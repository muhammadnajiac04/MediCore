from datetime import date
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from accounts.models import AccessGrant, PatientProfile

User = get_user_model()


class PatientProfileTests(TestCase):
    def setUp(self):
        self.patient = User.objects.create_user(
            username="alice",
            email="alice@example.com",
            password="Password123!",
            role=User.Role.PATIENT,
        )
        self.other_patient = User.objects.create_user(
            username="bob",
            email="bob@example.com",
            password="Password123!",
            role=User.Role.PATIENT,
        )
        self.doctor = User.objects.create_user(
            username="dr_smith",
            email="smith@hospital.com",
            password="Password123!",
            role=User.Role.HEALTHCARE_PROFESSIONAL,
        )

    def test_unauthenticated_profile_redirects_login(self):
        response = self.client.get(reverse("profile_detail"))
        self.assertEqual(response.status_code, 302)

    def test_patient_can_create_and_edit_profile(self):
        self.client.login(username="alice", password="Password123!")
        
        # Access edit page
        response = self.client.get(reverse("profile_edit"))
        self.assertEqual(response.status_code, 200)

        # Post update
        post_data = {
            "date_of_birth": "1992-06-20",
            "gender": "FEMALE",
            "blood_group": "A+",
            "height": "165.5",
            "weight": "58.0",
            "emergency_contact_name": "Charlie",
            "emergency_contact_phone": "+1-800-555-0100",
        }
        post_response = self.client.post(reverse("profile_edit"), post_data)
        self.assertRedirects(post_response, reverse("profile_detail"))

        profile = PatientProfile.objects.get(user=self.patient)
        self.assertEqual(profile.blood_group, "A+")
        self.assertEqual(float(profile.height), 165.5)
        self.assertEqual(profile.emergency_contact_name, "Charlie")

    def test_patient_cannot_view_another_patient_profile_without_grant(self):
        self.client.login(username="bob", password="Password123!")
        # Try accessing Alice's profile
        response = self.client.get(reverse("patient_profile_detail", kwargs={"user_id": self.patient.id}))
        self.assertRedirects(response, reverse("patient_dashboard"))

    def test_provider_with_grant_can_view_profile(self):
        # Create PatientProfile for Alice
        PatientProfile.objects.create(
            user=self.patient,
            blood_group="B+",
            emergency_contact_name="Alice Contact",
        )
        # Grant view_profile permission to dr_smith
        AccessGrant.objects.create(
            patient=self.patient,
            grantee=self.doctor,
            view_profile=True,
            status=AccessGrant.Status.ACTIVE,
        )

        self.client.login(username="dr_smith", password="Password123!")
        response = self.client.get(reverse("patient_profile_detail", kwargs={"user_id": self.patient.id}))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "B+")
        self.assertContains(response, "Alice Contact")
