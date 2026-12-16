"""QMS-wide registers: processes (ISO 13485 4.1.2, 4.1.3), infrastructure and its maintenance
(6.3), and software used in the QMS, production and monitoring (4.1.6, 7.5.6, 7.6)."""
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from . import services
from .access import form_page, qms_member, run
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
