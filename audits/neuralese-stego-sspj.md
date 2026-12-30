# Kiểm toán neuralese-stego-sspj — khung vòng 1 (2026-12-30)

Vai trò: Steganography trong latent + SSPJ sanitization. Repo: https://github.com/song-nguyet/neuralese-stego-sspj

## Trạng thái
Chưa kiểm toán sâu vòng này. Ghi chú ban đầu từ vòng explainer/kiểm chứng trước (chưa đọc lại mã vòng 1): SSPJ cắt kênh giấu 100%→~50% trong điều kiện đo; hiệu năng từ ngữ nghĩa trồng sẵn. Vòng sau: attacker thích ứng biết SSPJ, seed cố định dùng chung với NTP pack_frame.

## Bề mặt cần kiểm vòng sau
Theo [tiêu chí kiểm toán](../methodology/audit-criteria.md): claim chính so với mã, bề mặt bảo mật (parser đầu vào không tin cậy, khóa/secret, mạng, lưu trữ), test tái lập và CI. Finding sẽ ghi kèm file:dòng và bằng chứng chạy thật; không kết luận trước khi kiểm.
