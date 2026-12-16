package com.rxguard.app;

import android.content.ActivityNotFoundException;
import android.net.Uri;
import android.os.Bundle;
import android.widget.Toast;

import androidx.activity.result.ActivityResultLauncher;
import androidx.activity.result.contract.ActivityResultContracts;
import androidx.core.content.FileProvider;

import java.io.File;

/** Takes a photo with the phone's camera app, so no camera permission is needed. */
public class CameraActivity extends BaseActivity {
    private Uri target;
    private final ActivityResultLauncher<Uri> camera = registerForActivityResult(
            new ActivityResultContracts.TakePicture(), taken -> {
                if (taken && target != null) {
                    UploadActivity.photos.add(target);
                    open("Preview");
                    finish();
                }
            });

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        show(R.layout.screen_camera);
        if (state != null && state.getString("target") != null) target = Uri.parse(state.getString("target"));
        findViewById(R.id.capture).setOnClickListener(v -> {
            if (UploadActivity.photos.size() >= 4) {
                Toast.makeText(this, "4 photos already selected. Remove one first.", Toast.LENGTH_LONG).show();
                return;
            }
            File folder = new File(getCacheDir(), "photos");
            folder.mkdirs();
            target = FileProvider.getUriForFile(this, getPackageName() + ".files",
                    new File(folder, "rx_" + System.currentTimeMillis() + ".jpg"));
            try {
                camera.launch(target);
            } catch (ActivityNotFoundException e) {
                Toast.makeText(this, "No camera app found. Use the gallery instead.", Toast.LENGTH_LONG).show();
            }
        });
    }

    @Override protected void onSaveInstanceState(Bundle state) {
        super.onSaveInstanceState(state);
        if (target != null) state.putString("target", target.toString());
    }
}
