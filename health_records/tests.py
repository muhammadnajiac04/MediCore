from datetime import date
from io import BytesIO
from PIL import Image
from unittest.mock import patch
import urllib.error

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from accounts.models import AccessGrant, PatientProfile
from health_records.models import (
    AIConversation,
    HealthAnalysis,
    HealthRecommendation,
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


class LaboratoryResultCRUDTests(TestCase):
    def setUp(self):
        self.patient = User.objects.create_user(
            username="p_lab", email="lab@example.com", password="Password123!", role=User.Role.PATIENT
        )
        self.other_patient = User.objects.create_user(
            username="p_lab_other", email="lab2@example.com", password="Password123!", role=User.Role.PATIENT
        )
        self.caregiver = User.objects.create_user(
            username="c_lab", email="care@example.com", password="Password123!", role=User.Role.CAREGIVER
        )
        self.client.login(username="p_lab", password="Password123!")

    def test_patient_can_create_laboratory_result(self):
        data = {
            "test_name": "Hemoglobin A1c",
            "value": "5.7",
            "unit": "%",
            "reference_range": "< 5.7",
            "status": "NORMAL",
            "result_date": "2026-09-15",
        }
        res = self.client.post(reverse("laboratory_result_create"), data)
        self.assertRedirects(res, reverse("laboratory_result_list"))

        lab = LaboratoryResult.objects.get(test_name="Hemoglobin A1c")
        self.assertEqual(float(lab.value), 5.7)
        self.assertEqual(lab.source_report.patient, self.patient)

    def test_patient_can_update_laboratory_result(self):
        report = MedicalReport.objects.create(patient=self.patient, title="Blood Test")
        lab = LaboratoryResult.objects.create(
            source_report=report,
            test_name="Serum Creatinine",
            value=1.5,
            unit="mg/dL",
            status="HIGH",
        )
        edit_data = {
            "test_name": "Serum Creatinine",
            "value": "1.1",  # Corrected value
            "unit": "mg/dL",
            "reference_range": "0.7 - 1.3",
            "status": "NORMAL",
            "result_date": "2026-09-01",
        }
        res = self.client.post(reverse("laboratory_result_update", kwargs={"pk": lab.id}), edit_data)
        self.assertRedirects(res, reverse("laboratory_result_list"))
        lab.refresh_from_db()
        self.assertEqual(float(lab.value), 1.1)
        self.assertEqual(lab.status, "NORMAL")

    def test_cannot_edit_or_delete_other_patient_laboratory_result(self):
        other_report = MedicalReport.objects.create(patient=self.other_patient, title="Other Report")
        other_lab = LaboratoryResult.objects.create(
            source_report=other_report,
            test_name="Private Test",
            value=100.0,
            unit="mg/dL",
        )
        # Edit attempt returns 404
        res_edit = self.client.get(reverse("laboratory_result_update", kwargs={"pk": other_lab.id}))
        self.assertEqual(res_edit.status_code, 404)

        # Delete attempt returns 404
        res_del = self.client.post(reverse("laboratory_result_delete", kwargs={"pk": other_lab.id}))
        self.assertEqual(res_del.status_code, 404)
        self.assertTrue(LaboratoryResult.objects.filter(id=other_lab.id).exists())

    def test_caregiver_without_patient_id_redirected(self):
        self.client.login(username="c_lab", password="Password123!")
        res = self.client.get(reverse("laboratory_result_list"))
        self.assertRedirects(res, reverse("caregiver_dashboard"))


class EmergencySummaryTests(TestCase):
    def setUp(self):
        self.patient = User.objects.create_user(
            username="p_emergency", email="emg@example.com", password="Password123!", role=User.Role.PATIENT
        )
        self.caregiver = User.objects.create_user(
            username="c_emergency", email="emgcare@example.com", password="Password123!", role=User.Role.CAREGIVER
        )
        self.other_patient = User.objects.create_user(
            username="p_other_emg", email="other_emg@example.com", password="Password123!", role=User.Role.PATIENT
        )

        PatientProfile.objects.create(
            user=self.patient,
            blood_group="AB+",
            emergency_contact_name="Sarah Connor",
            emergency_contact_phone="+1-555-0188",
        )
        Medication.objects.create(
            patient=self.patient,
            name="Insulin Glargine",
            dosage="20 units",
            frequency="Once nightly",
            is_active=True,
        )
        MedicalHistory.objects.create(
            patient=self.patient,
            history_type=MedicalHistory.HistoryType.ILLNESS,
            title="Severe Penicillin Allergy",
            description="Causes anaphylaxis and hives.",
            event_date=date(2012, 6, 1),
        )

    def test_patient_can_view_own_emergency_summary(self):
        self.client.login(username="p_emergency", password="Password123!")
        res = self.client.get(reverse("emergency_summary"))
        self.assertEqual(res.status_code, 200)
        self.assertTemplateUsed(res, "health_records/emergency_summary.html")

        content = res.content.decode("utf-8")
        self.assertIn("AB+", content)
        self.assertIn("Sarah Connor", content)
        self.assertIn("+1-555-0188", content)
        self.assertIn("Severe Penicillin Allergy", content)
        self.assertIn("Insulin Glargine", content)

    def test_caregiver_with_grant_can_view_emergency_summary(self):
        AccessGrant.objects.create(
            patient=self.patient,
            grantee=self.caregiver,
            view_emergency_info=True,
            status=AccessGrant.Status.ACTIVE,
        )
        self.client.login(username="c_emergency", password="Password123!")
        res = self.client.get(reverse("patient_emergency_summary", kwargs={"patient_id": self.patient.id}))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Sarah Connor")
        self.assertContains(res, "Severe Penicillin Allergy")

    def test_caregiver_without_grant_denied_emergency_summary(self):
        self.client.login(username="c_emergency", password="Password123!")
        res = self.client.get(reverse("patient_emergency_summary", kwargs={"patient_id": self.patient.id}))
        self.assertRedirects(res, reverse("caregiver_dashboard"))


class TrendAnalysisTests(TestCase):
    def test_statistical_trend_calculation(self):
        from health_records.services.trend_service import calculate_trend_statistics

        # Upward progression
        data_up = [
            {"date": "2026-01-01", "value": 100.0, "unit": "mg/dL"},
            {"date": "2026-03-01", "value": 115.0, "unit": "mg/dL"},
            {"date": "2026-06-01", "value": 135.0, "unit": "mg/dL"},
        ]
        stats_up = calculate_trend_statistics(data_up)
        self.assertEqual(stats_up["direction"], "increasing")
        self.assertGreater(stats_up["slope"], 0)
        self.assertGreater(stats_up["percentage_change"], 0)

        # Downward progression
        data_down = [
            {"date": "2026-01-01", "value": 200.0, "unit": "mg/dL"},
            {"date": "2026-03-01", "value": 160.0, "unit": "mg/dL"},
            {"date": "2026-06-01", "value": 120.0, "unit": "mg/dL"},
        ]
        stats_down = calculate_trend_statistics(data_down)
        self.assertEqual(stats_down["direction"], "decreasing")
        self.assertLess(stats_down["slope"], 0)
        self.assertLess(stats_down["percentage_change"], 0)


class AIAnalysisServiceTests(TestCase):
    def setUp(self):
        self.patient = User.objects.create_user(
            username="p_ai", email="p_ai@example.com", password="Password123!", role=User.Role.PATIENT
        )
        self.other_patient = User.objects.create_user(
            username="other_p", email="other_p@example.com", password="Password123!", role=User.Role.PATIENT
        )
        self.report = MedicalReport.objects.create(
            patient=self.patient,
            title="Comprehensive Metabolic Panel",
            report_type=MedicalReport.ReportType.BLOOD_TEST,
            report_date=date(2026, 3, 1),
            ocr_status=MedicalReport.OCRStatus.COMPLETED,
        )

    def test_offline_synthesis_normal_report(self):
        from health_records.services.ai_service import generate_report_analysis

        LaboratoryResult.objects.create(
            source_report=self.report,
            test_name="Glucose, Fasting",
            value=85.0,
            unit="mg/dL",
            reference_range="70-99",
            status=LaboratoryResult.ResultStatus.NORMAL,
        )
        LaboratoryResult.objects.create(
            source_report=self.report,
            test_name="Total Cholesterol",
            value=175.0,
            unit="mg/dL",
            reference_range="125-200",
            status=LaboratoryResult.ResultStatus.NORMAL,
        )

        analysis = generate_report_analysis(self.report)
        self.assertIsNotNone(analysis)
        self.assertEqual(analysis.health_status, HealthAnalysis.HealthStatus.NORMAL)
        self.assertIn("standard reference", analysis.summary.lower())

        recommendations = analysis.recommendations.all()
        self.assertGreaterEqual(recommendations.count(), 1)
        self.assertEqual(recommendations.first().priority, HealthRecommendation.Priority.LOW)

    def test_offline_synthesis_abnormal_report(self):
        from health_records.services.ai_service import generate_report_analysis

        LaboratoryResult.objects.create(
            source_report=self.report,
            test_name="Fasting Blood Glucose",
            value=245.0,
            unit="mg/dL",
            reference_range="70-99",
            status=LaboratoryResult.ResultStatus.HIGH,
        )
        LaboratoryResult.objects.create(
            source_report=self.report,
            test_name="Hemoglobin A1c",
            value=9.4,
            unit="%",
            reference_range="4.0-5.6",
            status=LaboratoryResult.ResultStatus.HIGH,
        )

        analysis = generate_report_analysis(self.report)
        self.assertIsNotNone(analysis)
        self.assertEqual(analysis.health_status, HealthAnalysis.HealthStatus.CONSULT_A_DOCTOR)

        recs = analysis.recommendations.filter(priority=HealthRecommendation.Priority.HIGH)
        self.assertTrue(recs.exists())
        self.assertTrue(recs.filter(medical_department="Endocrinology").exists())

    def test_report_analysis_view_authorization(self):
        self.client.login(username="other_p", password="Password123!")
        res = self.client.post(reverse("generate_report_analysis", kwargs={"report_id": self.report.id}))
        self.assertRedirects(res, reverse("patient_dashboard"))


class AIAssistantTests(TestCase):
    def setUp(self):
        self.patient = User.objects.create_user(
            username="p_chat", email="p_chat@example.com", password="Password123!", role=User.Role.PATIENT
        )
        self.client.login(username="p_chat", password="Password123!")

    def test_acute_emergency_keyword_interception(self):
        from health_records.services.ai_service import ask_ai_assistant

        query = "I have intense chest pain, dizziness, and I cannot breathe properly"
        response = ask_ai_assistant(self.patient, query)

        self.assertIn("URGENT MEDICAL NOTICE", response)
        self.assertIn("911 or 112", response)

        # Confirm saved conversation flagged safety intercept
        conv = AIConversation.objects.filter(patient=self.patient).latest("created_at")
        self.assertEqual(conv.ai_model, "HealthBridge Safety Intercept")

    def test_chat_offline_responder_with_context(self):
        from health_records.services.ai_service import ask_ai_assistant

        Medication.objects.create(
            patient=self.patient,
            name="Atorvastatin",
            dosage="20mg",
            frequency="Daily at bedtime",
            is_active=True,
        )

        query = "What should I be mindful of regarding my medications?"
        response = ask_ai_assistant(self.patient, query)

        self.assertIn("active medication", response.lower())
        self.assertIn("DISCLAIMER: HealthBridge provides AI-assisted health intelligence", response)

        conv = AIConversation.objects.filter(patient=self.patient).latest("created_at")
        self.assertIn("Atorvastatin", conv.user_context)

    def test_ai_assistant_view_ajax_json(self):
        res = self.client.post(
            reverse("ai_assistant"),
            data='{"prompt": "Can you explain general blood pressure ranges?"}',
            content_type="application/json",
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["status"], "success")
        self.assertIn("blood pressure", data["response"].lower())

    def test_clear_ai_conversations_view(self):
        AIConversation.objects.create(
            patient=self.patient,
            user_question="Q1",
            ai_response="A1",
        )
        self.assertEqual(AIConversation.objects.filter(patient=self.patient).count(), 1)

        res = self.client.post(reverse("clear_ai_conversations"))
        self.assertRedirects(res, reverse("ai_assistant"))
        self.assertEqual(AIConversation.objects.filter(patient=self.patient).count(), 0)

    def test_ai_conversation_isolation_between_patients(self):
        other_patient = User.objects.create_user(
            username="other_chat", email="other_chat@example.com", password="Password123!", role=User.Role.PATIENT
        )
        AIConversation.objects.create(
            patient=other_patient,
            user_question="Secret personal question from other patient",
            ai_response="Secret response",
        )

        res = self.client.get(reverse("ai_assistant"))
        self.assertEqual(res.status_code, 200)
        self.assertNotContains(res, "Secret personal question from other patient")

    def test_different_questions_produce_distinct_relevant_offline_responses(self):
        from health_records.services.ai_service import ask_ai_assistant

        q1 = "What does fasting glucose mean and what are normal ranges?"
        q2 = "How do I upload a medical report PDF into HealthBridge?"
        q3 = "What are the standard blood pressure categories?"

        res1 = ask_ai_assistant(self.patient, q1)
        res2 = ask_ai_assistant(self.patient, q2)
        res3 = ask_ai_assistant(self.patient, q3)

        # Responses must be completely distinct
        self.assertNotEqual(res1, res2)
        self.assertNotEqual(res1, res3)
        self.assertNotEqual(res2, res3)

        # Question 1: Glucose specific content
        self.assertIn("Fasting Blood Glucose", res1)
        self.assertIn("70–99 mg/dL", res1)
        self.assertNotIn("Upload and Parse Medical Reports", res1)

        # Question 2: Upload/OCR feature guide
        self.assertIn("Upload and Parse Medical Reports", res2)
        self.assertIn("OCR Pipeline", res2)
        self.assertNotIn("Fasting Blood Glucose", res2)

        # Question 3: Blood pressure stages
        self.assertIn("Blood Pressure Stages", res3)
        self.assertIn("Systolic", res3)
        self.assertIn("Diastolic", res3)

    def test_laboratory_test_question_not_answered_with_generic_response(self):
        from health_records.services.ai_service import ask_ai_assistant

        q = "Can you explain what creatinine and eGFR mean for kidney health?"
        response = ask_ai_assistant(self.patient, q)

        self.assertIn("Serum Creatinine", response)
        self.assertIn("eGFR", response)
        self.assertIn("Kidney & Renal Function", response)
        # Verify it is not the old generic boilerplate
        self.assertNotIn("Biomarkers fluctuate depending on diet, sleep, physical activity", response)

    def test_patient_medications_question_accurately_lists_recorded_meds(self):
        from health_records.services.ai_service import ask_ai_assistant

        Medication.objects.create(
            patient=self.patient,
            name="Metformin",
            dosage="500mg",
            frequency="Twice daily",
            is_active=True,
        )
        Medication.objects.create(
            patient=self.patient,
            name="Lisinopril",
            dosage="10mg",
            frequency="Once daily",
            is_active=True,
        )

        q = "Can you list my active medications?"
        response = ask_ai_assistant(self.patient, q)

        self.assertIn("Metformin", response)
        self.assertIn("500mg", response)
        self.assertIn("Lisinopril", response)
        self.assertIn("10mg", response)

    def test_patient_with_no_medications_receives_accurate_empty_message(self):
        from health_records.services.ai_service import ask_ai_assistant

        q = "What medications am I taking?"
        response = ask_ai_assistant(self.patient, q)

        self.assertIn("no active medications", response.lower())
        self.assertIn("Medications → + Add Medication", response)

    def test_current_question_reaches_ai_service_and_saved(self):
        res = self.client.post(
            reverse("ai_assistant"),
            data='{"prompt": "What are evidence-based lifestyle habits for cholesterol?"}',
            content_type="application/json",
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["status"], "success")
        self.assertIn("Lipid Profile", data["response"])
        self.assertEqual(data["ai_model"], "HealthBridge Offline Clinical Engine")

        # Confirm saved in database
        latest = AIConversation.objects.filter(patient=self.patient).latest("created_at")
        self.assertEqual(latest.user_question, "What are evidence-based lifestyle habits for cholesterol?")
        self.assertEqual(latest.ai_model, "HealthBridge Offline Clinical Engine")

    @patch("health_records.services.ai_service._call_gemini_api")
    @patch("health_records.services.ai_service.is_gemini_configured", return_value=True)
    def test_gemini_integration_when_configured_and_mocked(self, mock_is_configured, mock_call_gemini):
        mock_call_gemini.return_value = "Gemini generated clinical analysis for cardiovascular health."

        from health_records.services.ai_service import ask_ai_assistant
        response = ask_ai_assistant(self.patient, "Tell me about cardiovascular health")

        self.assertIn("Gemini generated clinical analysis for cardiovascular health.", response)
        latest = AIConversation.objects.filter(patient=self.patient).latest("created_at")
        self.assertEqual(latest.ai_model, "Google Gemini 1.5 Flash")

    def test_missing_credentials_triggers_offline_fallback(self):
        from health_records.services.ai_service import ask_ai_assistant, is_gemini_configured

        self.assertFalse(is_gemini_configured())
        response = ask_ai_assistant(self.patient, "How do I invite a caregiver to view my records?")

        self.assertIn("How to Grant Access to Caregivers", response)
        latest = AIConversation.objects.filter(patient=self.patient).latest("created_at")
        self.assertEqual(latest.ai_model, "HealthBridge Offline Clinical Engine")

    @patch("health_records.services.ai_service._call_gemini_api")
    @patch("health_records.services.ai_service.is_gemini_configured", return_value=True)
    def test_ai_service_error_handled_gracefully(self, mock_is_configured, mock_call_gemini):
        mock_call_gemini.side_effect = urllib.error.URLError("Network unreachable")

        from health_records.services.ai_service import ask_ai_assistant
        response = ask_ai_assistant(self.patient, "What is blood pressure?")

        # Must not crash, falls back to offline engine
        self.assertIn("Blood Pressure Stages", response)
        latest = AIConversation.objects.filter(patient=self.patient).latest("created_at")
        self.assertEqual(latest.ai_model, "HealthBridge Offline Clinical Engine")

    def test_empty_question_handled_safely(self):
        from health_records.services.ai_service import ask_ai_assistant

        res = ask_ai_assistant(self.patient, "    ")
        self.assertEqual(res, "Please enter a valid health question or query.")

    def test_out_of_scope_query_redirects_to_health_topics(self):
        from health_records.services.ai_service import ask_ai_assistant

        res = ask_ai_assistant(self.patient, "What is the capital of France?")
        self.assertIn("dedicated exclusively to personal health intelligence", res)
        self.assertIn("I cannot assist with queries outside the scope of health", res)



