# NIRL Android client

Monitoring client for the NIRL dashboard/API: repository / claim / finding /
evidence status and report download. No benchmarks run on the phone; never
store the lab signing seed or GitHub tokens on it.

## Option A — APK (built, debug-signed)
`build/nirl-client.apk` — native Java (no Gradle/WebView), package
`org.nirl.client`, minSdk 26, targetSdk 35, ~17 KB.
Features: dashboard URL + API token entry; token stored AES-256-GCM encrypted
with a non-exportable AndroidKeyStore key (`TokenStore.java`); HTTPS enforced
(plain HTTP refused except 127.0.0.1/localhost, e.g. `adb reverse tcp:8765
tcp:8765`); Overview/Repositories/Claims/Findings/Evidence/Reports views over
`/api/*` with `Authorization: Bearer`; report download via DownloadManager
into `Downloads/` with the auth header.

Install: copy the APK to the phone and open it (allow "install unknown apps"
for your file manager), or `adb install build/nirl-client.apk`.
**Not tested on a physical device** — built and signature-verified
(apksigner v2+v3) on the lab VM only. Debug keystore (`build/debug.keystore`)
is for sideload testing; create a real release keystore before any store /
public distribution, and never commit keystores.

Rebuild (JDK 17 + Android build-tools/platform; see script header for the
dl.google.com direct-zip route when sdkmanager is unavailable):
```sh
./build-apk.sh        # JAVA_HOME / ANDROID_JAR / BUILD_TOOLS overridable
```

## Option B — Termux CLI client (stdlib only)
```sh
pkg install python
export NIRL_URL=https://lab.example.org   # or http://127.0.0.1:8765 local
export NIRL_API_TOKEN=...                 # or --token-file with chmod 600
python nirl_client.py summary
python nirl_client.py claims
python nirl_client.py download NIRL-OVERALL.md
```

## Option C — phone browser
Open the dashboard URL directly; set `NIRL_API_TOKEN` on the server and put
TLS (reverse proxy) in front before LAN/internet exposure. See
docs/INSTALL-ANDROID.md and docs/API.md.
