# MediGuard — Backend

Demonstration software. **Not a medical device, not comprehensive, and no regulatory compliance is claimed.**

## 1. Project Overview

MediGuard is a prescription analysis and medicine safety demonstration backend.

### Architecture

```text
api/                 Routes, bearer-token authentication, schemas
services/            Upload handling, confirmation, scheduling
prescription_engine/ Tesseract OCR, rule parser, optional vision transcription
medicine_engine/     Exact-match medicine catalog
safety_engine/       Deterministic safety checks
database/            SQLite storage with encrypted records
data/                Medicine, interaction and dose-limit JSON data
```

Flow: Upload → OCR extraction → Human confirmation → Safety check → Schedule generation.

## 2. Technology and Integration Agreements

| Decision | Agreement |
|---|---|
| Backend port | 8000 |
| Data format | JSON |
| API communication | REST |
| Android language | Java |
| Backend language | Python |
| Image upload | Multipart/form-data |
| Response validation | Pydantic |
| Integration owner | Both |

## 3. Installation and Setup

Requirements: Python 3.11+ and Tesseract OCR with English language data. Hindi is optional.

Install Tesseract:
- Windows: UB Mannheim Tesseract build; add it to PATH.
- Ubuntu: `sudo apt install tesseract-ocr tesseract-ocr-hin`
- macOS: `brew install tesseract tesseract-lang`

Create environment:

```bash
cd backend
python -m venv .venv
```

Activate on Windows:

```powershell
.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Run server:

```bash
python -m uvicorn main:app --host 0.0.0.0 --port 8000
```

API documentation: http://127.0.0.1:8000/docs

## 4. Configuration

| Variable | Purpose | Default |
|---|---|---|
| `MEDIGUARD_DB` | Database file | `database/mediguard_v2.db` |
| `MEDIGUARD_KEY` | Fernet encryption key | Generated beside DB |
| `MEDIGUARD_SIGNUP_KEY` | Restricts patient registration | Open |
| `MEDIGUARD_VISION_API_KEY` | Enables optional Anthropic vision | Off |
| `MEDIGUARD_VISION_MODEL` | Vision model | `claude-sonnet-5-5` |

## 5. API Endpoints

Base path: `/api/v1`.

All endpoints except `/health` and `POST /patients` require bearer-token authentication.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Health and OCR status |
| POST | `/patients` | Create patient and issue token |
| DELETE | `/patients/me` | Delete patient account and data |
| POST | `/prescriptions/analyze` | Upload and analyze prescription |
| GET | `/prescriptions/{id}` | Retrieve extraction |
| GET | `/prescriptions/{id}/image` | Retrieve original image |
| GET | `/prescriptions/{id}/crops/{line_id}` | Retrieve OCR crop |
| DELETE | `/prescriptions/{id}` | Delete prescription data |
| POST | `/medicines/confirm` | Confirm or reject medicine drafts |
| DELETE | `/medicines/{id}` | Delete confirmed medicine |
| POST | `/safety/check` | Run medicine safety checks |
| POST | `/schedule/generate` | Generate medicine schedule |

Responses use the envelope:

```json
{
  "success": true,
  "data": {},
  "error": null
}
```

## 6. Android Integration Flow

1. Register using `POST /patients`. Store the returned token securely using Android encrypted storage.
2. Upload prescription images using multipart/form-data.
3. Display extracted medicines, uncertainty fields, OCR evidence and unparsed lines.
4. Allow the user to review and confirm or reject drafts.
5. Send confirmed medicine IDs to the safety endpoint.
6. Display safety findings, limitations and `not_assessed` information.
7. Generate and display the medication schedule.

Important: `needs_review`, `incomplete` and `no_supported_findings` do not mean that a prescription is safe.

## 7. OCR and Vision Limitations

Tesseract OCR is not reliable for handwriting.

The optional vision feature sends prescription images to Anthropic when enabled. Patient consent is required.

Vision transcription is passed through the same rule-based parser. Extracted fields remain uncertain until human confirmation.

The vision integration was tested using a mocked provider response, not a live API or real handwriting validation.

## 8. Security Limitations

- Bearer-token authentication and owner-scoped records.
- Encrypted SQLite records and images.
- No HTTPS built into the development server.
- No rate limiting, token expiry or token recovery.
- Automatic data retention is not implemented.
- The default encryption key is stored beside the database.
- Large uploads may temporarily use unencrypted files.

Do not use real patient data in this demonstration build.

## 9. Medicine Dataset

`data/*.json` contains a small demonstration dataset.

It is not comprehensive and has not been reviewed by a pharmacist. Sources have different verification levels, including manufacturer documents and retailer listings.

## 10. Testing

Install development dependencies:

```bash
pip install -r requirements-dev.txt
```

Run tests:

```bash
python -m pytest -q
```

Regenerate synthetic prescription images:

```bash
python tests/make_sample.py
```

Latest local test result: **42 passed**.

## 11. Known Limitations and Future Work

- Limited medicine and interaction dataset.
- No comprehensive severity grading.
- Allergy, pregnancy, kidney and liver checks are not implemented.
- Weekly and alternate-day schedules are unsupported.
- Liquid dose calculations are unsupported.
- Some ambiguous dose ranges remain unparsed.
- Android client integration and testing remain to be completed.

## 12. Upgrading from Earlier Version

The `/api/v1` API requires authentication. The older `mediguard.db` database is not read. Safety status may now be `incomplete`.