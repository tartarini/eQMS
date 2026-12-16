"""QMS-wide registers: processes (ISO 13485 4.1.2, 4.1.3), infrastructure and its maintenance
(6.3), and software used in the QMS, production and monitoring (4.1.6, 7.5.6, 7.6)."""
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from . import services
from . import workflow as wf
from .access import form_page, qms_member, require_access, run
from .forms import (InfrastructureItemForm, MaintenanceForm, QmsProcessForm, QmsSoftwareForm,
                    SoftwareValidationForm)
from .models import AuditEvent, InfrastructureItem, QmsProcess, QmsSoftware, Signature


def _save(request, form, success):
    obj = form.save(commit=False)
    if run(request, services.save_register_entry, obj, request.user, success=success):
        form.save_m2m()
        return obj
    return None


def _create(request, form_class, title, list_name, detail_name, intro, success):
    form = form_class(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        obj = _save(request, form, success)
        if obj:
            return redirect(f"qms:{detail_name}", ref=obj.ref)
    return form_page(request, form, title, reverse(f"qms:{list_name}"), intro=intro)


def _edit(request, model, ref, form_class, detail_name):
    obj = get_object_or_404(model, ref=ref)
    form = form_class(request.POST or None, instance=obj, user=request.user)
    if request.method == "POST" and form.is_valid():
        if _save(request, form, "Saved."):
            return redirect(f"qms:{detail_name}", ref=ref)
    return form_page(request, form, f"Edit {obj.ref}", reverse(f"qms:{detail_name}", args=[ref]))


def _history(obj):
    return {"signatures": Signature.for_object(obj),
            "events": AuditEvent.for_object(obj).order_by("-id")}


# --- processes ---------------------------------------------------------------------------

@qms_member
def process_list(request):
    return render(request, "qms/process_list.html", {
        "processes": QmsProcess.objects.select_related("owner").prefetch_related(
            "objectives", "procedures", "audits")})


@qms_member
def process_create(request):
    return _create(request, QmsProcessForm, "New QMS process", "process_list", "process_detail",
                   "The QMS processes, who owns each, what goes in and out, how they interact "
                   "and how each is controlled and measured (ISO 13485 4.1.2, 4.1.3). QA or top "
                   "management maintain the register.", "Process added.")


@qms_member
def process_edit(request, ref):
    return _edit(request, QmsProcess, ref, QmsProcessForm, "process_detail")


@qms_member
def process_detail(request, ref):
    process = get_object_or_404(QmsProcess.objects.select_related("owner"), ref=ref)
    return render(request, "qms/process_detail.html", {
        "p": process, "audits": process.audits.select_related("device"), **_history(process)})


# --- infrastructure ----------------------------------------------------------------------

@qms_member
def infrastructure_list(request):
    return render(request, "qms/infrastructure_list.html", {
        "items": InfrastructureItem.objects.select_related("supplier")})


@qms_member
def infrastructure_create(request):
    return _create(request, InfrastructureItemForm, "New infrastructure item",
                   "infrastructure_list", "infrastructure_detail",
                   "Infrastructure whose maintenance affects quality: hosting, build and "
                   "deployment, backups, monitoring (ISO 13485 6.3). Say what maintenance it "
                   "needs and how often.", "Infrastructure item added.")


@qms_member
def infrastructure_edit(request, ref):
    return _edit(request, InfrastructureItem, ref, InfrastructureItemForm,
                 "infrastructure_detail")


@qms_member
def infrastructure_detail(request, ref):
    item = get_object_or_404(InfrastructureItem.objects.select_related("supplier"), ref=ref)
    if request.method == "POST":
        form = MaintenanceForm(request.POST)
        if form.is_valid():
            d = form.cleaned_data
            if run(request, services.record_maintenance, item, request.user, d["password"],
                   d["performed_on"], d["outcome"], d["details"],
                   success="Maintenance signed and recorded."):
                return redirect("qms:infrastructure_detail", ref=ref)
        else:
            messages.error(request, "Give the date, the outcome and what was done, and sign.")
    signatures = []
    for m in item.maintenance.select_related("performed_by"):
        signatures += list(Signature.for_object(m))
    return render(request, "qms/infrastructure_detail.html", {
        "i": item, "form": MaintenanceForm(), "maintenance": item.maintenance.all(),
        "signatures": signatures, "events": AuditEvent.for_object(item).order_by("-id")})


# --- software used in the QMS -------------------------------------------------------------

@qms_member
def software_list(request):
    return render(request, "qms/qms_software_list.html", {
        "items": QmsSoftware.objects.select_related("supplier")})


@qms_member
def software_create(request):
    return _create(request, QmsSoftwareForm, "New software used in the QMS", "software_list",
                   "software_detail",
                   "Software used in the QMS (ISO 13485 4.1.6), for production and service "
                   "provision such as build and deployment (7.5.6), or for monitoring and "
                   "measurement such as test tools (7.6). QA validates each before use, and "
                   "again when the version changes.", "Software added. QA validates it.")


@qms_member
def software_edit(request, ref):
    return _edit(request, QmsSoftware, ref, QmsSoftwareForm, "software_detail")


@qms_member
def software_detail(request, ref):
    sw = get_object_or_404(QmsSoftware.objects.select_related("supplier"), ref=ref)
    if request.method == "POST":
        form = SoftwareValidationForm(request.POST)
        if form.is_valid():
            d = form.cleaned_data
            if run(request, services.validate_software, sw, request.user, d["password"],
                   d["outcome"], d["summary"], success="Validation signed and recorded."):
                return redirect("qms:software_detail", ref=ref)
        else:
            messages.error(request, "Choose the outcome, summarise the validation and sign.")
    return render(request, "qms/qms_software_detail.html", {
        "s": sw, "form": SoftwareValidationForm(), **_history(sw)})


# --- analysis of data (ISO 13485 8.4, 8.2.5) ------------------------------------------------

@qms_member
def analysis(request):
    from . import analysis as A
    from .access import accessible_devices, current_device
    devices = accessible_devices(request.user).filter(active=True)
    code = request.GET.get("device")
    device = devices.filter(code=code).first() if code else current_device(request)
    data = A.dashboard([device] if device else devices, device=device)
    return render(request, "qms/analysis.html", {
        "device": device, "devices": devices, **data})


@qms_member
def threshold_create(request):
    from .forms import TrendThresholdForm
    form = TrendThresholdForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        if _save(request, form, "Threshold added."):
            return redirect("qms:analysis")
    return form_page(request, form, "New trend threshold", reverse("qms:analysis"),
                     intro="A count over a rolling window, for one device or every device, and "
                           "the limit above which a CAPA is prompted (ISO 13485 8.4). QA sets "
                           "thresholds; base each limit on the baseline, the risk file or the "
                           "PMS plan.")


@qms_member
def threshold_edit(request, ref):
    from .forms import TrendThresholdForm
    from .models import TrendThreshold
    obj = get_object_or_404(TrendThreshold, ref=ref)
    require_access(request, obj.device)
    form = TrendThresholdForm(request.POST or None, instance=obj, user=request.user)
    if request.method == "POST" and form.is_valid():
        if _save(request, form, "Saved."):
            return redirect("qms:analysis")
    return form_page(request, form, f"Edit {obj.ref}", reverse("qms:analysis"))


@qms_member
def threshold_capa(request, ref):
    from .models import TrendThreshold
    threshold = get_object_or_404(TrendThreshold, ref=ref)
    require_access(request, threshold.device)
    if request.method == "POST":
        capa = run(request, services.raise_trend_capa, threshold, request.user,
                   success="CAPA raised for the trend.")
        if capa:
            return redirect("qms:record_detail", ref=capa.ref)
    return redirect("qms:analysis")


# --- supplier agreements (ISO 13485 7.4) ----------------------------------------------------

@qms_member
def agreement_create(request, pk):
    from .forms import SupplierAgreementForm
    from .models import Supplier
    supplier = get_object_or_404(Supplier, pk=pk)
    form = SupplierAgreementForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        form.instance.supplier = supplier
        if _save(request, form, "Agreement added."):
            return redirect("qms:supplier_detail", pk=pk)
    return form_page(request, form, f"New agreement with {supplier.name}",
                     reverse("qms:supplier_detail", args=[pk]),
                     intro="A quality agreement, data processing agreement or contract with "
                           "the supplier, and when it expires (ISO 13485 7.4.1, 7.4.2). QA "
                           "records agreements.")


@qms_member
def agreement_edit(request, pk):
    from .forms import SupplierAgreementForm
    from .models import SupplierAgreement
    agreement = get_object_or_404(SupplierAgreement, pk=pk)
    form = SupplierAgreementForm(request.POST or None, instance=agreement, user=request.user)
    if request.method == "POST" and form.is_valid():
        if _save(request, form, "Saved."):
            return redirect("qms:supplier_detail", pk=agreement.supplier_id)
    return form_page(request, form, f"Edit agreement {agreement.reference}",
                     reverse("qms:supplier_detail", args=[agreement.supplier_id]))


# --- competence profiles and training records (ISO 13485 6.2) -------------------------------

@qms_member
def role_competence_create(request):
    from .forms import RoleCompetenceForm
    form = RoleCompetenceForm(request.POST or None, user=request.user,
                              initial={"role": request.GET.get("role")})
    if request.method == "POST" and form.is_valid():
        if _save(request, form, "Competence profile added."):
            return redirect("qms:competence_list")
    return form_page(request, form, "Competence required for a role",
                     reverse("qms:competence_list"),
                     intro="The education, training, skills and experience a QMS role needs "
                           "(ISO 13485 6.2 a). Competence records are assessed against it. QA or "
                           "top management maintain the profiles.")


@qms_member
def role_competence_edit(request, pk):
    from .forms import RoleCompetenceForm
    from .models import RoleCompetence
    obj = get_object_or_404(RoleCompetence, pk=pk)
    form = RoleCompetenceForm(request.POST or None, instance=obj, user=request.user)
    if request.method == "POST" and form.is_valid():
        if _save(request, form, "Saved."):
            return redirect("qms:competence_list")
    return form_page(request, form, f"Competence required: {obj.role}",
                     reverse("qms:competence_list"))


@qms_member
def training_record_create(request):
    from .forms import TrainingRecordForm
    form = TrainingRecordForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        obj = _save(request, form, "Training recorded. QA checks its effectiveness.")
        if obj:
            return redirect("qms:training_record_detail", ref=obj.ref)
    return form_page(request, form, "Record training", reverse("qms:competence_list"),
                     intro="Training other than reading a controlled document: an external "
                           "course, a conference, on-the-job or internal training (ISO 13485 "
                           "6.2). Record your own; QA can record anyone's.")


@qms_member
def training_record_detail(request, ref):
    from .forms import TrainingRecordEffectivenessForm
    from .models import TrainingRecord
    rec = get_object_or_404(TrainingRecord.objects.select_related("user"), ref=ref)
    if rec.user_id != request.user.pk and not services.user_has_role(request.user, [wf.QA]):
        from django.http import Http404
        raise Http404("Not found")
    if request.method == "POST":
        form = TrainingRecordEffectivenessForm(request.POST)
        if form.is_valid():
            d = form.cleaned_data
            if run(request, services.evaluate_training_record, rec, request.user,
                   d["password"], d["outcome"], d["method"],
                   success="Training effectiveness signed and recorded."):
                return redirect("qms:training_record_detail", ref=ref)
        else:
            messages.error(request, "Choose the outcome, say how it was checked and sign.")
    from .models import RoleCompetence
    return render(request, "qms/training_record_detail.html", {
        "t": rec, "form": TrainingRecordEffectivenessForm(),
        "profile": RoleCompetence.objects.filter(role=rec.role).first() if rec.role else None,
        **_history(rec)})


# --- regulatory submissions (ISO 13485 8.2.3, 7.2.3) ----------------------------------------

def _record_for(request, ref):
    from .models import Record
    record = get_object_or_404(Record, ref=ref)
    require_access(request, record.device)
    return record


@qms_member
def submission_plan(request, ref):
    record = _record_for(request, ref)
    if request.method == "POST":
        created = run(request, services.plan_submissions, record, request.user)
        if created is not None:
            if created is True or not created:
                messages.info(request, "Every market already has its submission planned.")
            else:
                messages.success(request, f"Planned {len(created)} submission(s).")
    return redirect("qms:record_detail", ref=ref)


@qms_member
def submission_create(request, ref):
    from .forms import SubmissionForm
    record = _record_for(request, ref)
    form = SubmissionForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        form.instance.record = record
        if run(request, services.add_submission, form.instance, request.user,
               success="Submission added."):
            return redirect("qms:record_detail", ref=ref)
    return form_page(request, form, f"New regulatory submission for {record.ref}",
                     reverse("qms:record_detail", args=[ref]),
                     intro="A follow-up, final, trend or other report to an authority. A trend "
                           "report with no due date gets the market's default deadline.")


@qms_member
def submission_submit(request, ref):
    from .forms import SubmitForm
    from .models import RegulatorySubmission
    sub = get_object_or_404(RegulatorySubmission.objects.select_related("record"), ref=ref)
    require_access(request, sub.record.device)
    if request.method == "POST":
        form = SubmitForm(request.POST)
        if form.is_valid():
            d = form.cleaned_data
            run(request, services.record_submission, sub, request.user, d["password"],
                d["submitted_on"], d["reference"], success="Submission signed and recorded.")
        else:
            messages.error(request, "Give the date submitted, the authority's reference and sign.")
    return redirect("qms:record_detail", ref=sub.record.ref)
