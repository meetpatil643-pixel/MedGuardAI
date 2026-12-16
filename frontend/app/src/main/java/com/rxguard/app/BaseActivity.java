package com.rxguard.app;

import android.os.Bundle;
import android.content.Intent;
import android.view.*;
import android.widget.TextView;
import android.widget.Toast;
import androidx.appcompat.app.AppCompatActivity;

/** Wires view tags: "go:Name", "back", "home", "toast". */
public abstract class BaseActivity extends AppCompatActivity {
    protected void show(int layout) {
        setContentView(layout);
        wire(findViewById(android.R.id.content));
    }
    private void wire(View v) {
        if (v.getTag() instanceof String) {
            String tag = (String) v.getTag();
            if (tag.startsWith("go:")) v.setOnClickListener(x -> open(tag.split(":")[1], tag.split(":").length > 2 ? tag.split(":")[2] : null));
            else if (tag.equals("back")) v.setOnClickListener(x -> finish());
            else if (tag.equals("home")) v.setOnClickListener(x -> open("Home"));
            else if (tag.equals("toast")) v.setOnClickListener(x -> Toast.makeText(this, ((TextView) x).getText() + " is not available yet", Toast.LENGTH_SHORT).show());
        }
        if (v instanceof ViewGroup) {
            ViewGroup group = (ViewGroup) v;
            for (int i = 0; i < group.getChildCount(); i++) wire(group.getChildAt(i));
        }
    }
    protected void open(String name) {
        open(name, null);
    }
    protected void open(String name, String item) {
        Intent intent = new Intent().setClassName(this, "com.rxguard.app." + name + "Activity");
        intent.addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP);
        if (item != null) intent.putExtra("item", item);
        startActivity(intent);
    }
}
