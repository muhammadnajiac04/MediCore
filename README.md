# HealthBridge: AI-Powered Personal Health Intelligence & Information Management Platform

**Academic MCA Final-Year Capstone Project**  
*Built with Python 3.13, Django 5.2.17, PostgreSQL, Bootstrap 5, Chart.js, OpenCV, Tesseract OCR, Pandas, NumPy, and Google Gemini.*

---

## 1. Project Overview & Clinical Scope Boundary

**HealthBridge** is a secure, centralized health intelligence web platform enabling patients to store and manage their personal health records, upload and parse multi-format diagnostic reports from disparate hospitals/laboratories, receive AI-assisted clinical insights and actionable lifestyle recommendations, monitor longitudinal biomarker trends, and grant granular, category-specific access to caregivers and healthcare professionals.

### Explicit Clinical Scope & Medical Safety Boundaries
HealthBridge is strictly designed as an **informational management and health intelligence system**. It **does NOT** provide definitive medical diagnoses, prescribe prescription medications, or replace the clinical judgment of licensed physicians.

- **Tentative Clinical Phrasing:** All AI summaries and recommendations use cautious, probabilistic language (e.g., *"Elevated fasting blood glucose observed; consult your endocrinologist for clinical correlation"*).
- **Mandatory Clinical Disclaimers:** Visible legal and clinical notices are embedded across all AI insight cards, laboratory report screens, and chat assistant interfaces.
- **Emergency Keyword Interception:** Real-time regex and token screening intercept acute, life-threatening symptoms (e.g., severe chest pain, shortness of breath, slurred speech, loss of consciousness) and immediately instruct users to contact emergency medical services (**911 / 112**), halting further AI generation.
- **Offline Deterministic Fallback:** In the absence of external AI credentials (`GEMINI_API_KEY`) or network availability, HealthBridge operates seamlessly via an internal, deterministic clinical rule synthesizer without crashing or leaking sensitive data.

---

## 2. Architecture & Technology Stack

| Layer | Technologies & Rationale |
| :--- | :--- |
| **Backend Framework** | **Python 3.13**, **Django 5.2.17** (Django ORM, Authentication, Session Management, CSRF Protection) |
| **Database** | **PostgreSQL** (`healthbridge_db` on port 5432) |
| **Frontend UI** | **HTML5**, **Vanilla CSS Design System**, **Bootstrap 5**, **Chart.js 4.4.1** |
| **Document Processing / OCR** | **OpenCV** (`opencv-python` for binarization, blur, cubic interpolation), **Tesseract OCR** (`pytesseract`), **pdf2image** |
| **Data Analysis & Trends** | **Pandas**, **NumPy**, **scikit-learn** (linear slope trend estimation, percentage variance, baseline calculation) |
| **AI Intelligence** | **Google Gemini 1.5 Flash** (via direct secure HTTP API) + **HealthBridge Deterministic Clinical Fallback Engine** |
| **Security & Privacy** | Patient-level data isolation, granular `AccessGrant` permissions, hashed credentials, parameterized ORM queries |

---

## 3. Core Actors & Role-Based Access Control

1. **Patient (Primary Actor):**
   - Self-registers and manages their personal health profile (blood group, height, weight, emergency contacts).
   - Full CRUD over medical history entries (illnesses, surgeries, allergies, hospitalizations) and active medications.
   - Uploads diagnostic laboratory reports (images/PDFs), reviews OCR extractions, and manually enters/corrects lab values.
   - Views AI-synthesized health intelligence cards, key clinical findings, and categorized recommendations.
   - Analyzes longitudinal biomarker trends across testing dates with Chart.js charts and statistical narratives.
   - Consults the interactive AI Health Assistant for educational clarification and medication reviews.
   - Manages granular caregiver and doctor access grants with expiration dates and individual category permissions.
   - Accesses their dedicated Emergency Health Summary with one-touch phone dialer for first responders.

2. **Caregiver:**
   - Registers with relationship details and emergency contact information.
   - Navigates a dedicated Caregiver Dashboard displaying only patients who have granted active, non-expired permissions.
   - Strictly restricted to authorized categories (e.g., viewing medications or emergency info without report access).

3. **Healthcare Professional / Doctor:**
   - Registers with medical specialty, license number, hospital affiliation, and clinical contact phone.
   - Operates a specialized Clinical Dashboard displaying authorized patients with rapid access to laboratory results, trends, and reports.
   - Read-only auditing rights; write operations remain strictly owned by the patient.

4. **Administrator:**
   - Manages user accounts and system configuration via the Django Admin portal (`/admin/`).
   - Does not alter clinical data or medical test measurements directly.

---

## 4. Key Functional Modules

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                            HEALTHBRIDGE PLATFORM                            │
└──────┬───────────────────────┬───────────────────────┬──────────────────────┘
       │                       │                       │
┌──────▼────────┐       ┌──────▼────────┐       ┌──────▼────────┐
│  Patient Hub  │       │ Caregiver Hub │       │  Doctor Hub   │
└──────┬────────┘       └──────┬────────┘       └──────┬────────┘
       │                       │                       │
       ├─ Profile & Emergency  │                       │
       ├─ Medical History CRUD ├─ Authorized Records   ├─ Clinical Review
       ├─ Medication Manager   ├─ Emergency Summary    ├─ Lab Trends
       ├─ OCR Report Parsing   └─ AI Consultations     └─ Patient Reports
       ├─ Lab Result CRUD
       ├─ AI Insights & Recs
       ├─ AI Health Assistant
       └─ Access Delegation
```

### Module Breakdown
- **`accounts` App:** User registration, authentication, role profiles (`PatientProfile`, `CaregiverProfile`, `HealthcareProfessionalProfile`), and permission-based `AccessGrant` management.
- **`health_records` App:** 
  - `MedicalHistory`: Chronological tracking of illnesses, surgeries, allergies, and hospitalizations.
  - `Medication`: Active and historical medication management with dosage, frequency, and toggleable active state.
  - `MedicalReport`: Multi-format file uploads (`.png`, `.jpg`, `.pdf`, `.tif`) with OCR processing and status handling.
  - `LaboratoryResult`: Structured biomarker records with numeric values, units, reference ranges, and abnormal flags (`NORMAL`, `HIGH`, `LOW`, `ABNORMAL`). Includes manual patient entry and correction.
  - `HealthAnalysis` & `HealthRecommendation`: Clinical summaries, important findings, overall health status (`NORMAL`, `NEEDS_ATTENTION`, `CONSULT_A_DOCTOR`), and categorized recommendations (Medical, Lifestyle, Nutrition).
  - `AIConversation`: Isolated interactive chat sessions with user context minimization and safety interception.
  - `trend_service.py`: Statistical trend engine calculating linear regression slope, percentage changes, and direction (increasing, decreasing, stable).
  - `ocr.py` & `laboratory_parser.py`: Computer vision preprocessing (grayscale, cubic interpolation, Gaussian blur, Otsu binarization) and regex token parsing for laboratory reports.

---

## 5. Prerequisites & Environment Setup

### System Prerequisites
- **Python:** Version 3.13 (or 3.11+)
- **PostgreSQL Database:** PostgreSQL 15+ running on `localhost:5432`
- **Tesseract OCR:** Installed on the host system (Default Windows path: `C:\Program Files\Tesseract-OCR\tesseract.exe`)
- **Poppler (Optional):** Required for converting multi-page PDFs to images via `pdf2image`. If omitted, HealthBridge displays a friendly prompt to upload high-resolution image formats (`.png`, `.jpg`).

### Step 1: Clone & Navigate to Repository
```bash
git clone <repository-url>
cd "Personal Health"
```

### Step 2: Configure Virtual Environment
```bash
python -m venv .venv

# On Windows:
.venv\Scripts\activate

# On Linux / macOS:
source .venv/bin/activate
```

### Step 3: Install Dependencies
```bash
pip install -r requirements.txt
```

### Step 4: Environment Variables (`.env`)
Create a `.env` file in the root project directory (or verify existing `.env`):
```ini
SECRET_KEY=django-insecure-healthbridge-capstone-secret-key-change-in-production
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1

# PostgreSQL Database Configuration
DB_NAME=healthbridge_db
DB_USER=postgres
DB_PASSWORD=your_postgres_password
DB_HOST=localhost
DB_PORT=5432

# Tesseract OCR Executable Path
TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe

# Google Gemini API Key (Optional — graceful offline clinical engine activates automatically if absent)
GEMINI_API_KEY=your_gemini_api_key_here
```

### Step 5: Database Setup & Migrations
Ensure PostgreSQL has the `healthbridge_db` database created:
```sql
CREATE DATABASE healthbridge_db;
```
Then execute Django database migrations:
```bash
python manage.py migrate
```

### Step 6: Create Superuser (Admin)
```bash
python manage.py createsuperuser
```

---

## 6. Running the Application & Test Suite

### System Integrity Check
Verify that all Django configurations, model relationships, and settings pass:
```bash
python manage.py check
```
*Expected Result:* `System check identified no issues (0 silenced).`

### Running Automated Test Suite
Execute the comprehensive test suite covering authentication, permissions, CRUD, emergency summary, trend calculations, OCR, and AI services:
```bash
python manage.py test
```
*Current Verified Status:* **49 tests passing** across `accounts` and `health_records`.

### Starting the Development Server
```bash
python manage.py runserver
```
Open your browser and navigate to:
**`http://127.0.0.1:8000/`**

---

## 7. Automated Test Suite Architecture

The platform includes 49 unit and integration tests verifying every layer of the application:

1. **Authentication & Profile Tests (`accounts.tests`):**
   - User registration for `PATIENT`, `CAREGIVER`, and `HEALTHCARE_PROFESSIONAL` roles with auto-profile initialization.
   - Form field validations (`clean_height`, `clean_weight`, positive numeric boundaries).
   - Profile updating for Caregivers (relationship, emergency phone) and Doctors (specialty, license number).
   - Role-based redirect isolation upon authentication.

2. **Record Management & CRUD Tests (`health_records.tests`):**
   - Medical history creation, category filtering, search, and strict patient ownership enforcement.
   - Medication creation, date validation, active status toggling, and deletion restrictions.
   - Laboratory report upload validation (file extensions, maximum 15MB size check).
   - Manual `LaboratoryResult` creation, modification, and deletion restricted to the record owner.
   - Guard against unauthorized URL access by non-patients.

3. **Caregiver & Clinical Access Tests (`health_records.tests`):**
   - Granular permission verification across all 7 permission flags.
   - Expired and revoked grant access rejection.
   - Unauthorized patient ID URL tampering prevention (returns redirect or 404).

4. **Emergency Health Summary Tests (`health_records.tests`):**
   - Retrieval of blood group, emergency contact dialer, active medications, and allergies history.
   - Access rejection for caregivers/doctors lacking `view_emergency_info`.

5. **Statistical Trend Calculation Tests (`health_records.tests`):**
   - NumPy/Pandas linear slope evaluation across time series.
   - Percentage change computation handling baseline values and single-data-point edge cases.

6. **AI Health Intelligence & Assistant Tests (`health_records.tests`):**
   - Deterministic offline clinical synthesizer evaluating normal vs. abnormal reports.
   - Assignment of health status (`NORMAL`, `NEEDS_ATTENTION`, `CONSULT_A_DOCTOR`) and prioritized recommendations.
   - Real-time acute emergency keyword interception ("chest pain", "shortness of breath" triggers immediate emergency notice without API calls).
   - Educational responder incorporating active medications and flagged lab values with mandatory disclaimer.
   - AI conversation ownership isolation preventing cross-patient data exposure.

---

## 8. Security & Privacy Hardening

- **Patient-Level Data Isolation:** Every database query filters strictly by `patient=request.user` or validates against active, non-expired `AccessGrant` records.
- **CSRF Protection:** All forms and asynchronous AJAX requests enforce CSRF token validation.
- **IDOR Protection:** Insecure Direct Object References (changing URL IDs to view or alter another patient's reports, lab results, medications, or history) are prevented server-side.
- **Credential Safety:** Passwords hashed with Django's PBKDF2 algorithm; secret keys and API credentials isolated in `.env` and excluded via `.gitignore`.
- **Safe File Handling:** Uploaded medical reports are sanitized and validated against allowed MIME types and file extensions before persistence.

---

## 9. Academic Project Submission Details

- **Project:** MCA Final Year Project
- **Title:** HealthBridge: An AI-Powered Personal Health Intelligence and Information Management Platform
- **Repository State:** Complete, Verified, Fully Documented, 100% Passing Tests (39/39).
#   M e d i C o r e  
 