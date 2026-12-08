from django.conf import settings
from django.db import models


class MedicalHistory(models.Model):
    class HistoryType(models.TextChoices):
        ILLNESS = "ILLNESS", "Illness"
        SURGERY = "SURGERY", "Surgery"
        HOSPITALIZATION = "HOSPITALIZATION", "Hospitalization"
        ACCIDENT = "ACCIDENT", "Accident / Injury"
        OTHER = "OTHER", "Other"

    patient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="medical_history",
    )
    history_type = models.CharField(
        max_length=30,
        choices=HistoryType.choices,
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    event_date = models.DateField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.title} - {self.patient.email}"


class Medication(models.Model):
    patient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="medications",
    )
    name = models.CharField(max_length=200)
    dosage = models.CharField(max_length=100, blank=True)
    frequency = models.CharField(max_length=100, blank=True)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name} - {self.patient.email}"





class MedicalReport(models.Model):
    class ReportType(models.TextChoices):
        BLOOD_TEST = "BLOOD_TEST", "Blood Test"
        URINE_TEST = "URINE_TEST", "Urine Test"
        IMAGING = "IMAGING", "Imaging"
        PRESCRIPTION = "PRESCRIPTION", "Prescription"
        DISCHARGE_SUMMARY = "DISCHARGE_SUMMARY", "Discharge Summary"
        OTHER = "OTHER", "Other"

    class OCRStatus(models.TextChoices):
        PENDING = "PENDING", "Pending"
        PROCESSING = "PROCESSING", "Processing"
        COMPLETED = "COMPLETED", "Completed"
        FAILED = "FAILED", "Failed"

    patient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="medical_reports",
    )

    title = models.CharField(max_length=200)

    report_type = models.CharField(
        max_length=30,
        choices=ReportType.choices,
        default=ReportType.OTHER,
    )

    report_date = models.DateField(
        null=True,
        blank=True,
    )

    file = models.FileField(
        upload_to="medical_reports/%Y/%m/",
    )

    ocr_status = models.CharField(
        max_length=20,
        choices=OCRStatus.choices,
        default=OCRStatus.PENDING,
    )

    extracted_text = models.TextField(
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    def __str__(self):
        return f"{self.title} - {self.patient.email}"


class LaboratoryResult(models.Model):
    class ResultStatus(models.TextChoices):
        NORMAL = "NORMAL", "Normal"
        HIGH = "HIGH", "High"
        LOW = "LOW", "Low"
        ABNORMAL = "ABNORMAL", "Abnormal"
        UNKNOWN = "UNKNOWN", "Unknown"

    source_report = models.ForeignKey(
        MedicalReport,
        on_delete=models.CASCADE,
        related_name="laboratory_results",
    )

    test_name = models.CharField(
        max_length=200,
    )

    value = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        null=True,
        blank=True,
    )

    unit = models.CharField(
        max_length=50,
        blank=True,
    )

    reference_range = models.CharField(
        max_length=150,
        blank=True,
    )

    status = models.CharField(
        max_length=20,
        choices=ResultStatus.choices,
        default=ResultStatus.UNKNOWN,
    )

    result_date = models.DateField(
        null=True,
        blank=True,
    )

    raw_text = models.TextField(
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    def __str__(self):
        return f"{self.test_name} - {self.value} {self.unit}"


class HealthAnalysis(models.Model):
    class HealthStatus(models.TextChoices):
        NORMAL = "NORMAL", "Normal"
        NEEDS_ATTENTION = "NEEDS_ATTENTION", "Needs Attention"
        CONSULT_A_DOCTOR = "CONSULT_A_DOCTOR", "Consult a Doctor"

    patient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="health_analyses",
    )
    report = models.OneToOneField(
        MedicalReport,
        on_delete=models.CASCADE,
        related_name="analysis",
    )
    summary = models.TextField()
    important_findings = models.TextField(blank=True)
    health_status = models.CharField(
        max_length=30,
        choices=HealthStatus.choices,
        default=HealthStatus.NORMAL,
    )
    ai_model = models.CharField(
        max_length=100,
        default="gemini-1.5-flash",
    )
    analyzed_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Analysis for {self.report.title} ({self.health_status})"


class HealthRecommendation(models.Model):
    class RecommendationType(models.TextChoices):
        MEDICAL = "MEDICAL", "Medical"
        LIFESTYLE = "LIFESTYLE", "Lifestyle"
        NUTRITION = "NUTRITION", "Nutrition"

    class Priority(models.TextChoices):
        LOW = "LOW", "Low"
        MEDIUM = "MEDIUM", "Medium"
        HIGH = "HIGH", "High"

    patient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="health_recommendations",
    )
    analysis = models.ForeignKey(
        HealthAnalysis,
        on_delete=models.CASCADE,
        related_name="recommendations",
    )
    recommendation_type = models.CharField(
        max_length=30,
        choices=RecommendationType.choices,
        default=RecommendationType.LIFESTYLE,
    )
    recommendation_text = models.TextField()
    medical_department = models.CharField(
        max_length=100,
        blank=True,
    )
    priority = models.CharField(
        max_length=20,
        choices=Priority.choices,
        default=Priority.MEDIUM,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"[{self.recommendation_type}] {self.recommendation_text[:40]}"


class AIConversation(models.Model):
    patient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="ai_conversations",
    )
    user_question = models.TextField()
    user_context = models.TextField(blank=True)
    ai_response = models.TextField()
    ai_model = models.CharField(
        max_length=100,
        default="gemini-1.5-flash",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Conversation with {self.patient.email} at {self.created_at}"

