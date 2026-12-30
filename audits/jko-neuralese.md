# Kiểm toán jko-neuralese — khung vòng 1 (2026-12-30)

Vai trò: JKO/Wasserstein cầu embedding liên họ. Repo: https://github.com/song-nguyet/jko-neuralese

## Trạng thái
Chưa kiểm toán sâu vòng này. Ghi chú ban đầu từ vòng explainer/kiểm chứng trước (chưa đọc lại mã vòng 1): Top-1 99,75% held-out cầu 3 LLM; relay 30 tầng 33,33%. Vòng sau: rò dữ liệu qua cầu khi dùng embedding riêng tư.

## Bề mặt cần kiểm vòng sau
Theo [tiêu chí kiểm toán](../methodology/audit-criteria.md): claim chính so với mã, bề mặt bảo mật (parser đầu vào không tin cậy, khóa/secret, mạng, lưu trữ), test tái lập và CI. Finding sẽ ghi kèm file:dòng và bằng chứng chạy thật; không kết luận trước khi kiểm.

## Phase 2 (2026-12-30) — benchmark độc lập
Commit `d87c57ea4349`, manifest `4c3f66f12a58526c…`, suite `benchmarks/jko_neuralese/jko_suite.py` (E1 synthetic).
- Repo không chứa dữ liệu embedding (cache ngoài/checkpoint release) → claim 99,75% không tái lập được từ repo: INCONCLUSIVE. Cơ chế khả thi: InfoNCE 2-hop Top-1 0.985 mild / 0.390 hard; cần hàng nghìn anchor, supervised per-pair.
- Relay 30 tầng 33,33%: INCONCLUSIVE, CI chồng lấn baseline; chuỗi cầu ridge sụp về chance từ 10 hop.
- Rò rỉ CONFIRMED: Gram dictionary attack nhận diện 96,3% sau cầu — output là fingerprint, không ẩn danh.
