package com.rxguard.app;

import android.content.Context;
import android.os.Handler;
import android.os.Looper;

import com.rxguard.app.api.ApiClient;
import com.rxguard.app.api.ApiException;

import org.json.JSONObject;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** Runs a call off the main thread and delivers the result back on it. */
final class Net {
    interface Call<T> { T run(ApiClient client) throws Exception; }
    interface Done<T> { void done(T result, String error); }

    private static final ExecutorService pool = Executors.newFixedThreadPool(3);
    private static final Handler main = new Handler(Looper.getMainLooper());

    static <T> void run(Context activity, Call<T> call, Done<T> done) {
        Context app = activity.getApplicationContext();
        pool.execute(() -> {
            try {
                T result = call.run(client(app));
                main.post(() -> done.done(result, null));
            } catch (ApiException e) {
                main.post(() -> {
                    String message = e.getMessage();
                    if (e.status == 401) {
                        Session.forget(app);
                        message = "The server no longer recognises this device. Please try again and re-upload "
                                + "your prescription. (" + e.getMessage() + ")";
                    }
                    done.done(null, message);
                });
            } catch (Exception e) {
                main.post(() -> done.done(null, "Something went wrong (" + e.getClass().getSimpleName() + ")"));
            }
        });
    }

    /** Registers this device on first use. */
    private static synchronized ApiClient client(Context app) throws Exception {
        String url = Store.baseUrl(app);
        String token = Store.token(app);
        if (token == null) {
            JSONObject registration = new ApiClient(url, null).register(Store.get(app, "signup_key"));
            token = registration.getString("token");
            Store.saveToken(app, token);
        }
        return new ApiClient(url, token);
    }
}
