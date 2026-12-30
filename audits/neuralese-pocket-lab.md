# Kiểm toán neuralese-pocket-lab — khung vòng 1 (2026-12-30)

Vai trò: Inspector NTP v0.2–v0.4 trên điện thoại, APK. Repo: https://github.com/song-nguyet/neuralese-pocket-lab

## Trạng thái
Chưa kiểm toán sâu vòng này. Ghi chú ban đầu từ vòng explainer/kiểm chứng trước (chưa đọc lại mã vòng 1): Đã biết: 15/15 vector RFC, 608/608 bit-flip bị từ chối v0.2–v0.4; v0.1 không kiểm MAC 376/416 lọt; bug nextGauss mean 0,931; số trưng bày hard-code. Vòng sau: quyền APK, lưu khóa trên máy, WebView bridge.

## Bề mặt cần kiểm vòng sau
Theo [tiêu chí kiểm toán](../methodology/audit-criteria.md): claim chính so với mã, bề mặt bảo mật (parser đầu vào không tin cậy, khóa/secret, mạng, lưu trữ), test tái lập và CI. Finding sẽ ghi kèm file:dòng và bằng chứng chạy thật; không kết luận trước khi kiểm.
