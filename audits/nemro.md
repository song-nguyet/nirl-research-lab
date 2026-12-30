# Kiểm toán nemro — khung vòng 1 (2026-12-30)

Vai trò: Flutter app vòng AI–não không EEG. Repo: https://github.com/song-nguyet/nemro

## Trạng thái
Chưa kiểm toán sâu vòng này. Ghi chú ban đầu từ vòng explainer/kiểm chứng trước (chưa đọc lại mã vòng 1): Bề mặt: quyền Android, lưu dữ liệu người dùng, keystore release. Không git-push từ VM theo quy tắc chủ hệ. Vòng sau: rà quyền + lưu trữ cục bộ.

## Bề mặt cần kiểm vòng sau
Theo [tiêu chí kiểm toán](../methodology/audit-criteria.md): claim chính so với mã, bề mặt bảo mật (parser đầu vào không tin cậy, khóa/secret, mạng, lưu trữ), test tái lập và CI. Finding sẽ ghi kèm file:dòng và bằng chứng chạy thật; không kết luận trước khi kiểm.
