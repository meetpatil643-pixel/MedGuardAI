package com.rxguard.app;

import android.graphics.BitmapFactory;
import android.os.Bundle;
import android.view.View;
import android.widget.ArrayAdapter;
import android.widget.CheckBox;
import android.widget.EditText;
import android.widget.ImageView;
import android.widget.RadioGroup;
import android.widget.Spinner;
import android.widget.TextView;

import com.rxguard.app.api.MedForm;

/** Correct one medicine against the prescription, then accept or reject it. */
public class CorrectionActivity extends BaseActivity {
    private static final int[] SLOT_IDS = {R.id.slot0, R.id.slot1, R.id.slot2, R.id.slot3};
    private MedForm form;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        show(R.layout.screen_correction);
        String item = getIntent().getStringExtra("item");
        int index = item == null ? -1 : Integer.parseInt(item);
        if (index < 0 || index >= Session.flow.medicines.size()) {
            finish();
            return;
        }
        form = Session.flow.medicines.get(index);
        ((TextView) findViewById(R.id.count)).setText("Medicine " + (index + 1) + " of " + Session.flow.medicines.size());
        ((TextView) findViewById(R.id.med_sub)).setText(form.draft == null ? "Added by hand"
                : "Read from image: “" + form.draft.optString("source_text") + "”");
        loadCrop();

        Spinner unit = findViewById(R.id.unit);
        unit.setAdapter(new ArrayAdapter<>(this, android.R.layout.simple_spinner_dropdown_item, MedForm.UNITS));
        if (state == null) { // after rotation Android restores what the user had typed
            set(R.id.brand, form.brand);
            set(R.id.ingredients, form.ingredients);
            set(R.id.strength, form.strength);
            set(R.id.dose, form.doseAmount);
            set(R.id.times, form.timesPerDay);
            set(R.id.days, form.durationDays);
            for (int i = 0; i < MedForm.UNITS.length; i++) if (MedForm.UNITS[i].equals(form.doseUnit)) unit.setSelection(i);
            for (int i = 0; i < 4; i++) ((CheckBox) findViewById(SLOT_IDS[i])).setChecked(form.timing[i]);
            ((CheckBox) findViewById(R.id.as_needed)).setChecked(form.asNeeded);
            ((RadioGroup) findViewById(R.id.food)).check(form.food.equals("before_food") ? R.id.food_before
                    : form.food.equals("after_food") ? R.id.food_after : R.id.food_none);
        }
        findViewById(R.id.save).setOnClickListener(v -> save());
        findViewById(R.id.reject).setOnClickListener(v -> {
            Session.flow.invalidate();
            if (form.draftId == null) Session.flow.medicines.remove(form);
            else form.state = MedForm.State.REJECTED;
            Session.persist(this);
            finish();
        });
    }

    private void set(int id, String value) {
        ((EditText) findViewById(id)).setText(value);
    }

    private String get(int id) {
        return ((EditText) findViewById(id)).getText().toString().trim();
    }

    private void save() {
        MedForm edited = new MedForm();
        edited.draftId = form.draftId;
        edited.prescriptionId = form.prescriptionId;
        edited.brand = get(R.id.brand);
        edited.ingredients = get(R.id.ingredients);
        edited.strength = get(R.id.strength);
        edited.doseAmount = get(R.id.dose);
        edited.doseUnit = (String) ((Spinner) findViewById(R.id.unit)).getSelectedItem();
        edited.timesPerDay = get(R.id.times);
        edited.durationDays = get(R.id.days);
        for (int i = 0; i < 4; i++) edited.timing[i] = ((CheckBox) findViewById(SLOT_IDS[i])).isChecked();
        edited.asNeeded = ((CheckBox) findViewById(R.id.as_needed)).isChecked();
        int food = ((RadioGroup) findViewById(R.id.food)).getCheckedRadioButtonId();
        edited.food = food == R.id.food_before ? "before_food" : food == R.id.food_after ? "after_food" : "";

        String problem = edited.problem();
        TextView error = findViewById(R.id.error);
        if (problem != null) {
            error.setText(problem);
            error.setVisibility(View.VISIBLE);
            return;
        }
        form.brand = edited.brand;
        form.ingredients = edited.ingredients;
        form.strength = edited.strength;
        form.doseAmount = edited.doseAmount;
        form.doseUnit = edited.doseUnit;
        form.timesPerDay = edited.timesPerDay;
        form.durationDays = edited.durationDays;
        System.arraycopy(edited.timing, 0, form.timing, 0, 4);
        form.asNeeded = edited.asNeeded;
        form.food = edited.food;
        form.state = MedForm.State.REVIEWED;
        Session.flow.invalidate();
        Session.persist(this);
        finish();
    }

    /** Shows the part of the photo this medicine was read from. */
    private void loadCrop() {
        if (form.draft == null || form.draft.isNull("crop_url")) return;
        String path = form.draft.optString("crop_url");
        Net.<byte[]>run(this, client -> client.download(path), (png, error) -> {
            if (png == null || isDestroyed()) return;
            ImageView crop = findViewById(R.id.crop);
            crop.setImageBitmap(BitmapFactory.decodeByteArray(png, 0, png.length));
            crop.setVisibility(View.VISIBLE);
        });
    }
}
