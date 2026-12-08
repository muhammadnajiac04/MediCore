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


class UserRegistrationTests(TestCase):
    def test_registration_page_renders(self):
        response = self.client.get(reverse("register"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/register.html")

    def test_patient_registration_flow(self):
        data = {
            "username": "new_patient",
            "email": "newpatient@example.com",
            "first_name": "Pat",
            "last_name": "Doe",
            "role": User.Role.PATIENT,
            "password": "StrongPassword123!",
            "confirm_password": "StrongPassword123!",
        }
        response = self.client.post(reverse("register"), data)
        self.assertRedirects(response, reverse("profile_edit"))

        user = User.objects.get(username="new_patient")
        self.assertEqual(user.role, User.Role.PATIENT)
        self.assertTrue(hasattr(user, "patient_profile"))
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)

    def test_caregiver_registration_flow(self):
        data = {
            "username": "new_caregiver",
            "email": "caregiver@example.com",
            "first_name": "Care",
            "last_name": "Giver",
            "role": User.Role.CAREGIVER,
            "password": "StrongPassword123!",
            "confirm_password": "StrongPassword123!",
        }
        response = self.client.post(reverse("register"), data)
        self.assertRedirects(response, reverse("caregiver_dashboard"))

        user = User.objects.get(username="new_caregiver")
        self.assertEqual(user.role, User.Role.CAREGIVER)
        self.assertTrue(hasattr(user, "caregiver_profile"))

    def test_professional_registration_flow(self):
        data = {
            "username": "dr_curie",
            "email": "curie@clinic.org",
            "first_name": "Marie",
            "last_name": "Curie",
            "role": User.Role.HEALTHCARE_PROFESSIONAL,
            "password": "StrongPassword123!",
            "confirm_password": "StrongPassword123!",
        }
        response = self.client.post(reverse("register"), data)
        self.assertRedirects(response, reverse("professional_dashboard"))

        user = User.objects.get(username="dr_curie")
        self.assertEqual(user.role, User.Role.HEALTHCARE_PROFESSIONAL)
        self.assertTrue(hasattr(user, "healthcare_professional_profile"))

    def test_registration_password_mismatch_fails(self):
        data = {
            "username": "mismatch_user",
            "email": "mismatch@example.com",
            "role": User.Role.PATIENT,
            "password": "Password123!",
            "confirm_password": "DifferentPassword456!",
        }
        response = self.client.post(reverse("register"), data)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="mismatch_user").exists())
        self.assertFormError(response.context["form"], "confirm_password", "Passwords do not match.")

    def test_registration_duplicate_email_fails(self):
        User.objects.create_user(
            username="existing_user",
            email="duplicate@example.com",
            password="Password123!",
        )
        data = {
            "username": "new_user",
            "email": "duplicate@example.com",
            "role": User.Role.PATIENT,
            "password": "Password123!",
            "confirm_password": "Password123!",
        }
        response = self.client.post(reverse("register"), data)
        self.assertEqual(response.status_code, 200)
        self.assertFormError(response.context["form"], "email", "An account with this email address already exists.")


class ProfileFormValidationTests(TestCase):
    def test_patient_height_and_weight_validation(self):
        from accounts.forms import PatientProfileForm

        # Unrealistic height
        form = PatientProfileForm(data={"height": 10, "weight": 70})
        self.assertFalse(form.is_valid())
        self.assertIn("height", form.errors)

        # Unrealistic weight
        form2 = PatientProfileForm(data={"height": 170, "weight": 500})
        self.assertFalse(form2.is_valid())
        self.assertIn("weight", form2.errors)

        # Realistic values
        form3 = PatientProfileForm(data={"height": 175, "weight": 72, "blood_group": "O+"})
        self.assertTrue(form3.is_valid())

    def test_caregiver_profile_update(self):
        caregiver = User.objects.create_user(
            username="mary_caregiver",
            email="mary@example.com",
            password="Password123!",
            role=User.Role.CAREGIVER,
        )
        self.client.login(username="mary_caregiver", password="Password123!")

        res = self.client.post(reverse("profile_edit"), {"relationship": "SPOUSE"})
        self.assertRedirects(res, reverse("profile_detail"))

        caregiver.caregiver_profile.refresh_from_db()
        self.assertEqual(caregiver.caregiver_profile.relationship, "SPOUSE")

    def test_doctor_profile_update(self):
        doctor = User.objects.create_user(
            username="dr_house",
            email="house@hospital.org",
            password="Password123!",
            role=User.Role.HEALTHCARE_PROFESSIONAL,
        )
        self.client.login(username="dr_house", password="Password123!")

        res = self.client.post(
            reverse("profile_edit"),
            {
                "profession": "DOCTOR",
                "specialization": "Diagnostics & Nephrology",
                "organization": "Princeton-Plainsboro",
                "license_number": "MED-99482",
            },
        )
        self.assertRedirects(res, reverse("profile_detail"))

        doctor.healthcare_professional_profile.refresh_from_db()
        self.assertEqual(doctor.healthcare_professional_profile.specialization, "Diagnostics & Nephrology")
        self.assertEqual(doctor.healthcare_professional_profile.organization, "Princeton-Plainsboro")

