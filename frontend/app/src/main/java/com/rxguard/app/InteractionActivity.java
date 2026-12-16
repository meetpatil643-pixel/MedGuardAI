package com.rxguard.app;

import android.os.Bundle;
import android.widget.LinearLayout;

import org.json.JSONObject;

/** The interaction findings from the latest safety report. */
public class InteractionActivity extends BaseActivity {

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        show(R.layout.screen_interaction);
        LinearLayout content = findViewById(R.id.content);
        for (JSONObject finding : Reports.findings(Session.flow.safety, "drug_interaction"))
            Reports.finding(content, finding);
        if (content.getChildCount() == 0)
            Ui.body(Ui.card(content), Session.flow.safety == null ? "No safety report yet."
                    : "The latest report lists no interaction finding. This is not a safety guarantee.");
        Ui.button(content, "Full safety report", false, v -> open("Dose"));
    }
}
