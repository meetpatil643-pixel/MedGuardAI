package com.rxguard.app;

import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.widget.EditText;
import android.widget.Toast;

/**
 * Lets the patient send the current safety result to a caregiver. The caregiver's name and number stay on this
 * phone; the text goes through whichever messaging app the patient picks. The server is not involved.
 */
public class CaregiverActivity extends BaseActivity {

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        show(R.layout.screen_caregiver);
        Session.restore(this);
        if (state == null) {
            ((EditText) findViewById(R.id.cg_name)).setText(Store.get(this, "cg_name"));
            ((EditText) findViewById(R.id.cg_phone)).setText(Store.get(this, "cg_phone"));
        }
        findViewById(R.id.cg_save).setOnClickListener(v -> {
            save();
            Toast.makeText(this, "Saved on this phone", Toast.LENGTH_SHORT).show();
        });
        findViewById(R.id.cg_sms).setOnClickListener(v -> sms());
        findViewById(R.id.cg_share).setOnClickListener(v -> share());
    }

    private String field(int id) {
        return ((EditText) findViewById(id)).getText().toString().trim();
    }

    private void save() {
        Store.put(this, "cg_name", field(R.id.cg_name));
        Store.put(this, "cg_phone", field(R.id.cg_phone));
    }

    /** null (with a message shown) when there is nothing to send. */
    private String message() {
        String summary = Reports.summary(Session.flow);
        if (summary.isEmpty()) {
            Toast.makeText(this, "Nothing to send yet. Run the safety check first.", Toast.LENGTH_LONG).show();
            return null;
        }
        return "MedGuard AI report (demonstration software, not medical advice)\n" + summary;
    }

    private void sms() {
        save();
        String phone = field(R.id.cg_phone);
        if (phone.isEmpty()) {
            Toast.makeText(this, "Enter the caregiver's phone number first", Toast.LENGTH_LONG).show();
            return;
        }
        String message = message();
        if (message == null) return;
        Intent intent = new Intent(Intent.ACTION_SENDTO, Uri.parse("smsto:" + Uri.encode(phone)));
        intent.putExtra("sms_body", message);
        launch(intent);
    }

    private void share() {
        save();
        String message = message();
        if (message == null) return;
        Intent intent = new Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, message);
        launch(Intent.createChooser(intent, "Share report"));
    }

    private void launch(Intent intent) {
        try {
            startActivity(intent);
        } catch (ActivityNotFoundException e) {
            Toast.makeText(this, "No app on this phone can send this", Toast.LENGTH_LONG).show();
        }
    }
}
