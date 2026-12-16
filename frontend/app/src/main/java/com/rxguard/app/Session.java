package com.rxguard.app;

import android.content.Context;

import com.rxguard.app.api.Workflow;

/** In-memory review state. Only server record IDs are persisted; medical details are not. */
final class Session {
    static final Workflow flow = new Workflow();
    static boolean busy;       // a confirm/safety request is running
    static int generation;     // bumps whenever the current prescription is replaced
    private static boolean restored;

    static void restore(Context context) {
        if (restored) return;
        restored = true;
        flow.prescriptionIds.addAll(Store.list(context, "prescription_ids"));
        flow.confirmedIds.addAll(Store.list(context, "confirmed_ids"));
    }

    static void persist(Context context) {
        Store.put(context, "prescription_ids", String.join(",", flow.prescriptionIds));
        Store.put(context, "confirmed_ids", String.join(",", flow.confirmedIds));
    }

    /** Forget the server account (token and every record ID that belongs to it). */
    static void reset(Context context) {
        generation++; // results of requests still in flight are no longer wanted
        forget(context);
    }

    /** Same, but lets the request that hit the error still report it. */
    static void forget(Context context) {
        flow.clear();
        History.clear(context); // the ids belonged to the account that is being forgotten
        Store.put(context, "token", "");
        persist(context);
    }
}
