package com.rxguard.app;

import android.os.Bundle;
import android.widget.TextView;

public class HomeActivity extends BaseActivity {

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        show(R.layout.screen_home);
    }

    @Override protected void onResume() {
        super.onResume();
        Session.restore(this);
        int confirmed = Session.flow.confirmedIds.size();
        ((TextView) findViewById(R.id.home_schedule)).setText(confirmed == 0
                ? "Confirm a prescription to create one" : confirmed + " confirmed medicine(s)");
        ((TextView) findViewById(R.id.home_safety)).setText(Session.flow.safety != null
                ? Reports.statusLabel(Session.flow.safety.optString("status"))
                : confirmed == 0 ? "No safety check yet" : "Tap to run the check again");
        int found = Session.flow.medicines.size();
        ((TextView) findViewById(R.id.home_recent)).setText(found > 0 ? found + " medicine(s) in the current review"
                : History.list(this).isEmpty() ? "Nothing scanned yet"
                : History.list(this).size() + " earlier upload(s). Tap to open one");
    }
}
