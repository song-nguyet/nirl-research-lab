# Kiểm toán axiom-latentshark — khung vòng 1 (2026-12-30)

Vai trò: Radar RMT phát hiện wiretap trên pcap. Repo: https://github.com/song-nguyet/axiom-latentshark

## Trạng thái
Chưa kiểm toán sâu vòng này. Ghi chú ban đầu từ vòng explainer/kiểm chứng trước (chưa đọc lại mã vòng 1): z +373…+388 nhưng báo động giả 100% đuôi phi đẳng hướng; CRC32 không phải MAC. Vòng sau: parser pcap với file thù địch, giới hạn bộ nhớ.

## Bề mặt cần kiểm vòng sau
Theo [tiêu chí kiểm toán](../methodology/audit-criteria.md): claim chính so với mã, bề mặt bảo mật (parser đầu vào không tin cậy, khóa/secret, mạng, lưu trữ), test tái lập và CI. Finding sẽ ghi kèm file:dòng và bằng chứng chạy thật; không kết luận trước khi kiểm.
