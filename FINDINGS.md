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
