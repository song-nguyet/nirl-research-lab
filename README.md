# NIRL Research Lab — Kiểm toán độc lập hệ Neuralese

Repo này chứa kết quả **kiểm toán bảo mật và tính đúng đắn độc lập** cho toàn bộ hệ GitHub neuralese của [@song-nguyet](https://github.com/song-nguyet). Mọi kết quả nằm ở đây; **các repo gốc không bị sửa** trong quá trình kiểm toán.

## Mục đích
Trả lời, bằng mã nguồn và bằng chứng chạy thật, câu hỏi: phần nào của hệ neuralese đủ tin để truyền trạng thái AI hoặc xử lý dữ liệu riêng tư, phần nào chỉ là nghiên cứu, và claim nào rộng hơn điều kiện đã đo.

## Phạm vi
23 repo riêng của song-nguyet tại 2026-12-30. Trong phạm vi: 14 repo neuralese cốt lõi + 6 repo liên quan. Ngoài phạm vi: `voynich-lab` (không thuộc hệ), chính repo này, và 43 fork của người khác.

### Cốt lõi (14)
| Repo | Ngôn ngữ | Vai trò | Trạng thái kiểm toán |
|---|---|---|---|
| [neuralese-sdk](audits/neuralese-sdk.md) | Rust + Python | Giao thức dây NTP v0.2–v0.5, X25519, AEAD | SÂU (NTP v0.4) |
| [universal-cognitive-bus](audits/universal-cognitive-bus.md) | Rust + Python | Bus vector chung, split-inference privacy | SÂU (bảo vệ dữ liệu) |
| [holoneuralese](audits/holoneuralese.md) | Python + Rust | Capsule holographic, stego firewall | Khung + ban đầu |
| [neuralese-pocket-lab](audits/neuralese-pocket-lab.md) | JavaScript/Android | Inspector crypto trên điện thoại | Khung + ban đầu |
| [jepa-neuralese](audits/jepa-neuralese.md) | Rust | JEPA pocket lab, planning | Khung + ban đầu |
| [neuralese-stego-sspj](audits/neuralese-stego-sspj.md) | Python | Giấu tin trong latent, SSPJ | Khung + ban đầu |
| [axiom-latentshark](audits/axiom-latentshark.md) | Rust | Radar RMT phát hiện wiretap | Khung + ban đầu |
| [ads-cft-neuralese](audits/ads-cft-neuralese.md) | Rust | Nén holographic MERA | Khung + ban đầu |
| [category-topos-neuralese](audits/category-topos-neuralese.md) | Rust | Heyting/topos logic layer | Khung + ban đầu |
| [jko-neuralese](audits/jko-neuralese.md) | Python | Cầu embedding liên họ model | Khung + ban đầu |
| [koopman-neuralese](audits/koopman-neuralese.md) | Rust | EDMD + mean-field game | Khung + ban đầu |
| [quantum-fisher-neuralese](audits/quantum-fisher-neuralese.md) | Rust | Lindblad/Fisher channel | Khung + ban đầu |
| [sheaf-neuralese](audits/sheaf-neuralese.md) | Rust | Sheaf cohomology consistency | Khung + ban đầu |
| [yang-mills-rg-neuralese](audits/yang-mills-rg-neuralese.md) | Rust | Gauge/RG consistency | Khung + ban đầu |

### Liên quan (6)
| Repo | Ngôn ngữ | Vai trò | Trạng thái |
|---|---|---|---|
| [holoneuralese-science](audits/holoneuralese-science.md) | Python | Thí nghiệm capacity/falsification HoloNeuralese | Khung |
| [song-nguyet.github.io](audits/song-nguyet.github.io.md) | Python/HTML | Hub: claims ledger, trang giải thích, bằng chứng | Khung |
| [nemro](audits/nemro.md) | Dart/Flutter | App khám phá vòng AI–não, không EEG | Khung |
| [open-agi-coding-agent](audits/open-agi-coding-agent.md) | Python | Coding agent runtime safety-first | Khung |
| [ai-lab-cockpit](audits/ai-lab-cockpit.md) | Python/Android | Cockpit điều khiển Hermes/AI-Scientist/Evolver | Khung |
| [relay-atlas-observatory](audits/relay-atlas-observatory.md) | JavaScript | Observatory báo cáo relay-atlas | Khung |

## Phương pháp
Xem [methodology/audit-criteria.md](methodology/audit-criteria.md). Nguyên tắc: đọc mã thật, chạy kiểm chứng khi khả thi, ghi finding kèm `file:dòng`, phân biệt **đã kiểm chứng** / **suy luận**, không bịa kết quả chưa kiểm, mức độ nghiêm trọng theo [bảng tổng hợp](FINDINGS.md).

## Trạng thái vòng 1 (2026-12-30)
- **Sâu:** NTP v0.4 trong neuralese-sdk và bảo vệ dữ liệu Universal Cognitive Bus — hai ưu tiên của chủ hệ.
- **Khung + ban đầu:** 12 repo cốt lõi còn lại và 6 repo liên quan — claim chính, bề mặt bảo mật, trạng thái test đã biết, câu hỏi cho vòng sau.
- Kết luận vòng 1: xem [FINDINGS.md](FINDINGS.md). Chưa phần nào được khuyến nghị cho dữ liệu riêng tư production; bản Rust NTP v0.4 gần nhất nhưng cần PSK bắt buộc + rà soát độc lập thêm.
