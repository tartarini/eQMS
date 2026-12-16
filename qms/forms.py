import os

from django import forms
from django.conf import settings
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator

from . import workflow as wf
from .models import (AUTHORISED_REP_ROLE, MANUFACTURER_ROLE, OPERATOR_ROLE_LABELS,
                     OPERATOR_ROLES, Appointment, Attachment, Deployment, AuditProgrammeItem, CompetenceRecord,
                     ConformityRequirement, Device, Document, DocumentLink, DocumentVersion,
                     Hazard, Organisation, QualityObjective, Record, RecordLink, RetentionDecision,
                     RiskControl, SoupItem, Supplier, TrainingAssignment, join_operator_roles,
                     parse_operator_roles)

DATE_FIELDS = {"date_aware", "effectiveness_due", "due_date", "period_start", "period_end",
               "planned_date", "issued_on", "verified_on", "next_due", "next_review",
               "last_anomaly_review"}
TEXTAREAS = {"description", "investigation_summary", "root_cause", "impact_analysis",
             "audit_scope", "attendees", "review_inputs", "resource_needs",
             "concession_justification", "acceptance_criteria",
             "resolution", "reportability_rationale", "change_summary", "hazard", "cause",
             "hazardous_situation", "harm", "benefit_risk_rationale", "scope", "notes",
             "purpose", "known_anomalies", "intended_purpose", "intended_users",
             "patient_population", "contraindications", "classification_rule", "manufacturer",
             "uk_responsible_person", "standards_applied", "software_items",
             "no_investigation_reason", "fsca_action", "fsca_recipients", "verification",
             "policy_link", "measure", "education", "qualifications", "experience",
             "justification", "method", "evidence"}


def _widgets(field_names):
    widgets = {}
    for name in field_names:
        if name in DATE_FIELDS:
            widgets[name] = forms.DateInput(attrs={"type": "date"})
        elif name in TEXTAREAS:
            widgets[name] = forms.Textarea(attrs={"rows": 3})
    if "hazards" in field_names:
        widgets["hazards"] = forms.SelectMultiple(attrs={"size": 6})
    return widgets


class SoftwareItemInput(forms.TextInput):
    """Text box that suggests the software items of the devices on offer (HTML datalist)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.suggestions = []  # (item, device code)

    def render(self, name, value, attrs=None, renderer=None):
        from django.utils.html import format_html, format_html_join
        list_id = f"{(attrs or {}).get('id') or 'id_' + name}_options"
        attrs = {**(attrs or {}), "list": list_id, "autocomplete": "off"}
        html = super().render(name, value, attrs, renderer)
        options = format_html_join("", '<option value="{}">{}</option>', self.suggestions)
        return format_html('{}<datalist id="{}">{}</datalist>', html, list_id, options)


class DeviceScopedForm:
    """Mixin: limits device-linked choices to the devices this person can access, and checks
    that a software item is one of its device's items."""

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        devices = Device.objects.filter(active=True)
        if user is not None:
            from .access import accessible_devices
            devices = accessible_devices(user)
            for name, field in self.fields.items():
                model = getattr(getattr(field, "queryset", None), "model", None)
                if model is Device:
                    field.queryset = field.queryset.filter(pk__in=devices)
                elif model is Hazard:
                    field.queryset = field.queryset.filter(device__in=devices)
                elif model is Record:
                    field.queryset = field.queryset.filter(device__in=devices)
        if "software_item" in self.fields:
            widget = SoftwareItemInput()
            widget.suggestions = [(item, d.code) for d in devices.order_by("code")
                                  for item in d.software_item_list()]
            self.fields["software_item"].widget = widget

    def _chosen_devices(self, data):
        if data.get("device"):
            return [data["device"]]
        if data.get("devices") is not None:
            return list(data["devices"])
        device = getattr(self.instance, "device", None) if hasattr(self, "instance") else None
        return [device] if device else []

    def clean(self):
        data = super().clean()
        item = (data.get("software_item") or "").strip()
        if "software_item" in self.fields and item:
            allowed = [i for d in self._chosen_devices(data) for i in d.software_item_list()]
            if allowed:
                match = next((i for i in allowed if i.lower() == item.lower()), None)
                if match is None:
                    self.add_error("software_item", "Choose one of the device's software items: "
                                   + ", ".join(allowed) + ".")
                else:
                    data["software_item"] = match
        return data


class RecordFormBase(DeviceScopedForm, forms.ModelForm):
    def clean(self):
        data = super().clean()
        device = data.get("device")
        hazards = data.get("hazards")
        if device and hazards:
            wrong = [h.ref for h in hazards if h.device_id != device.pk]
            if wrong:
                self.add_error("hazards", f"{', '.join(wrong)} belong(s) to another device.")
        return data


def record_form_class(record_type: str):
    field_names = ["device", "title", "description", "owner"] + wf.TYPE_FIELDS[record_type]
    form = forms.modelform_factory(Record, form=RecordFormBase, fields=field_names,
                                   widgets=_widgets(field_names))
    device = form.base_fields["device"]
    device.queryset = Device.objects.filter(active=True)
    # Only some records may be about the whole QMS rather than one device.
    device.required = record_type not in wf.QMS_SCOPE_TYPES
    if not device.required:
        device.empty_label = "Whole QMS (no device)"
        device.help_text = ("The device this record is about, or Whole QMS for a record about "
                            "the QMS itself.")
    return form


class SignForm(forms.Form):
    comment = forms.CharField(widget=forms.Textarea(attrs={"rows": 2}), required=False)
    password = forms.CharField(
        label="Password or signing PIN", widget=forms.PasswordInput, required=False,
        help_text="Re-enter your password (or signing PIN) to apply your electronic signature.")


TransitionForm = SignForm


class LinkForm(forms.Form):  # noqa: D101 - target access is checked in clean_target_ref
    link_type = forms.ChoiceField(choices=RecordLink.LINK_TYPES)
    target_ref = forms.CharField(label="Record reference", max_length=20,
                                 help_text="e.g. CR-0003")

    def __init__(self, *args, source=None, user=None, **kwargs):
        self.source = source
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_target_ref(self):
        ref = self.cleaned_data["target_ref"].strip().upper()
        try:
            target = Record.objects.get(ref=ref)
        except Record.DoesNotExist:
            raise forms.ValidationError(f"No record {ref}.")
        if self.source and target.pk == self.source.pk:
            raise forms.ValidationError("A record cannot link to itself.")
        if self.user is not None:
            from .access import can_access
            if not can_access(self.user, target.device):
                raise forms.ValidationError(f"No record {ref}.")
        self.cleaned_data["target"] = target
        return ref


def validate_upload(f):
    ext = os.path.splitext(f.name)[1].lower()
    if ext not in settings.QMS_ATTACHMENT_EXTENSIONS:
        raise forms.ValidationError(
            f"File type {ext or '(none)'} is not allowed. Allowed: "
            + ", ".join(settings.QMS_ATTACHMENT_EXTENSIONS))
    if f.size > settings.QMS_ATTACHMENT_MAX_MB * 1024 * 1024:
        raise forms.ValidationError(f"Files must be under {settings.QMS_ATTACHMENT_MAX_MB} MB.")
    return f


class AttachmentForm(forms.ModelForm):
    confirm_no_participant_data = forms.BooleanField(
        label="This file contains no patient or participant data (names, NHS or hospital "
              "numbers, identifiable images or recordings).")

    class Meta:
        model = Attachment
        fields = ["file", "description"]

    def clean_file(self):
        return validate_upload(self.cleaned_data["file"])


# --- documents -----------------------------------------------------------------

class DocumentForm(DeviceScopedForm, forms.ModelForm):
    class Meta:
        model = Document
        fields = ["title", "doc_type", "device", "tech_file_section", "description", "owner",
                  "review_period_months", "issuer"]
        widgets = _widgets(fields)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields["doc_type"].disabled = True


class VersionForm(DeviceScopedForm, forms.ModelForm):
    class Meta:
        model = DocumentVersion
        fields = ["version", "change_summary", "file", "change_request"]
        widgets = _widgets(fields)

    def clean_file(self):
        f = self.cleaned_data.get("file")
        if f and hasattr(f, "size") and not getattr(f, "_committed", True):
            validate_upload(f)
        return f


class DocumentLinkForm(forms.Form):
    """Link a document version to another version the person can see."""
    target = forms.ModelChoiceField(queryset=DocumentVersion.objects.none(),
                                    label="Linked document version")
    link_type = forms.ChoiceField(choices=DocumentLink.LINK_TYPES, label="Link type")

    def __init__(self, *args, user, source, **kwargs):
        from django.db.models import Q

        from .access import accessible_devices
        super().__init__(*args, **kwargs)
        visible = Q(document__device__isnull=True) | Q(
            document__device__in=accessible_devices(user))
        self.fields["target"].queryset = (
            DocumentVersion.objects.filter(visible).exclude(pk=source.pk)
            .select_related("document").order_by("document__number", "-created_at"))
        self.fields["target"].label_from_instance = lambda v: (
            f"{v.document.number} v{v.version} ({v.get_status_display()}) · {v.document.title}")


class TrainingRequirementForm(forms.Form):
    group = forms.ModelChoiceField(queryset=Group.objects.filter(name__in=wf.ANY_ROLE),
                                   label="Role that must be trained")


# --- risk --------------------------------------------------------------------------

class HazardForm(DeviceScopedForm, forms.ModelForm):
    class Meta:
        model = Hazard
        fields = ["device", "title", "hazard", "cause", "hazardous_situation", "harm", "software_item",
                  "owner", "severity_initial", "probability_initial", "severity_residual",
                  "probability_residual", "benefit_risk_rationale"]
        widgets = _widgets(fields)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk and self.instance.status == "accepted":
            self.fields["change_reason"] = forms.CharField(
                label="Reason for the change", widget=forms.Textarea(attrs={"rows": 2}),
                help_text="Saving reopens the hazard. QA must accept the changed risk again.")


class RiskControlForm(DeviceScopedForm, forms.ModelForm):
    class Meta:
        model = RiskControl
        fields = ["description", "control_type", "implemented_by", "verification_evidence",
                  "verified"]
        widgets = {"description": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, hazard=None, **kwargs):
        super().__init__(*args, **kwargs)
        if hazard is not None:
            self.fields["implemented_by"].queryset = self.fields["implemented_by"].queryset \
                .filter(device=hazard.device)

    def clean(self):
        data = super().clean()
        if data.get("verified") and not data.get("verification_evidence"):
            self.add_error("verification_evidence", "Evidence is required to mark it verified.")
        return data


# --- suppliers -----------------------------------------------------------------------

class SupplierForm(forms.ModelForm):
    class Meta:
        model = Supplier
        fields = ["name", "category", "criticality", "scope", "contact",
                  "evaluation_interval_months", "purchasing_requirements",
                  "acceptance_criteria", "qms_requirements", "notify_changes",
                  "verification_method", "notes"]
        widgets = _widgets(fields)


class SupplierEvaluationForm(forms.Form):
    outcome = forms.ChoiceField(choices=[c for c in Supplier.STATUSES if c[0] != "proposed"])
    notes = forms.CharField(widget=forms.Textarea(attrs={"rows": 3}),
                            help_text="Evidence reviewed and conclusion.")
    password = forms.CharField(label="Password or signing PIN", widget=forms.PasswordInput)


class SoupItemForm(DeviceScopedForm, forms.ModelForm):
    class Meta:
        model = SoupItem
        fields = ["name", "version", "supplier", "devices", "software_item", "purpose", "licence",
                  "safety_class", "known_anomalies", "last_anomaly_review", "verification",
                  "verified_on", "active"]
        widgets = _widgets(fields)

    def clean(self):
        data = super().clean()
        if data.get("verified_on") and not (data.get("verification") or "").strip():
            self.add_error("verification", "Say how this version was verified.")
        return data


# --- devices -----------------------------------------------------------------------------

ROLE_CHOICES = [(r, r) for r in wf.ROLES]


class RolesField(forms.MultipleChoiceField):
    """Tick-boxes for the roles a person holds on one device."""
    widget = forms.CheckboxSelectMultiple

    def __init__(self, **kwargs):
        kwargs.setdefault("choices", ROLE_CHOICES)
        kwargs.setdefault("label", "Roles on this device")
        super().__init__(**kwargs)


class TeamMemberForm(forms.Form):
    user = forms.ModelChoiceField(queryset=None, label="Person")
    roles = RolesField()
    note = forms.CharField(max_length=200, required=False, label="Responsibility (optional)")

    def __init__(self, *args, device=None, **kwargs):
        super().__init__(*args, **kwargs)
        from django.contrib.auth import get_user_model
        current = device.memberships.filter(active=True).values("user") if device else []
        self.fields["user"].queryset = get_user_model().objects.filter(
            is_active=True).exclude(pk__in=current).order_by("username")


# Organisation-wide roles are Django groups. A QMS admin sets them on People > Edit.
ORG_ROLE_CHOICES = [(r, r) for r in wf.ROLES + (wf.ALL_DEVICES, wf.QMS_ADMIN)]


class PersonForm(forms.Form):
    """A person's name, sign-in email address and organisation-wide roles (People > Edit)."""
    first_name = forms.CharField(max_length=150, required=False)
    last_name = forms.CharField(max_length=150, required=False)
    email = forms.EmailField(
        max_length=254, label="Email address",
        help_text="Sign-in with Google, Microsoft and other providers matches on this address, so "
                  "use the one the person signs in with there.")
    org_roles = forms.MultipleChoiceField(
        choices=ORG_ROLE_CHOICES, required=False, widget=forms.CheckboxSelectMultiple,
        label="Organisation-wide roles",
        help_text="These apply on every device the person can see. Roles on one device are set on "
                  "that device's team instead.")

    def __init__(self, *args, person=None, own_account=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.person = person
        if own_account:
            self.fields["org_roles"].disabled = True
            self.fields["org_roles"].help_text = ("You can't change your own organisation-wide "
                                                  "roles. Ask another QMS admin.")

    def clean_email(self):
        from allauth.account.models import EmailAddress
        from django.contrib.auth import get_user_model
        email = self.cleaned_data["email"].strip()
        taken = (get_user_model().objects.filter(is_active=True, email__iexact=email)
                 .exclude(pk=self.person.pk).exists()
                 or EmailAddress.objects.filter(email__iexact=email, user__is_active=True)
                 .exclude(user=self.person).exists())
        if taken:
            raise ValidationError("Another active account already uses this email address.")
        return email


class TeamRolesForm(forms.Form):
    roles = RolesField(required=False,
                       help_text="Untick every role to keep someone on the team with no role.")
    note = forms.CharField(max_length=200, required=False, label="Responsibility (optional)")


class OperatorRolesField(forms.MultipleChoiceField):
    """Tick-boxes for EU MDR economic operator roles, stored as a comma-separated string."""
    widget = forms.CheckboxSelectMultiple

    def __init__(self, **kwargs):
        kwargs.setdefault("choices", OPERATOR_ROLES)
        kwargs.setdefault("required", False)
        super().__init__(**kwargs)

    def prepare_value(self, value):
        return parse_operator_roles(value) if isinstance(value, str) else value

    def clean(self, value):
        return join_operator_roles(super().clean(value))


class DeviceForm(forms.ModelForm):
    operator_roles = OperatorRolesField(
        label="Our role for this device",
        help_text="What your organisation is for this device under the MDR. Choose from the "
                  "roles in the organisation profile.")

    class Meta:
        model = Device
        fields = ["name", "code", "owner", "current_version", "regulatory_status", "development_route",
                  "markets",
                  "operator_roles",
                  "description", "intended_purpose", "intended_users", "patient_population",
                  "contraindications", "eu_classification", "uk_classification",
                  "us_classification", "classification_rule",
                  "software_safety_class", "software_items", "basic_udi_di", "manufacturer",
                  "uk_responsible_person", "approved_body", "standards_applied",
                  "expected_lifetime_years", "active"]
        widgets = _widgets(fields)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.organisation = Organisation.current()
        self._route_optional()
        held = self.organisation.role_list() if self.organisation else []
        if held:  # offer only the roles the organisation holds, plus any already set
            keep = set(held) | set(self.instance.operator_role_list())
            self.fields["operator_roles"].choices = [c for c in OPERATOR_ROLES if c[0] in keep]

    def clean(self):
        data = super().clean()
        chosen = parse_operator_roles(data.get("operator_roles", ""))
        org = self.organisation
        if org and org.role_list():
            unheld = [OPERATOR_ROLE_LABELS[r] for r in chosen if r not in org.role_list()]
            if unheld:
                self.add_error("operator_roles", f"The organisation profile doesn't list "
                               f"{', '.join(unheld)}. Add it there first.")
        # When the organisation is the manufacturer (or authorised representative), its own
        # name and address go in the matching field unless something else was entered.
        if org:
            if MANUFACTURER_ROLE in chosen and not (data.get("manufacturer") or "").strip():
                data["manufacturer"] = org.name_and_address()
            if AUTHORISED_REP_ROLE in chosen and not (data.get("uk_responsible_person")
                                                      or "").strip():
                data["uk_responsible_person"] = org.name_and_address()
        return data

    # Optional on the form: a device that does not say its route is Greenfield.
    def _route_optional(self):
        self.fields["development_route"].required = False

    def clean_development_route(self):
        return self.cleaned_data.get("development_route") or "greenfield"


class OrganisationForm(forms.ModelForm):
    roles = OperatorRolesField(
        label="Economic operator roles",
        help_text="Every role your organisation holds for at least one device.")

    class Meta:
        model = Organisation
        fields = ["name", "address", "srn", "uk_registration", "roles"]
        widgets = {"address": forms.Textarea(attrs={"rows": 3})}

    def clean_roles(self):
        roles = self.cleaned_data["roles"]
        kept = set(parse_operator_roles(roles))
        in_use = {}
        for d in Device.objects.filter(active=True).exclude(operator_roles=""):
            for r in d.operator_role_list():
                if r not in kept:
                    in_use.setdefault(OPERATOR_ROLE_LABELS[r], []).append(d.code)
        if in_use:
            raise forms.ValidationError("Still in use: " + "; ".join(
                f"{label} on {', '.join(codes)}" for label, codes in in_use.items())
                + ". Change those devices first.")
        return roles


# --- account ---------------------------------------------------------------------------

class SigningPinForm(forms.Form):
    current_password = forms.CharField(widget=forms.PasswordInput, required=False)
    pin = forms.CharField(label="New signing PIN", widget=forms.PasswordInput, min_length=6,
                          help_text="At least 6 characters. Used only to sign records.")
    pin_confirm = forms.CharField(label="Repeat signing PIN", widget=forms.PasswordInput)

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        if not (user and user.has_usable_password()):
            del self.fields["current_password"]

    def clean(self):
        data = super().clean()
        if data.get("pin") != data.get("pin_confirm"):
            self.add_error("pin_confirm", "The PINs do not match.")
        if "current_password" in self.fields and not self.user.check_password(
                data.get("current_password") or ""):
            self.add_error("current_password", "Password not recognised.")
        return data


# --- invitations ---------------------------------------------------------------------------

class InvitationForm(forms.Form):
    """Email, roles on each device the inviter manages, expiry and an optional message."""
    email = forms.EmailField(label="Email address")
    expires_in_days = forms.IntegerField(label="Link expires after (days)", min_value=1)
    message = forms.CharField(widget=forms.Textarea(attrs={"rows": 3}), required=False,
                              label="Message (optional)")

    def __init__(self, *args, devices=(), first=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["expires_in_days"].initial = settings.QMS_INVITATION_DAYS
        self.fields["expires_in_days"].validators.append(
            MaxValueValidator(settings.QMS_INVITATION_MAX_DAYS))
        self.fields["expires_in_days"].widget.attrs["max"] = settings.QMS_INVITATION_MAX_DAYS
        self.devices = sorted(devices, key=lambda d: (d != first, d.name))
        for d in self.devices:
            self.fields[f"roles_{d.pk}"] = RolesField(
                required=False, label=f"Roles on {d.name} ({d.code})")
        order = ["email"] + [f"roles_{d.pk}" for d in self.devices] + ["expires_in_days",
                                                                        "message"]
        self.order_fields(order)

    @staticmethod
    def help_field_name(name):
        return "roles" if name.startswith("roles_") else name

    def grants(self) -> dict:
        return {d: self.cleaned_data.get(f"roles_{d.pk}") or [] for d in self.devices}

    def clean(self):
        data = super().clean()
        if self.devices and not any(data.get(f"roles_{d.pk}") for d in self.devices):
            raise forms.ValidationError("Tick at least one role on at least one device.")
        return data


# --- account requests -------------------------------------------------------------

ACCESS_ROLE_CHOICES = [("", "Choose…")] + [(r, r) for r in wf.ANY_ROLE] + [
    ("Auditor (read only)", "Auditor (read only)"), ("Not sure", "Not sure")]


class AccessRequestForm(forms.Form):
    first_name = forms.CharField(max_length=150)
    last_name = forms.CharField(max_length=150)
    email = forms.EmailField(label="Work email address")
    organisation = forms.CharField(max_length=200)
    position = forms.CharField(max_length=200, label="Job title or position")
    devices = forms.CharField(max_length=300, label="Devices or projects")
    role = forms.ChoiceField(choices=ACCESS_ROLE_CHOICES, label="Role you need")
    reason = forms.CharField(widget=forms.Textarea(attrs={"rows": 4}),
                             label=f"What you'll use {settings.QMS_PRODUCT_NAME} for", max_length=2000)
    agree = forms.BooleanField(label="These details are correct, and I understand that QA will "
                                     "review them and may contact me.")

    def __init__(self, *args, known_email="", **kwargs):
        super().__init__(*args, **kwargs)
        if known_email:  # verified by the sign-in provider: shown, not asked for
            del self.fields["email"]


class AccessApproveForm(forms.Form):
    device = forms.ModelChoiceField(queryset=None, label="Device team")
    roles = RolesField()
    note = forms.CharField(max_length=500, required=False, label="Note (optional)")

    def __init__(self, *args, devices=None, **kwargs):
        super().__init__(*args, **kwargs)
        from .models import Device
        self.fields["device"].queryset = Device.objects.filter(
            pk__in=[d.pk for d in (devices or [])]).order_by("name")


class AccessDeclineForm(forms.Form):
    reason = forms.CharField(widget=forms.Textarea(attrs={"rows": 3}), max_length=2000,
                             label="Reason (sent to the person)")


class _MultiFileInput(forms.FileInput):
    allow_multiple_selected = True


class DocumentImportForm(forms.Form):
    files = forms.FileField(
        required=False, label="Markdown files or a zip of them",
        widget=_MultiFileInput(attrs={"accept": ".md,.zip"}),
        help_text="Markdown (.md) files, or a zip archive of them.")



# --- QMS registers (quality objectives, audit programme, competence, retention, conformity) ---

PASSWORD = dict(label="Password or signing PIN", widget=forms.PasswordInput)


class QualityObjectiveForm(DeviceScopedForm, forms.ModelForm):
    class Meta:
        model = QualityObjective
        fields = ["title", "device", "policy_link", "measure", "target", "owner",
                  "review_period_months"]
        widgets = _widgets(fields)


class ObjectiveReviewForm(forms.Form):
    outcome = forms.ChoiceField(choices=QualityObjective.STATUSES, label="Status after review")
    result = forms.CharField(widget=forms.Textarea(attrs={"rows": 3}), label="Measured result")
    password = forms.CharField(**PASSWORD)


class AuditProgrammeItemForm(DeviceScopedForm, forms.ModelForm):
    class Meta:
        model = AuditProgrammeItem
        fields = ["kind", "device", "process", "area", "scope", "interval_months", "next_due",
                  "active"]
        widgets = _widgets(fields)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["device"].empty_label = "Whole QMS (no device)"


class CompetenceRecordForm(DeviceScopedForm, forms.ModelForm):
    class Meta:
        model = CompetenceRecord
        fields = ["user", "role", "device", "education", "qualifications", "experience",
                  "evidence", "next_review"]
        widgets = _widgets(fields)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from django.contrib.auth import get_user_model
        self.fields["user"].queryset = get_user_model().objects.filter(is_active=True) \
            .order_by("username")


class CompetenceAssessmentForm(forms.Form):
    outcome = forms.ChoiceField(choices=[c for c in CompetenceRecord.STATUSES
                                         if c[0] != "pending"])
    assessment = forms.CharField(widget=forms.Textarea(attrs={"rows": 3}),
                                 label="Basis of the assessment")
    next_review = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}),
                                  label="Next review")
    password = forms.CharField(**PASSWORD)


class DeploymentForm(forms.ModelForm):
    class Meta:
        model = Deployment
        fields = ["release", "site", "deployed_on", "retired_on", "notes"]
        widgets = {"deployed_on": forms.DateInput(attrs={"type": "date"}),
                   "retired_on": forms.DateInput(attrs={"type": "date"}),
                   "notes": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, device=None, **kwargs):
        super().__init__(*args, **kwargs)
        if device is not None:
            self.instance.device = device
            self.fields["release"].queryset = Record.objects.filter(
                device=device, record_type=wf.RELEASE, status="closed").order_by("-closed_at")
        self.fields["release"].label_from_instance = \
            lambda r: f"{r.software_version} ({r.ref})"


class AppointmentForm(forms.ModelForm):
    class Meta:
        model = Appointment
        fields = ["role", "user", "responsibilities", "effective_from"]
        widgets = {"effective_from": forms.DateInput(attrs={"type": "date"}),
                   "responsibilities": forms.Textarea(attrs={"rows": 5})}

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        from django.contrib.auth import get_user_model
        self.fields["user"].queryset = get_user_model().objects.filter(is_active=True) \
            .order_by("username")


class AppointmentSignForm(forms.Form):
    password = forms.CharField(**PASSWORD)


class TrainingEffectivenessForm(forms.Form):
    outcome = forms.ChoiceField(choices=TrainingAssignment.EFFECTIVENESS)
    method = forms.CharField(widget=forms.Textarea(attrs={"rows": 2}),
                             label="How effectiveness was checked")
    password = forms.CharField(**PASSWORD)


class RetentionDecisionForm(forms.Form):
    object_type = forms.CharField(widget=forms.HiddenInput)
    object_ref = forms.CharField(widget=forms.HiddenInput)
    decision = forms.ChoiceField(choices=RetentionDecision.DECISIONS)
    retain_until = forms.DateField(required=False, label="Decide again on",
                                   widget=forms.DateInput(attrs={"type": "date"}))
    rationale = forms.CharField(widget=forms.Textarea(attrs={"rows": 2}))
    password = forms.CharField(**PASSWORD)


class ConformityRequirementForm(forms.ModelForm):
    class Meta:
        model = ConformityRequirement
        fields = ["applies", "justification", "method", "evidence"]
        widgets = _widgets(fields)

    def clean(self):
        data = super().clean()
        if data.get("applies") == "no" and not (data.get("justification") or "").strip():
            self.add_error("justification", "Say why it does not apply.")
        return data


# --- QMS-wide registers (ISO 13485 4.1.2, 4.1.6, 6.3, 7.5.6, 7.6) ------------------------------

class QmsProcessForm(forms.ModelForm):
    class Meta:
        from .models import QmsProcess
        model = QmsProcess
        fields = ["name", "owner", "purpose", "inputs", "outputs", "interactions", "procedures",
                  "controls", "measures", "objectives", "risk", "active"]
        widgets = {f: forms.Textarea(attrs={"rows": 2}) for f in
                   ["purpose", "inputs", "outputs", "interactions", "controls", "measures"]}

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        from django.contrib.auth import get_user_model
        self.fields["owner"].queryset = get_user_model().objects.filter(is_active=True) \
            .order_by("username")
        self.fields["procedures"].queryset = Document.objects.filter(
            device__isnull=True, obsolete=False).order_by("number")
        self.fields["objectives"].queryset = QualityObjective.objects.exclude(
            status="retired").order_by("ref")


class InfrastructureItemForm(forms.ModelForm):
    class Meta:
        from .models import InfrastructureItem
        model = InfrastructureItem
        fields = ["name", "category", "supplier", "description", "quality_impact",
                  "maintenance_activity", "interval_months", "next_due", "active"]
        widgets = {"next_due": forms.DateInput(attrs={"type": "date"}),
                   **{f: forms.Textarea(attrs={"rows": 2}) for f in
                      ["description", "quality_impact", "maintenance_activity"]}}

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)


class MaintenanceForm(forms.Form):
    from .models import MaintenanceRecord as _M
    performed_on = forms.DateField(label="Done on", widget=forms.DateInput(attrs={"type": "date"}))
    outcome = forms.ChoiceField(choices=_M.OUTCOMES)
    details = forms.CharField(widget=forms.Textarea(attrs={"rows": 2}),
                              label="What was done, and the evidence")
    password = forms.CharField(**PASSWORD)


class QmsSoftwareForm(forms.ModelForm):
    class Meta:
        from .models import QmsSoftware
        model = QmsSoftware
        fields = ["name", "version", "use", "supplier", "intended_use", "risk",
                  "validation_approach", "revalidation_triggers"]
        widgets = {f: forms.Textarea(attrs={"rows": 2}) for f in
                   ["intended_use", "validation_approach", "revalidation_triggers"]}

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)


class SoftwareValidationForm(forms.Form):
    outcome = forms.ChoiceField(choices=[("validated", "Validated for its intended use"),
                                         ("not_validated", "Not fit for use")])
    summary = forms.CharField(widget=forms.Textarea(attrs={"rows": 3}),
                              label="Validation done, and where the evidence is")
    password = forms.CharField(**PASSWORD)


class TrendThresholdForm(forms.ModelForm):
    class Meta:
        from .models import TrendThreshold
        model = TrendThreshold
        fields = ["metric", "device", "window_days", "limit", "rationale", "active"]
        widgets = {"rationale": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        from .access import accessible_devices
        devices = accessible_devices(user) if user is not None else Device.objects.all()
        self.fields["device"].queryset = devices.filter(active=True)
        self.fields["device"].empty_label = "All devices (whole QMS)"


# --- suppliers and competence (ISO 13485 7.4, 6.2) -----------------------------------------

class SupplierAgreementForm(forms.ModelForm):
    class Meta:
        from .models import SupplierAgreement
        model = SupplierAgreement
        fields = ["kind", "reference", "signed_on", "expires_on", "notes", "active"]
        widgets = {"signed_on": forms.DateInput(attrs={"type": "date"}),
                   "expires_on": forms.DateInput(attrs={"type": "date"}),
                   "notes": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)


class RoleCompetenceForm(forms.ModelForm):
    class Meta:
        from .models import RoleCompetence
        model = RoleCompetence
        fields = ["role", "education", "training", "skills", "experience", "active"]
        widgets = {f: forms.Textarea(attrs={"rows": 2})
                   for f in ["education", "training", "skills", "experience"]}

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)


class TrainingRecordForm(forms.ModelForm):
    class Meta:
        from .models import TrainingRecord
        model = TrainingRecord
        fields = ["user", "title", "kind", "provider", "completed_on", "role", "evidence"]
        widgets = {"completed_on": forms.DateInput(attrs={"type": "date"})}

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        from django.contrib.auth import get_user_model
        people = get_user_model().objects.filter(is_active=True).order_by("username")
        if user is not None:
            from .services import user_has_role
            if not user_has_role(user, [wf.QA]):
                people = people.filter(pk=user.pk)
            self.fields["user"].initial = user.pk
        self.fields["user"].queryset = people
        self.fields["user"].label = "Person"


class TrainingRecordEffectivenessForm(forms.Form):
    outcome = forms.ChoiceField(choices=[("effective", "Effective"),
                                         ("not_effective", "Not effective")])
    method = forms.CharField(widget=forms.Textarea(attrs={"rows": 2}),
                             label="How effectiveness was checked")
    password = forms.CharField(**PASSWORD)


# --- regulatory submissions (ISO 13485 8.2.3, 7.2.3) ---------------------------------------

class SubmissionForm(forms.ModelForm):
    class Meta:
        from .models import RegulatorySubmission
        model = RegulatorySubmission
        fields = ["market", "kind", "authority", "due_date", "notes"]
        widgets = {"due_date": forms.DateInput(attrs={"type": "date"}),
                   "notes": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["authority"].help_text = "Leave empty for the market's usual authority."


class SubmitForm(forms.Form):
    submitted_on = forms.DateField(label="Submitted on",
                                   widget=forms.DateInput(attrs={"type": "date"}))
    reference = forms.CharField(label="Authority reference", max_length=100)
    password = forms.CharField(**PASSWORD)
