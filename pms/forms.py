import os

from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from qms.models import Device

from .links import parse_issue_url
from .models import PmsProfile, Report


class RegistrationForm(forms.Form):
    full_name = forms.CharField(max_length=150, label="Your name",
                                help_text="As you would like us to address you.")
    email = forms.EmailField(help_text="We send the activation link here.")
    username = forms.CharField(max_length=150,
                               help_text="The name you will sign in with.")
    user_type = forms.ChoiceField(choices=PmsProfile.USER_TYPES, label="I am a",
                                  help_text="Clinician, patient, carer or other end user.")
    organisation = forms.CharField(
        max_length=120, required=False, label="Hospital, clinic or organisation",
        help_text="Where you use the device, if that applies to you.")
    password1 = forms.CharField(widget=forms.PasswordInput, label="Password",
                                help_text="At least 12 characters, not a common password.")
    password2 = forms.CharField(widget=forms.PasswordInput, label="Repeat the password",
                                help_text="Type the same password again.")
    consent = forms.BooleanField(
        label="I understand what happens to my reports",
        help_text="Reports are kept as post-market surveillance records for the life of the "
                  "device. QMS staff see your name with your report, for traceability. We "
                  "contact you only if you ask us to.")

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if User.objects.filter(username__iexact=username).exists():
            raise ValidationError("That username is taken. Choose another.")
        return username

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError("An account with this email address already exists. "
                                  "Sign in, or use Forgotten password.")
        return email

    def clean(self):
        data = super().clean()
        p1, p2 = data.get("password1"), data.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "The two passwords do not match.")
        if p1:
            try:
                validate_password(p1, user=User(username=data.get("username", ""),
                                                email=data.get("email", "")))
            except ValidationError as err:
                self.add_error("password1", err)
        return data


SCREENSHOT_EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".webp")
SCREENSHOT_MAX_MB = 10
SCREENSHOT_MAX_COUNT = 5
SCREENSHOT_SIGNATURES = {  # the first bytes of each image type, checked against the extension
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",), ".jpeg": (b"\xff\xd8\xff",),
    ".gif": (b"GIF87a", b"GIF89a"),
}


def validate_screenshot(f):
    ext = os.path.splitext(f.name)[1].lower()
    if ext not in SCREENSHOT_EXTENSIONS:
        raise ValidationError(
            f"{f.name}: use a picture file ("
            + ", ".join(e.lstrip(".") for e in SCREENSHOT_EXTENSIONS) + ").")
    if f.size > SCREENSHOT_MAX_MB * 1024 * 1024:
        raise ValidationError(f"{f.name}: pictures must be under {SCREENSHOT_MAX_MB} MB.")
    head = f.read(12)
    f.seek(0)
    if ext == ".webp":
        valid = head[:4] == b"RIFF" and head[8:12] == b"WEBP"
    else:
        valid = any(head.startswith(sig) for sig in SCREENSHOT_SIGNATURES[ext])
    if not valid:
        raise ValidationError(f"{f.name} is not a valid picture of that type.")
    return f


class MultipleFileInput(forms.FileInput):
    allow_multiple_selected = True


class MultipleScreenshotField(forms.FileField):
    """Several picture files at once, each checked by validate_screenshot."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput(
            attrs={"accept": "image/png,image/jpeg,image/gif,image/webp"}))
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        items = data if isinstance(data, (list, tuple)) else ([data] if data else [])
        if len(items) > SCREENSHOT_MAX_COUNT:
            raise ValidationError(f"Send at most {SCREENSHOT_MAX_COUNT} pictures.")
        return [validate_screenshot(super(MultipleScreenshotField, self).clean(f))
                for f in items]


class ReportForm(forms.ModelForm):
    """Feedback: the short form. One form for all three kinds; the kind decides which fields are
    required."""

    class Meta:
        model = Report
        fields = ["device", "title", "description", "occurred_on", "aware_on", "software_version",
                  "environment", "steps", "harm", "contact_ok"]
        labels = {"device": "Device", "title": "Summary",
                  "description": "Describe what happened or what you think"}
        widgets = {"description": forms.Textarea(attrs={"rows": 6}),
                   "steps": forms.Textarea(attrs={"rows": 3}),
                   "occurred_on": forms.DateInput(attrs={"type": "date"}),
                   "aware_on": forms.DateInput(attrs={"type": "date"})}
        help_texts = {"title": "A short summary, in your own words.",
                      "description": "What you saw, what you expected, and what effect it had."}

    def __init__(self, *args, kind, **kwargs):
        super().__init__(*args, **kwargs)
        self.kind = kind
        self.fields["device"].queryset = Device.objects.order_by("name")
        self.fields["device"].empty_label = "Choose the device"
        self.fields["harm"].required = False
        self.fields["harm"].choices = [("", "Choose")] + list(Report.HARM)
        if kind == "feedback":
            self.fields["description"].label = "Your feedback"
            self.fields["harm"].widget = forms.HiddenInput()
        if kind in ("complaint", "vigilance"):
            self.fields["harm"].required = True
        if kind == "vigilance":
            self.fields["occurred_on"].required = True
            self.fields["aware_on"].required = True
            self.fields["description"].label = "What happened"
            self.fields["title"].label = "Summary of the problem"

    def clean(self):
        data = super().clean()
        if self.kind == "feedback":
            data["harm"] = "none"
        return data


class DetailedReportForm(ReportForm):
    """Complaints and suspected incidents: when and where it happened, the device in use, the
    problem, its severity, screenshots, and who may contact the reporter."""
    screenshots = MultipleScreenshotField(
        required=False, label="Screenshots of the problem",
        help_text=f"Up to {SCREENSHOT_MAX_COUNT} pictures, each under {SCREENSHOT_MAX_MB} MB: "
                  + ", ".join(e.lstrip(".") for e in SCREENSHOT_EXTENSIONS) + ".")

    class Meta(ReportForm.Meta):
        fields = ReportForm.Meta.fields + [
            "occurred_time", "operating_system", "browser", "device_features", "network",
            "problem_type", "severity", "role_in_device", "contact_tech_support",
            "contact_device_contact", "authorised_staff"]
        labels = {**ReportForm.Meta.labels, "occurred_time": "Time it happened",
                  "problem_type": "Type of problem", "severity": "Severity"}
        widgets = {**ReportForm.Meta.widgets,
                   "occurred_time": forms.TimeInput(attrs={"type": "time"}),
                   "device_features": forms.Textarea(attrs={"rows": 2}),
                   "authorised_staff": forms.CheckboxSelectMultiple}
        help_texts = ReportForm.Meta.help_texts

    def __init__(self, *args, kind, **kwargs):
        super().__init__(*args, kind=kind, **kwargs)
        staff = self.fields["authorised_staff"]
        staff.required = False
        staff.queryset = User.objects.none()
        device_id = self.data.get(self.add_prefix("device")) if self.is_bound else None
        if device_id and str(device_id).isdigit():
            staff.queryset = (User.objects
                              .filter(device_memberships__device_id=device_id,
                                      device_memberships__active=True)
                              .distinct().order_by("first_name", "last_name", "username"))
        staff.label_from_instance = lambda u: u.get_full_name() or u.username
        if kind == "vigilance":
            for name in ("occurred_time", "problem_type", "severity", "role_in_device"):
                self.fields[name].required = True

    def clean(self):
        data = super().clean()
        chosen = (data.get("contact_tech_support") or data.get("contact_device_contact")
                  or data.get("authorised_staff"))
        if chosen and not data.get("contact_ok"):
            self.add_error("contact_ok", "Tick this to allow the contact you have chosen.")
        return data


class ExternalIssueForm(forms.Form):
    url = forms.URLField(
        max_length=500, label="Link to the issue",
        help_text="Paste the address of an issue already raised for this problem, for example "
                  "https://github.com/owner/repo/issues/12.")

    def clean_url(self):
        url = self.cleaned_data["url"].strip()
        try:
            parse_issue_url(url)
        except ValueError as err:
            raise ValidationError(str(err))
        return url


class TriageForm(forms.Form):
    status = forms.ChoiceField(choices=[s for s in Report.STATUSES if s[0] != "closed"],
                               label="Status",
                               help_text="Where this report is in the QMS process. Close it with "
                                         "Close report.")


class PromoteForm(forms.Form):
    record_type = forms.ChoiceField(
        label="Raise a QMS record",
        help_text="A Complaint for a dissatisfaction, an Incident for a suspected serious "
                  "incident, a Problem Report for a defect to fix. The record carries the "
                  "investigation and decisions; this report closes once it is closed.")

    def __init__(self, *args, **kwargs):
        from .services import PROMOTE_TYPES
        super().__init__(*args, **kwargs)
        self.fields["record_type"].choices = PROMOTE_TYPES


class CloseForm(forms.Form):
    note = forms.CharField(
        label="Reason for closing", required=False, widget=forms.Textarea(attrs={"rows": 3}),
        help_text="Needed when there is no QMS record. For a complaint or suspected incident, "
                  "justify why it is not handled as one.")
    hazard_review = forms.ChoiceField(
        label="Risk register review", required=False,
        choices=[("", "—")] + Report.HAZARD_REVIEWS,
        help_text="Needed when the report states harm or a high or critical severity.")
    password = forms.CharField(
        label="Password or signing PIN", required=False, widget=forms.PasswordInput,
        help_text="QA signs when a complaint or suspected incident closes without a QMS record.")
