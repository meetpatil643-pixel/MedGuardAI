package com.rxguard.app;

import android.widget.LinearLayout;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.List;

/** Turns server JSON into readable cards. Nothing here adds medical content of its own. */
final class Reports {
    static String words(String code) {
        String text = code.replace('_', ' ');
        return text.isEmpty() ? text : Character.toUpperCase(text.charAt(0)) + text.substring(1);
    }

    static String join(JSONArray array) {
        List<String> out = new ArrayList<>();
        for (int i = 0; array != null && i < array.length(); i++) out.add(words(array.optString(i)));
        return String.join(", ", out);
    }

    static String statusLabel(String status) {
        if (status.equals("needs_review")) return "Needs review";
        if (status.equals("incomplete")) return "Incomplete check";
        if (status.equals("no_supported_findings")) return "No supported findings (not a safety guarantee)";
        return words(status);
    }

    static String medicineDetails(JSONObject record) {
        List<String> ingredients = new ArrayList<>();
        JSONArray list = record.optJSONArray("active_ingredients");
        for (int i = 0; list != null && i < list.length(); i++) {
            JSONObject item = list.optJSONObject(i);
            ingredients.add(item.optString("name")
                    + (item.isNull("strength_mg") ? "" : " " + item.optString("strength_mg") + " mg"));
        }
        StringBuilder out = new StringBuilder("Ingredients: ")
                .append(ingredients.isEmpty() ? "unknown" : String.join(", ", ingredients));
        JSONObject source = record.optJSONObject("mapping_source");
        if (source != null) out.append("\nSource: ").append(source.optString("title"));
        JSONArray conflicts = record.optJSONArray("conflicts");
        for (int i = 0; conflicts != null && i < conflicts.length(); i++)
            out.append("\nConflict: ").append(conflicts.optString(i));
        return out.toString();
    }

    static void finding(LinearLayout parent, JSONObject finding) {
        LinearLayout card = Ui.card(parent);
        String type = finding.optString("finding_type");
        Ui.chip(card, words(type), type.equals("drug_interaction") || type.contains("above_reference") ? "red" : "amber");
        List<String> names = new ArrayList<>();
        JSONArray medicines = finding.optJSONArray("medicines_involved");
        for (int i = 0; medicines != null && i < medicines.length(); i++)
            names.add(medicines.optJSONObject(i).optString("brand_name"));
        Ui.title(card, String.join(", ", names));
        Ui.body(card, finding.optString("explanation"));
        Ui.body(card, "What to do: " + finding.optString("recommended_action"));
        Ui.body(card, "Severity: " + words(finding.optString("severity"))
                + (finding.optBoolean("requires_professional_review") ? " · Professional review required" : ""));
        // evidence_source is a source object, a list of them, or null
        JSONArray sources = finding.optJSONArray("evidence_source");
        if (sources == null) sources = new JSONArray().put(finding.optJSONObject("evidence_source"));
        for (int i = 0; i < sources.length(); i++) {
            JSONObject source = sources.optJSONObject(i);
            if (source != null) Ui.body(card, "Source: " + source.optString("title")
                    + (source.isNull("url") ? "" : "\n" + source.optString("url")));
        }
    }

    /** Plain-text version of the current result. Only server text is used; nothing is added except the reminder. */
    static String summary(com.rxguard.app.api.Workflow flow) {
        StringBuilder out = new StringBuilder();
        JSONArray medicines = flow.confirmed;
        List<String> names = new ArrayList<>();
        for (int i = 0; medicines != null && i < medicines.length(); i++)
            names.add(medicines.optJSONObject(i).optString("brand_name"));
        if (!names.isEmpty()) out.append("Confirmed medicines: ").append(String.join(", ", names)).append(".\n");
        JSONObject report = flow.safety;
        if (report == null) {
            if (out.length() > 0) out.append("The safety check has not been run yet.\n");
            return out.toString().trim();
        }
        out.append("Safety check result: ").append(statusLabel(report.optString("status"))).append(".\n");
        out.append(report.optBoolean("assessment_complete")
                ? "Everything in this limited dataset was assessed.\n" : "The assessment is incomplete.\n");
        for (JSONObject finding : findings(report)) {
            List<String> involved = new ArrayList<>();
            JSONArray list = finding.optJSONArray("medicines_involved");
            for (int i = 0; list != null && i < list.length(); i++)
                involved.add(list.optJSONObject(i).optString("brand_name"));
            out.append(words(finding.optString("finding_type"))).append(": ").append(String.join(", ", involved))
                    .append(". ").append(finding.optString("explanation")).append(" What to do: ")
                    .append(finding.optString("recommended_action")).append("\n");
        }
        out.append("This does not mean the medicines are safe. Ask a doctor or pharmacist.");
        return out.toString().trim();
    }

    static List<JSONObject> findings(JSONObject report, String... types) {
        List<JSONObject> out = new ArrayList<>();
        JSONArray all = report == null ? null : report.optJSONArray("findings");
        for (int i = 0; all != null && i < all.length(); i++) {
            JSONObject item = all.optJSONObject(i);
            for (String type : types) if (type.equals(item.optString("finding_type"))) out.add(item);
            if (types.length == 0) out.add(item);
        }
        return out;
    }
}
