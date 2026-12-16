package com.rxguard.app.api;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/** One medicine under review. Text fields hold what the user sees; toRequest() builds ConfirmMedicine. */
public class MedForm {
    public enum State { PENDING, REVIEWED, REJECTED }

    public static final String[] SLOTS = {"morning", "afternoon", "evening", "night"};
    public static final String[] UNITS = {"tablet", "capsule", "mg", "g", "mcg", "ml"};

    /** The extracted draft as received; null for a medicine typed in by the user. */
    public JSONObject draft;
    public String draftId, prescriptionId;
    public State state = State.PENDING;

    public String brand = "", ingredients = "", strength = "", doseAmount = "", doseUnit = "tablet";
    public String timesPerDay = "", durationDays = "", food = "";
    public final boolean[] timing = new boolean[4];
    public boolean asNeeded;

    public static MedForm fromDraft(JSONObject draft, String prescriptionId) throws JSONException {
        MedForm form = new MedForm();
        form.draft = draft;
        form.draftId = draft.getString("draft_id");
        form.prescriptionId = prescriptionId;
        form.brand = text(draft, "brand_name");
        form.strength = text(draft, "strength");
        form.food = text(draft, "food_instruction");
        JSONObject dose = draft.optJSONObject("prescribed_dose");
        if (dose != null) {
            form.doseAmount = number(dose.getDouble("amount"));
            form.doseUnit = dose.getString("unit");
        }
        JSONObject frequency = draft.optJSONObject("frequency");
        if (frequency != null) {
            form.timesPerDay = text(frequency, "times_per_day");
            form.asNeeded = frequency.optBoolean("as_needed");
            JSONArray slots = frequency.optJSONArray("timing");
            for (int i = 0; slots != null && i < slots.length(); i++)
                for (int s = 0; s < SLOTS.length; s++) if (SLOTS[s].equals(slots.getString(i))) form.timing[s] = true;
        }
        JSONObject duration = draft.optJSONObject("duration");
        if (duration != null) form.durationDays = text(duration, "days");
        return form;
    }

    static String text(JSONObject json, String key) {
        return json.isNull(key) ? "" : json.optString(key);
    }

    public static String number(double value) {
        return value == Math.rint(value) ? String.valueOf((long) value) : String.valueOf(value);
    }

    /** The first problem with the entered values, or null. Mirrors api/schemas.py. */
    public String problem() {
        try {
            toRequest();
            return null;
        } catch (IllegalArgumentException e) {
            return e.getMessage();
        } catch (JSONException e) {
            return "These values cannot be sent";
        }
    }

    public JSONObject toRequest() throws JSONException {
        JSONObject out = new JSONObject();
        out.put("brand_name", length(brand, 2, 100, "Medicine name"));
        List<JSONObject> list = new ArrayList<>();
        // "name" or "name: mg", separated by new lines or commas
        for (String part : ingredients.split("[\\n,]")) {
            if (part.trim().isEmpty()) continue;
            String[] pair = part.split(":", 2);
            JSONObject ingredient = new JSONObject().put("name", length(pair[0], 2, 80, "Ingredient name"));
            if (pair.length == 2 && !pair[1].trim().isEmpty())
                ingredient.put("strength_mg", decimal(pair[1].toLowerCase(Locale.ROOT).replace("mg", ""), 10000,
                        "Ingredient strength (mg)"));
            list.add(ingredient);
        }
        if (list.size() > 10) throw new IllegalArgumentException("At most 10 ingredients");
        out.put("active_ingredients", new JSONArray(list));
        if (!strength.trim().isEmpty()) out.put("strength", length(strength, 1, 50, "Strength"));
        if (!doseAmount.trim().isEmpty())
            out.put("prescribed_dose", new JSONObject()
                    .put("amount", decimal(doseAmount, 10000, "Dose amount")).put("unit", doseUnit));

        JSONArray slots = new JSONArray();
        for (int i = 0; i < SLOTS.length; i++) if (timing[i]) slots.put(SLOTS[i]);
        boolean hasTimes = !timesPerDay.trim().isEmpty();
        if (hasTimes || asNeeded || slots.length() > 0) {
            if (!hasTimes && !asNeeded)
                throw new IllegalArgumentException("Enter times per day, or tick 'Only when needed'");
            JSONObject frequency = new JSONObject().put("as_needed", asNeeded).put("timing", slots);
            int times = hasTimes ? whole(timesPerDay, 24, "Times per day") : 0;
            if (hasTimes) frequency.put("times_per_day", times);
            if (slots.length() > 0 && slots.length() != times)
                throw new IllegalArgumentException("Ticked times of day must match 'times per day'");
            out.put("frequency", frequency);
        }
        if (!durationDays.trim().isEmpty())
            out.put("duration", new JSONObject().put("days", whole(durationDays, 3650, "Duration in days")));
        if (!food.isEmpty()) out.put("food_instruction", food);
        if (prescriptionId != null) out.put("prescription_id", prescriptionId);
        if (draftId != null) out.put("draft_id", draftId);
        return out;
    }

    private static String length(String value, int min, int max, String label) {
        String v = value.trim();
        if (v.length() < min || v.length() > max)
            throw new IllegalArgumentException(label + " must be " + min + " to " + max + " characters");
        return v;
    }

    private static double decimal(String value, double max, String label) {
        try {
            double number = Double.parseDouble(value.trim());
            if (number > 0 && number <= max) return number;
        } catch (NumberFormatException ignored) {
            // falls through to the message below
        }
        throw new IllegalArgumentException(label + " must be a number above 0 and at most " + number(max));
    }

    private static int whole(String value, int max, String label) {
        try {
            int number = Integer.parseInt(value.trim());
            if (number >= 1 && number <= max) return number;
        } catch (NumberFormatException ignored) {
            // falls through to the message below
        }
        throw new IllegalArgumentException(label + " must be a whole number from 1 to " + max);
    }
}
