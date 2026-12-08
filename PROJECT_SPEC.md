# PROJECT_SPEC.md

## Project Title
AI-Powered Personal Health Intelligence Platform

## Type
MCA final-year academic web application.

## One-Line Description
A centralized web platform where a patient stores personal health information and medical reports from multiple hospitals/labs, gets AI-assisted report analysis, tracks long-term lab-value trends, and gives controlled access to caregivers.

## Explicit Scope Boundary (read before generating any AI/analysis code)
This system does NOT diagnose disease, prescribe medication, or replace a doctor. All AI-generated health content must:
- Use tentative, informational language ("this value is outside the reference range; consider discussing with a healthcare professional"), never definitive diagnostic claims.
- Include a visible disclaimer on every analysis/recommendation/chat screen.
- Redirect urgent-sounding user input toward professional/emergency help rather than attempting to handle it.

---

## Actors
1. **Patient** — primary user; manages own records, reports, and caregiver access.
2. **Caregiver** — access limited to what a specific patient explicitly authorizes.
3. **Administrator** — manages users, monitors system, does not edit medical data/values.
4. **AI Services** — OCR, LLM analysis, ML trend detection, chat assistant (not a human actor, represents backend AI processes).

---

## Tech Stack
- **Backend:** Python, Django (Django ORM for DB access; DRF only if an API layer is explicitly needed)
- **Frontend:** HTML, CSS, Bootstrap 5, JavaScript, Chart.js
- **Database:** MySQL
- **OCR:** Tesseract (via `pytesseract`), OpenCV (`opencv-python`) for preprocessing, `pdf2image` for PDF-to-image conversion
- **AI/LLM:** Google Gemini API (`google-generativeai`) — used for report analysis, recommendations, and the chat assistant
- **ML/Data analysis:** Pandas, NumPy, scikit-learn (used for historical trend calculation — a slope/statistical technique, not a trained predictive model; be accurate about this distinction in any generated documentation)
- **Auth:** Django's built-in auth system, extended with a `role` field (patient / caregiver / admin)
- **Secrets:** API keys and DB credentials in a `.env` file, never hardcoded, never committed

---

## Database Schema (MySQL, via Django models)

### USERS
```
user_id PK
name
email
password_hash
role            # patient | caregiver | admin
status
created_at
```

### PATIENT
```
patient_id PK
user_id FK -> USERS (1:1)
patient_code
date_of_birth
gender
```

### CAREGIVER_ACCESS
```
access_id PK
patient_id FK -> PATIENT
caregiver_id FK -> USERS
access_type
permissions      # e.g. JSON/comma list: records, reports, status, trends, recommendations
status
granted_at
revoked_at
```

### PERSONAL_HEALTH_RECORDS
```
record_id PK
patient_id FK -> PATIENT (1:1)
blood_group
allergies
height
weight
chronic_conditions
medical_history
accident_history
surgery_history
hospitalization_history
current_medications
medication_details
updated_at
```

### MEDICAL_REPORTS
```
report_id PK
patient_id FK -> PATIENT (1:N)
hospital_or_lab
report_type
report_date
file_path
file_type
upload_date
extraction_status   # pending | processed | failed
```

### LABORATORY_RESULTS
```
result_id PK
report_id FK -> MEDICAL_REPORTS (1:N)
test_name
test_value
unit
reference_min
reference_max
test_date
abnormal_flag
```

### HEALTH_ANALYSES
```
analysis_id PK
patient_id FK -> PATIENT
report_id FK -> MEDICAL_REPORTS
summary
important_findings
health_status       # Normal | Needs Attention | Consult a Doctor
analyzed_at
ai_model
```

### HEALTH_TRENDS
```
trend_id PK
patient_id FK -> PATIENT (1:N)
parameter_name
analysis_period
trend_direction      # increasing | decreasing | stable
current_value
previous_value
trend_summary
ml_result
```

### HEALTH_RECOMMENDATIONS
```
recommendation_id PK
patient_id FK -> PATIENT
analysis_id FK -> HEALTH_ANALYSES (1:N)
recommendation_type   # medical | lifestyle | nutrition
recommendation_text
medical_department
priority
created_at
```

### AI_CONVERSATIONS
```
conversation_id PK
patient_id FK -> PATIENT (1:N)
user_question
user_context
ai_response
ai_model
created_at
```

**Relationships summary:**
USERS 1:1 PATIENT · PATIENT 1:1 PERSONAL_HEALTH_RECORDS · PATIENT 1:N MEDICAL_REPORTS · MEDICAL_REPORTS 1:N LABORATORY_RESULTS · MEDICAL_REPORTS 1:N HEALTH_ANALYSES · HEALTH_ANALYSES 1:N HEALTH_RECOMMENDATIONS · PATIENT 1:N HEALTH_TRENDS · PATIENT 1:N AI_CONVERSATIONS · PATIENT 1:N CAREGIVER_ACCESS · USERS 1:N CAREGIVER_ACCESS (as caregiver_id)

---

## Django App Structure
- `accounts` — USERS, PATIENT, auth, registration/login, role-based routing
- `records` — PERSONAL_HEALTH_RECORDS (health profile)
- `reports` — MEDICAL_REPORTS, LABORATORY_RESULTS, OCR pipeline
- `analysis` — HEALTH_ANALYSES, HEALTH_TRENDS, HEALTH_RECOMMENDATIONS, Gemini integration, trend calculation
- `caregiver` — CAREGIVER_ACCESS, permission-filtered views
- `assistant` — AI_CONVERSATIONS, chat interface

---

## Core Workflow
```
Patient registers/logs in
  -> fills personal health profile
  -> uploads medical report (PDF/image)
  -> OCR pipeline (OpenCV preprocess -> Tesseract -> parse) extracts structured lab values
  -> patient can manually correct extracted values
  -> Gemini analyzes structured values -> summary + findings + health status
  -> Gemini generates general recommendations from the analysis
  -> historical values across reports are compared (Pandas) -> trend direction
  -> dashboard shows status, findings, trend charts (Chart.js), recommendations
  -> patient can chat with AI assistant for health-education questions
  -> patient can invite/authorize a caregiver with specific permissions
  -> caregiver sees only authorized data
  -> admin manages users/access records/system monitoring in the background
```

---

## Security & Access Rules (non-negotiable, apply to every prompt/feature)
- Every patient-only view must check that the logged-in user owns the data being requested (no accessing another patient's records/files via URL manipulation).
- Caregiver views must filter strictly by `CAREGIVER_ACCESS.permissions` for that specific patient-caregiver pair, and re-check on every request (not just at login).
- Passwords hashed via Django's default hasher — never store or log plaintext.
- File uploads validated by type and size before saving.
- API keys and DB credentials in `.env`, excluded via `.gitignore`.
- Errors from OCR or the Gemini API must fail gracefully with a user-facing message — never crash the page or leak stack traces.

---

## Explicitly Out of Scope
- Real-time emergency response / crisis handling beyond redirecting the user to seek professional help.
- Definitive medical diagnosis or treatment plans.
- Prescribing or recommending specific medications or dosages.
- Predictive ML models requiring large training datasets (trend detection here is statistical/rule-based on the patient's own historical values, not a trained classifier).

---

## Status Log
*(Agents and the developer update this section as phases are completed — see PROGRESS.md for the detailed running log; keep only a one-line phase summary here.)*
- Phase 0: not started
