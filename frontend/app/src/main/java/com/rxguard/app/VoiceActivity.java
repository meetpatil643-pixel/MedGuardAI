package com.rxguard.app;

import android.os.Bundle;
import android.speech.tts.TextToSpeech;
import android.speech.tts.UtteranceProgressListener;
import android.widget.Button;
import android.widget.TextView;
import android.widget.Toast;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/** Reads the current safety result aloud with the phone's own text-to-speech. Nothing is sent to the server. */
public class VoiceActivity extends BaseActivity {
    private TextToSpeech tts;
    private boolean ready, speaking;
    private String text = "";
    private Button play;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        show(R.layout.screen_voice);
        Session.restore(this);
        play = findViewById(R.id.play);
        text = Reports.summary(Session.flow);
        TextView shown = findViewById(R.id.voice_text);
        shown.setText(text.isEmpty()
                ? "Nothing to read yet. Confirm your medicines and run the safety check first." : text);
        play.setEnabled(false);
        play.setOnClickListener(v -> toggle());
        tts = new TextToSpeech(getApplicationContext(), status -> runOnUiThread(() -> {
            if (isDestroyed()) return;
            if (status != TextToSpeech.SUCCESS) {
                shown.setText("This phone has no working text-to-speech engine. Install one in Settings > Accessibility.");
                return;
            }
            int result = tts.setLanguage(Locale.getDefault());
            if (result == TextToSpeech.LANG_MISSING_DATA || result == TextToSpeech.LANG_NOT_SUPPORTED)
                result = tts.setLanguage(Locale.ENGLISH);
            if (result == TextToSpeech.LANG_MISSING_DATA || result == TextToSpeech.LANG_NOT_SUPPORTED) {
                Toast.makeText(this, "No voice data installed for this language", Toast.LENGTH_LONG).show();
                return;
            }
            tts.setOnUtteranceProgressListener(new UtteranceProgressListener() {
                @Override public void onStart(String id) { }
                @Override public void onDone(String id) { if (id.startsWith("last")) finished(); }
                @Override @SuppressWarnings("deprecation") public void onError(String id) { finished(); }
            });
            ready = true;
            play.setEnabled(!text.isEmpty());
        }));
    }

    private void finished() {
        runOnUiThread(() -> {
            speaking = false;
            if (!isDestroyed()) play.setText("Play");
        });
    }

    private void toggle() {
        if (!ready) return;
        if (speaking) {
            tts.stop();
            finished();
            return;
        }
        // the engine limits one request to about 4000 characters
        List<String> chunks = new ArrayList<>();
        StringBuilder current = new StringBuilder();
        for (String line : text.split("\n")) {
            if (current.length() + line.length() > 3000 && current.length() > 0) {
                chunks.add(current.toString());
                current.setLength(0);
            }
            current.append(line).append('\n');
        }
        if (current.length() > 0) chunks.add(current.toString());
        for (int i = 0; i < chunks.size(); i++)
            tts.speak(chunks.get(i), TextToSpeech.QUEUE_ADD, null, (i == chunks.size() - 1 ? "last" : "part") + i);
        speaking = true;
        play.setText("Stop");
    }

    @Override protected void onDestroy() {
        if (tts != null) {
            tts.stop();
            tts.shutdown();
        }
        super.onDestroy();
    }
}
