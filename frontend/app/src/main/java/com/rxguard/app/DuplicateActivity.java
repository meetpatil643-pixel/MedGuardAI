package com.rxguard.app;

import android.os.Bundle;
import android.widget.LinearLayout;

import org.json.JSONObject;

/** The duplicate ingredient findings from the latest safety report. */
public class DuplicateActivity extends BaseActivity {

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        show(R.layout.screen_duplicate);
        LinearLayout content = findViewById(R.id.content);
        for (JSONObject finding : Reports.findings(Session.flow.safety, "duplicate_ingredient", "repeated_unverified_brand"))
            Reports.finding(content, finding);
        if (content.getChildCount() == 0)
            Ui.body(Ui.card(content), Session.flow.safety == null ? "No safety report yet."
                    : "The latest report lists no duplicate ingredient finding. This is not a safety guarantee.");
        Ui.button(content, "Full safety report", false, v -> open("Dose"));
    }
}
