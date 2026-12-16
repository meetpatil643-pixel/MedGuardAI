package com.rxguard.app;

import android.content.Context;

import com.rxguard.app.api.Workflow;

import org.json.JSONException;
import org.json.JSONObject;

/** Confirm (only if not already confirmed) and then run the safety check. */
final class Safety {
    interface Failed { void failed(String message); }

    static void run(BaseActivity activity, Runnable success, Failed failed) throws JSONException {
        if (Session.busy) return;
        Context app = activity.getApplicationContext();
        Workflow flow = Session.flow;
        int ticket = Session.generation;
        if (!flow.confirmedIds.isEmpty()) {
            check(activity, ticket, success, failed);
            return;
        }
        JSONObject confirm = flow.confirmRequest();
        Session.busy = true;
        Net.<JSONObject>run(activity, client -> client.confirm(confirm), (result, error) -> {
            Session.busy = false;
            if (ticket != Session.generation) return;
            try {
                if (error != null) {
                    failed.failed(error);
                    return;
                }
                flow.applyConfirm(result);
                Session.persist(app);
                if (flow.confirmedIds.isEmpty()) failed.failed("All medicines were rejected, so there is nothing to check.");
                else check(activity, ticket, success, failed);
            } catch (JSONException e) {
                failed.failed("The server reply could not be understood.");
            }
        });
    }

    private static void check(BaseActivity activity, int ticket, Runnable success, Failed failed) throws JSONException {
        Context app = activity.getApplicationContext();
        JSONObject request = Session.flow.safetyRequest(number(app, "age"), number(app, "weight"));
        Session.busy = true;
        Net.<JSONObject>run(activity, client -> client.safetyCheck(request), (report, error) -> {
            Session.busy = false;
            if (ticket != Session.generation) return;
            if (error != null) failed.failed(error);
            else {
                Session.flow.safety = report;
                if (!activity.isDestroyed()) success.run();
            }
        });
    }

    private static Double number(Context context, String key) {
        String value = Store.get(context, key);
        return value.isEmpty() ? null : Double.valueOf(value);
    }
}
