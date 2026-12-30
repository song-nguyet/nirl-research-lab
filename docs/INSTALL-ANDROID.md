# NIRL on Android

Android is a monitoring/control client (spec §10): view repository, claim,
finding and evidence status, download reports. Heavy benchmarks run on PC/VM.
Never store the lab signing seed or GitHub tokens on the phone.

## Option A — APK client
`android/build/nirl-client.apk` (package `org.nirl.client`, minSdk 26).
Copy to the phone and open it (allow "install unknown apps" for your file
manager), or `adb install android/build/nirl-client.apk`. Enter the dashboard
URL and `NIRL_API_TOKEN`; the token is stored AES-256-GCM encrypted under a
non-exportable AndroidKeyStore key. HTTPS is enforced — plain HTTP is refused
except loopback, so for a PC dashboard use either a TLS reverse proxy URL or:
```sh
adb reverse tcp:8765 tcp:8765   # then URL http://127.0.0.1:8765 in the app
```
The APK is debug-signed and was built/signature-verified on the lab VM; it has
**not** been tested on a physical device yet. Rebuild: `cd android && ./build-apk.sh`
(JDK 17 + build-tools/platform; no Gradle). Details: [../android/README.md](../android/README.md).

## Option B — Termux CLI client
```sh
pkg install python git
git clone https://github.com/song-nguyet/nirl-research-lab && cd nirl-research-lab
export NIRL_URL=https://lab.example.org
export NIRL_API_TOKEN=...        # or --token-file FILE with chmod 600
python android/nirl_client.py summary
python android/nirl_client.py claims
python android/nirl_client.py download NIRL-OVERALL.md
```

## Option C — Termux full lab (verify evidence on-device)
```sh
pkg install python git
git clone https://github.com/song-nguyet/nirl-research-lab && cd nirl-research-lab
pip install numpy fastapi "pydantic>=2" uvicorn plotly
python nirl.py ledger verify
python -m dashboard              # http://127.0.0.1:8765 in the phone browser
```
