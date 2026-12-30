# Tiêu chí kiểm toán

## 1. Mật mã học
- Thuật toán có chuẩn (RFC) và test vector chính thức không; tự chế primitive bị đánh dấu rủi ro.
- Constant-time: so sánh tag/MAC bằng compare_digest/subtle; ladder/field arithmetic không rẽ nhánh theo secret; ngôn ngữ runtime (Python big-int) mặc định coi là không constant-time.
- AEAD: nonce duy nhất theo (key, direction, epoch); cơ chế chống nonce reuse khi crash/restart/clone session; counter có bền vững (fsync, quyền file, khóa liên tiến trình) không.
- KDF: domain separation từng khóa con, transcript binding, salt/IKM rõ ràng, độ dài khóa.
- Handshake: xác thực đối tác (PSK/chữ ký) hay chỉ DH ẩn danh (MITM); trạng thái máy ép xác nhận trước khi dùng session; nonce hai phía độ dài/entropy; downgrade phiên bản.
- Ratchet/rotation: một chiều không, có post-compromise security không, xóa khóa cũ, đồng bộ epoch, chống DoS lệch epoch.
- Replay: cửa sổ, thứ tự kiểm tra (AEAD trước khi ghi nhận), bền vững qua restart.

## 2. Bảo vệ dữ liệu / riêng tư
- Mô hình đe dọa nêu rõ: honest-but-curious, MITM chủ động, known-plaintext, dictionary/Gram matching.
- Biến đổi trực giao/bảo toàn tích trong giữ nguyên ma trận Gram — kiểm tra tấn công khớp Gram/dictionary, không chỉ nearest-neighbor trực tiếp.
- "Differential privacy" phải có epsilon, sensitivity, phân phối nhiễu chuẩn; nhiễu uniform sigma nhỏ không phải DP.
- Khóa: độ dài bit, CSPRNG hay PRNG thường (splitmix64), dùng lại khóa qua nhiều gói, known-plaintext khôi phục biến đổi.
- Metadata plaintext: header, session id, seq, phase commit, timing, kích thước.
- Redaction: xóa đúng vị trí kiểm tra không phải bảo đảm riêng tư tổng quát; kiểm tra rò qua vị trí lân cận/attention.

## 3. Claim so với mã
- Mỗi claim công khai đối chiếu điều kiện đo; số hard-code trong studio/demo bị ghi riêng.
- Witness/flag do người gửi tự khai không phải attestation.
- Fixture tổng hợp (khóa cố định, vocab nhỏ) không suy ra bảo đảm production.

## 4. Test và tái lập
- Test vector chuẩn, test tương thích liên ngôn ngữ, fuzz parser, CI xanh trên main.
- Artifact có hash đầu vào; rerun độc lập; số mồ côi không nguồn bị đánh dấu.

## Mức độ nghiêm trọng
- **Critical:** phá vỡ bảo mật trong điều kiện dùng dự kiến (nonce reuse, MITM mặc định cho dữ liệu riêng tư).
- **High:** rò dữ liệu/khóa khả thi, hoặc claim riêng tư sai lệch căn bản.
- **Medium:** suy yếu có điều kiện, metadata, DoS, lệch chính sách giữa các bản triển khai.
- **Low/Info:** vệ sinh mã, tài liệu, giới hạn đã tự công bố trung thực.
