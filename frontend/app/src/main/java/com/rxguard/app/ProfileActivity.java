package com.rxguard.app;

import android.app.AlertDialog;
import android.os.Bundle;
import android.widget.EditText;
import android.widget.TextView;
import android.widget.Toast;

import com.rxguard.app.api.ApiClient;

import org.json.JSONObject;

/** Age and weight for dose checks, and the server connection. Stored on this phone only. */
public class ProfileActivity extends BaseActivity {

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        show(R.layout.screen_profile);
        if (state == null) {
            set(R.id.age, Store.get(this, "age"));
            set(R.id.weight, Store.get(this, "weight"));
            set(R.id.url, Store.baseUrl(this));
            set(R.id.signup_key, Store.get(this, "signup_key"));
        }
        findViewById(R.id.save).setOnClickListener(v -> {
            if (save()) toast("Saved on this phone");
        });
        findViewById(R.id.test).setOnClickListener(v -> test());
        findViewById(R.id.delete).setOnClickListener(v -> new AlertDialog.Builder(this)
                .setTitle("Delete server data?")
                .setMessage("Removes your uploads, medicines and account from the server.")
                .setNegativeButton("Cancel", null)
                .setPositiveButton("Delete", (d, w) -> delete())
                .show());
    }

    private void set(int id, String value) {
        ((EditText) findViewById(id)).setText(value);
    }

    private String get(int id) {
        return ((EditText) findViewById(id)).getText().toString().trim();
    }

    private void toast(String message) {
        Toast.makeText(this, message, Toast.LENGTH_LONG).show();
    }

    /** Blank is allowed: age and weight are optional. */
    private static boolean valid(String value, double min, double max) {
        if (value.isEmpty()) return true;
        try {
            double number = Double.parseDouble(value);
            return number >= min && number <= max;
        } catch (NumberFormatException e) {
            return false;
        }
    }

    private boolean save() {
        String age = get(R.id.age), weight = get(R.id.weight), url = get(R.id.url);
        if (!valid(age, 0, 130) || !valid(weight, 0.1, 500)) {
            toast("Age must be 0–130 and weight 0.1–500 kg (or leave blank)");
            return false;
        }
        if (!url.startsWith("http://") && !url.startsWith("https://")) {
            toast("Server address must start with http:// or https://");
            return false;
        }
        if (!url.endsWith("/")) url += "/";
        // a token belongs to one server
        if (!url.equals(Store.baseUrl(this))) Session.reset(this);
        if (!age.equals(Store.get(this, "age")) || !weight.equals(Store.get(this, "weight"))) Session.flow.safety = null;
        Store.put(this, "age", age);
        Store.put(this, "weight", weight);
        Store.put(this, "base_url", url);
        Store.put(this, "signup_key", get(R.id.signup_key));
        return true;
    }

    private void test() {
        if (!save()) return;
        TextView result = findViewById(R.id.result);
        result.setText("Connecting…");
        // the health check needs no account, so it does not go through Net's registration
        String url = Store.baseUrl(this);
        new Thread(() -> {
            String message;
            try {
                JSONObject ocr = new ApiClient(url, null).health().getJSONObject("ocr");
                message = "Connected. OCR " + (ocr.getBoolean("available")
                        ? "available: " + Reports.join(ocr.getJSONArray("languages")) : "is NOT installed on the server");
            } catch (Exception e) {
                message = e.getMessage();
            }
            String shown = message;
            runOnUiThread(() -> result.setText(shown));
        }).start();
    }

    private void delete() {
        if (Store.token(this) == null) {
            Session.reset(this);
            toast("This phone has no server account");
            return;
        }
        Net.<Boolean>run(this, client -> {
            client.deleteAccount();
            return true;
        }, (done, error) -> {
            if (error == null) Session.reset(getApplicationContext());
            toast(error == null ? "Server data deleted" : error);
        });
    }
}
