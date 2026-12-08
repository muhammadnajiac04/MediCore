# MediCore – Personal Health Intelligence Platform

<p align="center">
  <strong>A smarter way to organize, understand, and manage personal health information.</strong>
</p>

<p align="center">
  An intelligent healthcare management platform designed to centralize medical records, organize health information, monitor laboratory trends, and support informed health management.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.13-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/Django-Framework-092E20?style=for-the-badge&logo=django&logoColor=white" alt="Django">
  <img src="https://img.shields.io/badge/Database-PostgreSQL-4169E1?style=for-the-badge&logo=postgresql&logoColor=white" alt="PostgreSQL">
  <img src="https://img.shields.io/badge/Status-Academic%20Project-blue?style=for-the-badge" alt="Academic Project">
</p>

---

## Overview

**MediCore** is a web-based Personal Health Intelligence Platform developed to simplify the management of personal medical information.

Medical information is often scattered across laboratory reports, prescriptions, medical documents, and different healthcare providers. MediCore aims to bring this information together in one organized platform.

The system provides features for managing patient profiles, maintaining medical history, organizing medications, uploading medical reports, extracting report information using OCR, and monitoring laboratory results over time.

It also incorporates role-based access, emergency health summaries, and an AI-assisted health information interface.

The primary goal is to make personal health information more accessible, structured, and easier to understand.

## Key Features

### 🏥 Personal Health Management
- Patient registration and authentication.
- Personal health profile management.
- Centralized medical history.
- Medication information management.
- Organized access to health records.

### 📄 Medical Report Management
- Upload and manage medical documents.
- Store and access laboratory reports.
- OCR-based text extraction from supported medical documents.
- Report details and structured health information.
- Easier retrieval of previously uploaded reports.

### 📊 Laboratory Trend Analysis
- Organize laboratory test results.
- Track changes in recorded values.
- Compare historical laboratory measurements.
- Visualize health-related trends.
- Support better understanding of changes over time.

### 🤖 AI-Assisted Health Interface
- AI-powered health information interaction.
- Health-related analysis and recommendations.
- Context-oriented assistance through the platform.
- Designed to complement organized patient health information.

### 👥 Role-Based Access Management
- Patient account management.
- Caregiver dashboard.
- Healthcare professional dashboard.
- Access grant management.
- Permission-based access to relevant health information.

### 🚨 Emergency Health Summary
- Consolidated emergency-related health information.
- Easier access to important patient details.
- Designed to support quick information retrieval during emergencies.

---

## System Modules

| Module | Description |
|---|---|
| Authentication & Accounts | Registration, login, profiles, and account management |
| Patient Management | Personal details and medical history |
| Medical Reports | Document upload, storage, and report viewing |
| OCR Processing | Extraction of text from supported medical documents |
| Laboratory Management | Recording and organizing laboratory results |
| Trend Analysis | Monitoring changes in laboratory measurements |
| AI Assistant | AI-assisted health information interface |
| Caregiver Management | Caregiver access and dashboard |
| Professional Management | Healthcare professional access and dashboard |
| Emergency Summary | Consolidated emergency health information |

---

## System Architecture

MediCore follows a modular web application architecture using Django for backend processing and a relational database for persistent information storage.

```mermaid
flowchart TD
    A["Users"] --> B["Web Interface"]
    B --> C["Django Application"]

    C --> D["Authentication & Access Control"]
    C --> E["Patient & Medical Records"]
    C --> F["Report Management"]
    C --> G["Laboratory Trend Analysis"]
    C --> H["AI Assistant"]
    C --> I["Emergency Summary"]

    F --> J["OCR Processing"]
    J --> K["OpenCV & Tesseract"]

    E --> L["PostgreSQL Database"]
    G --> L
    D --> L
    H --> M["AI Service Integration"]
    I --> L
```

### Application Workflow

1. Users access the platform through the web interface.
2. Django handles requests, authentication, permissions, and business logic.
3. Medical reports are uploaded and processed through the report management module.
4. OCR components extract text from supported documents.
5. Laboratory information is organized for historical comparison and trend analysis.
6. The AI interface provides an additional layer of health information assistance.
7. Relevant information is stored and retrieved through the database.

---

## Technology Stack

| Category | Technologies |
|---|---|
| Backend | Python, Django |
| Frontend | HTML5, CSS3, JavaScript |
| Database | PostgreSQL |
| Image Processing | OpenCV |
| OCR | Tesseract OCR, Pytesseract |
| Data Processing | NumPy, Pandas |
| AI Integration | Gemini API integration |
| Development Environment | Python Virtual Environment |
| Version Control | Git, GitHub |

---

## Project Structure

```text
MediCore/
│
├── accounts/
│   ├── templates/
│   ├── forms.py
│   ├── models.py
│   ├── permissions.py
│   ├── urls.py
│   └── views.py
│
├── health_records/
│   ├── migrations/
│   ├── services/
│   │   ├── ai_service.py
│   │   └── trend_service.py
│   │
│   ├── templates/
│   │   └── health_records/
│   │
│   ├── forms.py
│   ├── models.py
│   ├── tests.py
│   ├── urls.py
│   └── views.py
│
├── healthbridge/
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
│
├── templates/
├── medical_reports/
├── media/                 # Local uploads; excluded from Git
│
├── manage.py
├── requirements.txt
├── README.md
├── PROJECT_SPEC.md
└── IMPLEMENTATION_AUDIT.md
```

---

## Installation and Setup

Follow these instructions to run MediCore locally.

### 1. Clone the Repository

```bash
git clone https://github.com/YOUR_USERNAME/MediCore.git
```

```bash
cd MediCore
```

Replace `YOUR_USERNAME` with your GitHub username.

### 2. Create a Virtual Environment

**Windows (PowerShell)**

```powershell
python -m venv .venv
```

Activate it:

```powershell
.\.venv\Scripts\Activate.ps1
```

**Linux / macOS**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
python -m pip install --upgrade pip
```

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create a local `.env` file in the project root.

Configure the environment variables required by your Django settings, including:

- Django secret key.
- Database connection settings.
- AI service API key, if AI integration is enabled.
- Debug and deployment settings.

Use placeholder values in documentation. Never commit real credentials or API keys.

### 5. Configure the Database

Configure PostgreSQL and the database connection according to the project's Django settings.

Then apply migrations:

```bash
python manage.py makemigrations
python manage.py migrate
```

### 6. Configure Tesseract OCR

MediCore uses Pytesseract as a Python interface to the Tesseract OCR engine.

Install the Tesseract OCR application separately and make sure its executable is accessible through your system PATH.

Verify the installation:

```bash
tesseract --version
```

Verify the Python package:

```bash
python -c "import pytesseract; print('Pytesseract is ready')"
```

### 7. Run the Development Server

```bash
python manage.py check
```

```bash
python manage.py runserver
```

Open your browser:

```text
http://127.0.0.1:8000/
```

---

## Testing

Run the Django test suite using:

```bash
python manage.py test
```

Check the project configuration:

```bash
python manage.py check
```

Testing should cover authentication, permissions, medical record management, report processing, and laboratory trend functionality.

---

## Security and Privacy

Healthcare information is sensitive. Security and privacy are important considerations in MediCore.

The project follows these development practices:

- Role-based access management.
- Authentication and permission checks.
- Environment-based
