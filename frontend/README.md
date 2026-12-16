# MedGuard AI (Android) + MediGuard (FastAPI)

Java Android app connected to the MediGuard backend. **Demonstration software, not a medical device. Do not use real patient data.**

## 1. Start the backend (on your PC)
Needs Python 3.11+ and Tesseract with English data (Hindi optional).

    cd backend
    python -m venv .venv
    .venv\Scripts\Activate.ps1          # Windows   (macOS/Linux: source .venv/bin/activate)
    pip install -r requirements.txt
    python -m uvicorn main:app --host 0.0.0.0 --port 8000

Check http://127.0.0.1:8000/health shows `"available": true` for OCR.
If your existing `.venv` was created on another machine, delete it and create it again.

## 2. Build the app
Android Studio: open this folder, sync (internet needed), Run. JDK 17, Android SDK 35, Android 8.0+.
Command line: `./gradlew assembleDebug` (Windows: `gradlew.bat assembleDebug`).

## 3. API configuration
* Emulator: nothing to do. Default is `http://10.0.2.2:8000/`.
* Physical phone: same Wi-Fi as the PC. Find the PC IPv4 (`ipconfig` / `ip addr`), then in the app open
  Patient Profile > Server address, enter `http://<that IP>:8000/`, tap Test connection.
  Allow Python/port 8000 through the PC firewall.
* The default can be changed in `app/src/main/res/values/strings.xml`.
* Plain HTTP is allowed in **debug builds only** (`app/src/debug/AndroidManifest.xml`). Release builds need HTTPS.
* If the server sets `MEDIGUARD_SIGNUP_KEY`, enter the same key in Patient Profile.

## Workflow
Upload (camera or 1-4 gallery images) > Preview > Use Photo > View extracted medicines >
tap each medicine: correct, then Save or Reject > Confirm & run safety check > Safety Report > Schedule.

## Screen to endpoint map
| Screen | Endpoint |
|---|---|
| Patient Profile (Test connection) | GET /health |
| First request on a device (automatic) | POST /api/v1/patients |
| Processing | POST /api/v1/prescriptions/analyze |
| Extracted Medicines (reload after restart) | GET /api/v1/prescriptions/{id} |
| Confirm medicine details (line crop) | GET /api/v1/prescriptions/{id}/crops/{line_id} |
| Extracted Medicines (confirm) | POST /api/v1/medicines/confirm, then POST /api/v1/safety/check |
| Safety Report, Duplicate, Interaction | result of POST /api/v1/safety/check |
| My Schedule | POST /api/v1/schedule/generate |
| Extracted Medicines (Delete this upload) | DELETE /api/v1/prescriptions/{id} |
| Recent Scans (open an earlier upload) | GET /api/v1/prescriptions/{id} |
| Voice read-out, Caregiver | none: uses the safety result already on the phone |
| Patient Profile (Delete my server data) | DELETE /api/v1/patients/me |

## Also on the phone (no server involved)
* **Recent Scans**: the app remembers the ids of your last 20 uploads and reloads one from the server when tapped (the backend has no list endpoint). Ids are forgotten if you change server or delete your server data.
* **Voice read-out**: reads the confirmed medicines and safety result with the phone's own text-to-speech (needs a TTS engine and voice data installed).
* **Caregiver**: stores a name and number on the phone and sends the latest safety result by SMS or any sharing app you pick.

## Not available
* Family profiles, image crop, weekly summary, dose reminders/tracking.
* Allergy and condition checks (backend does not assess them).
* No UI for: original image download, deleting a single confirmed medicine (`ApiClient.deleteMedicine` exists, tested, not wired to a screen), server vision mode (`use_vision` is not sent, so images are not forwarded to a third party).

## Troubleshooting: "Cannot reach the server" / "took too long"
* "Cannot reach the server at <address>": the phone never connected. Emulator: address must be `http://10.0.2.2:8000/`. Real phone: use the PC's Wi-Fi IP in Patient Profile > Server address, start the backend with `--host 0.0.0.0`, same Wi-Fi, firewall open for port 8000. Tap **Test connection** in Patient Profile.
* "The server was reached but did not finish within N seconds": the backend is running but OCR is slow. Use a clearer or smaller photo, or one image at a time; check the backend console.
* "OCR failed or timed out" comes from the backend (Tesseract limit of 40 s per image).

## Known limits
* A review in progress is kept in memory; if Android kills the app, review again.
* Start date is not sent to the schedule endpoint, so no start/end dates are shown.
