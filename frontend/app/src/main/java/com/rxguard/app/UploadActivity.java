package com.rxguard.app;

import android.os.Bundle;
import android.net.Uri;
import android.widget.*;
import androidx.activity.result.*;
import androidx.activity.result.contract.ActivityResultContracts;
import java.util.*;

public class UploadActivity extends BaseActivity {
    static final List<Uri> photos = new ArrayList<>();
    private final ActivityResultLauncher<PickVisualMediaRequest> picker = registerForActivityResult(
            new ActivityResultContracts.PickMultipleVisualMedia(4), uris -> {
                for (Uri u : uris) if (photos.size() < 4 && !photos.contains(u)) photos.add(u);
                refresh();
            });
    private void refresh() {
        LinearLayout box = findViewById(R.id.previews);
        box.removeAllViews();
        float dp = getResources().getDisplayMetrics().density;
        for (Uri u : photos) {
            LinearLayout cell = new LinearLayout(this);
            cell.setOrientation(LinearLayout.VERTICAL);
            ImageView image = new ImageView(this);
            image.setScaleType(ImageView.ScaleType.CENTER_CROP);
            image.setContentDescription("Selected photo");
            Images.load(image, u);
            Button remove = new Button(this);
            remove.setText("✕");
            remove.setContentDescription("Remove photo");
            remove.setOnClickListener(v -> { photos.remove(u); refresh(); });
            cell.addView(image, new LinearLayout.LayoutParams(-1, (int) (96 * dp)));
            cell.addView(remove, new LinearLayout.LayoutParams(-1, (int) (48 * dp)));
            LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(0, -2, 1);
            params.setMarginEnd((int) (6 * dp));
            box.addView(cell, params);
        }
    }
    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        show(R.layout.screen_upload);
        findViewById(android.R.id.content).findViewWithTag("pick").setOnClickListener(v -> picker.launch(
                new PickVisualMediaRequest.Builder().setMediaType(ActivityResultContracts.PickVisualMedia.ImageOnly.INSTANCE).build()));
        findViewById(R.id.check).setOnClickListener(v -> {
            if (photos.isEmpty()) Toast.makeText(this, "Take or choose a photo first", Toast.LENGTH_SHORT).show();
            else open("Preview");
        });
    }

    @Override protected void onResume() {
        super.onResume();
        refresh();
    }
}
