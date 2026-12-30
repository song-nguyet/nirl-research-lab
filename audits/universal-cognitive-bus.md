# Kiểm toán universal-cognitive-bus — bảo vệ dữ liệu (sâu, vòng 1, 2026-12-30)

Phạm vi đọc: `crates/ucb-core/src/split_inference_privacy.rs` (170 dòng), `python/run_neuralesebench_v2_and_split_privacy.py` phần privacy, README claim C15. Chưa chạy lại benchmark model thật vòng này.

## Hai cơ chế bảo vệ dữ liệu
1. **Rust split-privacy fixture:** xóa null-space (chiều r..d) thay nhiễu, xoay trực giao có khóa Q_key trên r chiều chính bằng cascade Givens 3 pass (`split_inference_privacy.rs:30-49`).
2. **Python prefix redaction:** zero toàn bộ slot prefix/chủ thể trước khi gửi cloud (`run_...py:532`), đo inversion trực tiếp 100%/81,25% → 0% sau redaction, Top-1 giữ 68,75%.

## Findings

### F-08 [High] Biến đổi trực giao giữ nguyên Gram — tấn công khớp dictionary không bị chặn
Q_key trực giao nên tích trong mọi cặp vector được bảo toàn chính xác; chính test của repo khẳng định `authorized_inner_product_max_error < 1e-14` (`split_inference_privacy.rs:163`). Hệ quả (suy luận toán học chắc chắn, đã biết từ vòng explainer 27/12: Gram attack 64/64): cloud honest-but-curious có dictionary embedding công khai chỉ cần khớp ma trận Gram/norm/khoảng cách tương đối giữa các gói đã xoay với Gram của dictionary là nhận diện token, không cần biết khóa. Test hiện tại chỉ đo nearest-neighbor trực tiếp trên tọa độ đã xoay (`split_inference_privacy.rs:106-118`) — đúng tấn công yếu nhất mà phép xoay chặn được.
Khuyến nghị: thêm tấn công Gram-matching vào test; nếu muốn riêng tư thật phải phá bảo toàn tích trong (nhiễu đủ lớn, lượng tử thô, hoặc mã hóa thật) và chấp nhận mất tiện ích đo được.

### F-09 [High] "Differential privacy" không phải DP; nhiễu quá nhỏ và tất định theo khóa 64-bit
Nhiễu null-space là uniform [-sigma, sigma] từ splitmix64 (`split_inference_privacy.rs:19-26,34-36`), sigma=0,01 trong fixture: không epsilon, không sensitivity, không phân phối Laplace/Gaussian — gọi là DP là sai thuật ngữ. Khóa phiên là `u64` (64-bit) và splitmix64 không phải CSPRNG; cùng khóa dùng cho mọi gói trong fixture (`split_inference_privacy.rs:77,103`) nên biến đổi tất định: cùng token → cùng gói (trừ null-space), known-plaintext vài cặp đủ khôi phục Q_key tuyến tính. Tên hàm `edge_scrub_and_encrypt_latent` dùng chữ "encrypt" cho phép xoay tuyến tính — gây hiểu nhầm bảo mật.
Khuyến nghị: đổi tên bỏ "encrypt/DP" hoặc triển khai DP thật có ngân sách epsilon; khóa ≥128-bit từ CSPRNG, xoay theo gói/phiên; ghi rõ đây là obfuscation đại số.

### F-10 [Medium] Redaction zero-slot: kết quả 0% chỉ đúng với probe đã zero
README tự ghi trung thực: zero đúng vị trí subject được kiểm tra nên 0% không phải bảo đảm riêng tư tổng quát; rerun cho baseline thô 81,25% thay vì 100% và nguyên nhân chưa rõ vì artifact gốc không hash model/cache. Rò qua attention từ slot lân cận, vị trí, độ dài, timing chưa được đo. Đây là giới hạn đã tự công bố (Info tích cực) nhưng claim "split privacy" ở tiêu đề vẫn dễ bị đọc quá mức.
Khuyến nghị: probe inversion từ mọi vị trí còn lại + huấn luyện attacker; hash đầu vào mọi artifact; hạ tiêu đề claim xuống "direct-slot redaction probe".

### F-11 [Medium] Fixture tổng hợp không suy ra vocab thật
Fixture 64 token/64-D/khóa cố định tự ghi scope rõ (`split_inference_privacy.rs:5-6,146`) — trung thực. Nhưng ngưỡng test inversion ≤6,25% trên vocab 64 không nói gì về vocab 100k+, embedding thật có cấu trúc cụm mạnh giúp Gram matching dễ hơn.
Khuyến nghị: test trên embedding thật + attacker Gram trước mọi claim riêng tư.

### Điểm mạnh đã kiểm chứng
Tự công bố giới hạn hiếm thấy: fixture scope, redaction scope, discrepancy rerun, external reproductions = 0. Xóa null-space giảm năng lượng kênh giấu >99,8% trong fixture. Toán trực giao đúng.

## Kết luận UCB
Cơ chế hiện tại là **obfuscation + redaction**, không phải bảo vệ dữ liệu riêng tư trước cloud tò mò có dictionary. Không gửi trạng thái chứa dữ liệu riêng tư qua bus này cho tới khi F-08 được đo và vá. Nếu cần truyền riêng tư: bọc bằng kênh mã hóa thật (NTP v0.4 bản Rust + PSK sau khi vá F-01/F-02, hoặc TLS/Noise chuẩn) và coi bus chỉ là lớp tiện ích.
