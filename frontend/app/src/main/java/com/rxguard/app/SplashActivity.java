package com.rxguard.app;

import android.os.Bundle;
import android.os.*;

public class SplashActivity extends BaseActivity {
    private final Handler handler = new Handler(Looper.getMainLooper());
    private final Runnable next = () -> { open("Home"); finish(); };
    @Override protected void onStart() { super.onStart(); handler.postDelayed(next, 1500); }
    @Override protected void onStop() { handler.removeCallbacks(next); super.onStop(); }
    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        show(R.layout.screen_splash);
        
    }
}
