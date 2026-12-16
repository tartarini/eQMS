"""QMS registers: quality objectives, the internal audit programme, competence and training
effectiveness, retention decisions and the conformity checklist (Essential Requirements or
GSPRs) of each device."""
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from . import conformity, services
from . import workflow as wf
from .access import (accessible_devices, current_device, form_page, qms_member, require_access,
                     run, scope)
from .forms import (AppointmentForm, DeploymentForm, AppointmentSignForm, AuditProgrammeItemForm, CompetenceAssessmentForm, CompetenceRecordForm,
                    ConformityRequirementForm, ObjectiveReviewForm, QualityObjectiveForm,
                    RetentionDecisionForm, TrainingEffectivenessForm)
from .models import (Appointment, AuditEvent, Deployment, InfrastructureItem, QmsProcess,
                     QmsSoftware, AuditProgrammeItem, CompetenceRecord, ConformityRequirement,
                     Device, QualityObjective, RetentionDecision, Signature, TrainingAssignment)


def _save(request, form, success):
    obj = form.save(commit=False)
    if run(request, services.save_register_entry, obj, request.user, success=success):
        if hasattr(form, "save_m2m"):
            form.save_m2m()
        return obj
    return None


@qms_member
def registers(request):
    """The QMS registers at a glance."""
    devices = accessible_devices(request.user)
    objectives = scope(QualityObjective.objects.all(), request, allow_shared=True)
    programme = scope(AuditProgrammeItem.objects.filter(active=True), request, allow_shared=True)
    return render(request, "qms/registers.html", {
        "objectives": objectives.exclude(status="retired").count(),
        "objectives_overdue": sum(o.review_overdue for o in objectives),
        "programme": programme.count(),
        "programme_overdue": sum(p.overdue for p in programme),
        "competence_pending": _visible_competence(request).filter(status="pending").count(),
        "effectiveness_pending": _effectiveness_pending(request).count(),
        "retention_open": len(services.open_retention_items()),
        "appointments_active": Appointment.objects.filter(status="active").count(),
        "processes": QmsProcess.objects.filter(active=True).count(),
        "infrastructure_overdue": sum(i.overdue for i in InfrastructureItem.objects.all()),
        "infrastructure": InfrastructureItem.objects.filter(active=True).count(),
        "software": QmsSoftware.objects.exclude(status="retired").count(),
        "software_to_validate": sum(s.needs_validation for s in QmsSoftware.objects.all()),
        "appointments_draft": Appointment.objects.filter(status="draft").count(),
        "devices": devices.filter(active=True).order_by("code"),
    })


# --- quality objectives ------------------------------------------------------------------

@qms_member
def objective_list(request):
    status = request.GET.get("status", "current")
    objectives = scope(QualityObjective.objects.select_related("device", "owner"), request,
                       allow_shared=True)
    if status == "current":
        objectives = objectives.exclude(status="retired")
    return render(request, "qms/objective_list.html", {"objectives": objectives,
                                                       "status": status})


@qms_member
def objective_create(request):
    form = QualityObjectiveForm(request.POST or None, user=request.user,
                                initial={"device": current_device(request)})
    if request.method == "POST" and form.is_valid():
        obj = _save(request, form, "Quality objective added.")
        if obj:
            return redirect("qms:objective_detail", ref=obj.ref)
    return form_page(request, form, "New quality objective", reverse("qms:objective_list"),
                     intro="Objectives are measurable and consistent with the quality policy "
                           "(ISO 13485 5.4.1). QA or top management add and review them.")


@qms_member
def objective_edit(request, ref):
    obj = get_object_or_404(QualityObjective, ref=ref)
    require_access(request, obj.device)
    form = QualityObjectiveForm(request.POST or None, instance=obj, user=request.user)
    if request.method == "POST" and form.is_valid():
        if _save(request, form, "Saved."):
            return redirect("qms:objective_detail", ref=ref)
    return form_page(request, form, f"Edit {obj.ref}",
                     reverse("qms:objective_detail", args=[ref]))


@qms_member
def objective_detail(request, ref):
    obj = get_object_or_404(QualityObjective.objects.select_related("device", "owner"), ref=ref)
    require_access(request, obj.device)
    if request.method == "POST":
        form = ObjectiveReviewForm(request.POST)
        if form.is_valid():
            if run(request, services.review_objective, obj, request.user,
                   form.cleaned_data["password"], form.cleaned_data["outcome"],
                   form.cleaned_data["result"], success="Review signed and recorded."):
                return redirect("qms:objective_detail", ref=ref)
        else:
            messages.error(request, "Choose the status, record the result and sign.")
    return render(request, "qms/objective_detail.html", {
        "o": obj, "review_form": ObjectiveReviewForm(initial={"outcome": obj.status}),
        "signatures": Signature.for_object(obj),
        "events": AuditEvent.for_object(obj).order_by("-id"),
    })


# --- internal audit programme ------------------------------------------------------------

@qms_member
def audit_programme(request):
    items = scope(AuditProgrammeItem.objects.select_related("device")
                  .prefetch_related("audits"), request, allow_shared=True)
    return render(request, "qms/audit_programme.html", {"items": items})


@qms_member
def programme_create(request):
    form = AuditProgrammeItemForm(request.POST or None, user=request.user,
                                  initial={"device": current_device(request)})
    if request.method == "POST" and form.is_valid():
        if _save(request, form, "Added to the audit programme."):
            return redirect("qms:audit_programme")
    return form_page(request, form, "Add to the audit programme",
                     reverse("qms:audit_programme"),
                     intro="Plan audits of each process at intervals that reflect its importance "
                           "and earlier results (ISO 13485 8.2.4). Internal Audit records are "
                           "raised automatically as each audit falls due.")


@qms_member
def programme_edit(request, pk):
    item = get_object_or_404(AuditProgrammeItem, pk=pk)
    require_access(request, item.device)
    form = AuditProgrammeItemForm(request.POST or None, instance=item, user=request.user)
    if request.method == "POST" and form.is_valid():
        if _save(request, form, "Saved."):
            return redirect("qms:audit_programme")
    return form_page(request, form, f"Edit audit programme: {item}",
                     reverse("qms:audit_programme"))


# --- competence and training effectiveness -------------------------------------------------

def _visible_competence(request):
    devices = accessible_devices(request.user)
    from django.db.models import Q
    return CompetenceRecord.objects.select_related("user", "device").filter(
        Q(device__isnull=True) | Q(device__in=devices))


def _effectiveness_pending(request):
    devices = accessible_devices(request.user)
    from django.db.models import Q
    return (TrainingAssignment.objects.filter(completed_at__isnull=False, effectiveness="")
            .filter(Q(version__document__device__isnull=True)
                    | Q(version__document__device__in=devices))
            .select_related("user", "version__document").order_by("completed_at"))


@qms_member
def competence_list(request):
    from .models import RoleCompetence, TrainingRecord
    training = TrainingRecord.objects.select_related("user")
    if not services.user_has_role(request.user, [wf.QA]):
        training = training.filter(user=request.user)
    return render(request, "qms/competence_list.html", {
        "profiles": RoleCompetence.objects.all(),
        "training_records": training[:200],
        "records": _visible_competence(request),
        "pending": _effectiveness_pending(request)[:100],
        "effect_form": TrainingEffectivenessForm(),
    })


@qms_member
def competence_create(request):
    form = CompetenceRecordForm(request.POST or None, user=request.user,
                                initial={"device": current_device(request)})
    if request.method == "POST" and form.is_valid():
        obj = _save(request, form, "Competence record added. QA assesses it with a signature.")
        if obj:
            return redirect("qms:competence_detail", ref=obj.ref)
    return form_page(request, form, "New competence record", reverse("qms:competence_list"),
                     intro="The education, training, skills and experience a person has for a "
                           "role (ISO 13485 6.2). For a Clinical Safety Officer, include their "
                           "professional registration (DCB0129).")


@qms_member
def competence_edit(request, ref):
    obj = get_object_or_404(CompetenceRecord, ref=ref)
    require_access(request, obj.device)
    form = CompetenceRecordForm(request.POST or None, instance=obj, user=request.user)
    if request.method == "POST" and form.is_valid():
        if _save(request, form, "Saved."):
            return redirect("qms:competence_detail", ref=ref)
    return form_page(request, form, f"Edit {obj.ref}",
                     reverse("qms:competence_detail", args=[ref]))


@qms_member
def competence_detail(request, ref):
    obj = get_object_or_404(_visible_competence(request), ref=ref)
    if request.method == "POST":
        form = CompetenceAssessmentForm(request.POST)
        if form.is_valid():
            if run(request, services.assess_competence, obj, request.user,
                   form.cleaned_data["password"], form.cleaned_data["outcome"],
                   form.cleaned_data["assessment"], form.cleaned_data["next_review"],
                   success="Assessment signed and recorded."):
                return redirect("qms:competence_detail", ref=ref)
        else:
            messages.error(request, "Choose the outcome, record the basis and sign.")
    from .models import RoleCompetence, TrainingRecord
    return render(request, "qms/competence_detail.html", {
        "c": obj, "assess_form": CompetenceAssessmentForm(),
        "profile": RoleCompetence.objects.filter(role=obj.role, active=True).first(),
        "training_records": TrainingRecord.objects.filter(user=obj.user),
        "signatures": Signature.for_object(obj),
        "events": AuditEvent.for_object(obj).order_by("-id"),
    })


@qms_member
@require_POST
def training_evaluate(request, pk):
    assignment = get_object_or_404(_effectiveness_pending(request), pk=pk)
    form = TrainingEffectivenessForm(request.POST)
    if form.is_valid():
        run(request, services.evaluate_training, assignment, request.user,
            form.cleaned_data["password"], form.cleaned_data["outcome"],
            form.cleaned_data["method"], success="Training effectiveness signed and recorded.")
    else:
        messages.error(request, "Choose the outcome, say how it was checked and sign.")
    return redirect("qms:competence_list")


# --- appointments -------------------------------------------------------------------------

@qms_member
def appointment_list(request):
    appointments = Appointment.objects.select_related("user")
    current = {a.role: a for a in appointments if a.status == "active"}
    return render(request, "qms/appointment_list.html", {
        "appointments": appointments,
        "roles": [(code, label, current.get(code)) for code, label in Appointment.ROLES],
    })


@qms_member
def appointment_create(request):
    form = AppointmentForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        obj = _save(request, form, "Appointment drafted. Top management signs it to put it in "
                                   "effect.")
        if obj:
            return redirect("qms:appointment_detail", ref=obj.ref)
    return form_page(request, form, "New appointment", reverse("qms:appointment_list"),
                     intro="Top management appoints a management representative with documented "
                           "responsibilities and authority (ISO 13485 5.5.2). The PRRC (EU MDR "
                           "Art. 15) and UK Responsible Person are appointed the same way.")


@qms_member
def appointment_edit(request, ref):
    obj = get_object_or_404(Appointment, ref=ref, status="draft")
    form = AppointmentForm(request.POST or None, instance=obj, user=request.user)
    if request.method == "POST" and form.is_valid():
        if _save(request, form, "Saved."):
            return redirect("qms:appointment_detail", ref=ref)
    return form_page(request, form, f"Edit {obj.ref}",
                     reverse("qms:appointment_detail", args=[ref]))


@qms_member
def appointment_detail(request, ref):
    obj = get_object_or_404(Appointment.objects.select_related("user"), ref=ref)
    if request.method == "POST":
        form = AppointmentSignForm(request.POST)
        if form.is_valid():
            if run(request, services.sign_appointment, obj, request.user,
                   form.cleaned_data["password"],
                   success="Appointment signed. It is now in effect."):
                return redirect("qms:appointment_detail", ref=ref)
        else:
            messages.error(request, "Enter your password or signing PIN to sign.")
    return render(request, "qms/appointment_detail.html", {
        "a": obj, "sign_form": AppointmentSignForm(),
        "signatures": Signature.for_object(obj),
        "events": AuditEvent.for_object(obj).order_by("-id"),
    })


# --- retention decisions -------------------------------------------------------------------

@qms_member
def retention(request):
    if request.method == "POST":
        form = RetentionDecisionForm(request.POST)
        if form.is_valid():
            d = form.cleaned_data
            run(request, services.decide_retention, d["object_type"], d["object_ref"],
                request.user, d["password"], d["decision"], d["rationale"], d["retain_until"],
                success=f"Retention decision for {d['object_ref']} signed and recorded.")
        else:
            messages.error(request, "Choose a decision, give the reason and sign.")
        return redirect("qms:retention")
    devices = {d.code for d in accessible_devices(request.user)}
    items = [i for i in services.open_retention_items()
             if i["device"] in devices or i["device"] == "QMS-wide"]
    for i in items:
        i["form"] = RetentionDecisionForm(initial={"object_type": i["kind"],
                                                   "object_ref": i["ref"]},
                                          prefix=f"{i['kind']}-{i['ref']}")
    from django.db.models import Q
    from .models import Document, Record
    visible = accessible_devices(request.user)
    refs = set(Record.objects.filter(device__in=visible).values_list("ref", flat=True)) | set(
        Document.objects.filter(Q(device__isnull=True) | Q(device__in=visible))
        .values_list("number", flat=True))
    decisions = [d for d in RetentionDecision.objects.select_related("decided_by")[:200]
                 if d.object_ref in refs][:50]
    return render(request, "qms/retention.html", {"items": items, "decisions": decisions})


# --- conformity checklist -------------------------------------------------------------------

# --- software releases and deployments -------------------------------------------------------

@qms_member
def deployments(request, code):
    """Authorised releases of a device and where each runs (ISO 13485 7.5.8, 7.5.9)."""
    device = get_object_or_404(Device, code=code)
    require_access(request, device)
    form = DeploymentForm(request.POST or None, device=device)
    if request.method == "POST" and form.is_valid():
        if _save(request, form, "Deployment recorded."):
            return redirect("qms:deployments", code=code)
    rows = device.deployments.select_related("release")
    return render(request, "qms/deployments.html", {
        "device": device, "form": form,
        "active": [d for d in rows if d.active],
        "retired": [d for d in rows if not d.active],
        "releases": device.records.filter(record_type=wf.RELEASE).order_by("-created_at"),
    })


@qms_member
def deployment_edit(request, pk):
    obj = get_object_or_404(Deployment.objects.select_related("device"), pk=pk)
    require_access(request, obj.device)
    form = DeploymentForm(request.POST or None, instance=obj, device=obj.device)
    if request.method == "POST" and form.is_valid():
        if _save(request, form, "Saved."):
            return redirect("qms:deployments", code=obj.device.code)
    return form_page(request, form, f"Edit deployment at {obj.site}",
                     reverse("qms:deployments", args=[obj.device.code]),
                     intro="Set Retired on when the site stops running this release, for example "
                           "after an upgrade (record the new release as its own deployment).")


@qms_member
def trace_matrix(request, code):
    """Design inputs to outputs, verification and validation (ISO 13485 7.3.4, 7.3.6, 7.3.7)."""
    from . import trace
    device = get_object_or_404(Device, code=code)
    require_access(request, device)
    return render(request, "qms/trace_matrix.html", {"device": device,
                                                     "matrix": trace.build(device)})


@qms_member
def conformity_checklist(request, code):
    device = get_object_or_404(Device, code=code)
    require_access(request, device)
    if request.method == "POST":
        framework = request.POST.get("framework", "")
        added = run(request, services.seed_conformity, device, framework, request.user)
        if added is not None:
            messages.success(request, f"{added} requirement(s) added to the checklist.")
        return redirect("qms:conformity_checklist", code=code)
    rows = device.conformity_requirements.all()
    present = set(rows.values_list("framework", flat=True))
    return render(request, "qms/conformity_checklist.html", {
        "device": device, "rows": rows,
        "frameworks": [(f, dict(ConformityRequirement.FRAMEWORKS)[f], f in present)
                       for f in conformity.frameworks_for(device)],
        "gaps": sum(1 for r in rows if r.gap),
    })


@qms_member
def conformity_edit(request, pk):
    row = get_object_or_404(ConformityRequirement.objects.select_related("device"), pk=pk)
    require_access(request, row.device)
    form = ConformityRequirementForm(request.POST or None, instance=row)
    if request.method == "POST" and form.is_valid():
        if _save(request, form, "Saved."):
            return redirect(reverse("qms:conformity_checklist", args=[row.device.code])
                            + f"#req-{row.pk}")
    return form_page(request, form,
                     f"{row.get_framework_display()} {row.number} – {row.device.name}",
                     reverse("qms:conformity_checklist", args=[row.device.code]),
                     intro=row.requirement)
