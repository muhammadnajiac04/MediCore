from pathlib import Path
from django import forms

from .models import (
    LaboratoryResult,
    MedicalHistory,
    MedicalReport,
    Medication,
)

ALLOWED_REPORT_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".bmp",
    ".tif",
    ".tiff",
    ".webp",
    ".pdf",
}

MAX_REPORT_FILE_SIZE = 15 * 1024 * 1024  # 15 MB


class MedicalReportForm(forms.ModelForm):
    class Meta:
        model = MedicalReport
        fields = [
            "title",
            "report_type",
            "report_date",
            "file",
        ]
        widgets = {
            "title": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "e.g. Lipid Profile Lab Test",
                }
            ),
            "report_type": forms.Select(
                attrs={
                    "class": "form-select",
                }
            ),
            "report_date": forms.DateInput(
                attrs={
                    "class": "form-control",
                    "type": "date",
                }
            ),
            "file": forms.ClearableFileInput(
                attrs={
                    "class": "form-control",
                    "accept": ".jpg,.jpeg,.png,.bmp,.tif,.tiff,.webp,.pdf",
                }
            ),
        }

    def clean_file(self):
        uploaded_file = self.cleaned_data.get("file")
        if not uploaded_file:
            raise forms.ValidationError("Please provide a report file to upload.")

        ext = Path(uploaded_file.name).suffix.lower()
        if ext not in ALLOWED_REPORT_EXTENSIONS:
            raise forms.ValidationError(
                f"Unsupported file format '{ext}'. Allowed formats: JPG, JPEG, PNG, BMP, TIFF, WEBP, PDF."
            )

        if uploaded_file.size > MAX_REPORT_FILE_SIZE:
            size_mb = uploaded_file.size / (1024 * 1024)
            raise forms.ValidationError(
                f"File size ({size_mb:.1f} MB) exceeds maximum allowed limit of 15 MB."
            )

        return uploaded_file


class MedicalHistoryForm(forms.ModelForm):
    class Meta:
        model = MedicalHistory
        fields = [
            "history_type",
            "title",
            "description",
            "event_date",
        ]
        widgets = {
            "history_type": forms.Select(attrs={"class": "form-select"}),
            "title": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "e.g. Type 2 Diabetes Diagnosis, Knee Arthroscopy",
                }
            ),
            "description": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "Clinical notes, treatment details, or attending physician summary...",
                }
            ),
            "event_date": forms.DateInput(
                attrs={
                    "class": "form-control",
                    "type": "date",
                }
            ),
        }


class MedicationForm(forms.ModelForm):
    class Meta:
        model = Medication
        fields = [
            "name",
            "dosage",
            "frequency",
            "start_date",
            "end_date",
            "notes",
            "is_active",
        ]
        widgets = {
            "name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "e.g. Metformin, Lisinopril",
                }
            ),
            "dosage": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "e.g. 500mg, 10ml",
                }
            ),
            "frequency": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "e.g. Twice daily with meals",
                }
            ),
            "start_date": forms.DateInput(
                attrs={
                    "class": "form-control",
                    "type": "date",
                }
            ),
            "end_date": forms.DateInput(
                attrs={
                    "class": "form-control",
                    "type": "date",
                }
            ),
            "notes": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 2,
                    "placeholder": "Special instructions, reason for taking, prescribing doctor...",
                }
            ),
            "is_active": forms.CheckboxInput(
                attrs={
                    "class": "form-check-input",
                }
            ),
        }

    def clean(self):
        cleaned_data = super().clean()
        start = cleaned_data.get("start_date")
        end = cleaned_data.get("end_date")
        if start and end and end < start:
            self.add_error("end_date", "Medication end date cannot precede start date.")
        return cleaned_data


class LaboratoryResultForm(forms.ModelForm):
    class Meta:
        model = LaboratoryResult
        fields = [
            "test_name",
            "value",
            "unit",
            "reference_range",
            "status",
            "result_date",
        ]
        widgets = {
            "test_name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "e.g. Fasting Blood Glucose, Total Cholesterol",
                }
            ),
            "value": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Numeric lab measurement (e.g. 95.5)",
                    "step": "any",
                }
            ),
            "unit": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "e.g. mg/dL, mmol/L, %",
                }
            ),
            "reference_range": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "e.g. 70 - 99",
                }
            ),
            "status": forms.Select(
                attrs={"class": "form-select"}
            ),
            "result_date": forms.DateInput(
                attrs={
                    "class": "form-control",
                    "type": "date",
                }
            ),
        }