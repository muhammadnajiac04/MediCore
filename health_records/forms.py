from django import forms

from .models import MedicalReport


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
                    "placeholder": "Enter report title",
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