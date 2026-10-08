from datetime import date
from io import BytesIO
from PIL import Image
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from accounts.models import AccessGrant, PatientProfile
from health_records.models import (
    LaboratoryResult,
    MedicalHistory,
    MedicalReport,
    Medication,
)

User = get_user_model()


class PatientDashboardTests(TestCase):
    def setUp(self):
        self.patient_user = User.objects.create_user(
            username="patient_jane",
            email="jane@example.com",
            password="SecurePassword123!",
            first_name="Jane",
            last_name="Doe",
            role=User.Role.PATIENT,
        )

        self.other_patient = User.objects.create_user(
            username="patient_bob",
            email="bob@example.com",
            password="SecurePassword123!",
            first_name="Bob",
            last_name="Smith",
            role=User.Role.PATIENT,
        )

        self.dashboard_url = reverse("patient_dashboard")

    def test_unauthenticated_user_redirected_to_login(self):
        response = self.client.get(self.dashboard_url)
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse("login")))

    def test_dashboard_with_empty_patient_data(self):
        self.client.login(username="patient_jane", password="SecurePassword123!")
        response = self.client.get(self.dashboard_url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "health_records/dashboard.html")

        dashboard = response.context["dashboard"]
        self.assertIsNone(dashboard["patient_profile"])
        self.assertEqual(dashboard["total_reports_count"], 0)
        self.assertEqual(dashboard["active_medications_count"], 0)
        self.assertEqual(dashboard["medical_history_count"], 0)
        self.assertEqual(dashboard["total_lab_results_count"], 0)
        self.assertEqual(dashboard["abnormal_lab_results_count"], 0)
        self.assertFalse(dashboard["has_emergency_contact"])

    def test_dashboard_with_populated_patient_data(self):
        profile = PatientProfile.objects.create(
            user=self.patient_user,
            date_of_birth=date(1990, 5, 15),
            gender=PatientProfile.Gender.FEMALE,
            blood_group=PatientProfile.BloodGroup.O_POSITIVE,
            height=168.00,
            weight=62.50,
            emergency_contact_name="John Doe",
            emergency_contact_phone="+1-555-0199",
        )

        active_med = Medication.objects.create(
            patient=self.patient_user,
            name="Atorvastatin",
            dosage="20mg",
            frequency="Once daily at night",
            is_active=True,
        )
        inactive_med = Medication.objects.create(
            patient=self.patient_user,
            name="Amoxicillin",
            dosage="500mg",
            frequency="Three times daily",
            is_active=False,
        )

        history = MedicalHistory.objects.create(
            patient=self.patient_user,
            history_type=MedicalHistory.HistoryType.SURGERY,
            title="Appendectomy",
            description="Laparoscopic appendectomy performed without complications.",
            event_date=date(2018, 3, 10),
        )

        report = MedicalReport.objects.create(
            patient=self.patient_user,
            title="Comprehensive Metabolic Panel",
            report_type=MedicalReport.ReportType.BLOOD_TEST,
            report_date=date(2026, 9, 20),
            ocr_status=MedicalReport.OCRStatus.COMPLETED,
        )

        LaboratoryResult.objects.create(
            source_report=report,
            test_name="Glucose",
            value=95.0,
            unit="mg/dL",
            reference_range="70 - 99",
            status=LaboratoryResult.ResultStatus.NORMAL,
            result_date=date(2026, 9, 20),
        )
        LaboratoryResult.objects.create(
            source_report=report,
            test_name="Total Cholesterol",
            value=245.0,
            unit="mg/dL",
            reference_range="< 200",
            status=LaboratoryResult.ResultStatus.HIGH,
            result_date=date(2026, 9, 20),
        )

        self.client.login(username="patient_jane", password="SecurePassword123!")
        response = self.client.get(self.dashboard_url)
        self.assertEqual(response.status_code, 200)

        dashboard = response.context["dashboard"]
        self.assertEqual(dashboard["patient_profile"], profile)
        self.assertEqual(dashboard["total_reports_count"], 1)
        self.assertEqual(dashboard["active_medications_count"], 1)
        self.assertEqual(dashboard["medical_history_count"], 1)
        self.assertEqual(dashboard["total_lab_results_count"], 2)
        self.assertEqual(dashboard["abnormal_lab_results_count"], 1)
        self.assertTrue(dashboard["has_emergency_contact"])

        content = response.content.decode("utf-8")
        self.assertIn("O+", content)
        self.assertIn("Atorvastatin", content)
        self.assertNotIn("Amoxicillin", content)
        self.assertIn("Appendectomy", content)
        self.assertIn("Total Cholesterol", content)

    def test_dashboard_data_isolation_between_patients(self):
        other_report = MedicalReport.objects.create(
            patient=self.other_patient,
            title="Bob Private Report",
            report_type=MedicalReport.ReportType.IMAGING,
            report_date=date(2026, 8, 1),
        )
        LaboratoryResult.objects.create(
            source_report=other_report,
            test_name="Bob Secret Lab",
            value=12.0,
            unit="mg/dL",
            status=LaboratoryResult.ResultStatus.NORMAL,
        )

        self.client.login(username="patient_jane", password="SecurePassword123!")
        response = self.client.get(self.dashboard_url)
        self.assertEqual(response.status_code, 200)

        dashboard = response.context["dashboard"]
        self.assertEqual(dashboard["total_reports_count"], 0)
        self.assertEqual(dashboard["total_lab_results_count"], 0)

        content = response.content.decode("utf-8")
        self.assertNotIn("Bob Private Report", content)


class MedicalHistoryCRUDTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="p_history", email="h@example.com", password="Password123!", role=User.Role.PATIENT
        )
        self.other_user = User.objects.create_user(
            username="p_other", email="o@example.com", password="Password123!", role=User.Role.PATIENT
        )
        self.client.login(username="p_history", password="Password123!")

    def test_create_medical_history(self):
        data = {
            "history_type": "SURGERY",
            "title": "Gallbladder Removal",
            "description": "Cholecystectomy elective procedure",
            "event_date": "2021-04-10",
        }
        res = self.client.post(reverse("medical_history_create"), data)
        self.assertRedirects(res, reverse("medical_history_list"))
        self.assertTrue(MedicalHistory.objects.filter(title="Gallbladder Removal", patient=self.user).exists())

    def test_update_medical_history_owner_only(self):
        item = MedicalHistory.objects.create(
            patient=self.user,
            history_type=MedicalHistory.HistoryType.ILLNESS,
            title="Asthma",
        )
        edit_data = {
            "history_type": "ILLNESS",
            "title": "Mild Asthma (Controlled)",
            "description": "Inhaler as needed",
            "event_date": "2015-01-01",
        }
        res = self.client.post(reverse("medical_history_update", kwargs={"pk": item.id}), edit_data)
        self.assertRedirects(res, reverse("medical_history_list"))
        item.refresh_from_db()
        self.assertEqual(item.title, "Mild Asthma (Controlled)")

    def test_cannot_edit_or_delete_other_patient_history(self):
        other_item = MedicalHistory.objects.create(
            patient=self.other_user,
            history_type=MedicalHistory.HistoryType.ACCIDENT,
            title="Fracture",
        )
        # Edit attempt should 404
        res_edit = self.client.get(reverse("medical_history_update", kwargs={"pk": other_item.id}))
        self.assertEqual(res_edit.status_code, 404)

        # Delete attempt should 404
        res_del = self.client.post(reverse("medical_history_delete", kwargs={"pk": other_item.id}))
        self.assertEqual(res_del.status_code, 404)
        self.assertTrue(MedicalHistory.objects.filter(id=other_item.id).exists())


class MedicationCRUDTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="p_meds", email="m@example.com", password="Password123!", role=User.Role.PATIENT
        )
        self.client.login(username="p_meds", password="Password123!")

    def test_create_and_toggle_medication(self):
        data = {
            "name": "Metformin",
            "dosage": "500mg",
            "frequency": "Twice daily",
            "is_active": True,
        }
        res = self.client.post(reverse("medication_create"), data)
        self.assertRedirects(res, reverse("medication_list"))
        med = Medication.objects.get(name="Metformin", patient=self.user)
        self.assertTrue(med.is_active)

        # Toggle to inactive
        self.client.post(reverse("medication_toggle_status", kwargs={"pk": med.id}))
        med.refresh_from_db()
        self.assertFalse(med.is_active)

    def test_medication_date_validation(self):
        data = {
            "name": "Antibiotic",
            "dosage": "250mg",
            "start_date": "2026-05-10",
            "end_date": "2026-05-01",  # Invalid: end before start
        }
        res = self.client.post(reverse("medication_create"), data)
        self.assertEqual(res.status_code, 200)
        self.assertFormError(res.context["form"], "end_date", "Medication end date cannot precede start date.")


class MedicalReportAndLabTests(TestCase):
    def setUp(self):
        self.patient = User.objects.create_user(
            username="p_reports", email="r@example.com", password="Password123!", role=User.Role.PATIENT
        )
        self.other_patient = User.objects.create_user(
            username="p_other2", email="o2@example.com", password="Password123!", role=User.Role.PATIENT
        )
        self.doctor = User.objects.create_user(
            username="dr_jones", email="j@example.com", password="Password123!", role=User.Role.HEALTHCARE_PROFESSIONAL
        )

    def test_report_detail_authorization(self):
        report = MedicalReport.objects.create(
            patient=self.patient,
            title="Private Bloodwork",
            report_type=MedicalReport.ReportType.BLOOD_TEST,
        )

        # Owner has access
        self.client.login(username="p_reports", password="Password123!")
        res = self.client.get(reverse("medical_report_detail", kwargs={"report_id": report.id}))
        self.assertEqual(res.status_code, 200)

        # Other patient denied
        self.client.login(username="p_other2", password="Password123!")
        res_denied = self.client.get(reverse("medical_report_detail", kwargs={"report_id": report.id}))
        self.assertRedirects(res_denied, reverse("patient_dashboard"))

        # Doctor with grant has access
        AccessGrant.objects.create(
            patient=self.patient,
            grantee=self.doctor,
            view_reports=True,
            status=AccessGrant.Status.ACTIVE,
        )
        self.client.login(username="dr_jones", password="Password123!")
        res_granted = self.client.get(reverse("medical_report_detail", kwargs={"report_id": report.id}))
        self.assertEqual(res_granted.status_code, 200)
