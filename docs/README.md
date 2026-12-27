# Hệ thống tài liệu: Content Translator
> **Phiên bản**: v3.7.0 (27/12/2026) — sitemap liệt kê 100% file
> **Tôn chỉ**: **Minimalist — Single-User — Hiệu Quả — Nhanh — UI Siêu Nhẹ & Thực Dụng**
> **Bản chất**: **"Công cụ gửi nội dung cho AI và nhận bản dịch về, phục vụ duy nhất một người dùng."**

---

## ⚡ Cấu hình & API key nhập vào đâu?

1. **API Key (Gemini + OpenAI-compatible)**: nhập trên WebUI trang Cấu Hình —
   keys hiện **đầy đủ**, sửa trực tiếp trong danh sách (xóa dòng = xóa key).
   Hoặc sửa `config/providers.json` (đã gitignore). `config/keys.json` cũ chỉ còn
   giá trị migration 1 chiều.
2. **Cấu hình chung**: `config/config.json` (`max_chunk_chars: 16000`,
   `api_delay_seconds`, `timeout_seconds`, `default_prompt`). Mọi lượt gọi chọn
   explicit provider/model, không fallback ngầm.
3. **Database**: `workspace/app.db` (3 bảng `projects/files/runs`, chỉ index + log,
   không checkpoint). Toàn bộ `workspace/` đã gitignore.
4. **Chạy**: `python main.py` → http://127.0.0.1:8000 (nhớ restart server sau khi
   pull code — nút ↻ cuối sidebar). CLI: `python run.py input.txt output.txt`.

---

## 📚 Bản đồ tài liệu

### Sống (mặt tiền — đọc hàng ngày)

| File | Nội dung | Trạng thái |
|---|---|---|
| [`00_PROJECT_MANIFESTO.md`](00_PROJECT_MANIFESTO.md) | Tôn chỉ & contract tối cao — **READ-FIRST** | sống, v2.6 |
| [`02_CORE_SYSTEM_AND_UI_SPECIFICATIONS.md`](02_CORE_SYSTEM_AND_UI_SPECIFICATIONS.md) | Đặc tả lõi: providers SSOT, prefs, error taxonomy, `app.db` | sống, v3.1.0 |
| [`04_PHASE_2_LEAN_WEBUI_AND_BEYOND.md`](04_PHASE_2_LEAN_WEBUI_AND_BEYOND.md) | Đặc tả UI + API contract, SSE | đóng băng — tham khảo lịch sử, không phải contract (bảng endpoint đã lệch `main.py`) |
| [`06_AI_MODELS_MANAGEMENT_SPEC.md`](06_AI_MODELS_MANAGEMENT_SPEC.md) | Đặc tả provider/model | sống |
| [`12_DEPLOYMENT_AND_RUNBOOK.md`](12_DEPLOYMENT_AND_RUNBOOK.md) | Cài mới, cập nhật, backup, sự cố | sống |
| [`23_UI_STYLE_GUIDE.md`](23_UI_STYLE_GUIDE.md) | Style guide: zero-animation, tokens, controls 34px | sống, v3.4.1 |
| [`ROADMAP.md`](ROADMAP.md) | Lịch sử release v2.5 → 3.5.0 + mục ★ "Việc cần làm tiếp theo" | sống |
| [`BACKLOG.md`](BACKLOG.md) | **Việc chưa làm duy nhất** (gộp từ 10+16+21) | sống |
| [`25_BAO_CAO_DANH_GIA_TOAN_DIEN.md`](25_BAO_CAO_DANH_GIA_TOAN_DIEN.md) | Báo cáo đánh giá toàn diện mã nguồn & UI 18/09/2026 (soát xét sau phản biện 19/09) | sống |
| [`26_KE_HOACH_THI_CONG_3_GIAI_DOAN.md`](26_KE_HOACH_THI_CONG_3_GIAI_DOAN.md) | Kế hoạch thi công v2 — thứ tự 8 bước đã duyệt, bảng trọng tài phản biện | sống (đã thi công xong, xem 28) |
| [`27_KE_HOACH_WORKBENCH_BIEN_TAP_AI.md`](27_KE_HOACH_WORKBENCH_BIEN_TAP_AI.md) | Đề xuất trang Workbench biên tập & xử lý AI — **chưa triển khai** | sống (chờ duyệt) |
| [`28_BAN_GIAO_THI_CONG_8_BUOC.md`](28_BAN_GIAO_THI_CONG_8_BUOC.md) | Bàn giao thi công 8 bước 19/09: nhật ký từng bước + checklist test tay B1–B9 | sống |
| [`29_BAO_CAO_GOP_FILE_LIST_VA_DIALOG_CONG_CU.md`](29_BAO_CAO_GOP_FILE_LIST_VA_DIALOG_CONG_CU.md) | Gộp file-list + 4 công cụ file thành nút/`<dialog>` (Bước 5 dọn `#v-tools` còn dở) | sống |
| [`30_DANH_GIA_LUONG_DU_AN_BIEN_DICH_VA_UX_TOI_GIAN.md`](30_DANH_GIA_LUONG_DU_AN_BIEN_DICH_VA_UX_TOI_GIAN.md) | Đánh giá luồng Dự án → Biên dịch, phân biệt code tối giản và UX tối giản | lịch sử — đã thay bởi `33_*` |
| [`31_KE_HOACH_TRIEN_KHAI_WUI_DU_AN_PLUS.md`](31_KE_HOACH_TRIEN_KHAI_WUI_DU_AN_PLUS.md) | Kế hoạch handoff triển khai UI mới trong `wui/` | **HỦY** — không triển khai, `wui/` không tồn tại; thay bằng `32_*` |
| [`32_KE_HOACH_CAI_TAO_TRUC_TIEP_WEBUI_TREN_BRANCH_MOI.md`](32_KE_HOACH_CAI_TAO_TRUC_TIEP_WEBUI_TREN_BRANCH_MOI.md) | Kế hoạch cải tạo trực tiếp `web/` trên branch riêng (8 bước, chốt 5 blocker + mã handoff) | sống — HOÀN TẤT, merge v3.7.0 |
| [`33_BAO_CAO_DANH_GIA_RASOAT_2026-12-27.md`](33_BAO_CAO_DANH_GIA_RASOAT_2026-12-27.md) | Báo cáo đánh giá & rà soát toàn diện 27/12/2026 (baseline v3.7.0) | sống (lịch sử, đã xử lý qua 34) |
| [`34_KE_HOACH_THI_CONG_SAU_RA_SOAT_33.md`](34_KE_HOACH_THI_CONG_SAU_RA_SOAT_33.md) | Kế hoạch thi công sau rà soát 33 — bản 5 (gói A/B/D đã làm; phần để lại ở `BACKLOG.md`) | sống |

### Lưu trữ (đọc khi cần tra cứu — không xóa)

| Thư mục | Nội dung |
|---|---|
| [`archive/plans-done/`](archive/plans-done/) | 9 plan đã hoàn thành: 03, 08, 09, 11, 15, 17, 18, 20, 22 |
| [`archive/reference/`](archive/reference/) | 6 spec tham khảo non-normative: 01, 05, 13, 14, 19, `EDITOR_*` |
| [`archive/reports/`](archive/reports/) | 2 báo cáo phiên: `BAO_CAO_*`, 24 |
| [`archive/superseded/`](archive/superseded/) | 3 backlog/proposal cũ (10, 16, 21) — đã gộp vào `BACKLOG.md` |
| [`archive/wip/`](archive/wip/) | 12 nháp `del_*` cũ |

### Quy ước

- Contract sống ở mặt tiền; plan-done/spec-cũ/báo cáo-phiên xuống `archive/`.
- Backlog duy nhất là `BACKLOG.md` (không mở file backlog thứ hai).
- Thêm tài liệu sống mới: đặt số tiếp theo (`33_*`), ghi 1 dòng vào bảng trên.
