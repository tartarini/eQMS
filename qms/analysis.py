"""Analysis of data (ISO 13485 8.4) and monitoring of processes (8.2.5).

Computes, for one device or for the devices a person can see, the trends a manufacturer must
analyse: post-market reports, complaints, problem reports by severity, software item and
version, incidents, nonconformities, CAPA ageing, audit findings, quality objectives and the
measures of the QMS processes. ``TrendThreshold`` lines say when a count is high enough to need
a CAPA; :func:`evaluate` checks them. A breach also prompts the question whether the trend must
be reported (EU MDR Art. 88).
"""
from collections import Counter
from datetime import date, timedelta

from django.db.models import Q
from django.utils import timezone

from . import workflow as wf

# Metrics a threshold can watch: key -> (label, description of the count)
METRICS = {
    "pms_reports": ("Post-market reports", "post-market reports received in the window"),
    "complaints": ("Complaints", "complaints raised in the window"),
    "problem_reports": ("Problem reports", "problem reports raised in the window"),
    "serious_problems": ("Critical or major problem reports",
                         "problem reports of critical or major severity raised in the window"),
    "incidents": ("Incidents", "incidents raised in the window"),
    "nonconformances": ("Nonconformities", "nonconformities raised in the window"),
    "audit_nonconformities": ("Audits with nonconformities",
                              "internal audits raised in the window that found nonconformities"),
    "capas_aged": ("Open CAPAs older than the window",
                   "CAPAs still open that were raised before the window began"),
}
METRIC_CHOICES = [(k, v[0]) for k, v in METRICS.items()]

COUNTED_TYPES = [wf.COMPLAINT, wf.PROBLEM_REPORT, wf.INCIDENT, wf.NONCONFORMANCE, wf.CAPA]
AGE_BUCKETS = [(30, "Up to 30 days"), (90, "31 to 90 days"), (180, "91 to 180 days"),
               (None, "Over 180 days")]


def _records(devices, include_qms=True):
    from .models import Record
    cond = Q(device__in=devices)
    if include_qms:
        cond |= Q(device__isnull=True)
    return Record.objects.filter(cond)


def _pms(devices):
    from pms.models import Report
    return Report.objects.filter(device__in=devices)


def metric_value(metric: str, devices, window_days: int, today: date = None,
                 include_qms: bool = True) -> int:
    """The count a threshold compares with its limit."""
    today = today or timezone.localdate()
    start = today - timedelta(days=window_days)
    records = _records(devices, include_qms)
    in_window = records.filter(created_at__date__gt=start, created_at__date__lte=today)
    if metric == "pms_reports":
        return _pms(devices).filter(created_at__date__gt=start,
                                    created_at__date__lte=today).count()
    simple = {"complaints": wf.COMPLAINT, "problem_reports": wf.PROBLEM_REPORT,
              "incidents": wf.INCIDENT, "nonconformances": wf.NONCONFORMANCE}
    if metric in simple:
        return in_window.filter(record_type=simple[metric]).count()
    if metric == "serious_problems":
        return in_window.filter(record_type=wf.PROBLEM_REPORT,
                                severity__in=["critical", "major"]).count()
    if metric == "audit_nonconformities":
        return in_window.filter(record_type=wf.INTERNAL_AUDIT,
                                audit_findings="nonconformities").count()
    if metric == "capas_aged":
        return records.filter(record_type=wf.CAPA, created_at__date__lte=start).exclude(
            status__in=wf.TERMINAL_STATES).count()
    raise ValueError(f"Unknown metric {metric}")


def _months(today, count):
    """The first day of each of the last ``count`` months, oldest first."""
    first = today.replace(day=1)
    out = []
    for _ in range(count):
        out.append(first)
        first = (first - timedelta(days=1)).replace(day=1)
    return list(reversed(out))


def monthly(devices, months: int = 12, today: date = None, include_qms=True) -> dict:
    """Counts per month for post-market reports and each counted record type."""
    today = today or timezone.localdate()
    starts = _months(today, months)
    keys = [f"{m:%Y-%m}" for m in starts]
    rows = {"labels": [f"{m:%b %Y}" for m in starts], "series": []}
    begin = starts[0]
    records = _records(devices, include_qms).filter(created_at__date__gte=begin)
    pms = Counter(f"{r:%Y-%m}" for r in _pms(devices).filter(
        created_at__date__gte=begin).values_list("created_at", flat=True))
    rows["series"].append({"label": "Post-market reports", "counts": [pms[k] for k in keys]})
    labels = dict(wf.RECORD_TYPES)
    for t in COUNTED_TYPES:
        c = Counter(f"{d:%Y-%m}" for d in records.filter(record_type=t).values_list(
            "created_at", flat=True))
        rows["series"].append({"label": labels[t], "counts": [c[k] for k in keys]})
    for s in rows["series"]:
        s["total"] = sum(s["counts"])
        s["max"] = max(s["counts"]) or 1
        s["cells"] = list(zip(rows["labels"], s["counts"]))
    return rows


def breakdowns(devices, months: int = 12, today: date = None) -> dict:
    """Complaints and problem reports in the period by severity, software item and version."""
    today = today or timezone.localdate()
    begin = _months(today, months)[0]
    qs = _records(devices, include_qms=False).filter(
        record_type__in=[wf.COMPLAINT, wf.PROBLEM_REPORT], created_at__date__gte=begin)

    def count(field, labels=None):
        c = Counter(qs.values_list(field, flat=True))
        out = [((labels or {}).get(k, k) or "Not recorded", n) for k, n in c.most_common()]
        return out

    from .models import Record
    return {"severity": count("severity", dict(Record.SEVERITY)),
            "software_item": count("software_item")[:10],
            "software_version": count("software_version")[:10]}


def by_supplier(devices, months: int = 12, today: date = None, include_qms=True) -> list:
    """Nonconformities and CAPAs naming a supplier in the period (ISO 13485 8.4 d)."""
    today = today or timezone.localdate()
    begin = _months(today, months)[0]
    qs = _records(devices, include_qms).filter(
        record_type__in=[wf.NONCONFORMANCE, wf.CAPA], supplier__isnull=False,
        created_at__date__gte=begin)
    rows = Counter((r["supplier__pk"], r["supplier__name"], r["record_type"])
                   for r in qs.values("supplier__pk", "supplier__name", "record_type"))
    out = {}
    for (pk, name, rtype), n in rows.items():
        row = out.setdefault(pk, {"pk": pk, "name": name, "ncs": 0, "capas": 0})
        row["ncs" if rtype == wf.NONCONFORMANCE else "capas"] += n
    return sorted(out.values(), key=lambda r: -(r["ncs"] + r["capas"]))


def capa_ageing(devices, today: date = None, include_qms=True) -> dict:
    """Open CAPAs by age, and the mean days to close CAPAs closed in the last 12 months."""
    today = today or timezone.localdate()
    capas = _records(devices, include_qms).filter(record_type=wf.CAPA)
    buckets = Counter()
    open_capas = list(capas.exclude(status__in=wf.TERMINAL_STATES).values_list(
        "created_at", flat=True))
    for created in open_capas:
        age = (today - timezone.localdate(created)).days
        for limit, label in AGE_BUCKETS:
            if limit is None or age <= limit:
                buckets[label] += 1
                break
    closed = capas.filter(closed_at__isnull=False,
                          closed_at__date__gte=today - timedelta(days=365))
    days = [(c.closed_at - c.created_at).days for c in closed.only("closed_at", "created_at")]
    return {"buckets": [(label, buckets[label]) for _, label in AGE_BUCKETS],
            "open": len(open_capas), "closed": len(days),
            "mean_days_to_close": round(sum(days) / len(days)) if days else None}


def audit_findings(devices, months: int = 12, today: date = None, include_qms=True) -> list:
    today = today or timezone.localdate()
    begin = _months(today, months)[0]
    c = Counter(_records(devices, include_qms).filter(
        record_type=wf.INTERNAL_AUDIT, created_at__date__gte=begin).values_list(
        "audit_findings", flat=True))
    labels = dict(wf.AUDIT_FINDINGS)
    return [(labels.get(k, "Not yet recorded"), n) for k, n in c.most_common()]


def evaluate(thresholds, today: date = None) -> list:
    """For each threshold: its current value and whether it is breached."""
    from .models import Device
    out = []
    for t in thresholds:
        devices = [t.device] if t.device else Device.objects.filter(active=True)
        value = metric_value(t.metric, devices, t.window_days, today,
                             include_qms=t.device is None)
        out.append({"t": t, "value": value, "breached": value > t.limit,
                    "capa_open": t.capa_id is not None
                    and t.capa.status not in wf.TERMINAL_STATES})
    return out


def dashboard(devices, device=None, today: date = None) -> dict:
    """Everything the analysis page shows for one device (``device``) or several."""
    from .models import QmsProcess, QualityObjective, TrendThreshold
    include_qms = device is None
    objectives = QualityObjective.objects.exclude(status="retired")
    objectives = objectives.filter(device=device) if device else objectives.filter(
        Q(device__in=devices) | Q(device__isnull=True))
    thresholds = TrendThreshold.objects.filter(active=True).select_related("device", "capa")
    thresholds = thresholds.filter(device=device) if device else thresholds.filter(
        Q(device__in=devices) | Q(device__isnull=True))
    return {
        "monthly": monthly(devices, today=today, include_qms=include_qms),
        "breakdowns": breakdowns(devices, today=today),
        "capa": capa_ageing(devices, today=today, include_qms=include_qms),
        "audits": audit_findings(devices, today=today, include_qms=include_qms),
        "suppliers": by_supplier(devices, today=today, include_qms=include_qms),
        "objectives": objectives.select_related("device"),
        "processes": QmsProcess.objects.filter(active=True).prefetch_related("objectives")
        if include_qms else [],
        "thresholds": evaluate(thresholds, today),
    }
