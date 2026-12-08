import json
import logging
import os
import urllib.request
import urllib.error

from django.conf import settings

from ..models import (
    AIConversation,
    HealthAnalysis,
    HealthRecommendation,
    LaboratoryResult,
    MedicalHistory,
    Medication,
)

logger = logging.getLogger(__name__)

MANDATORY_DISCLAIMER = (
    "DISCLAIMER: HealthBridge provides AI-assisted health intelligence and information management "
    "for educational and tracking purposes only. This system does NOT provide medical diagnosis, "
    "prescribe medication, or replace the clinical judgment of a qualified healthcare professional. "
    "Always consult a licensed physician regarding your medical reports or symptoms."
)

ACUTE_EMERGENCY_KEYWORDS = [
    "chest pain",
    "heart attack",
    "cannot breathe",
    "can't breathe",
    "shortness of breath",
    "difficulty breathing",
    "stroke",
    "paralysis",
    "unconscious",
    "overdose",
    "severe bleeding",
    "suicide",
    "seizure",
]


def is_gemini_configured():
    api_key = getattr(settings, "GEMINI_API_KEY", "") or os.getenv("GEMINI_API_KEY", "")
    api_key = api_key.strip()
    return bool(api_key and api_key != "your_gemini_api_key")


def _call_gemini_api(prompt, system_instruction=None):
    """
    Direct HTTP request to Google Gemini API using urllib.
    Avoids brittle SDK version mismatches and requires no paid credentials.
    """
    api_key = getattr(settings, "GEMINI_API_KEY", "") or os.getenv("GEMINI_API_KEY", "")
    api_key = api_key.strip()
    if not api_key or api_key == "your_gemini_api_key":
        raise ValueError("Valid GEMINI_API_KEY not configured.")

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={api_key}"

    payload = {
        "contents": [
            {
                "parts": [
                    {"text": prompt}
                ]
            }
        ]
    }

    if system_instruction:
        payload["system_instruction"] = {
            "parts": [{"text": system_instruction}]
        }

    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
    )

    with urllib.request.urlopen(req, timeout=15) as response:
        res_data = json.loads(response.read().decode("utf-8"))
        candidates = res_data.get("candidates", [])
        if candidates:
            parts = candidates[0].get("content", {}).get("parts", [])
            if parts:
                return parts[0].get("text", "")
        return ""


def synthesize_report_analysis_offline(report):
    """
    High-quality, deterministic clinical synthesizer used as fallback
    when Gemini API is not configured or network calls are unavailable.
    """
    lab_results = list(report.laboratory_results.all())

    abnormal_results = [
        r for r in lab_results
        if r.status in [
            LaboratoryResult.ResultStatus.HIGH,
            LaboratoryResult.ResultStatus.LOW,
            LaboratoryResult.ResultStatus.ABNORMAL,
        ]
    ]

    findings_lines = []
    recommendations_data = []

    if not lab_results:
        summary = (
            f"Report '{report.title}' was reviewed. No structured laboratory results were "
            "detected in this document. Please review the raw document text or enter test values manually."
        )
        health_status = HealthAnalysis.HealthStatus.NORMAL
        findings_lines.append("• No structured laboratory biomarker readings available for evaluation.")
        recommendations_data.append({
            "type": HealthRecommendation.RecommendationType.MEDICAL,
            "text": "Consider adding specific laboratory test values manually to track biomarker trends.",
            "department": "General Medicine",
            "priority": HealthRecommendation.Priority.LOW,
        })
    elif abnormal_results:
        if len(abnormal_results) >= 2:
            health_status = HealthAnalysis.HealthStatus.CONSULT_A_DOCTOR
        else:
            health_status = HealthAnalysis.HealthStatus.NEEDS_ATTENTION

        summary = (
            f"Analysis of {len(lab_results)} laboratory test(s) identified {len(abnormal_results)} "
            "measurement(s) that appear outside conventional laboratory reference intervals. "
            "These findings warrant discussion with your attending physician to evaluate clinical significance."
        )

        for r in abnormal_results:
            findings_lines.append(
                f"• {r.test_name}: {r.value} {r.unit} (Flagged {r.status}, reference: {r.reference_range or 'N/A'})"
            )

        # Contextual recommendations based on test names
        test_names_lower = " ".join(r.test_name.lower() for r in abnormal_results)

        if any(term in test_names_lower for term in ["cholesterol", "lipid", "triglyceride", "ldl", "hdl"]):
            recommendations_data.append({
                "type": HealthRecommendation.RecommendationType.NUTRITION,
                "text": "Consider reviewing dietary saturated fats and incorporating soluble fiber and omega-3 sources.",
                "department": "Cardiology",
                "priority": HealthRecommendation.Priority.HIGH,
            })
            recommendations_data.append({
                "type": HealthRecommendation.RecommendationType.LIFESTYLE,
                "text": "Engage in moderate aerobic physical activity (e.g., 30 minutes walking) subject to physician clearance.",
                "department": "Cardiology",
                "priority": HealthRecommendation.Priority.MEDIUM,
            })
            recommendations_data.append({
                "type": HealthRecommendation.RecommendationType.MEDICAL,
                "text": "Schedule a follow-up lipid profile review with your physician or cardiologist.",
                "department": "Cardiology",
                "priority": HealthRecommendation.Priority.HIGH,
            })

        if any(term in test_names_lower for term in ["glucose", "sugar", "hba1c", "insulin"]):
            recommendations_data.append({
                "type": HealthRecommendation.RecommendationType.NUTRITION,
                "text": "Emphasize low-glycemic meals, portion moderation, and consistent meal timing.",
                "department": "Endocrinology",
                "priority": HealthRecommendation.Priority.HIGH,
            })
            recommendations_data.append({
                "type": HealthRecommendation.RecommendationType.MEDICAL,
                "text": "Consult an endocrinologist or primary care physician for comprehensive metabolic evaluation.",
                "department": "Endocrinology",
                "priority": HealthRecommendation.Priority.HIGH,
            })

        if any(term in test_names_lower for term in ["creatinine", "urea", "bun", "egfr", "kidney"]):
            recommendations_data.append({
                "type": HealthRecommendation.RecommendationType.LIFESTYLE,
                "text": "Maintain adequate daily hydration unless fluid restriction has been clinically advised.",
                "department": "Nephrology",
                "priority": HealthRecommendation.Priority.MEDIUM,
            })
            recommendations_data.append({
                "type": HealthRecommendation.RecommendationType.MEDICAL,
                "text": "Consult with a nephrologist or general physician regarding renal clearance values.",
                "department": "Nephrology",
                "priority": HealthRecommendation.Priority.HIGH,
            })

        if not recommendations_data:
            recommendations_data.append({
                "type": HealthRecommendation.RecommendationType.MEDICAL,
                "text": "Bring these lab results to your next medical appointment for clinical correlation.",
                "department": "General Medicine",
                "priority": HealthRecommendation.Priority.HIGH,
            })
            recommendations_data.append({
                "type": HealthRecommendation.RecommendationType.LIFESTYLE,
                "text": "Maintain consistent sleep and hydration habits while awaiting clinical review.",
                "department": "General Medicine",
                "priority": HealthRecommendation.Priority.LOW,
            })

    else:
        health_status = HealthAnalysis.HealthStatus.NORMAL
        summary = (
            f"All {len(lab_results)} evaluated laboratory test(s) in '{report.title}' appear within "
            "standard reference intervals. Biomarkers indicate expected physiological baseline."
        )
        for r in lab_results[:5]:
            findings_lines.append(
                f"• {r.test_name}: {r.value} {r.unit} (Within reference: {r.reference_range or 'Normal'})"
            )

        recommendations_data.append({
            "type": HealthRecommendation.RecommendationType.LIFESTYLE,
            "text": "Continue routine wellness behaviors, regular physical activity, and adequate hydration.",
            "department": "Preventive Medicine",
            "priority": HealthRecommendation.Priority.LOW,
        })
        recommendations_data.append({
            "type": HealthRecommendation.RecommendationType.NUTRITION,
            "text": "Maintain a balanced, nutrient-dense diet emphasizing fresh produce and whole grains.",
            "department": "Dietetics",
            "priority": HealthRecommendation.Priority.LOW,
        })

    important_findings = "\n".join(findings_lines)
    return summary, important_findings, health_status, recommendations_data, "HealthBridge Clinical Synthesizer (Offline Engine)"


def generate_report_analysis(report):
    """
    Generate or regenerate a HealthAnalysis and associated HealthRecommendations
    for a MedicalReport using Google Gemini if available, or fallback synthesizer.
    """
    # Remove existing analysis and associated recommendations
    HealthAnalysis.objects.filter(report=report).delete()

    used_gemini = False
    ai_model = "HealthBridge Clinical Synthesizer"

    if is_gemini_configured() and report.laboratory_results.exists():
        try:
            lab_summary = "\n".join(
                f"- {r.test_name}: {r.value} {r.unit} (Status: {r.status}, Range: {r.reference_range})"
                for r in report.laboratory_results.all()
            )
            prompt = (
                f"Analyze these laboratory results for report '{report.title}':\n{lab_summary}\n\n"
                "Provide a JSON response with keys: 'summary', 'important_findings', "
                "'health_status' (one of 'Normal', 'Needs Attention', 'Consult a Doctor'), "
                "and 'recommendations' (a list of objects with 'type' ('medical'|'lifestyle'|'nutrition'), "
                "'text', 'department', and 'priority' ('Low'|'Medium'|'High')). "
                "Do not make definitive diagnostic claims. Use tentative educational language."
            )
            system_instruction = (
                "You are an informational health intelligence summarizer for a personal health records system. "
                "Never diagnose diseases or prescribe medication. Output strict JSON only."
            )
            raw_text = _call_gemini_api(prompt, system_instruction=system_instruction)
            # Parse JSON
            cleaned_text = raw_text.strip()
            if cleaned_text.startswith("```json"):
                cleaned_text = cleaned_text[7:]
            if cleaned_text.endswith("```"):
                cleaned_text = cleaned_text[:-3]
            parsed = json.loads(cleaned_text.strip())

            summary = parsed.get("summary", "")
            important_findings = parsed.get("important_findings", "")
            if isinstance(important_findings, list):
                important_findings = "\n".join(f"• {item}" for item in important_findings)

            status_str = parsed.get("health_status", "Needs Attention").upper()
            if "CONSULT" in status_str:
                health_status = HealthAnalysis.HealthStatus.CONSULT_A_DOCTOR
            elif "ATTENTION" in status_str:
                health_status = HealthAnalysis.HealthStatus.NEEDS_ATTENTION
            else:
                health_status = HealthAnalysis.HealthStatus.NORMAL

            recommendations_data = parsed.get("recommendations", [])
            ai_model = "Google Gemini 1.5 Flash"
            used_gemini = True
        except Exception as exc:
            logger.warning("Gemini API call failed (%s), falling back to offline synthesizer.", exc)
            used_gemini = False

    if not used_gemini:
        (
            summary,
            important_findings,
            health_status,
            recommendations_data,
            ai_model,
        ) = synthesize_report_analysis_offline(report)

    # Save HealthAnalysis
    analysis = HealthAnalysis.objects.create(
        patient=report.patient,
        report=report,
        summary=summary,
        important_findings=important_findings,
        health_status=health_status,
        ai_model=ai_model,
    )

    # Save Recommendations
    for rec in recommendations_data:
        rtype_str = rec.get("type", "lifestyle").upper()
        if rtype_str == "MEDICAL":
            rtype = HealthRecommendation.RecommendationType.MEDICAL
        elif rtype_str == "NUTRITION":
            rtype = HealthRecommendation.RecommendationType.NUTRITION
        else:
            rtype = HealthRecommendation.RecommendationType.LIFESTYLE

        prio_str = rec.get("priority", "medium").upper()
        if prio_str == "HIGH":
            priority = HealthRecommendation.Priority.HIGH
        elif prio_str == "LOW":
            priority = HealthRecommendation.Priority.LOW
        else:
            priority = HealthRecommendation.Priority.MEDIUM

        HealthRecommendation.objects.create(
            patient=report.patient,
            analysis=analysis,
            recommendation_type=rtype,
            recommendation_text=rec.get("text", ""),
            medical_department=rec.get("department", "General Medicine"),
            priority=priority,
        )

    return analysis


def synthesize_offline_assistant_response(patient, clean_question):
    """
    Deterministic, question-aware clinical response system used when Gemini API
    is not configured or encounters errors. Handles questions across diverse
    categories: medications, specific lab tests, biomarker education, application features,
    longitudinal trends, lifestyle/wellness, and out-of-scope non-health queries.
    """
    q_lower = clean_question.lower()

    # Pre-fetch patient's authorized records safely (minimal data minimization)
    meds = list(Medication.objects.filter(patient=patient).order_by("-is_active", "name"))
    active_meds = [m for m in meds if m.is_active]

    labs = list(
        LaboratoryResult.objects.filter(source_report__patient=patient)
        .select_related("source_report")
        .order_by("-result_date", "-created_at")
    )
    abnormal_labs = [
        r for r in labs
        if r.status in [
            LaboratoryResult.ResultStatus.HIGH,
            LaboratoryResult.ResultStatus.LOW,
            LaboratoryResult.ResultStatus.ABNORMAL,
        ]
    ]

    # Category 1: Non-health or Out-of-Scope Queries
    non_health_indicators = [
        "capital of", "weather", "recipe for cake", "movie", "programming", "python code",
        "write code", "who is the president", "joke", "song", "bitcoin", "crypto", "stock market",
        "football", "cricket score", "solve equation"
    ]
    if any(nh in q_lower for nh in non_health_indicators):
        response = (
            "HealthBridge Assistant is dedicated exclusively to personal health intelligence, "
            "laboratory report interpretation, biomarker trends, and medical record management.\n\n"
            "I cannot assist with queries outside the scope of health and medicine. "
            "You can ask me questions such as:\n"
            "• Summarizing your recorded medications and active schedules\n"
            "• Explaining laboratory tests (e.g., fasting glucose, lipid profile, creatinine)\n"
            "• Interpreting abnormal biomarker flags and standard reference intervals\n"
            "• Preparing questions for your next doctor's appointment\n"
            "• Explaining longitudinal health trends and slope calculations\n"
            "• How to upload reports, invite caregivers, or use the Emergency Health Summary"
        )
        return response, "HealthBridge Offline Clinical Engine"

    # Category 2: HealthBridge Application Features & Navigation
    app_feature_keywords = [
        "how do i", "how to upload", "upload report", "add lab", "invite caregiver",
        "grant access", "emergency summary", "features", "how does healthbridge work",
        "how to use", "how do i add", "how to delete"
    ]
    if any(k in q_lower for k in app_feature_keywords):
        if any(term in q_lower for term in ["upload", "report", "pdf", "image", "scan", "ocr"]):
            response = (
                "### How to Upload and Parse Medical Reports in HealthBridge\n\n"
                "1. **Navigate to Reports:** Click 'Medical Reports' in the left navigation sidebar.\n"
                "2. **Click Upload:** Select the '+ Upload Report' button at the top.\n"
                "3. **Choose File:** Select a clear document image (.png, .jpg) or PDF (up to 15MB).\n"
                "4. **Automated OCR Pipeline:** HealthBridge uses computer vision (OpenCV) for image preprocessing "
                "(grayscale conversion, cubic interpolation, Gaussian blur, Otsu binarization) and Tesseract OCR "
                "to extract laboratory test names, numeric values, units, and reference ranges.\n"
                "5. **Review Extracted Data:** Extracted laboratory measurements appear automatically on the report detail page.\n"
                "6. **Manual Corrections:** If any value was misread due to scan quality, you can click 'Edit' or '+ Add Lab Result' "
                "to adjust values manually."
            )
        elif any(term in q_lower for term in ["caregiver", "doctor", "access", "grant", "permission", "invite"]):
            response = (
                "### How to Grant Access to Caregivers or Healthcare Professionals\n\n"
                "1. **Access Management:** Click the 'Access Management' icon in the sidebar.\n"
                "2. **Grant Access:** Select '+ Grant Access'.\n"
                "3. **Specify Grantee:** Enter the registered email address of your caregiver or doctor.\n"
                "4. **Choose Granular Permissions:** HealthBridge enforces strict category-level permissions:\n"
                "   • View Health Profile\n"
                "   • View Medical History\n"
                "   • View Medications\n"
                "   • View Medical Reports\n"
                "   • View Laboratory Results\n"
                "   • View Health Trends\n"
                "   • View Emergency Information\n"
                "5. **Set Expiry & Revoke:** You may set an optional expiration date. Grants can be revoked at any time."
            )
        elif "emergency" in q_lower:
            response = (
                "### How Emergency Health Summary Works in HealthBridge\n\n"
                "The Emergency Health Summary is a high-visibility, rapid-access portal designed for emergency situations and first responders:\n\n"
                "• **Blood Group Badge:** Prominently displays your verified blood type.\n"
                "• **Click-to-Call Dialer:** Click the emergency contact number to instantly dial on mobile devices.\n"
                "• **Documented Allergies:** Highlights documented drug, food, and environmental allergies.\n"
                "• **Active Medications:** Lists current medications and dosages to help medical personnel prevent adverse drug interactions.\n"
                "• **Privacy Enforced:** Caregivers and doctors can only access this view if explicitly authorized with 'View Emergency Info' permission."
            )
        else:
            response = (
                "### HealthBridge Platform Features Overview\n\n"
                "HealthBridge is a comprehensive personal health intelligence platform:\n"
                "• **Health Profile:** Manage your physiological metrics (blood group, height, weight, emergency contacts).\n"
                "• **Medical History:** Maintain records of illnesses, surgeries, allergies, and hospitalizations.\n"
                "• **Medications:** Manage current prescriptions, dosages, frequencies, and active statuses.\n"
                "• **Medical Reports & OCR:** Upload reports; automated OCR parses structured laboratory results.\n"
                "• **Laboratory Results CRUD:** Full ownership to add, modify, or delete laboratory readings.\n"
                "• **Trend Visualizations:** Chart.js longitudinal graphs with statistical slope and percentage variance.\n"
                "• **AI Health Intelligence:** Synthesized findings, executive summaries, and prioritized recommendations.\n"
                "• **AI Health Assistant:** Interactive clinical questions, medication reviews, and appointment checklists."
            )
        return response, "HealthBridge Offline Clinical Engine"

    # Category 3: Patient's Own Recorded Medications
    med_query_keywords = [
        "my medication", "my medicine", "my pill", "my prescription", "current medication",
        "what medication", "list my med", "active medication", "what drugs", "my dosage",
        "am i taking", "what pills"
    ]
    if any(k in q_lower for k in med_query_keywords):
        lines = ["### Your Recorded Medications on HealthBridge\n"]
        if active_meds:
            lines.append(f"You currently have **{len(active_meds)} active medication(s)** recorded on file:\n")
            for m in active_meds:
                dosage_str = f" — Dosage: `{m.dosage}`" if m.dosage else " — Dosage: Not specified"
                freq_str = f", Frequency: {m.frequency}" if m.frequency else ""
                lines.append(f"• **{m.name}**{dosage_str}{freq_str}")

            inactive_meds = [m for m in meds if not m.is_active]
            if inactive_meds:
                lines.append(f"\n*Past / Inactive Medications ({len(inactive_meds)}):* " + ", ".join(m.name for m in inactive_meds))

            lines.append("\n**Important Clinical Note:** Always adhere strictly to prescribed dosages and administration schedules. Never pause or modify medication regimens without consulting your prescribing physician or pharmacist.")
        else:
            lines.append("You currently have **no active medications** listed on your HealthBridge profile.")
            lines.append("To record your medications, navigate to **Medications → + Add Medication**.")

        return "\n".join(lines), "HealthBridge Offline Clinical Engine"

    # Category 4: Patient's Own Recorded Lab Results & Flags
    lab_query_keywords = [
        "my lab", "my test result", "my blood test", "flagged", "abnormal",
        "recent lab", "my results", "what are my labs", "my reports", "show my test"
    ]
    if any(k in q_lower for k in lab_query_keywords):
        lines = ["### Your Recorded Laboratory Values & Findings\n"]
        if abnormal_labs:
            lines.append(f"**Attention Required:** You have **{len(abnormal_labs)} flagged measurement(s)** outside standard laboratory reference intervals:\n")
            for r in abnormal_labs[:8]:
                ref = f" (Reference: {r.reference_range})" if r.reference_range else ""
                date_str = f" on {r.result_date}" if r.result_date else ""
                lines.append(f"• **{r.test_name}**: `{r.value} {r.unit}` — Flagged **{r.status}**{ref}{date_str}")
            lines.append("\n**Clinical Suggestion:** Bring these findings to your physician for diagnostic correlation and clinical evaluation.")
        elif labs:
            lines.append(f"**All Normal:** You have **{len(labs)} laboratory test(s)** recorded on file, and all current values fall within standard reference intervals.\n")
            for r in labs[:5]:
                ref = f" (Reference: {r.reference_range})" if r.reference_range else ""
                lines.append(f"• {r.test_name}: `{r.value} {r.unit}`{ref} — Normal")
        else:
            lines.append("You have **no laboratory test results** currently recorded on your HealthBridge profile.")
            lines.append("Upload a diagnostic report via **Medical Reports → Upload Report** or enter values manually via **Lab Results → + Add Lab Result**.")

        return "\n".join(lines), "HealthBridge Offline Clinical Engine"

    # Category 5: Specific Laboratory Biomarkers & Clinical Education
    # Fasting Blood Glucose / HbA1c / Diabetes
    if any(k in q_lower for k in ["glucose", "sugar", "hba1c", "a1c", "diabetes", "glycemic", "insulin"]):
        lines = [
            "### Clinical Biomarker Education: Blood Glucose & HbA1c\n",
            "**What These Tests Measure:**",
            "• **Fasting Blood Glucose (FBG):** Measures circulating glucose concentration after an 8–12 hour fast.",
            "• **HbA1c (Glycated Hemoglobin):** Measures the percentage of hemoglobin bound to glucose, reflecting average glycemic control over the preceding 2–3 months.\n",
            "**Standard Clinical Reference Ranges:**",
            "• **Fasting Glucose:** Normal is **70–99 mg/dL**. Impaired fasting glucose (prediabetes) is **100–125 mg/dL**. Fasting levels of **≥ 126 mg/dL** on multiple occasions warrant clinical evaluation for diabetes.",
            "• **HbA1c:** Normal is **< 5.7%**. Prediabetes range is **5.7%–6.4%**. Diabetes diagnostic threshold is **≥ 6.5%**.\n"
        ]
        glucose_tests = [r for r in labs if any(term in r.test_name.lower() for term in ["glucose", "sugar", "hba1c", "a1c"])]
        if glucose_tests:
            lines.append("**[Your Recorded Health Data]:**")
            for gt in glucose_tests[:3]:
                lines.append(f"• Recorded **{gt.test_name}**: `{gt.value} {gt.unit}` (Status: **{gt.status}**, Reference: {gt.reference_range or 'N/A'})")
            lines.append("")
        else:
            lines.append("**[Your Recorded Health Data]:** No glucose or HbA1c measurements are currently recorded in your profile.\n")

        lines.append("**Discussion Points for Your Physician:** Ask about dietary carbohydrate moderation, glycemic index choices, physical exercise, and recommended screening intervals.")
        return "\n".join(lines), "HealthBridge Offline Clinical Engine"

    # Cholesterol & Lipid Profile
    if any(k in q_lower for k in ["cholesterol", "lipid", "ldl", "hdl", "triglyceride", "lipoprotein"]):
        lines = [
            "### Clinical Biomarker Education: Lipid Profile\n",
            "**Key Lipid Fractions & Clinical Targets:**",
            "• **Total Cholesterol:** Desirable baseline is typically **< 200 mg/dL**.",
            "• **LDL Cholesterol ('Bad' Cholesterol):** Low-Density Lipoprotein contributes to atherogenic plaque accumulation in arterial walls. Optimal target is **< 100 mg/dL** (or **< 70 mg/dL** for individuals with elevated cardiovascular risk).",
            "• **HDL Cholesterol ('Good' Cholesterol):** High-Density Lipoprotein transports excess cholesterol to the liver for excretion. Protective target is **≥ 40 mg/dL** (men) and **≥ 50 mg/dL** (women).",
            "• **Triglycerides:** Main form of stored metabolic fat. Normal fasting level is **< 150 mg/dL**.\n"
        ]
        lipid_tests = [r for r in labs if any(term in r.test_name.lower() for term in ["cholesterol", "lipid", "ldl", "hdl", "triglyceride"])]
        if lipid_tests:
            lines.append("**[Your Recorded Health Data]:**")
            for lt in lipid_tests[:4]:
                lines.append(f"• Recorded **{lt.test_name}**: `{lt.value} {lt.unit}` (Status: **{lt.status}**, Reference: {lt.reference_range or 'N/A'})")
            lines.append("")
        else:
            lines.append("**[Your Recorded Health Data]:** No lipid profile measurements are currently recorded in your profile.\n")

        lines.append("**Discussion Points for Your Physician:** Review dietary saturated fat vs. soluble fiber intake, regular aerobic cardiovascular exercise, and comprehensive cardiovascular risk scores.")
        return "\n".join(lines), "HealthBridge Offline Clinical Engine"

    # Kidney / Renal Function
    if any(k in q_lower for k in ["creatinine", "bun", "egfr", "kidney", "renal", "urea"]):
        lines = [
            "### Clinical Biomarker Education: Kidney & Renal Function\n",
            "**Key Parameters:**",
            "• **Serum Creatinine:** A byproduct of normal muscle metabolism cleared by healthy kidneys. Typical reference interval is **0.7–1.3 mg/dL** (men) and **0.6–1.1 mg/dL** (women). Elevated levels may indicate reduced glomerular filtration.",
            "• **eGFR (Estimated Glomerular Filtration Rate):** Calculated filtration rate based on creatinine, age, and biological sex. Normal is **≥ 90 mL/min/1.73m²**. Values consistently below 60 warrant nephrology evaluation.",
            "• **BUN (Blood Urea Nitrogen):** Standard reference is **7–20 mg/dL**. Elevated ratios often reflect dehydration, high dietary protein, or reduced renal clearance.\n"
        ]
        renal_tests = [r for r in labs if any(term in r.test_name.lower() for term in ["creatinine", "bun", "egfr", "urea"])]
        if renal_tests:
            lines.append("**[Your Recorded Health Data]:**")
            for rt in renal_tests[:3]:
                lines.append(f"• Recorded **{rt.test_name}**: `{rt.value} {rt.unit}` (Status: **{rt.status}**)")
            lines.append("")
        else:
            lines.append("**[Your Recorded Health Data]:** No renal function measurements are currently recorded in your profile.\n")

        lines.append("**Discussion Points for Your Physician:** Ensure adequate daily hydration, review any nephrotoxic medications (such as frequent NSAID use), and assess urinary protein biomarkers.")
        return "\n".join(lines), "HealthBridge Offline Clinical Engine"

    # Liver Function
    if any(k in q_lower for k in ["liver", "alt", "ast", "sgpt", "sgot", "bilirubin", "hepatic", "alkaline phosphatase", "alp"]):
        lines = [
            "### Clinical Biomarker Education: Liver Function Tests (LFTs)\n",
            "**Key Enzymes & Markers:**",
            "• **ALT (Alanine Aminotransferase):** Enzyme found predominantly in liver parenchyma. Typical reference is **7–56 U/L**. Elevations indicate hepatocellular inflammation or stress.",
            "• **AST (Aspartate Aminotransferase):** Found in liver, heart, and muscle tissue. Typical reference is **10–40 U/L**.",
            "• **Bilirubin:** Breakdown product of hemoglobin. Total bilirubin standard reference is **0.2–1.2 mg/dL**.\n"
        ]
        liver_tests = [r for r in labs if any(term in r.test_name.lower() for term in ["alt", "ast", "bilirubin", "liver", "sgpt", "sgot"])]
        if liver_tests:
            lines.append("**[Your Recorded Health Data]:**")
            for lt in liver_tests[:3]:
                lines.append(f"• Recorded **{lt.test_name}**: `{lt.value} {lt.unit}` (Status: **{lt.status}**)")
            lines.append("")
        else:
            lines.append("**[Your Recorded Health Data]:** No liver function measurements are currently recorded in your profile.\n")

        lines.append("**Discussion Points for Your Physician:** Discuss medication metabolization, alcohol consumption, and metabolic liver health.")
        return "\n".join(lines), "HealthBridge Offline Clinical Engine"

    # Complete Blood Count / Hemoglobin / Anemia
    if any(k in q_lower for k in ["hemoglobin", "cbc", "anemia", "wbc", "rbc", "platelet", "blood count", "iron"]):
        lines = [
            "### Clinical Biomarker Education: Complete Blood Count (CBC)\n",
            "**Core Components:**",
            "• **Hemoglobin (Hb):** Iron-rich protein carrying oxygen. Typical normal values are **13.8–17.2 g/dL** (men) and **12.1–15.1 g/dL** (women). Low levels indicate anemia.",
            "• **White Blood Cell (WBC) Count:** Defensive immune cells. Normal interval is **4,000–11,000 /µL**. Elevated counts (leukocytosis) often reflect acute infection, inflammation, or physical stress.",
            "• **Platelets:** Essential for blood clotting. Normal interval is **150,000–450,000 /µL**.\n"
        ]
        cbc_tests = [r for r in labs if any(term in r.test_name.lower() for term in ["hemoglobin", "wbc", "rbc", "platelet", "cbc", "hematocrit"])]
        if cbc_tests:
            lines.append("**[Your Recorded Health Data]:**")
            for ct in cbc_tests[:3]:
                lines.append(f"• Recorded **{ct.test_name}**: `{ct.value} {ct.unit}` (Status: **{ct.status}**)")
            lines.append("")
        else:
            lines.append("**[Your Recorded Health Data]:** No CBC measurements are currently recorded in your profile.\n")

        lines.append("**Discussion Points for Your Physician:** Discuss iron, vitamin B12, or folate levels if hemoglobin or RBC indices are low.")
        return "\n".join(lines), "HealthBridge Offline Clinical Engine"

    # Blood Pressure / Hypertension
    if any(k in q_lower for k in ["blood pressure", "hypertension", "systolic", "diastolic", "bp"]):
        lines = [
            "### Clinical Education: Blood Pressure Stages\n",
            "**Standard Clinical Classifications (AHA / ACC):**",
            "• **Normal:** Systolic < 120 mmHg **AND** Diastolic < 80 mmHg.",
            "• **Elevated:** Systolic 120–129 mmHg **AND** Diastolic < 80 mmHg.",
            "• **Stage 1 Hypertension:** Systolic 130–139 mmHg **OR** Diastolic 80–89 mmHg.",
            "• **Stage 2 Hypertension:** Systolic ≥ 140 mmHg **OR** Diastolic ≥ 90 mmHg.",
            "• **Hypertensive Crisis:** Systolic > 180 mmHg and/or Diastolic > 120 mmHg requires prompt emergency medical attention.\n",
            "**Measurement Best Practices:** Rest seated quietly for 5 minutes before reading, avoid caffeine or exercise 30 minutes prior, and keep cuff at heart level."
        ]
        return "\n".join(lines), "HealthBridge Offline Clinical Engine"

    # Thyroid Function
    if any(k in q_lower for k in ["thyroid", "tsh", "t3", "t4", "hypothyroidism", "hyperthyroidism"]):
        lines = [
            "### Clinical Biomarker Education: Thyroid Function\n",
            "**Key Hormones:**",
            "• **TSH (Thyroid Stimulating Hormone):** Standard reference range is approximately **0.4–4.0 mIU/L**.",
            "• **High TSH:** Often signifies primary hypothyroidism (underactive thyroid), where the pituitary signals the thyroid to produce more hormone.",
            "• **Low TSH:** Often signifies hyperthyroidism (overactive thyroid), where excessive circulating hormone suppresses pituitary TSH secretion.\n",
            "**Clinical Note:** Symptoms of thyroid dysfunction can include weight fluctuations, thermal intolerance, fatigue, and heart rate variations."
        ]
        return "\n".join(lines), "HealthBridge Offline Clinical Engine"

    # Vitamins & Electrolytes
    if any(k in q_lower for k in ["vitamin", "electrolyte", "potassium", "sodium", "calcium", "b12"]):
        lines = [
            "### Clinical Education: Vitamins & Electrolytes\n",
            "• **Vitamin D (25-OH):** Crucial for calcium absorption and immune function. Levels < 20 ng/mL represent clinical deficiency.",
            "• **Vitamin B12:** Essential for neurologic integrity and erythrocyte production. Normal range is **200–900 pg/mL**.",
            "• **Potassium:** Normal serum range is **3.5–5.0 mEq/L**. Critical for cardiac rhythm and muscle contractility.",
            "• **Sodium:** Normal serum range is **135–145 mEq/L**. Primary regulator of fluid balance and extracellular volume."
        ]
        return "\n".join(lines), "HealthBridge Offline Clinical Engine"

    # Category 6: Longitudinal Health Trends
    if any(k in q_lower for k in ["trend", "progress", "over time", "chart", "graph", "long term", "slope", "tracking"]):
        lines = [
            "### Understanding Longitudinal Biomarker Trends in HealthBridge\n",
            "**How HealthBridge Analyzes Your Health Data:**",
            "• **Chronological Time Series:** When you upload diagnostic reports over time, HealthBridge groups measurements by test name and testing date.",
            "• **Statistical Slope Estimation:** Using linear regression analysis, the platform calculates whether a biomarker is **increasing**, **decreasing**, or **stable**.",
            "• **Percentage Change:** Quantifies the net relative variance between your earliest and most recent test dates.",
            "• **Interactive Visualizations:** Open **Lab Trends** from the sidebar to view dynamic Chart.js time-series plots for any tracked biomarker.\n"
        ]
        from .trend_service import get_available_laboratory_tests
        available_tests = get_available_laboratory_tests(patient)
        if available_tests:
            lines.append(f"**Tracked Biomarkers on File ({len(available_tests)}):** " + ", ".join(available_tests[:6]))
            lines.append("\nSelect any biomarker under **Lab Trends** to view historical trend lines and calculated statistical direction.")
        else:
            lines.append("You currently have no multi-point laboratory data recorded. Upload reports from multiple visits to unlock trend charts.")

        return "\n".join(lines), "HealthBridge Offline Clinical Engine"

    # Category 7: Doctor Visit Preparation
    if any(k in q_lower for k in ["question for doctor", "ask my doctor", "doctor visit", "appointment", "what should i ask"]):
        lines = [
            "### Structured Checklist for Your Next Healthcare Appointment\n",
            "Here are recommended questions tailored to clinical discussions:\n",
            "1. **Biomarker Review:** *'Are my latest laboratory numbers within expected targets for my age, gender, and individual health history?'*",
            "2. **Specific Abnormalities:** " + (f"*'My records show flagged readings for {[r.test_name for r in abnormal_labs[:3]]}. What might be causing these deviations?'*" if abnormal_labs else "*'Do any of my normal values show shifting trends that warrant attention?'*"),
            "3. **Medication Management:** " + (f"*'Are my current doses of {[m.name for m in active_meds[:3]]} still optimal, and are there potential side effects I should monitor?'*" if active_meds else "*'Are there any preventive supplements or medications I should consider?'*"),
            "4. **Actionable Lifestyle Goals:** *'What specific dietary, exercise, or sleep modifications would yield the most clinical benefit before our next visit?'*",
            "5. **Follow-up Timing:** *'When should we schedule follow-up bloodwork or routine preventive screenings?'*"
        ]
        return "\n".join(lines), "HealthBridge Offline Clinical Engine"

    # Category 8: Lifestyle, Nutrition, and General Wellness
    if any(k in q_lower for k in ["lifestyle", "diet", "food", "exercise", "sleep", "stress", "habit", "water", "hydration", "weight", "nutrition"]):
        lines = [
            "### Evidence-Based Lifestyle & Preventive Wellness Guidance\n",
            "**1. Nutrient-Dense Dietary Patterns:**",
            "Emphasize whole vegetables, fiber-rich legumes, whole grains, nuts, and lean protein sources. Minimize refined carbohydrates, trans fats, and excess dietary sodium (< 2,300 mg/day).\n",
            "**2. Physical Activity Targets:**",
            "Aim for at least 150 minutes of moderate-intensity aerobic exercise (e.g. brisk walking) weekly, combined with 2 sessions of resistance or strength training.\n",
            "**3. Restorative Sleep Hygiene:**",
            "Maintain 7–9 hours of nightly sleep in a dark, cool environment. Consistent sleep timing supports hormonal and glycemic regulation.\n",
            "**4. Hydration Standards:**",
            "Consume approximately 2 to 3 liters of water daily, adjusted for physical activity and climate.\n",
            "**5. Stress Moderation:**",
            "Chronic psychological stress elevates cortisol and blood pressure. Integrate mindfulness, meditation, or regular outdoor walking into your daily routine."
        ]
        return "\n".join(lines), "HealthBridge Offline Clinical Engine"

    # Category 9: General Health Question Contextual Synthesizer
    response = (
        f"### Educational Overview regarding '{clean_question}'\n\n"
        "In clinical and preventive medicine, maintaining optimal health involves understanding how daily habits, "
        "genetic factors, and physiological biomarkers interact.\n\n"
        "**Key Educational Considerations:**\n"
        "• Health indicators fluctuate across circadian rhythms, nutrition, hydration status, and acute physical stress.\n"
        "• Individual laboratory results should always be interpreted within the context of your overall medical history, "
        "current medications, and physical exam findings rather than in isolation.\n"
        "• If your question relates to specific symptoms or diagnostic interpretation, consult with your primary healthcare provider."
    )
    if active_meds:
        response += f"\n\n**Note on Your Profile:** You currently have {len(active_meds)} active medication(s) recorded."
    if abnormal_labs:
        response += f"\n**Note on Your Profile:** You have {len(abnormal_labs)} flagged lab value(s) on file that your doctor can review."

    return response, "HealthBridge Offline Clinical Engine"


def ask_ai_assistant(patient, question):
    """
    Process a user health question in the context of their authorized health records.
    Safely rejects emergencies, enforces medical disclaimers, uses Gemini when configured,
    and falls back to a deterministic, question-aware offline response engine.
    """
    clean_question = question.strip() if question else ""
    if not clean_question:
        return "Please enter a valid health question or query."

    clean_q_lower = clean_question.lower()

    # 1. Acute emergency safety screening
    if any(keyword in clean_q_lower for keyword in ACUTE_EMERGENCY_KEYWORDS):
        emergency_warning = (
            "🚨 URGENT MEDICAL NOTICE:\n\n"
            "Your question refers to acute, severe, or potentially life-threatening symptoms. "
            "Please immediately contact emergency medical services (such as 911 or 112) or proceed "
            "to the nearest hospital emergency room.\n\n"
            "HealthBridge is an informational management platform and CANNOT provide emergency evaluation or treatment."
        )
        AIConversation.objects.create(
            patient=patient,
            user_question=clean_question,
            user_context="Emergency Keyword Triggered",
            ai_response=emergency_warning,
            ai_model="HealthBridge Safety Intercept",
        )
        return emergency_warning

    # 2. Gather patient context securely (minimal data minimization)
    context_parts = []
    profile = getattr(patient, "patient_profile", None)
    if profile:
        if profile.blood_group and profile.blood_group != "UNKNOWN":
            context_parts.append(f"Blood Group: {profile.blood_group}")
        if profile.gender:
            context_parts.append(f"Gender: {profile.gender}")

    # Active medications
    meds = list(Medication.objects.filter(patient=patient, is_active=True).values_list("name", "dosage"))
    if meds:
        med_str = ", ".join(f"{name} ({dosage})" if dosage else name for name, dosage in meds[:5])
        context_parts.append(f"Active Medications: {med_str}")

    # Recent abnormal labs
    abnormal_labs = list(
        LaboratoryResult.objects.filter(
            source_report__patient=patient,
            status__in=[
                LaboratoryResult.ResultStatus.HIGH,
                LaboratoryResult.ResultStatus.LOW,
                LaboratoryResult.ResultStatus.ABNORMAL,
            ]
        ).values_list("test_name", "value", "unit")[:5]
    )
    if abnormal_labs:
        lab_str = ", ".join(f"{name}: {val} {unit}" for name, val, unit in abnormal_labs)
        context_parts.append(f"Recent Flagged Labs: {lab_str}")

    user_context = " | ".join(context_parts) if context_parts else "General Health Context"
    ai_response = None
    ai_model = None

    # 3. Call Google Gemini if configured
    if is_gemini_configured():
        try:
            prompt = (
                f"Patient Health Context: {user_context}\n\n"
                f"User Question: {clean_question}\n\n"
                "Respond in a helpful, educational, and empathetic manner. "
                "Do NOT diagnose conditions, prescribe medications, or advise changes to dosages. "
                "Use tentative language and clearly remind the patient to consult their doctor."
            )
            system_instruction = (
                "You are HealthBridge Assistant, an AI personal health intelligence assistant. "
                "Never diagnose diseases. Inform patients of general medical knowledge and encourage consulting a doctor."
            )
            candidate_response = _call_gemini_api(prompt, system_instruction=system_instruction)
            if candidate_response and candidate_response.strip():
                ai_response = candidate_response.strip()
                ai_model = "Google Gemini 1.5 Flash"
        except Exception as exc:
            logger.warning("Gemini chat assistant failed (%s), using question-aware offline responder.", exc)
            ai_response = None
            ai_model = None

    # 4. Use Question-Aware Deterministic Offline Engine if Gemini is absent or failed
    if not ai_response:
        ai_response, ai_model = synthesize_offline_assistant_response(patient, clean_question)

    # 5. Append Mandatory Clinical Disclaimer
    ai_response = ai_response.strip() + f"\n\n---\n*{MANDATORY_DISCLAIMER}*"

    # 6. Persist conversation history with exact model attribution
    AIConversation.objects.create(
        patient=patient,
        user_question=clean_question,
        user_context=user_context,
        ai_response=ai_response,
        ai_model=ai_model,
    )

    return ai_response
