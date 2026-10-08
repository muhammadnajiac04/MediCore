from django import forms
from .models import PatientProfile


class PatientProfileForm(forms.ModelForm):
    class Meta:
        model = PatientProfile
        fields = [
            "date_of_birth",
            "gender",
            "blood_group",
            "height",
            "weight",
            "emergency_contact_name",
            "emergency_contact_phone",
        ]
        widgets = {
            "date_of_birth": forms.DateInput(
                attrs={"class": "form-control", "type": "date"}
            ),
            "gender": forms.Select(attrs={"class": "form-select"}),
            "blood_group": forms.Select(attrs={"class": "form-select"}),
            "height": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Height in cm",
                    "step": "0.1",
                    "min": "30",
                    "max": "260",
                }
            ),
            "weight": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Weight in kg",
                    "step": "0.1",
                    "min": "1",
                    "max": "400",
                }
            ),
            "emergency_contact_name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Full name of emergency contact",
                }
            ),
            "emergency_contact_phone": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Phone number with country code",
                }
            ),
        }

    def clean_height(self):
        height = self.cleaned_data.get("height")
        if height is not None and (height < 30 or height > 260):
            raise forms.ValidationError("Please enter a realistic height between 30 and 260 cm.")
        return height

    def clean_weight(self):
        weight = self.cleaned_data.get("weight")
        if weight is not None and (weight < 1 or weight > 400):
            raise forms.ValidationError("Please enter a realistic weight between 1 and 400 kg.")
        return weight
