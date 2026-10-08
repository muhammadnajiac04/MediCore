from django.contrib.auth.models import AbstractUser
from django.db import models
from django.core.exceptions import ValidationError


class User(AbstractUser):
    class Role(models.TextChoices):
        PATIENT = "PATIENT", "Patient"
        CAREGIVER = "CAREGIVER", "Caregiver"
        HEALTHCARE_PROFESSIONAL = "HEALTHCARE_PROFESSIONAL", "Healthcare Professional"

    email = models.EmailField(unique=True)
    role = models.CharField(
        max_length=30,
        choices=Role.choices,
        default=Role.PATIENT,
    )
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.email

    

class PatientProfile(models.Model):
    class Gender(models.TextChoices):
        MALE = "MALE", "Male"
        FEMALE = "FEMALE", "Female"
        OTHER = "OTHER", "Other"
        PREFER_NOT_TO_SAY = "PREFER_NOT_TO_SAY", "Prefer not to say"

    class BloodGroup(models.TextChoices):
        A_POSITIVE = "A+", "A+"
        A_NEGATIVE = "A-", "A-"
        B_POSITIVE = "B+", "B+"
        B_NEGATIVE = "B-", "B-"
        AB_POSITIVE = "AB+", "AB+"
        AB_NEGATIVE = "AB-", "AB-"
        O_POSITIVE = "O+", "O+"
        O_NEGATIVE = "O-", "O-"
        UNKNOWN = "UNKNOWN", "Unknown"

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="patient_profile",
    )

    date_of_birth = models.DateField(null=True, blank=True)

    gender = models.CharField(
        max_length=30,
        choices=Gender.choices,
        blank=True,
    )

    blood_group = models.CharField(
        max_length=10,
        choices=BloodGroup.choices,
        default=BloodGroup.UNKNOWN,
    )

    height = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Height in centimeters",
    )

    weight = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Weight in kilograms",
    )

    emergency_contact_name = models.CharField(
        max_length=150,
        blank=True,
    )

    emergency_contact_phone = models.CharField(
        max_length=20,
        blank=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Patient Profile - {self.user.email}"



class CaregiverProfile(models.Model):
    class Relationship(models.TextChoices):
        PARENT = "PARENT", "Parent"
        SPOUSE = "SPOUSE", "Spouse"
        CHILD = "CHILD", "Child"
        SIBLING = "SIBLING", "Sibling"
        RELATIVE = "RELATIVE", "Relative"
        FRIEND = "FRIEND", "Friend"
        OTHER = "OTHER", "Other"

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="caregiver_profile",
    )

    relationship = models.CharField(
        max_length=20,
        choices=Relationship.choices,
        default=Relationship.OTHER,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Caregiver Profile - {self.user.email}"




class HealthcareProfessionalProfile(models.Model):
    class Profession(models.TextChoices):
        DOCTOR = "DOCTOR", "Doctor"
        NURSE = "NURSE", "Nurse"
        HEALTHCARE_STAFF = "HEALTHCARE_STAFF", "Healthcare Staff"
        OTHER = "OTHER", "Other"

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="healthcare_professional_profile",
    )

    profession = models.CharField(
        max_length=30,
        choices=Profession.choices,
    )

    specialization = models.CharField(
        max_length=150,
        blank=True,
    )

    organization = models.CharField(
        max_length=200,
        blank=True,
    )

    license_number = models.CharField(
        max_length=100,
        blank=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Healthcare Professional - {self.user.email}"



class AccessGrant(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        REVOKED = "REVOKED", "Revoked"
        EXPIRED = "EXPIRED", "Expired"

    patient = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="access_grants_given",
    )

    grantee = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="access_grants_received",
    )

    view_profile = models.BooleanField(default=False)
    view_medical_history = models.BooleanField(default=False)
    view_medications = models.BooleanField(default=False)
    view_reports = models.BooleanField(default=False)
    view_lab_results = models.BooleanField(default=False)
    view_health_trends = models.BooleanField(default=False)
    view_emergency_info = models.BooleanField(default=False)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
    )

    granted_at = models.DateTimeField(auto_now_add=True)

    expires_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    revoked_at = models.DateTimeField(
        null=True,
        blank=True,
    )
    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(patient=models.F("grantee")),
                name="accessgrant_patient_not_grantee",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(view_profile=True)
                    | models.Q(view_medical_history=True)
                    | models.Q(view_medications=True)
                    | models.Q(view_reports=True)
                    | models.Q(view_lab_results=True)
                    | models.Q(view_health_trends=True)
                    | models.Q(view_emergency_info=True)
                ),
                name="accessgrant_at_least_one_permission",
            ),
        ]

    

    def clean(self):
        if self.patient_id and self.patient.role != User.Role.PATIENT:
            raise ValidationError(
                "The patient must have the PATIENT role."
            )

        if self.grantee_id and self.grantee.role not in {
            User.Role.CAREGIVER,
            User.Role.HEALTHCARE_PROFESSIONAL,
        }:
            raise ValidationError(
                "The grantee must be a caregiver or healthcare professional."
            )

        if self.patient_id and self.grantee_id:
            if self.patient_id == self.grantee_id:
                raise ValidationError(
                    "A patient cannot grant access to themselves."
                )

        permissions = [
            self.view_profile,
            self.view_medical_history,
            self.view_medications,
            self.view_reports,
            self.view_lab_results,
            self.view_health_trends,
            self.view_emergency_info,
        ]

        if not any(permissions):
            raise ValidationError(
                "At least one access permission must be enabled."
            )

    def __str__(self):
        return f"Access Grant - {self.patient.email} → {self.grantee.email}"
    
    
    
    
