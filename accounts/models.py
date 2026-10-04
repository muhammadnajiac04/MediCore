from django.contrib.auth.models import AbstractUser
from django.db import models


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