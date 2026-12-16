package com.rxguard.app.api;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.List;

/** State of the prescription currently being reviewed, and the request bodies built from it. */
public class Workflow {
    public final List<MedForm> medicines = new ArrayList<>();
    public final List<String> prescriptionIds = new ArrayList<>();
    public final List<String> confirmedIds = new ArrayList<>();
    public final List<String> warnings = new ArrayList<>();
    public final List<String> unreadLines = new ArrayList<>();
    public JSONArray confirmed; // records returned by /medicines/confirm
    public JSONObject safety;   // report returned by /safety/check

    public void clear() {
        medicines.clear();
        prescriptionIds.clear();
        warnings.clear();
        unreadLines.clear();
        invalidate();
    }

    /** Call after any edit: earlier confirmation and results no longer describe what is on screen. */
    public void invalidate() {
        confirmedIds.clear();
        confirmed = null;
        safety = null;
    }

    /** Accepts either a single Prescription or a Batch response. */
    public void load(JSONObject data) throws JSONException {
        clear();
        JSONArray list = data.optJSONArray("prescriptions");
        if (list == null) list = new JSONArray().put(data);
        for (int i = 0; i < list.length(); i++) add(list.getJSONObject(i));
    }

    public void add(JSONObject prescription) throws JSONException {
        String id = prescription.getString("prescription_id");
        prescriptionIds.add(id);
        JSONArray drafts = prescription.getJSONArray("medicines");
        for (int i = 0; i < drafts.length(); i++) medicines.add(MedForm.fromDraft(drafts.getJSONObject(i), id));
        JSONArray notes = prescription.getJSONArray("warnings");
        for (int i = 0; i < notes.length(); i++)
            if (!warnings.contains(notes.getString(i))) warnings.add(notes.getString(i));
        JSONArray unread = prescription.getJSONArray("unparsed_lines");
        for (int i = 0; i < unread.length(); i++) unreadLines.add(unread.getJSONObject(i).getString("text"));
    }

    public MedForm addManual() {
        MedForm form = new MedForm();
        form.prescriptionId = prescriptionIds.isEmpty() ? null : prescriptionIds.get(0);
        medicines.add(form);
        invalidate();
        return form;
    }

    public int pending() {
        int count = 0;
        for (MedForm form : medicines) if (form.state == MedForm.State.PENDING) count++;
        return count;
    }

    public int reviewed() {
        int count = 0;
        for (MedForm form : medicines) if (form.state == MedForm.State.REVIEWED) count++;
        return count;
    }

    /** ConfirmRequest. Only valid once the user has saved or rejected every medicine. */
    public JSONObject confirmRequest() throws JSONException {
        if (medicines.isEmpty() || pending() > 0) throw new IllegalStateException("Review every medicine first");
        JSONArray accepted = new JSONArray();
        JSONArray rejected = new JSONArray();
        for (MedForm form : medicines) {
            if (form.state == MedForm.State.REVIEWED) accepted.put(form.toRequest());
            else if (form.draftId != null) rejected.put(form.draftId);
        }
        return new JSONObject().put("confirmed", true).put("medicines", accepted).put("rejected_draft_ids", rejected);
    }

    public void applyConfirm(JSONObject result) throws JSONException {
        confirmed = result.getJSONArray("medicines");
        confirmedIds.clear();
        for (int i = 0; i < confirmed.length(); i++)
            confirmedIds.add(confirmed.getJSONObject(i).getString("medicine_id"));
    }

    private JSONArray references() throws JSONException {
        JSONArray out = new JSONArray();
        for (String id : confirmedIds) out.put(new JSONObject().put("medicine_id", id));
        return out;
    }

    /** SafetyRequest. Age and weight are optional; pass null when unknown. */
    public JSONObject safetyRequest(Double age, Double weightKg) throws JSONException {
        JSONObject patient = new JSONObject();
        if (age != null) patient.put("age_years", age.doubleValue());
        if (weightKg != null) patient.put("weight_kg", weightKg.doubleValue());
        return new JSONObject().put("medicines", references()).put("patient", patient)
                .put("prescription_ids", new JSONArray(prescriptionIds));
    }

    /** ScheduleRequest. No start_date: the app does not know when the course started. */
    public JSONObject scheduleRequest() throws JSONException {
        return new JSONObject().put("medicines", references());
    }
}
