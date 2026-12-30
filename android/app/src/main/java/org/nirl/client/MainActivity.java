package org.nirl.client;

import android.app.Activity;
import android.app.DownloadManager;
import android.content.Context;
import android.net.Uri;
import android.os.Bundle;
import android.os.Environment;
import android.text.InputType;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** NIRL Android client: repo/claim/evidence status + report download.
 *  Monitoring only — no benchmarks, no signing seed, no GitHub token here. */
public class MainActivity extends Activity {
    private final ExecutorService io = Executors.newSingleThreadExecutor();
    private EditText urlField;
    private EditText tokenField;
    private EditText reportField;
    private TextView output;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        int pad = (int) (16 * getResources().getDisplayMetrics().density);
        root.setPadding(pad, pad, pad, pad);

        TextView title = new TextView(this);
        title.setText("NIRL Client — audit lab monitor");
        title.setTextSize(20);
        root.addView(title);

        urlField = field("Dashboard URL, e.g. https://lab.example.org", false);
        urlField.setText(TokenStore.baseUrl(this));
        root.addView(urlField);
        tokenField = field("API token (NIRL_API_TOKEN; stored KeyStore-encrypted)", true);
        tokenField.setText(TokenStore.token(this));
        root.addView(tokenField);
        root.addView(button("Save connection", v -> save()));

        LinearLayout row1 = row();
        row1.addView(button("Overview", v -> fetch("/api/summary")));
        row1.addView(button("Repositories", v -> fetch("/api/repositories")));
        row1.addView(button("Claims", v -> fetch("/api/claims")));
        root.addView(row1);
        LinearLayout row2 = row();
        row2.addView(button("Findings", v -> fetch("/api/findings")));
        row2.addView(button("Evidence", v -> fetch("/api/experiments")));
        row2.addView(button("Reports", v -> fetch("/api/reports")));
        root.addView(row2);

        reportField = field("Report filename, e.g. NIRL-OVERALL.md", false);
        root.addView(reportField);
        root.addView(button("Download report", v -> downloadReport()));

        output = new TextView(this);
        output.setTextIsSelectable(true);
        output.setText("Set the URL/token, Save, then tap Overview.\n"
                + "HTTPS required (http only for 127.0.0.1 via adb reverse).");
        ScrollView scroll = new ScrollView(this);
        scroll.addView(output);
        root.addView(scroll, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));
        setContentView(root);
    }

    private EditText field(String hint, boolean password) {
        EditText e = new EditText(this);
        e.setHint(hint);
        e.setSingleLine(true);
        if (password) {
            e.setInputType(InputType.TYPE_CLASS_TEXT
                    | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        }
        return e;
    }

    private LinearLayout row() {
        LinearLayout l = new LinearLayout(this);
        l.setOrientation(LinearLayout.HORIZONTAL);
        return l;
    }

    private Button button(String label, android.view.View.OnClickListener click) {
        Button b = new Button(this);
        b.setText(label);
        b.setOnClickListener(click);
        b.setLayoutParams(new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT,
                ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        return b;
    }

    private void save() {
        try {
            String url = urlField.getText().toString().trim();
            ApiClient.validateBaseUrl(url);
            TokenStore.save(this, url, tokenField.getText().toString().trim());
            toast("Saved (token KeyStore-encrypted)");
        } catch (Exception ex) {
            toast(ex.getMessage());
        }
    }

    private ApiClient client() {
        return new ApiClient(urlField.getText().toString().trim(),
                tokenField.getText().toString().trim());
    }

    private void fetch(String path) {
        output.setText("Loading " + path + " …");
        io.execute(() -> {
            try {
                String body = client().get(path);
                String pretty = pretty(body);
                runOnUiThread(() -> output.setText(pretty));
            } catch (Exception ex) {
                runOnUiThread(() -> output.setText("Error: " + ex.getMessage()));
            }
        });
    }

    private String pretty(String body) {
        try {
            String t = body.trim();
            if (t.startsWith("[")) return new JSONArray(t).toString(2);
            if (t.startsWith("{")) return new JSONObject(t).toString(2);
        } catch (Exception ignored) {
            // fall through to raw body
        }
        return body;
    }

    private void downloadReport() {
        String name = reportField.getText().toString().trim();
        if (!name.endsWith(".md") || name.contains("/") || name.contains("..")) {
            toast("Enter a bare report filename like NIRL-OVERALL.md");
            return;
        }
        try {
            String base = urlField.getText().toString().trim().replaceAll("/+$", "");
            ApiClient.validateBaseUrl(base);
            DownloadManager.Request req = new DownloadManager.Request(
                    Uri.parse(base + "/reports/" + Uri.encode(name)));
            String token = tokenField.getText().toString().trim();
            if (!token.isEmpty()) {
                req.addRequestHeader("Authorization", "Bearer " + token);
            }
            req.setTitle(name);
            req.setNotificationVisibility(
                    DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED);
            req.setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, name);
            DownloadManager dm = (DownloadManager) getSystemService(Context.DOWNLOAD_SERVICE);
            dm.enqueue(req);
            toast("Downloading to Downloads/" + name);
        } catch (Exception ex) {
            toast(ex.getMessage());
        }
    }

    private void toast(String msg) {
        Toast.makeText(this, msg == null ? "error" : msg, Toast.LENGTH_LONG).show();
    }

    @Override
    protected void onDestroy() {
        io.shutdownNow();
        super.onDestroy();
    }
}
