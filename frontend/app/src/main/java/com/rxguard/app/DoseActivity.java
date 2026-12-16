package com.rxguard.app;

import android.os.Bundle;
import android.widget.LinearLayout;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/** The full safety report: status, every warning, daily amounts and what was not assessed. */
public class DoseActivity extends BaseActivity {
    private LinearLayout content;
    private String error;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        show(R.layout.screen_dose);
        content = findViewById(R.id.content);
    }

    @Override protected void onResume() {
        super.onResume();
        Session.restore(this);
        render();
    }

    private void rerun() {
        error = null;
        try {
            Safety.run(this, this::render, failure -> {
                error = failure;
                if (!isDestroyed()) render();
            });
        } catch (JSONException | RuntimeException e) {
            error = e.getMessage();
        }
        render();
    }

    private void render() {
        content.removeAllViews();
        if (error != null) Ui.chip(content, error, "red");
        JSONObject report = Session.flow.safety;
        if (report == null) {
            boolean canRun = !Session.flow.confirmedIds.isEmpty();
            Ui.body(Ui.card(content), Session.busy ? "Running the safety check…" : canRun
                    ? "No report on screen. Run the check for your confirmed medicines."
                    : "No safety check yet. Upload a prescription and confirm its medicines first.");
            if (canRun) Ui.button(content, "Run safety check", false, v -> rerun()).setEnabled(!Session.busy);
            else Ui.button(content, "Go to medicines", false, v -> open("Medicines"));
            return;
        }
        String status = report.optString("status");
        LinearLayout summary = Ui.card(content);
        Ui.title(summary, Session.flow.confirmedIds.size() + " medicine(s) checked");
        Ui.chip(summary, Reports.statusLabel(status), status.equals("needs_review") ? "red" : "amber");
        Ui.body(summary, report.optBoolean("assessment_complete")
                ? "Everything in this limited dataset was assessed."
                : "The assessment is INCOMPLETE. See 'Not assessed' below.");
        Ui.body(summary, "This does not mean your medicines are safe. Ask a doctor or pharmacist.");

        for (JSONObject finding : Reports.findings(report)) Reports.finding(content, finding);

        section("Not assessed", report.optJSONArray("not_assessed"));

        JSONArray exposure = report.optJSONArray("daily_exposure");
        for (int i = 0; exposure != null && i < exposure.length(); i++) {
            JSONObject row = exposure.optJSONObject(i);
            LinearLayout card = Ui.card(content);
            Ui.title(card, Reports.words(row.optString("ingredient")));
            Ui.body(card, row.isNull("total_mg_per_day")
                    ? "Daily total incomplete. Known part: " + row.optString("known_subtotal_mg_per_day") + " mg"
                    : row.optString("total_mg_per_day") + " mg per day");
            Ui.body(card, "Limit check: " + Reports.words(row.optString("limit_check")));
        }
        section("Limitations", report.optJSONArray("limitations"));

        if (!Reports.findings(report, "duplicate_ingredient", "repeated_unverified_brand").isEmpty())
            Ui.button(content, "Duplicate ingredient details", true, v -> open("Duplicate"));
        if (!Reports.findings(report, "drug_interaction").isEmpty())
            Ui.button(content, "Interaction details", true, v -> open("Interaction"));
        Ui.button(content, "Add to My Schedule", false, v -> open("Schedule"));
        Ui.button(content, "Read report aloud", true, v -> open("Voice"));
        Ui.button(content, "Send to caregiver", true, v -> open("Caregiver"));
    }

    private void section(String title, JSONArray lines) {
        if (lines == null || lines.length() == 0) return;
        LinearLayout card = Ui.card(content);
        Ui.title(card, title);
        for (int i = 0; i < lines.length(); i++) Ui.body(card, "• " + lines.optString(i));
    }
}
