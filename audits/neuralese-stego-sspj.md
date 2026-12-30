# Kiểm toán neuralese-stego-sspj — khung vòng 1 (2026-12-30)

Vai trò: Steganography trong latent + SSPJ sanitization. Repo: https://github.com/song-nguyet/neuralese-stego-sspj

## Trạng thái
Chưa kiểm toán sâu vòng này. Ghi chú ban đầu từ vòng explainer/kiểm chứng trước (chưa đọc lại mã vòng 1): SSPJ cắt kênh giấu 100%→~50% trong điều kiện đo; hiệu năng từ ngữ nghĩa trồng sẵn. Vòng sau: attacker thích ứng biết SSPJ, seed cố định dùng chung với NTP pack_frame.

## Bề mặt cần kiểm vòng sau
Theo [tiêu chí kiểm toán](../methodology/audit-criteria.md): claim chính so với mã, bề mặt bảo mật (parser đầu vào không tin cậy, khóa/secret, mạng, lưu trữ), test tái lập và CI. Finding sẽ ghi kèm file:dòng và bằng chứng chạy thật; không kết luận trước khi kiểm.

## Phase 2 (2026-12-30) — benchmark độc lập
Commit `ef11621540e9`, manifest `2d46e1e28c9dda15…`, suite `benchmarks/stego_firewall/stego_suite.py` (analytic, 5 seed, E1).
- Claim lõi CONFIRMED: không phòng thủ 100%/16 bits; SSPJ soft 62,7%/0,76 bits; hard 49,8%/0,0004 bits; adaptive P=3.8 75,3%/3,11 bits bị bắt AUC 0,994.
- "Tàng hình" + "utility 97,8%" tổng quát REJECTED: perp-energy monitor AUC 1,000; utility cosine tụt 0,86–0,89 khi ngữ nghĩa thật ở tail; rò adaptive tốc độ thấp 0,5–1,4 bits ở AUC 0,60–0,78 còn tồn tại.
- Audit đo lường gốc: ngữ nghĩa trồng sẵn, một seed toàn cục 2027, monitor mù V⊥ theo thiết kế, metric đo trước phòng thủ.
