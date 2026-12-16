package com.rxguard.app;

import android.net.Uri;
import android.os.Bundle;
import android.view.View;
import android.widget.TextView;

import com.rxguard.app.api.ApiClient;

import org.json.JSONObject;

import java.util.ArrayList;
import java.util.List;

/** Uploads the selected photos and waits for the server's OCR result. */
public class ProcessingActivity extends BaseActivity {

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        show(R.layout.screen_processing);
        findViewById(R.id.next).setOnClickListener(v -> {
            open("Medicines");
            finish();
        });
        findViewById(R.id.retry).setOnClickListener(v -> upload());
        findViewById(R.id.settings).setOnClickListener(v -> open("Profile"));
        upload();
    }

    private void status(String message, boolean working, boolean failed, boolean ready) {
        ((TextView) findViewById(R.id.status)).setText(message);
        findViewById(R.id.progress).setVisibility(working ? View.VISIBLE : View.GONE);
        findViewById(R.id.retry).setVisibility(failed ? View.VISIBLE : View.GONE);
        findViewById(R.id.settings).setVisibility(failed ? View.VISIBLE : View.GONE);
        findViewById(R.id.next).setEnabled(ready);
    }

    /** The server has them now: do not send them again with the next prescription or keep camera copies. */
    private void discardPhotos() {
        UploadActivity.photos.clear();
        java.io.File[] files = new java.io.File(getCacheDir(), "photos").listFiles();
        if (files != null) for (java.io.File file : files) file.delete();
    }

    private void upload() {
        List<Uri> photos = new ArrayList<>(UploadActivity.photos);
        if (photos.isEmpty()) {
            status("No photo selected. Go back and add one.", false, false, false);
            return;
        }
        status("Uploading and reading " + photos.size() + " image(s). This can take a minute.", true, false, false);
        int ticket = ++Session.generation;
        Net.<JSONObject>run(this, client -> {
            client.health(); // fails fast with a clear message if the server cannot be reached
            List<ApiClient.Upload> uploads = new ArrayList<>();
            for (int i = 0; i < photos.size(); i++)
                uploads.add(new ApiClient.Upload("prescription" + (i + 1) + ".jpg", "image/jpeg",
                        Images.jpeg(getApplicationContext(), photos.get(i))));
            return client.analyze(uploads);
        }, (data, error) -> {
            // ignore results that arrive after the user left or started another upload
            if (ticket != Session.generation || isFinishing() || isDestroyed()) return;
            if (error == null) {
                try {
                    Session.flow.load(data);
                    Session.persist(this);
                    History.add(getApplicationContext(), Session.flow.prescriptionIds, Session.flow.medicines.size());
                    discardPhotos();
                    int count = Session.flow.medicines.size();
                    status(count == 0 ? "No medicines were recognised. You can type them in on the next screen."
                            : "Found " + count + " medicine line(s). Review each one.", false, false, true);
                    return;
                } catch (org.json.JSONException e) {
                    error = "The server reply could not be understood.";
                }
            }
            status(error, false, true, false);
        });
    }
}
