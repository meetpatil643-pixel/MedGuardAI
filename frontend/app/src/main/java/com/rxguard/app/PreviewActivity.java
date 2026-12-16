package com.rxguard.app;

import android.os.Bundle;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

public class PreviewActivity extends BaseActivity {

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        show(R.layout.screen_preview);
        findViewById(R.id.use).setOnClickListener(v -> {
            if (UploadActivity.photos.isEmpty()) Toast.makeText(this, "Add a photo first", Toast.LENGTH_SHORT).show();
            else open("Processing");
        });
        findViewById(R.id.retake).setOnClickListener(v -> {
            if (!UploadActivity.photos.isEmpty()) UploadActivity.photos.remove(UploadActivity.photos.size() - 1);
            open("Camera");
            finish();
        });
    }

    @Override protected void onResume() {
        super.onResume();
        LinearLayout more = findViewById(R.id.more);
        more.removeAllViews();
        int count = UploadActivity.photos.size();
        ((TextView) findViewById(R.id.summary)).setText(count == 0 ? "No photo selected. Go back and add one."
                : count + " photo(s) selected. Check that the text is sharp and readable.");
        ImageView first = findViewById(R.id.photo);
        if (count > 0) Images.load(first, UploadActivity.photos.get(0));
        else first.setImageResource(R.drawable.ic_image);
        for (int i = 1; i < count; i++) {
            ImageView image = new ImageView(this);
            image.setContentDescription("Selected photo " + (i + 1));
            image.setAdjustViewBounds(true);
            Images.load(image, UploadActivity.photos.get(i));
            more.addView(image, new LinearLayout.LayoutParams(-1, Ui.dp(this, 200)));
        }
    }
}
