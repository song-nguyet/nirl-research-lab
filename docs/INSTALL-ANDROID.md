# NIRL on Android (Termux) — control & monitoring client
Android does not run heavy benchmarks; it monitors experiments, views reports,
syncs the evidence ledger and controls tasks through the dashboard API (spec 10).
```sh
pkg install python git
git clone https://github.com/song-nguyet/nirl-research-lab && cd nirl-research-lab
pip install numpy fastapi "pydantic>=2" uvicorn
python nirl.py ledger verify     # verify evidence integrity on the phone
python nirl.py dashboard         # http://127.0.0.1:8765 in the phone browser
```
Or simply open the PC dashboard from the phone browser on the same Wi-Fi.
Never store the lab signing seed or GitHub tokens on the phone.
