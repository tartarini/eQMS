"""Management review input pack (ISO 13485 5.6.2).

When QA records a management review as held, the inputs the standard lists are compiled from
the QMS and frozen on the record as text, so the review shows exactly what was in front of top
management. A device review covers that device's records; a QMS-wide review (no device) covers
every device. The period runs from the last closed review of the same scope, or the previous 12
months when there is none.
"""
from datetime import timedelta

from django.utils import timezone

from . import workflow as wf


def period_start(record):
    from .models import Record
    previous = (Record.objects.filter(record_type=wf.MANAGEMENT_REVIEW, status="closed",
                                      device=record.device, closed_at__isnull=False)
                .exclude(pk=record.pk).order_by("-closed_at").first())
    if previous:
        return previous.closed_at, previous
    return timezone.now() - timedelta(days=365), None


def _records(record, since):
    from .models import Record
    qs = Record.objects.all()
    if record.device_id:
        qs = qs.filter(device=record.device)
    return qs, qs.filter(created_at__gte=since)


def _count(qs, **filters):
    return qs.filter(**filters).count()


def build_pack(record) -> str:
    """The pack as text, computed now (also shown as a preview before the review is held)."""
    from pms.models import Report

    from .models import QualityObjective, Supplier
    since, previous = period_start(record)
    every, new = _records(record, since)
    open_ = every.exclude(status__in=wf.TERMINAL_STATES)
    closed = every.filter(closed_at__gte=since)
    reports = Report.objects.filter(created_at__gte=since)
    if record.device_id:
        reports = reports.filter(device=record.device)
    objectives = QualityObjective.objects.exclude(status="retired")
    if record.device_id:
        objectives = objectives.filter(device__in=[record.device]) | \
            objectives.filter(device__isnull=True)

    def line(label, value):
        return f"- {label}: {value}"

    scope = record.device.name if record.device_id else "the whole QMS (all devices)"
    out = [f"Management review inputs for {scope}, from {since:%d %b %Y} to "
           f"{timezone.now():%d %b %Y} (ISO 13485 5.6.2). Compiled automatically when the "
           "review was held."]

    out += ["", "a) Feedback"]
    for kind, label in Report.KINDS:
        out.append(line(f"Post-market reports: {label.lower()}",
                        reports.filter(kind=kind).count()))
    out.append(line("Post-market reports stating harm or high severity",
                    sum(1 for r in reports if r.needs_hazard_review)))

    out += ["", "b) Complaint handling"]
    out.append(line("Complaints received", _count(new, record_type=wf.COMPLAINT)))
    out.append(line("Complaints closed", _count(closed, record_type=wf.COMPLAINT)))
    out.append(line("Complaints open now", _count(open_, record_type=wf.COMPLAINT)))

    out += ["", "c) Reporting to regulatory authorities"]
    out.append(line("Incidents raised", _count(new, record_type=wf.INCIDENT)))
    out.append(line("Incidents reported (with a reference)",
                    new.filter(record_type=wf.INCIDENT).exclude(mhra_reference="").count()))
    out.append(line("Field safety notices issued",
                    every.filter(record_type=wf.FIELD_SAFETY, issued_on__gte=since.date()).count()))

    out += ["", "d) Audits"]
    out.append(line("Internal audits closed", _count(closed, record_type=wf.INTERNAL_AUDIT)))
    out.append(line("Audits with nonconformities",
                    _count(closed, record_type=wf.INTERNAL_AUDIT,
                           audit_findings="nonconformities")))
    out.append(line("Internal audits open now", _count(open_, record_type=wf.INTERNAL_AUDIT)))

    out += ["", "e) Monitoring and measurement of processes (quality objectives)"]
    for o in objectives.order_by("ref").distinct():
        flag = " (review overdue)" if o.review_overdue else ""
        out.append(line(f"{o.ref} {o.title}", f"{o.get_status_display()}; latest result: "
                                              f"{o.latest_result or 'none recorded'}{flag}"))
    if not objectives.exists():
        out.append("- No quality objectives.")

    from .models import QmsProcess
    processes = list(QmsProcess.objects.filter(active=True).prefetch_related("objectives"))
    if processes:
        out.append("- QMS processes and their measures:")
        for proc in processes:
            measured = "; ".join(f"{o.ref} {o.get_status_display()}" for o in proc.objectives.all())
            out.append(f"  - {proc.ref} {proc.name} (risk {proc.get_risk_display().lower()}): "
                       f"{measured or proc.measures or 'no measure recorded'}")

    out += ["", "f) Monitoring and measurement of product"]
    out.append(line("Problem Reports raised", _count(new, record_type=wf.PROBLEM_REPORT)))
    out.append(line("Problem Reports open now", _count(open_, record_type=wf.PROBLEM_REPORT)))
    out.append(line("Nonconforming product records raised",
                    _count(new, record_type=wf.NONCONFORMANCE)))
    out.append(line("Software releases authorised", _count(closed, record_type=wf.RELEASE)))

    out += ["", "g) Corrective and preventive action"]
    out.append(line("CAPAs opened", _count(new, record_type=wf.CAPA)))
    out.append(line("CAPAs closed", _count(closed, record_type=wf.CAPA)))
    overdue_capas = [r.ref for r in open_.filter(record_type=wf.CAPA) if r.is_overdue]
    out.append(line("CAPAs open now", _count(open_, record_type=wf.CAPA)
                    ) + (f" (overdue: {', '.join(overdue_capas)})" if overdue_capas else ""))

    out += ["", "h) Follow-up actions from previous management reviews"]
    if previous is None:
        out.append("- No earlier review of this scope.")
    else:
        targets = previous.outgoing_links.filter(link_type__in=("escalated_to", "triggered"))
        out.append(f"- Previous review {previous.ref}: actions decided: "
                   f"{previous.get_actions_raised_display() or 'not recorded'}")
        for link in targets.select_related("target"):
            out.append(line(f"{link.target.ref} {link.target.title}",
                            link.target.get_status_display()))

    out += ["", "i) Changes that could affect the QMS"]
    out.append(line("Change Requests closed", _count(closed, record_type=wf.CHANGE_REQUEST)))
    out.append(line("Changes to the QMS itself (no device) closed",
                    closed.filter(record_type=wf.CHANGE_REQUEST, device__isnull=True).count()))
    out.append(line("Change Requests open now", _count(open_, record_type=wf.CHANGE_REQUEST)))

    from .analysis import evaluate
    from .models import TrendThreshold
    thresholds = TrendThreshold.objects.filter(active=True).select_related("device", "capa")
    if record.device_id:
        thresholds = thresholds.filter(device=record.device)
    breached = [r for r in evaluate(thresholds) if r["breached"]]
    out += ["", "Trend analysis (ISO 13485 8.4)"]
    out.append(line("Trend thresholds breached", len(breached)))
    for r in breached:
        capa = f", {r['t'].capa.ref}" if r["t"].capa_id else ", no CAPA raised"
        out.append(f"  - {r['t']}: {r['value']}{capa}")

    from .models import InfrastructureItem, QmsSoftware
    out += ["", "Infrastructure and software used in the QMS"]
    out.append(line("Infrastructure maintenance overdue",
                    sum(1 for i in InfrastructureItem.objects.all() if i.overdue)))
    out.append(line("Software awaiting validation or revalidation",
                    sum(1 for s in QmsSoftware.objects.all() if s.needs_validation)))

    out += ["", "Suppliers"]
    suppliers = list(Supplier.objects.all())
    out.append(line("Supplier evaluations overdue",
                    sum(1 for s in suppliers if s.evaluation_overdue)))
    from .models import SupplierAgreement
    out.append(line("Supplier agreements expired",
                    sum(1 for a in SupplierAgreement.objects.filter(active=True) if a.expired)))
    out.append(line("Nonconformities and CAPAs naming a supplier",
                    new.filter(record_type__in=[wf.NONCONFORMANCE, wf.CAPA],
                               supplier__isnull=False).count()))

    out += ["", "j) Recommendations for improvement and k) new or revised regulatory "
            "requirements: see 'Review inputs' on this record."]
    return "\n".join(out)


def compile_pack(record):
    """Freeze the pack on the record. Called by the management review 'hold' transition."""
    record.review_input_pack = build_pack(record)
