package com.rxguard.app;

import android.app.AlertDialog;
import android.os.Bundle;
import android.widget.LinearLayout;
import android.widget.Toast;

import com.rxguard.app.api.MedForm;
import com.rxguard.app.api.Workflow;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.List;

/** Extracted medicines: review each one, then confirm and run the safety check. */
public class MedicinesActivity extends BaseActivity {
    private final Workflow flow = Session.flow;
    private LinearLayout content;
    private String error;
    private boolean loading;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        show(R.layout.screen_medicines);
        content = findViewById(R.id.content);
    }

    @Override protected void onResume() {
        super.onResume();
        Session.restore(this);
        // drop a manual entry the user opened but never filled in
        flow.medicines.removeIf(m -> m.draftId == null && m.brand.isEmpty());
        if (flow.medicines.isEmpty() && !flow.prescriptionIds.isEmpty() && !loading) reload();
        else render();
    }

    /** After an app restart the drafts are fetched again from the server. */
    private void reload() {
        loading = true;
        render();
        List<String> ids = new ArrayList<>(flow.prescriptionIds);
        int ticket = Session.generation;
        Net.<List<JSONObject>>run(this, client -> {
            List<JSONObject> out = new ArrayList<>();
            for (String id : ids) out.add(client.prescription(id));
            return out;
        }, (records, failure) -> {
            loading = false;
            error = failure;
            if (ticket == Session.generation && records != null && flow.medicines.isEmpty()) {
                try {
                    List<String> confirmed = new ArrayList<>(flow.confirmedIds);
                    flow.clear();
                    for (JSONObject record : records) flow.add(record);
                    flow.confirmedIds.addAll(confirmed);
                    flow.warnings.add("Reloaded from the server. Review each medicine again, and re-add any you "
                            + "typed by hand earlier.");
                } catch (JSONException e) {
                    error = "The server reply could not be understood.";
                }
            }
            if (!isDestroyed()) render();
        });
    }

    private void render() {
        content.removeAllViews();
        if (error != null) Ui.chip(content, error, "red");
        if (loading) {
            Ui.body(content, "Loading your last upload…");
            return;
        }
        for (String warning : flow.warnings) Ui.chip(content, warning, "amber");
        if (flow.medicines.isEmpty()) {
            Ui.body(Ui.card(content), flow.prescriptionIds.isEmpty()
                    ? "No prescription yet. Upload one from the home screen."
                    : "No medicines were recognised. Add them by hand below.");
        }
        for (int i = 0; i < flow.medicines.size(); i++) card(i);

        if (!flow.unreadLines.isEmpty()) {
            LinearLayout card = Ui.card(content);
            Ui.title(card, "Lines that were NOT interpreted");
            Ui.body(card, "Compare with your prescription and add any missing medicine.");
            for (String line : flow.unreadLines) Ui.body(card, "• " + line);
        }
        if (flow.prescriptionIds.isEmpty()) {
            Ui.button(content, "Upload prescription", false, v -> open("Upload"));
            return;
        }
        Ui.button(content, "Add medicine by hand", true, v -> {
            if (Session.busy) return;
            flow.addManual();
            open("Correction", String.valueOf(flow.medicines.size() - 1));
        });
        if (!flow.prescriptionIds.isEmpty())
            Ui.button(content, "Delete this upload from the server", true, v -> askDelete());
        if (flow.medicines.isEmpty()) return;
        String label = Session.busy ? "Checking…" : flow.pending() > 0
                ? "Review " + flow.pending() + " more medicine(s)" : "Confirm & run safety check";
        Ui.button(content, label, false, v -> askConfirm()).setEnabled(!Session.busy && flow.pending() == 0);
    }

    private void card(int index) {
        MedForm m = flow.medicines.get(index);
        LinearLayout card = Ui.card(content);
        Ui.title(card, m.brand.isEmpty() ? "Unnamed medicine" : m.brand);
        if (m.state == MedForm.State.REVIEWED) Ui.chip(card, "Reviewed", "safe");
        else if (m.state == MedForm.State.REJECTED) Ui.chip(card, "Rejected (will not be checked)", "red");
        else Ui.chip(card, "Needs your review", "amber");

        StringBuilder details = new StringBuilder();
        details.append("Strength: ").append(orDash(m.strength));
        details.append("\nDose: ").append(m.doseAmount.isEmpty() ? "—" : m.doseAmount + " " + m.doseUnit);
        details.append("\nTimes per day: ").append(orDash(m.timesPerDay));
        List<String> slots = new ArrayList<>();
        for (int i = 0; i < 4; i++) if (m.timing[i]) slots.add(MedForm.SLOTS[i]);
        if (!slots.isEmpty()) details.append(" (").append(String.join(", ", slots)).append(')');
        if (m.asNeeded) details.append("\nOnly when needed");
        details.append("\nDuration: ").append(m.durationDays.isEmpty() ? "—" : m.durationDays + " days");
        if (!m.food.isEmpty()) details.append('\n').append(Reports.words(m.food));
        Ui.body(card, details.toString());

        if (m.draft != null) {
            Ui.body(card, "Read from image: “" + m.draft.optString("source_text") + "”");
            String unsure = Reports.join(m.draft.optJSONArray("uncertain_fields"));
            if (m.state == MedForm.State.PENDING && !unsure.isEmpty()) Ui.body(card, "Please check: " + unsure);
        }
        JSONObject record = confirmedFor(m);
        if (record != null) Ui.body(card, Reports.medicineDetails(record));
        card.setOnClickListener(v -> {
            if (!Session.busy) open("Correction", String.valueOf(index));
        });
        Ui.body(card, "Tap to " + (m.state == MedForm.State.PENDING ? "review" : "change"));
    }

    private JSONObject confirmedFor(MedForm m) {
        JSONArray records = flow.confirmed;
        for (int i = 0; records != null && i < records.length(); i++) {
            JSONObject record = records.optJSONObject(i);
            if (m.draftId != null ? m.draftId.equals(record.optString("draft_id"))
                    : m.brand.equalsIgnoreCase(record.optString("brand_name"))) return record;
        }
        return null;
    }

    private static String orDash(String value) {
        return value.isEmpty() ? "—" : value;
    }

    private void askConfirm() {
        new AlertDialog.Builder(this)
                .setTitle("Confirm these medicines?")
                .setMessage(flow.reviewed() + " to be checked, " + (flow.medicines.size() - flow.reviewed())
                        + " rejected. Confirm only if you compared them with the prescription and pack labels.")
                .setNegativeButton("Go back", null)
                .setPositiveButton("Confirm", (d, w) -> submit())
                .show();
    }

    private void submit() {
        error = null;
        try {
            Safety.run(this, () -> {
                open("Dose");
            }, failure -> {
                error = failure;
                if (!isDestroyed()) render();
            });
        } catch (JSONException | RuntimeException e) {
            error = e.getMessage();
        }
        if (Session.busy) render();
        else if (error != null) Toast.makeText(this, error, Toast.LENGTH_LONG).show();
    }

    private void askDelete() {
        if (Session.busy) return;
        new AlertDialog.Builder(this)
                .setTitle("Delete this upload?")
                .setMessage("The prescription image, its extracted medicines and any medicines confirmed from it "
                        + "will be removed from the server. This cannot be undone.")
                .setNegativeButton("Keep", null)
                .setPositiveButton("Delete", (d, w) -> deleteUpload())
                .show();
    }

    /** DELETE /prescriptions/{id} for every image of this upload. A 404 means it is already gone. */
    private void deleteUpload() {
        List<String> ids = new ArrayList<>(flow.prescriptionIds);
        Session.busy = true;
        error = null;
        render();
        Net.<Integer>run(this, client -> {
            int removed = 0;
            for (String id : ids) {
                try {
                    client.deletePrescription(id);
                    removed++;
                } catch (com.rxguard.app.api.ApiException e) {
                    if (e.status != 404) throw e;
                }
            }
            return removed;
        }, (removed, failure) -> {
            Session.busy = false;
            if (failure == null) {
                // keep the device's server account; only forget this upload
                History.remove(getApplicationContext(), ids);
                Session.generation++;
                flow.clear();
                Session.persist(getApplicationContext());
                Toast.makeText(getApplicationContext(), "Upload deleted from the server", Toast.LENGTH_LONG).show();
            } else {
                error = failure;
            }
            if (!isDestroyed()) render();
        });
    }
}
