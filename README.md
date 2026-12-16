# MedGuardAI
### AI-Powered Prescription Analysis and Medication Safety Support

MedGuardAI is an AI-assisted healthcare technology project designed to help users understand prescriptions and identify potential medication-related safety concerns.

The project combines an Android application with a Python-based backend to support prescription processing, medicine information retrieval, and medication safety checks.

---

## 1. Problem Statement

Prescriptions can be difficult for patients to understand. Handwritten or unclear medicine names, dosage instructions, and potential drug interactions can create medication-related risks.

Patients and caregivers may not always have an easy way to interpret prescription information or identify possible safety concerns.

## 2. Our Solution

MedGuardAI aims to make prescription information easier to understand through an integrated Android and backend system.

The system includes:

- Prescription image processing and OCR.
- Prescription text extraction and parsing.
- Medicine information lookup.
- Medication interaction and safety checks.
- An Android-based user interface.
- Backend APIs for processing and supporting application functionality.

The goal is to provide an additional layer of medication information and safety awareness.

## 3. Key Components

### Android Frontend
The Android application provides the user-facing interface.

- Built using Java and XML.
- Android Studio project.
- Communicates with backend services through APIs.

### Python Backend
The backend handles prescription processing and medication-related operations.

- FastAPI-based API layer.
- Prescription OCR and parsing.
- Medicine catalog and dosage-related data.
- Medication interaction checks.
- SQLite-based data storage.
- Backend test suite.

## 4. System Architecture

```text
        USER
          |
          v
   ANDROID APPLICATION
       (Java/XML)
          |
          v
      BACKEND API
        (FastAPI)
          |
     +----+-----+
     |          |
     v          v
 Prescription  Medicine
 Processing    Engine
     |          |
     v          v
 OCR & Parser  Safety Checks
     |          |
     +----+-----+
          |
          v
     DATABASE
       (SQLite)
          |
          v
   PROCESSED RESULTS
          |
          v
   ANDROID APPLICATION
```

## 5. Technology Stack

| Component | Technology |
|---|---|
| Android Frontend | Java, XML |
| Development IDE | Android Studio |
| Backend | Python |
| API Framework | FastAPI |
| OCR | Tesseract OCR |
| Database | SQLite |
| API Documentation | OpenAPI |
| Testing | Pytest |
| Version Control | Git and GitHub |

## 6. Project Structure

```text
MedGuardAI/
│
├── backend/
│   ├── api/
│   ├── data/
│   ├── database/
│   ├── medicine_engine/
│   ├── prescription_engine/
│   ├── safety_engine/
│   ├── services/
│   ├── tests/
│   ├── main.py
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   └── README.md
│
├── frontend/
│   ├── app/
│   ├── gradle/
│   ├── build.gradle
│   ├── settings.gradle
│   ├── gradlew
│   └── README.md
│
└── .gitignore
```

## 7. Installation and Setup

### Backend Setup

**Prerequisites**
- Python 3.10 or a compatible version.
- Tesseract OCR installed and configured.
- Git.

**Step 1: Clone the repository**

```bash
git clone https://github.com/meetpatil643-pixel/MedGuardAI.git
cd MedGuardAI
```

**Step 2: Create a virtual environment**

Windows:

```powershell
python -m venv venv
venv\Scripts\activate
```

**Step 3: Install dependencies**

```bash
pip install -r backend/requirements.txt
```

**Step 4: Start the backend**

```bash
cd backend
uvicorn main:app --reload
```

The API documentation is generally available at:

```text
http://127.0.0.1:8000/docs
```

### Android Frontend Setup

1. Open Android Studio.
2. Select **Open**.
3. Choose the `frontend` directory.
4. Allow Gradle synchronization to complete.
5. Configure the backend connection according to the project's build instructions.
6. Build and run the application on an emulator or Android device.

Refer to `frontend/BUILD_INSTRUCTIONS.md` for project-specific build instructions.

## 8. Potential Applications

- Helping users interpret prescription information.
- Supporting medication information lookup.
- Identifying potential medicine interaction concerns.
- Providing additional medication safety awareness.
- Supporting caregivers and healthcare technology workflows.

## 9. Limitations and Responsible Use

MedGuardAI is an educational and hackathon project. It is not a replacement for a qualified doctor or pharmacist.

- OCR accuracy may vary depending on handwriting and image quality.
- Extracted prescription information should be checked by a qualified professional.
- Medication safety results depend on the completeness and accuracy of the available medicine data.
- The system should not independently determine or change a patient's treatment.
- Clinical validation and broader real-world testing are required before healthcare deployment.

**Always consult a qualified healthcare professional before making medication decisions.**

## 10. Future Scope

Possible future improvements include:

- Improved multilingual prescription recognition.
- Better recognition of multiple medicines in one prescription.
- More robust dosage and instruction extraction.
- Expanded medicine and interaction databases.
- Improved user experience and accessibility.
- Further backend and Android integration.
- Clinical evaluation with appropriate professional oversight.

## 11. Repository

GitHub: https://github.com/meetpatil643-pixel/MedGuardAI

---

**MedGuardAI — Making Prescription Information Easier to Understand and Medication Safety More Accessible.**
