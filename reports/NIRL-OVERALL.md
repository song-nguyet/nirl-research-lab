# NIRL Overall Research Report

- Repositories scanned: 16
- Registered claims: 22
- Evidence records: 16
- Status distribution: {'PASS': 11, 'FAIL': 4, 'NOT_RUN': 1}
- Evidence levels E0–E4: {'E1': 15, 'E0': 1}

## Repositories

- `song-nguyet/holoneuralese` commit `b405d9e8101e` 2026-12-30T08:19:11Z files=186 tests=True ci=True
- `song-nguyet/neuralese-sdk` commit `2db3aa2d6871` 2026-12-30T08:13:50Z files=70 tests=True ci=True
- `song-nguyet/neuralese-pocket-lab` commit `7f83fa4a4f0d` 2026-12-30T06:24:59Z files=32 tests=True ci=True
- `song-nguyet/sheaf-neuralese` commit `641a9e5e77fb` 2026-12-29T11:40:50Z files=28 tests=True ci=True
- `song-nguyet/koopman-neuralese` commit `cbc0a249f02e` 2026-12-29T11:41:02Z files=25 tests=False ci=True
- `song-nguyet/axiom-latentshark` commit `ec29a1bde223` 2026-12-27T11:00:56Z files=44 tests=False ci=True
- `song-nguyet/universal-cognitive-bus` commit `8c3b787bcd6a` 2026-12-27T12:14:02Z files=32 tests=True ci=True
- `song-nguyet/quantum-fisher-neuralese` commit `f52f5b157cc3` 2026-12-29T11:40:57Z files=25 tests=False ci=True
- `song-nguyet/yang-mills-rg-neuralese` commit `909a28747163` 2026-12-29T11:41:08Z files=25 tests=False ci=True
- `song-nguyet/ads-cft-neuralese` commit `1e70b7733c61` 2026-12-27T12:13:09Z files=26 tests=True ci=True
- `song-nguyet/category-topos-neuralese` commit `0f7b36e5ef3e` 2026-12-29T11:41:14Z files=24 tests=False ci=True
- `song-nguyet/song-nguyet.github.io` commit `1d900de030f0` 2026-12-30T08:56:32Z files=661 tests=True ci=True
- `song-nguyet/song-nguyet` commit `80d2d3b770f9` 2026-12-29T11:57:55Z files=2 tests=False ci=False
- `song-nguyet/jepa-neuralese` commit `48c427101d10` 2026-12-30T08:09:40Z files=76 tests=True ci=True
- `song-nguyet/jko-neuralese` commit `d87c57ea4349` 2026-12-27T12:15:47Z files=42 tests=True ci=True
- `song-nguyet/neuralese-stego-sspj` commit `ef11621540e9` 2026-12-27T12:15:20Z files=50 tests=True ci=True

## Findings summary

# Bảng tổng hợp findings — vòng 1 (2026-12-30)

| ID | Mức | Repo | Finding | Trạng thái |
|---|---|---|---|---|
| F-01 | Critical* | neuralese-sdk | Python NTP v0.4 handshake không xác thực mặc định (MITM); Rust đã fail-closed | Đã kiểm chứng chạy thật |
| F-02 | High | neuralese-sdk | Nonce reuse khi dựng lại session/crash trước lưu counter; lưu counter Python không fsync/quyền | Đã kiểm chứng chạy thật |
| F-03 | High | neuralese-sdk | Crypto Python không constant-time mọi tầng | Đọc mã |
| F-04 | Medium | neuralese-sdk | Confirm không ép thực thi; nonce handshake không kiểm độ dài | Đã kiểm chứng chạy thật |
| F-05 | Medium | neuralese-sdk | Ratchet epoch không post-compromise security; desync DoS | Đọc mã |
| F-06 | Medium | neuralese-sdk | Metadata plaintext 44/76 byte; session_id 16-bit; phase_commit không kiểm chứng | Đọc mã |
| F-07 | Low | neuralese-sdk | PSK nối thô IKM, từ env, không ép độ dài | Đọc mã |
| F-08 | High | universal-cognitive-bus | Xoay trực giao giữ Gram → dictionary/Gram matching nhận diện token | Toán + test của repo |
| F-09 | High | universal-cognitive-bus | "DP"/"encrypt" sai thuật ngữ; khóa 64-bit splitmix64 tất định | Đọc mã |
| F-10 | Medium | universal-cognitive-bus | Redaction 0% chỉ với probe đã zero; baseline rerun lệch chưa rõ | README/artifact |
| F-11 | Medium | universal-cognitive-bus | Fixture 64 token không suy ra vocab thật | Đọc mã |

*Critical trong điều kiện dùng cho dữ liệu riêng tư; với nghiên cứu interop có cảnh báo thì hạ xuống High.

Chi tiết: [neuralese-sdk](audits/neuralese-sdk.md) · [universal-cognitive-bus](audits/universal-cognitive-bus.md). 18 repo còn lại ở trạng thái khung vòng 1, chưa có finding — không đồng nghĩa sạch.
