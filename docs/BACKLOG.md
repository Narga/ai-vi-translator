# BACKLOG — việc chưa làm duy nhất (gộp từ 10 + 16 + 21)

> **Quy tắc:** file này là nơi duy nhất ghi việc chưa làm.
> Phase chỉ là thứ tự thực hiện, không phải version. Chỉ bump version khi user yêu cầu
> hoặc thay đổi lớn được duyệt. Hồ sơ việc đã xong: `ROADMAP.md` + `docs/archive/`.
> Litmus test trước mọi mục mới (manifesto §5):
> *"Có giúp gửi chunk và nhận bản dịch nhanh hơn, nhẹ hơn không?"*
> Thứ tự thi công chốt theo `26_KE_HOACH_THI_CONG_3_GIAI_DOAN.md` v2 (8 bước).

---

## ĐÃ XONG 19/09/2026 (chi tiết thi công + checklist tay: báo cáo 28)

> 8 bước dưới đã thực hiện xong, suite 260 passed. Giữ lại làm hồ sơ.

- [x] **1.** UI auto-save: message đúng + `_paneSaved` + `listFiles()`; gỡ `POST /api/save`
  thừa (đang ghi đè `chunk_count` thật thành 0); 1 file gửi ngay không dialog;
  gộp 2 nút ↻ thành 1. Mỗi việc 1 commit.
- [x] **2.** `busy_timeout=5000` cho 2 SQLite (WAL hoãn).
- [x] **3.** Test contract trước: `test_ai_contract.py` (2 client × 7 case) + mở rộng
  SSE ở `test_server.py` (thứ tự event, lock release, no-partial, `chunk_count`) +
  checklist browser tay (rename/xóa project, reload/restart giữa phiên).
- [x] **4.** `atomic_write_json()` (scope chống ghi dở tiến trình, validator nhận
  object, giữ mode file, backup `.bak` best-effort) + dọn accessor `keys.json` chết
  (giữ `_migrate_legacy` vĩnh viễn).
- [x] **5.** `BaseAIClient` sau khi bước 3 xanh (6 điểm mở rộng, `AIResponseError(code)`,
  text cũ nguyên văn; không sửa test cũ).
- [x] **6a.** Shared selection: store trung tâm key = project+side + factory
  `createFileList()`; đổi project luôn clear. Commit riêng.
- [x] **6b.** Nav 1-project: bỏ dropdown `wProj`, sidebar mở đúng project đang làm;
  guard project mất + confirm khi pane bẩn; 5 acceptance criteria. Commit riêng.
- [x] **7.** Tách `translate_service` orchestration (persist là callback); đổi import
  test liên quan trong cùng commit.
- [x] **8.** Cuối cùng, mỗi việc 1 commit: strict UTF-8 (**đổi hành vi có chủ đích**,
  message ổn định + test + hướng dẫn cứu dữ liệu); multipart chung;
  `provider_catalog.py`; cờ merge-guessed + test mới.
- [x] Keyboard Cmd/Ctrl+Enter+S+F/Esc (~20 dòng) + badge filter-model (~5 dòng,
  chống đổi model lặng lẽ). Nhớ config per-project, `sendInfo` 3 dòng, layout
  sticky-toolbar, dark mode: để backlog khi UI hết rối.

## P3 — Chỉ làm khi cần (hoãn dài hạn)

- Token/chi phí ước tính trong dialog Gửi AI (hiển thị, không cam kết).
- Find-replace: preview số match mỗi file (dry-run) + undo `.bak`.
- Tải 100 chương + script 1-click local; glossary UI; handoff tóm tắt nối tiếp;
  trích xuất thực thể/nhân vật; checkpoint/resume chunk (chỉ khi nhu cầu thật).
- Test tay còn nợ: responsive nhiều độ phân giải; vòng export→import và
  archive→restore trên file thật; `.epub` mở trong Sigil/Calibre.

## Mãi mãi KHÔNG làm (trừ khi manifesto đổi)

Multi-user/auth, queue phân tán, cloud sync, plugin marketplace/framework động,
OCR nhúng lõi, chấm điểm bằng model thứ hai, tối ưu hàng nghìn file trước nhu cầu
thực tế, mask key / secret vault / HTTPS nội bộ (manifesto §7 đã chốt: chống public,
không chống chính người dùng).
