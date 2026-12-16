# Test report

## Ran and passed
* Backend test suite: 41 of 42 passed (Linux, Python 3.12, Tesseract 5.3.4).
  Failure: `test_analyze_real_ocr` expects "Zygorin 10"; this Tesseract reads "Zyqorin 10". Backend not modified.
* 32 of 32 end-to-end checks: the app's own `api/` classes (ApiClient, Workflow, MedForm) against a live
  uvicorn server, using Android's org.json on a desktop JVM. Covered health, registration, single and two-image
  upload with real OCR, crop download, corrections, confirm, safety, schedule, reload, account delete, and errors
  401/404/413/415/422/server down/bad address. A separate check covered the signup key.
* All Java compiles against the API 35 android.jar, with **hand-written stubs for AndroidX and Material**.
* Resources link with aapt against API 23 (verification copy with Material styles and three newer
  attributes removed). All XML parses; view ids and navigation targets resolve.

## Re-run in this session (Linux, JDK 21, Python 3.12, Tesseract 5.3.4)
* Live backend + the app's own `api/` classes (ApiClient, Workflow, MedForm) with org.json 20240303: 12 of 12 passed.
  health, register, single-image upload with real OCR (3 medicines read from a generated test image),
  confirm, safety check, schedule, deleteMedicine, repeat delete (404), deletePrescription, get-after-delete (404),
  safety on deleted medicines (404), bad token (401).
* Backend suite re-run: 41 of 42 passed (same known OCR spelling failure). A first run showed one extra failure while my test server shared its data folder; it passed on re-run.
* New `MedicinesActivity` code parses (javac reports only missing-Android-symbol errors). It was NOT compiled against the Android SDK.

## Round 3 (this session)
* **Compiled:** every Java file in the app compiles with javac against the real Android API 33 `android.jar`, with small stubs only for AppCompatActivity, MaterialButton, FileProvider, the AndroidX activity-result classes and a generated `R` class. This is a compile check, not a Gradle build.
* **Live backend, app's own api/ classes (14 of 14 + 12 of 12 passed):** single 1800 px photo OCR (20 lines read), two-image batch upload (2 prescription ids), confirm, safety check, `Reports.summary` text, History add/remove/cap/damaged-data handling, reload by id, delete medicine/prescription, 404s, 401.
* **Network failures:** connection refused gives "Cannot reach the server at <address>…" with the emulator/phone hint; a server that accepts the connection but never answers gives "The server was reached but did not finish within 60 seconds…". A bug I introduced (connect() called too early, "Already connected") was caught by this test and fixed before delivery.
* **Not demonstrated:** an 8-second connect timeout to a silent address (the sandbox rejects unroutable addresses immediately), and anything that needs Android itself: voice output, SMS/share sheets, history screen, rename on the launcher, rotation, camera.
* OCR speed on the backend here: 1–3 s per image up to 4000×3000 px (1 CPU, English only). On your PC, Windows Tesseract with Hindi data installed can be much slower.

## NOT run
* Gradle build / APK: Google Maven and Gradle servers were unreachable. **The app has not been built.**
* Nothing has run on an emulator or phone: UI, navigation, camera, gallery, image re-encoding,
  token encryption (Android Keystore) and cleartext configuration are untested.

## Check on a device
1. Sync and build. 2. Profile > Test connection. 3. Gallery upload of a backend sample image.
4. Camera capture. 5. Correct, reject and add a medicine; confirm. 6. Safety report and schedule.
7. Stop the server and try an upload (error + Try again). 8. Rotate on each screen; restart the app.
