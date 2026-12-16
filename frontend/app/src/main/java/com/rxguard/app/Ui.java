package com.rxguard.app;

import android.content.Context;
import android.graphics.Typeface;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.TextView;

import com.google.android.material.button.MaterialButton;

/** Builds cards, text and buttons in the same style as the XML screens. */
final class Ui {
    static int dp(Context context, int value) {
        return Math.round(value * context.getResources().getDisplayMetrics().density);
    }

    private static LinearLayout.LayoutParams row(Context context, int width, int topMargin) {
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(width, -2);
        params.topMargin = dp(context, topMargin);
        return params;
    }

    static LinearLayout card(LinearLayout parent) {
        Context c = parent.getContext();
        LinearLayout card = new LinearLayout(c);
        card.setOrientation(LinearLayout.VERTICAL);
        card.setBackgroundResource(R.drawable.card);
        card.setElevation(dp(c, 3));
        card.setPadding(dp(c, 20), dp(c, 20), dp(c, 20), dp(c, 20));
        parent.addView(card, row(c, -1, 12));
        return card;
    }

    static TextView text(LinearLayout parent, String value, int sp, int color, boolean bold) {
        Context c = parent.getContext();
        TextView view = new TextView(c);
        view.setText(value);
        view.setTextSize(sp);
        view.setTextColor(c.getColor(color));
        if (bold) view.setTypeface(Typeface.DEFAULT_BOLD);
        parent.addView(view, row(c, -1, 4));
        return view;
    }

    static TextView title(LinearLayout parent, String value) {
        return text(parent, value, 17, R.color.ink, true);
    }

    static TextView body(LinearLayout parent, String value) {
        return text(parent, value, 14, R.color.slate, false);
    }

    /** level: "safe", "amber" or "red". */
    static TextView chip(LinearLayout parent, String value, String level) {
        Context c = parent.getContext();
        TextView view = new TextView(c);
        view.setText(value);
        view.setTextSize(12);
        view.setTypeface(Typeface.DEFAULT_BOLD);
        view.setTextColor(c.getColor(level.equals("red") ? R.color.red : level.equals("amber") ? R.color.amber : R.color.safe));
        view.setBackgroundResource(level.equals("red") ? R.drawable.chip_red
                : level.equals("amber") ? R.drawable.chip_amber : R.drawable.chip_safe);
        view.setPadding(dp(c, 12), dp(c, 5), dp(c, 12), dp(c, 5));
        parent.addView(view, row(c, -2, 6));
        return view;
    }

    static MaterialButton button(LinearLayout parent, String label, boolean outlined, View.OnClickListener click) {
        Context c = parent.getContext();
        MaterialButton button = outlined
                ? new MaterialButton(c, null, com.google.android.material.R.attr.materialButtonOutlinedStyle)
                : new MaterialButton(c);
        button.setText(label);
        button.setAllCaps(false);
        button.setMinHeight(dp(c, 56));
        button.setOnClickListener(click);
        parent.addView(button, row(c, -1, 12));
        return button;
    }
}
