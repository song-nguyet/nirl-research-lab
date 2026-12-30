# Kiểm toán neuralese-sdk — NTP v0.4 (sâu, vòng 1, 2026-12-30)

Phạm vi đọc: `python/neuralese_sdk/ntp04.py` (281 dòng), `x25519.py` (126), `ntp03.py` (HKDF/ChaCha20-Poly1305), `ntp02.py` (replay window), `crates/neuralese-sdk-core/src/ntp_v04.rs` (1.164), `x25519.rs` (314), test tương thích Python–Rust. Chạy thật: dựng session Python, pack/unpack frame 76 byte, thử handshake không PSK + nonce rỗng, dựng lại session cùng khóa. (pytest không có trên máy kiểm toán; test tương thích chưa chạy lại vòng này.)

## Nhận định ban đầu của chủ hệ — kiểm chứng
| Nhận định | Phán quyết |
|---|---|
| X25519 RFC 7748, Python không constant-time | **Đúng.** `x25519.py:46-69` ladder big-int, `_cswap` số học, `pow(z2, p-2, p)`; docstring dòng 6 tự thừa nhận chưa audit timing. Có test vector RFC + từ chối low-order (`x25519.py:80-82,90-121`). Bản Rust `x25519.rs:38-39,203-205` dùng mask + black_box kiểu TweetNaCl — tốt hơn hẳn. |
| ChaCha20-Poly1305 AEAD + phân tách khóa hai chiều | **Đúng.** `ntp03.py:111-126` tag RFC 8439, so sánh `hmac.compare_digest`; `ntp04.py:91-97` HKDF domain-separated key/IV/commit theo C2S/S2C. |
| Handshake transcript hash + HMAC hai chiều | **Đúng một phần.** `ntp04.py:72-88,163-168` transcript SHA-256 gồm basis_id, hai public key, hai nonce, auth_mode; confirm HMAC hai chiều khóa riêng. Nhưng xem F-01/F-04: xác nhận không bị ép thực thi và không xác thực danh tính khi không PSK. |

## Findings

### F-01 [Critical nếu dùng cho dữ liệu riêng tư] Python: handshake không xác thực là mặc định, MITM toàn quyền
`ntp04.py:117-119` `load_psk_from_env()` trả `b""` lặng lẽ khi thiếu env; `from_handshake(..., psk=b"")` (`ntp04.py:154,162`) chấp nhận `auth_mode=0`. Đã chạy thật: session không PSK + nonce rỗng hai phía vẫn pack/unpack thành công. DH ẩn danh + confirm HMAC chỉ chứng minh "đối tác giữ khóa DH của phiên này", không chứng minh đối tác là ai — MITM đứng giữa có hai phiên hợp lệ. **Lệch chính sách nghiêm trọng với Rust:** `ntp_v04.rs` từ chối `auth_mode=0` trừ khi bật tường minh `allow_unauthenticated_ephemeral`/`NEURALESE_DEV_MODE=1` (fail-closed, ghi NTP-04). Python phải theo cùng chính sách.
Khuyến nghị: Python fail-closed như Rust; PSK tối thiểu 32 byte; cân nhắc chữ ký danh tính dài hạn thay PSK dùng chung.

### F-02 [High] Nonce reuse khi dựng lại/clone session hoặc crash trước khi lưu counter
Nonce = IV XOR epoch_seq (`ntp04.py:100-102`), duy nhất chỉ khi (khóa, seq) không lặp. Đã chạy thật: dựng lại `Ntp04Session` từ cùng khóa/nonce cho **frame trùng hệt từng byte** — cùng key+nonce ChaCha20-Poly1305. Lưu counter là tùy chọn, thủ công (`save_counter_state`, `ntp04.py:262-272`): không fsync file/thư mục, tmp path dự đoán được, không đặt quyền 0600, không khóa liên tiến trình; crash sau khi gửi mà trước khi lưu → restart gửi lại cùng seq → nonce reuse, lộ XOR plaintext và khóa Poly1305 một lần. Rust đã sửa phần lớn (0600, fsync, rename nguyên tử, NTP-05) nhưng việc gọi lưu vẫn là trách nhiệm caller — cần lưu-trước-khi-gửi hoặc counter phần cứng.
Khuyến nghị: API pack tự lưu counter bền vững trước khi trả frame; từ chối pack khi chưa gắn state store trong chế độ production.

### F-03 [High] Python crypto không constant-time ở mọi tầng
Ngoài X25519: Poly1305 big-int (`ntp03.py:101-108`), ChaCha20 vòng lặp Python (`ntp03.py:77-97`). Timing/cache side channel khả thi trên máy dùng chung; hiệu năng thấp khuyến khích tắt bảo mật. Docstring đã cảnh báo trung thực (Info tích cực).
Khuyến nghị: production dùng Rust hoặc `cryptography` hazmat; Python giữ vai trò interop/giáo dục, ghi rõ trong README đầu trang.

### F-04 [Medium] Máy trạng thái handshake không ép xác nhận; nonce không kiểm độ dài
`from_handshake` trả session dùng được ngay; `verify_peer_confirm` (`ntp04.py:175-178`) là static method caller có thể quên gọi. `c_nonce/s_nonce` không kiểm độ dài (đã thử: rỗng vẫn qua) — Rust ép `[u8;32]`. Transcript không gồm wire version/flags đàm phán → rủi ro downgrade liên phiên bản là suy luận cần test chéo v0.3/v0.5.
Khuyến nghị: session chỉ kích hoạt sau confirm; ép nonce 32 byte; đưa version + tham số đàm phán vào transcript.

### F-05 [Medium] Ratchet epoch không có post-compromise security; lệch epoch gây DoS
`rotate()` (`ntp04.py:180-193`) suy khóa epoch sau từ secret hiện tại bằng HKDF một chiều: tốt cho forward secrecy quá khứ, nhưng lộ epoch secret hiện tại → suy được mọi epoch tương lai. Không có DH tươi. Rotate không có tín hiệu trong băng; hai phía lệch epoch thì frame bị từ chối (`ntp04.py:237-238`), cửa sổ replay reset — kẻ tấn công ép desync là DoS phiên.
Khuyến nghị: DH ratchet định kỳ; thông điệp rotate có xác thực + grace window epoch cũ.

### F-06 [Medium] Metadata plaintext và phase_commit không được kiểm chứng
44/76 byte header là AAD plaintext: session_id (chỉ 16-bit, `ntp04.py:165` — va chạm phiên dễ), epoch/seq, basis_id, phase_commit, witness. phase_commit là HMAC cắt 64-bit trên phase+norm đã lượng tử (`ntp04.py:105-114`) nhưng phía nhận **không recompute/kiểm chứng** nó (chỉ chép vào kết quả, `ntp04.py:258`) — giá trị cam kết gần như trang trí ngoài AEAD AAD; đồng thời là fingerprint xác định của (phase, norm) khi khóa commit lộ. Witness là hằng số người gửi tự khai (`SENDER_CLAIMED_WITNESS`), mã đã ghi trung thực "not remote attestation" (`ntp04.py:250`).
Khuyến nghị: bỏ hoặc kiểm chứng thật phase_commit; session_id 64-bit+; tài liệu hóa metadata rò rỉ.

### F-07 [Low] PSK nối thô vào IKM; PSK từ env
`master = HKDF-Extract(transcript, dh + psk)` (`ntp04.py:164`): không length-prefix/domain riêng cho PSK (auth_mode trong transcript giảm nhẹ). PSK qua biến môi trường lộ qua `/proc`, crash dump, log. Không kiểm độ dài/entropy PSK tối thiểu.
Khuyến nghị: HKDF-Extract riêng hoặc info domain cho PSK; ép ≥32 byte; hỗ trợ file descriptor/secret store.

### Điểm mạnh đã kiểm chứng
Domain separation khóa/IV/commit/confirm; từ chối low-order X25519; replay window 64 gói kiểm tra sau AEAD, accept sau kiểm witness (`ntp04.py:244-255`, thứ tự đúng); seq 48-bit + epoch 16-bit có chặn tràn; từ chối non-finite; Rust fail-closed PSK + lưu counter 0600/fsync/rename; tài liệu tự công bố giới hạn (chưa audit, metadata cleartext, không post-quantum).

## Kết luận NTP v0.4
Thiết kế giao thức nền đúng hướng và bản Rust đã vá nhiều lỗi vòng trước. **Chưa dùng cho dữ liệu riêng tư production** cho tới khi: Python fail-closed như Rust (F-01), chống nonce reuse bền vững mặc định (F-02), ép confirm + nonce 32 byte (F-04). Ưu tiên sửa theo thứ tự F-01 → F-02 → F-04.
