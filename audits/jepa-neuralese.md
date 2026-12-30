# Kiểm toán jepa-neuralese — khung vòng 1 (2026-12-30)

Vai trò: JEPA pocket lab Rust, CCA/Koopman, planning. Repo: https://github.com/song-nguyet/jepa-neuralese

## Trạng thái
Chưa kiểm toán sâu vòng này. Ghi chú ban đầu từ vòng explainer/kiểm chứng trước (chưa đọc lại mã vòng 1): Tự bác bỏ SJ-4/SJ-5/ViT-lite, thu hồi v1.0.0–v1.2.0 — tín hiệu uy tín. Headline planning 1.0 là 5 seed, tái lập ~0,6. Bề mặt bảo mật thấp (offline); vòng sau: parser safetensors/checkpoint không tin cậy.

## Bề mặt cần kiểm vòng sau
Theo [tiêu chí kiểm toán](../methodology/audit-criteria.md): claim chính so với mã, bề mặt bảo mật (parser đầu vào không tin cậy, khóa/secret, mạng, lưu trữ), test tái lập và CI. Finding sẽ ghi kèm file:dòng và bằng chứng chạy thật; không kết luận trước khi kiểm.

## Phase 2 (2026-12-30) — benchmark độc lập
Commit `48c427101d10`, manifest `81fb4171f0373454…`, suite `benchmarks/jepa_neuralese/jepa_suite.py` (numpy, E1 synthetic; VM không cargo/PyTorch nên không chạy lại Rust telemetry).
- SJ-1 CONFIRMED đại số: max diff 3.5e-15 (control không whitening 0.462).
- SJ-1b/T9 CONFIRMED yếu trên toy: clean bão hòa (untrained cũng 3.9996), bằng chứng thật là noisy-eval learned 3.663 > oracle raw 3.422.
- SJ-2 partial: variance reg ngăn collapse nhưng spectral entropy gần mù trước scale collapse (std 0.0069, ER chỉ 8.95→7.57).
- SJ-3 CONFIRMED số: ρ=0.9917, rel err 0.0033 (repo 0.00237); caveat reference 0.995 là phần tử Jacobian, không tự chứng minh Koopman eigenvalue.
- SJ-4/SJ-5 INCONCLUSIVE (không reimplement CEM); EDMD thua MLP predictor mọi horizon, nhất quán negative results T11–T20.
