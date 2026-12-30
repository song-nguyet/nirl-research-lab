# Kiểm toán holoneuralese — khung vòng 1 (2026-12-30)

Vai trò: Capsule holographic K branch, MAC từng nhánh, chiếu tái dựng chống stego. Repo: https://github.com/song-nguyet/holoneuralese

## Trạng thái
Chưa kiểm toán sâu vòng này. Ghi chú ban đầu từ vòng explainer/kiểm chứng trước (chưa đọc lại mã vòng 1): Đã kiểm sâu 27/12 vòng explainer: firewall narrowband bị spread-spectrum phá (khôi phục 99,8–100% bit), đã thu hẹp claim + MAC + projection đưa bit giấu xuống 0–6,7%. Vòng sau: kiểm MAC truncation 16 byte, khóa capsule, MCP server 8 tool + SQLite (injection, quyền file).

## Bề mặt cần kiểm vòng sau
Theo [tiêu chí kiểm toán](../methodology/audit-criteria.md): claim chính so với mã, bề mặt bảo mật (parser đầu vào không tin cậy, khóa/secret, mạng, lưu trữ), test tái lập và CI. Finding sẽ ghi kèm file:dòng và bằng chứng chạy thật; không kết luận trước khi kiểm.
