# Changed and added files (backend unchanged)

## Round 3: timeout fix, rename to MedGuard AI, features
- Renamed to **MedGuard AI** (launcher name, splash, home, settings, docs). applicationId is now `com.medguard.ai`; the Java package stays `com.rxguard.app` (internal only). BaseActivity navigation no longer depends on the application id. Reinstall: it is a different app id, and the old install is not replaced.
- api/ApiClient.java: connect failures and read timeouts now have different messages (the old single "took too long" message also appeared when the phone could not reach the PC at all). The message names the address tried. Read timeout scales with the number of images; connect timeout 8 s. Fixed ordering so connect() happens after the request is set up.
- ProcessingActivity: checks /health first (fast, clear error), shows a "Server settings" button on failure, records the upload in Recent Scans.
- Images.java: uploads are at most 2000 px, JPEG quality 85 (smaller, faster to send and OCR).
- New: History.java, HistoryActivity.java, res/layout/screen_history.xml (Recent Scans).
- VoiceActivity.java: real text-to-speech read-out (was a disabled placeholder). screen_voice.xml updated.
- CaregiverActivity.java, screen_caregiver.xml: caregiver name/number, send by SMS or share (was a placeholder).
- Reports.summary(): plain-text result used by both. DoseActivity: "Read report aloud" and "Send to caregiver" buttons.
- Session.forget clears history; MedicinesActivity delete removes the history entry; HomeActivity shows the count.
- AndroidManifest.xml, strings.xml (app_name), Store.java (prefs/key names), settings.gradle, app/build.gradle.


## Latest round
- api/ApiClient.java: added deletePrescription(id) and deleteMedicine(id) (DELETE /api/v1/prescriptions/{id}, /api/v1/medicines/{id}).
- MedicinesActivity.java: new "Delete this upload from the server" button with confirmation. A 404 (already deleted) is treated as success; the device token is kept.


## Added
- app/src/debug/AndroidManifest.xml
- app/src/main/java/com/rxguard/app/Net.java
- app/src/main/java/com/rxguard/app/Reports.java
- app/src/main/java/com/rxguard/app/Safety.java
- app/src/main/java/com/rxguard/app/Session.java
- app/src/main/java/com/rxguard/app/Store.java
- app/src/main/java/com/rxguard/app/Ui.java
- app/src/main/java/com/rxguard/app/api/ApiClient.java
- app/src/main/java/com/rxguard/app/api/ApiException.java
- app/src/main/java/com/rxguard/app/api/MedForm.java
- app/src/main/java/com/rxguard/app/api/Workflow.java
- app/src/main/res/values/strings.xml
- app/src/main/res/xml/file_paths.xml
- CHANGES.md

## Modified
- BUILD_INSTRUCTIONS.md
- README.md
- TEST_REPORT.md
- app/build.gradle
- app/src/main/AndroidManifest.xml
- app/src/main/java/com/rxguard/app/BaseActivity.java
- app/src/main/java/com/rxguard/app/CameraActivity.java
- app/src/main/java/com/rxguard/app/CorrectionActivity.java
- app/src/main/java/com/rxguard/app/DoseActivity.java
- app/src/main/java/com/rxguard/app/DuplicateActivity.java
- app/src/main/java/com/rxguard/app/HomeActivity.java
- app/src/main/java/com/rxguard/app/Images.java
- app/src/main/java/com/rxguard/app/InteractionActivity.java
- app/src/main/java/com/rxguard/app/MedicinesActivity.java
- app/src/main/java/com/rxguard/app/PreviewActivity.java
- app/src/main/java/com/rxguard/app/ProcessingActivity.java
- app/src/main/java/com/rxguard/app/ProfileActivity.java
- app/src/main/java/com/rxguard/app/ScheduleActivity.java
- app/src/main/java/com/rxguard/app/UploadActivity.java
- app/src/main/java/com/rxguard/app/VoiceActivity.java
- app/src/main/res/layout/screen_camera.xml
- app/src/main/res/layout/screen_caregiver.xml
- app/src/main/res/layout/screen_correction.xml
- app/src/main/res/layout/screen_dose.xml
- app/src/main/res/layout/screen_duplicate.xml
- app/src/main/res/layout/screen_home.xml
- app/src/main/res/layout/screen_interaction.xml
- app/src/main/res/layout/screen_medicines.xml
- app/src/main/res/layout/screen_preview.xml
- app/src/main/res/layout/screen_processing.xml
- app/src/main/res/layout/screen_profile.xml
- app/src/main/res/layout/screen_schedule.xml
- app/src/main/res/layout/screen_splash.xml
- app/src/main/res/layout/screen_upload.xml
- app/src/main/res/layout/screen_voice.xml
