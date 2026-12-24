package com.orvix.app;

import android.app.Activity;
import android.os.Bundle;
import android.graphics.Color;
import android.graphics.Typeface;
import android.view.Gravity;
import android.view.View;
import android.view.inputmethod.EditorInfo;
import android.widget.*;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.*;
import java.net.HttpURLConnection;
import java.net.URL;

public class MainActivity extends Activity {
    private final int AQUA = Color.rgb(27, 184, 202);
    private LinearLayout messages;
    private EditText input;
    private ScrollView scroll;
    private Button send;
    private static final String ENDPOINT = "http://127.0.0.1:8080/v1/chat/completions";

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().setStatusBarColor(Color.WHITE);
        getWindow().setNavigationBarColor(Color.WHITE);
        LinearLayout page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setBackgroundColor(Color.rgb(247, 251, 252));

        LinearLayout header = new LinearLayout(this);
        header.setGravity(Gravity.CENTER_VERTICAL);
        header.setPadding(22, 18, 22, 18);
        header.setBackgroundColor(Color.WHITE);
        TextView logo = new TextView(this);
        logo.setText("ORVIX");
        logo.setTextColor(AQUA);
        logo.setTextSize(25);
        logo.setTypeface(null, Typeface.BOLD);
        header.addView(logo);
        TextView status = new TextView(this);
        status.setText("   • LOCAL AI");
        status.setTextColor(Color.GRAY);
        status.setTextSize(11);
        header.addView(status);
        page.addView(header);

        scroll = new ScrollView(this);
        messages = new LinearLayout(this);
        messages.setOrientation(LinearLayout.VERTICAL);
        messages.setPadding(16, 16, 16, 16);
        scroll.addView(messages);
        page.addView(scroll, new LinearLayout.LayoutParams(-1, 0, 1));

        TextView welcome = new TextView(this);
        welcome.setText("Hello! I'm ORVIX.\\nConnect your local 3B model to start chatting.");
        welcome.setTextColor(Color.rgb(45, 65, 72));
        welcome.setTextSize(17);
        welcome.setPadding(16, 20, 16, 20);
        messages.addView(welcome);

        LinearLayout composer = new LinearLayout(this);
        composer.setPadding(12, 10, 12, 14);
        composer.setBackgroundColor(Color.WHITE);
        input = new EditText(this);
        input.setSingleLine(true);
        input.setHint("Message ORVIX...");
        input.setTextSize(16);
        input.setImeOptions(EditorInfo.IME_ACTION_SEND);
        composer.addView(input, new LinearLayout.LayoutParams(0, 52, 1));
        send = new Button(this);
        send.setText("SEND");
        send.setTextColor(Color.WHITE);
        send.setBackgroundTintList(android.content.res.ColorStateList.valueOf(AQUA));
        composer.addView(send);
        page.addView(composer);
        setContentView(page);

        send.setOnClickListener(v -> submit());
        input.setOnEditorActionListener((v, action, event) -> {
            if (action == EditorInfo.IME_ACTION_SEND) { submit(); return true; }
            return false;
        });
    }

    private void bubble(String text, boolean user) {
        TextView t = new TextView(this);
        t.setText(text);
        t.setTextSize(15);
        t.setTextColor(user ? Color.WHITE : Color.rgb(35, 55, 62));
        t.setPadding(15, 12, 15, 12);
        t.setBackgroundTintList(null);
        t.setBackgroundColor(user ? AQUA : Color.WHITE);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
            -2, -2, 0);
        lp.gravity = user ? Gravity.RIGHT : Gravity.LEFT;
        lp.setMargins(0, 6, 0, 6);
        t.setMaxWidth((int)(getResources().getDisplayMetrics().widthPixels * .82));
        messages.addView(t, lp);
        scroll.post(() -> scroll.fullScroll(View.FOCUS_DOWN));
    }

    private void submit() {
        String text = input.getText().toString().trim();
        if (text.isEmpty()) return;
        input.setText("");
        bubble(text, true);
        send.setEnabled(false);
        new Thread(() -> {
            String answer = askModel(text);
            runOnUiThread(() -> {
                bubble(answer, false);
                send.setEnabled(true);
            });
        }).start();
    }

    private String askModel(String prompt) {
        HttpURLConnection c = null;
        try {
            JSONObject msg = new JSONObject();
            msg.put("role", "user");
            msg.put("content", prompt);
            JSONArray arr = new JSONArray().put(msg);
            JSONObject body = new JSONObject();
            body.put("model", "local-model");
            body.put("messages", arr);
            c = (HttpURLConnection) new URL(ENDPOINT).openConnection();
            c.setRequestMethod("POST");
            c.setConnectTimeout(8000);
            c.setReadTimeout(120000);
            c.setDoOutput(true);
            c.setRequestProperty("Content-Type", "application/json");
            try (OutputStream out = c.getOutputStream()) {
                out.write(body.toString().getBytes("UTF-8"));
            }
            InputStream stream = c.getResponseCode() < 400 ? c.getInputStream() : c.getErrorStream();
            ByteArrayOutputStream bytes = new ByteArrayOutputStream();
            byte[] buffer = new byte[4096]; int n;
            while ((n = stream.read(buffer)) > 0) bytes.write(buffer, 0, n);
            JSONObject result = new JSONObject(bytes.toString("UTF-8"));
            return result.getJSONArray("choices").getJSONObject(0)
                .getJSONObject("message").optString("content", "No response.");
        } catch (Exception e) {
            return "Can't connect to your local model. Start llama-server with your 3B GGUF model at 127.0.0.1:8080.\\n\\nDetails: " + e.getMessage();
        } finally { if (c != null) c.disconnect(); }
    }
}
