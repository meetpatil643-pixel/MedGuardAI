package com.rxguard.app;

import android.os.Bundle;
import android.widget.LinearLayout;

import java.text.DateFormat;
import java.util.Date;
import java.util.List;

/** Earlier uploads from this phone. Tapping one reloads it from the server for review. */
public class HistoryActivity extends BaseActivity {
    private LinearLayout content;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        show(R.layout.screen_history);
        content = findViewById(R.id.content);
    }

    @Override protected void onResume() {
        super.onResume();
        Session.restore(this); // must run before the review state is replaced below
        render();
    }

    private void render() {
        content.removeAllViews();
        List<History.Entry> entries = History.list(this);
        if (entries.isEmpty()) Ui.body(Ui.card(content), "Nothing scanned yet. Upload a prescription to start.");
        for (History.Entry entry : entries) {
            LinearLayout card = Ui.card(content);
            Ui.title(card, DateFormat.getDateTimeInstance(DateFormat.MEDIUM, DateFormat.SHORT)
                    .format(new Date(entry.time)));
            Ui.body(card, entry.ids.size() + " image(s) · " + entry.count + " medicine line(s) read");
            Ui.body(card, "Tap to load it again from the server and review it.");
            card.setOnClickListener(v -> {
                if (Session.busy) return;
                Session.generation++;
                Session.flow.clear();
                Session.flow.prescriptionIds.addAll(entry.ids);
                Session.persist(this);
                open("Medicines");
            });
        }
        Ui.button(content, "Upload a new prescription", false, v -> open("Upload"));
    }
}
