from django import forms
from .models import (
    AccessGrant,
    CaregiverProfile,
    HealthcareProfessionalProfile,
    PatientProfile,
    User,
)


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


class UserRegistrationForm(forms.ModelForm):
    password = forms.CharField(
        widget=forms.PasswordInput(
            attrs={"class": "form-control", "placeholder": "Create a strong password"}
        ),
        min_length=8,
        label="Password",
    )
    confirm_password = forms.CharField(
        widget=forms.PasswordInput(
            attrs={"class": "form-control", "placeholder": "Confirm your password"}
        ),
        min_length=8,
        label="Confirm Password",
    )

    class Meta:
        model = User
        fields = ["username", "email", "first_name", "last_name", "role"]
        widgets = {
            "username": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "Username"}
            ),
            "email": forms.EmailInput(
                attrs={"class": "form-control", "placeholder": "name@example.com"}
            ),
            "first_name": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "First name"}
            ),
            "last_name": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "Last name"}
            ),
            "role": forms.Select(attrs={"class": "form-select"}),
        }

    def clean_email(self):
        email = self.cleaned_data.get("email")
        if email and User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email address already exists.")
        return email

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get("password")
        confirm_password = cleaned_data.get("confirm_password")

        if password and confirm_password and password != confirm_password:
            self.add_error("confirm_password", "Passwords do not match.")

        return cleaned_data


class CaregiverProfileForm(forms.ModelForm):
    class Meta:
        model = CaregiverProfile
        fields = ["relationship"]
        widgets = {
            "relationship": forms.Select(attrs={"class": "form-select"}),
        }


class HealthcareProfessionalProfileForm(forms.ModelForm):
    class Meta:
        model = HealthcareProfessionalProfile
        fields = ["profession", "specialization", "organization", "license_number"]
        widgets = {
            "profession": forms.Select(attrs={"class": "form-select"}),
            "specialization": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g. Cardiology, Internal Medicine"}
            ),
            "organization": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g. City General Hospital"}
            ),
            "license_number": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "Medical Registration / License ID"}
            ),
        }


class AccessGrantForm(forms.ModelForm):
    class Meta:
        model = AccessGrant
        fields = [
            "grantee",
            "view_profile",
            "view_medical_history",
            "view_medications",
            "view_reports",
            "view_lab_results",
            "view_health_trends",
            "view_emergency_info",
            "expires_at",
        ]
        widgets = {
            "grantee": forms.Select(
                attrs={"class": "form-select"}
            ),
            "view_profile": forms.CheckboxInput(
                attrs={"class": "form-check-input"}
            ),
            "view_medical_history": forms.CheckboxInput(
                attrs={"class": "form-check-input"}
            ),
            "view_medications": forms.CheckboxInput(
                attrs={"class": "form-check-input"}
            ),
            "view_reports": forms.CheckboxInput(
                attrs={"class": "form-check-input"}
            ),
            "view_lab_results": forms.CheckboxInput(
                attrs={"class": "form-check-input"}
            ),
            "view_health_trends": forms.CheckboxInput(
                attrs={"class": "form-check-input"}
            ),
            "view_emergency_info": forms.CheckboxInput(
                attrs={"class": "form-check-input"}
            ),
            "expires_at": forms.DateTimeInput(
                attrs={
                    "class": "form-control",
                    "type": "datetime-local",
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["grantee"].queryset = User.objects.filter(
            role__in=[
                User.Role.CAREGIVER,
                User.Role.HEALTHCARE_PROFESSIONAL,
            ]
        ).order_by("email")

        self.fields["grantee"].label = "Caregiver / Healthcare Professional"

    def clean(self):
        cleaned_data = super().clean()

        permissions = [
            cleaned_data.get("view_profile"),
            cleaned_data.get("view_medical_history"),
            cleaned_data.get("view_medications"),
            cleaned_data.get("view_reports"),
            cleaned_data.get("view_lab_results"),
            cleaned_data.get("view_health_trends"),
            cleaned_data.get("view_emergency_info"),
        ]

        if not any(permissions):
            raise forms.ValidationError(
                "Select at least one permission."
            )

        return cleaned_data
