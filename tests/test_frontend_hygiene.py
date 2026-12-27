"""Khóa vệ sinh frontend: dữ liệu ngoài vào innerHTML/href phải qua esc()/safeHref()."""

import hashlib
import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
JS_DIR = REPO / "web" / "js"
VENDOR_DIR = REPO / "web" / "vendor"
INDEX_HTML = REPO / "web" / "index.html"

# sha256 đã ghi CHANGELOG — vendor bị đổi ngoài ý muốn là test đỏ ngay
VENDOR_HASHES = {
    "marked.min.js": "69451c8541c9c1e7a4bf3ffc6f73c4d89633de92bfbe3e484dfe182ef8091f88",
    "dompurify.min.js": "f263b05369e050fa175d4ecb9c9358eb4253602d510297adfb31df48b2f1c4d5",
    "diff_match_patch.js": "9a79cf031ac7c2e366416181051acb3e6d2cacf79c5354148f4c71ea20c7e4a3",
}

# ID do JS tự tạo lúc chạy (không có trong HTML tĩnh) — allowlist kín, thêm mới phải ghi lý do
DYNAMIC_IDS = {"toast", "wReloadBtn"}  # wReloadBtn: nút "Nạp lại kết quả" do showReloadButton() tạo sau khi đối chiếu đĩa


def _all_js():
    return "".join((JS_DIR / f).read_text(encoding="utf-8") for f in sorted(
        p.name for p in JS_DIR.glob("*.js")))


def test_no_dangling_dom_references():
    html = INDEX_HTML.read_text(encoding="utf-8")
    ids = set(re.findall(r'id="([^"]+)"', html))
    used = set(re.findall(r"\$\('([^']+)'\)", _all_js()))
    dangling = {u for u in used if u not in ids} - DYNAMIC_IDS
    assert not dangling, f"JS trỏ ID không tồn tại trong HTML (gây TypeError chết script): {dangling}"


def _src(name):
    return (JS_DIR / name).read_text(encoding="utf-8")


def test_no_raw_provider_interpolation():
    s = _src("settings.js")
    assert '"${p.id}"' not in s and ">${p.name}<" not in s  # phải esc(p.id)/esc(p.name)
    assert "${esc(p.id)}" in s and "${esc(p.name)}" in s
    assert '"${d.quota_url}"' not in s and ".href=d.docs_url" not in s


def test_safehref_whitelist():
    s = _src("settings.js")
    assert "function safeHref" in s
    assert "https?" in s  # chỉ https? được qua, còn lại thành "#"
    assert 'safeHref(d.quota_url)' in s and 'safeHref(d.docs_url)' in s


def test_vendor_integrity():
    for name, want in VENDOR_HASHES.items():
        p = VENDOR_DIR / name
        assert p.exists(), f"thiếu web/vendor/{name} (commit kèm theo manifesto §9)"
        got = hashlib.sha256(p.read_bytes()).hexdigest()
        assert got == want, f"{name} đã bị thay đổi (muốn {want[:12]}…, thấy {got[:12]}…)"


def test_load_script_once_shared():
    s = _src("app.js")
    assert "function loadScriptOnce" in s  # vendor lazy-load, không <script defer> toàn app
    html = INDEX_HTML.read_text(encoding="utf-8")
    assert "vendor/" not in html  # không script vendor tĩnh trong index


def test_preview_wiring():
    html = INDEX_HTML.read_text(encoding="utf-8")
    assert "openPreview('tSrc'" in html and "openPreview('tOut'" in html
    assert 'id="prevDlg"' in html and 'aria-labelledby="prevTitle"' in html
    assert 'aria-label="Đóng xem trước"' in html
    assert "js/preview.js" in html


def test_preview_safety():
    s = _src("preview.js")
    assert ".value" in s  # pane là textarea, đọc .value (fallback textContent cho tương thích)
    assert "DOMPurify.sanitize(marked.parse(" in s  # markdown qua sanitize
    assert 'sandbox' in s and "allow-" not in s  # iframe câm, không allow-*
    assert 'referrerpolicy' in s
    assert "loadScriptOnce('vendor/marked.min.js')" in s
    # không gán raw filename/title/path vào innerHTML (targeted trên file mới)
    for pat in ("innerHTML = fname", "innerHTML = label", "innerHTML=`${fname",
                "innerHTML = title", "+ fname +", "+ label +"):
        assert pat not in s, f"preview.js chèn chuỗi động raw vào HTML: {pat}"


def test_docs_tab_wiring():
    html = INDEX_HTML.read_text(encoding="utf-8")
    assert 'data-v="docs"' in html and 'id="v-docs"' in html
    assert "js/docs.js" in html and "loadDocList()" in html
    assert 'id="docList"' in html and 'id="docBody"' in html


def test_docs_safety():
    s = _src("docs.js")
    # list/title/path dựng bằng DOM + textContent; innerHTML chỉ để xóa trắng
    # hoặc gán HTML đã qua DOMPurify.sanitize
    assert "document.createElement" in s and ".textContent" in s
    import re as _re
    non_empty = [m for m in _re.findall(r"\.innerHTML\s*=\s*([^;]+);", s)
                 if m.strip() not in ("''", '""')
                 and not m.strip().startswith("DOMPurify.sanitize(")]
    assert not non_empty, f"docs.js gán innerHTML không sanitize: {non_empty}"
    assert "DOMPurify.sanitize(marked.parse(" in s  # .md qua sanitize
    assert "loadScriptOnce('vendor/marked.min.js')" in s
    assert "<iframe" not in s  # viewer không render HTML (bất biến an ninh)


def test_workspace_toolbar_regroup():
    html = INDEX_HTML.read_text(encoding="utf-8")
    # preview/save per-editor trong hrow, không còn trong #wTools
    assert "openPreview('tSrc'" in html and "openPreview('tOut'" in html
    assert "saveSrc()" in html and "saveRes()" in html
    tools = html.split('id="wTools"')[1].split('id="wActions"')[0]
    assert "openPreview" not in tools and "saveTl()" not in tools
    assert "wsRenameSel" not in tools and "wsDelSel" not in tools and "fltToggle" not in tools
    assert "copyTl()" not in tools and "wrapTog()" not in tools and "findDlg" not in tools
    # header Kết quả: Full-view → Wrap → Preview → Tìm kiếm → Diff → Copy → Save
    order = ["btnFullRes", "wrapTog()", "openPreview('tOut'", "toggleFindPanel(true)",
             "openDiff()", "copyTl()", "saveRes()"]
    idx = [html.index(x) for x in order]
    assert idx == sorted(idx), "thứ tự nút header Kết quả sai"
    # khối actions căn phải, đúng thứ tự Gửi → Hủy → Dịch lại (clearTl đã gộp vào retryTl: startTl xóa trắng đầu hàm)
    acts = html.split('id="wActions"')[1].split("</span>")[0]
    ai = [acts.index(x) for x in ("sendOpen()", "cancelTl()", "retryTl()")]
    assert ai == sorted(ai), "thứ tự khối actions sai"
    assert "clearTl" not in html and "function clearTl" not in _src("workspace.js")
    assert "#wActions{margin-left:auto" in open(REPO / "web" / "css" / "app.css").read()
    # +prompts dropdown + info luôn hiện (workspace không còn <details>)
    ws = html.split('id="v-workspace"')[1].split('id="v-prompts"')[0]
    assert "<details" not in ws
    assert 'id="wExtraBtn"' in html and 'id="wExtraPanel"' in html
    assert 'id="wInfoBar"' in html and 'id="wExtraEst"' in html and 'id="wFileInfo"' in html
    css = open(REPO / "web" / "css" / "app.css").read()
    assert "flex-direction: column" in css  # prompt + file: 2 dòng trong 1 khối info, không tràn
    # filter panel neo dưới nút (relative wrapper), label mỗi dòng
    assert "flt-h" in html and html.index('id="fltPanel"') > html.index('id="fltToolBtn"')
    assert "position:relative" in html
    # tab Tài liệu tự nạp khi mở (app.js gọi; sidebar không onclick inline vì bị ghi đè)
    assert '<button data-v="docs">' in html
    assert 'onclick="loadDocList()"' in html  # chỉ còn nút ↻ refresh tay
    assert "loadDocList()" in open(REPO / "web" / "js" / "app.js").read()
    # lọc/đổi tên/xóa cùng dòng tiêu đề Tập tin, đúng thứ tự
    i_f, i_r, i_d = html.index("fltToggle"), html.index("wsRenameSel"), html.index("wsDelSel")
    assert i_f < i_r < i_d
    assert "js/batch.js" in html  # helper skip dùng chung


def test_tools_page_removed():
    # Bước 4: gỡ trang Công cụ legacy (công cụ file sống ở cột Tập tin workspace).
    html = INDEX_HTML.read_text(encoding="utf-8")
    assert '<button data-v="tools">' not in html and 'id="v-tools"' not in html
    assert '<button data-v="workspace">' not in html  # vào workspace từ card Dự án
    assert "js/tools.js" not in html
    assert not (REPO / "web" / "js" / "tools.js").exists()
    for i in ("toolCols", "toolFilesWrap", "toolFileList", "toolTabSrc", "toolTabRes",
              "toolTaskPanel", "toolBody", "toolScope", "toolFiles", "toolLog"):
        assert f'id="{i}"' not in html, f"còn sót #{i}"
    init = open(JS_DIR / "init.js").read()
    assert "loadToolFiles" not in init and "loadToolPanel" not in init
    assert "data-v=\"workspace\"" not in init and "data-v=\"tools\"" not in init
    assert "loadToolFiles" not in open(JS_DIR / "projects.js").read()
    app = _src("app.js")
    assert "tự tải lại sau ~4 giây" in app and "alert('Server" not in app  # restart 1 confirm
    st = _src("settings.js")
    assert "function loadPluginToggles" in st  # Card E sống cùng trang Cài đặt
    assert "loadPluginToggles()" in init


def test_filetools_wiring_and_safety():
    import re as _re
    html = INDEX_HTML.read_text(encoding="utf-8")
    # khối 4 nút icon cạnh Gửi AI (di chuyển cả khối được, cột Tập tin giữ nguyên 260px)
    tools = html.split('id="wTools"')[1].split('id="wActions"')[0]
    assert 'id="wFileTools"' in tools
    for fn in ("mergeOpen()", "splitOpen()", "convertOpen()", "epubOpen()"):
        assert fn in tools, f"thiếu nút {fn} trong khối công cụ"
    for i in ("mergeDlg", "splitDlg", "convertDlg", "epubDlg",
              "mergeCount", "mergeInfo", "mergeName", "mergeDel", "mergeLog",
              "splitCount", "splitInfo", "splitMax", "splitLog",
              "convertCount", "convertInfo", "convertWipe", "convertLog",
              "epubCount", "epubInfo", "epubTitleIn", "epubAuthorIn", "epubLog"):
        assert f'id="{i}"' in html, f"thiếu #{i} trong HTML"
    assert 'name="mergeOrder"' in html and 'name="convertTarget"' in html  # radio thay dropdown
    assert 'id="mergeOrder"' not in html and 'id="convertTarget"' not in html
    for dlg, title in (("mergeDlg", "mergeTitle"), ("splitDlg", "splitTitle"),
                       ("convertDlg", "convertTitle"), ("epubDlg", "epubTitle")):
        assert f'aria-labelledby="{title}"' in html  # a11y như các dialog cũ
    # nút tải lại danh sách file nằm trái nút lọc, tooltip tiếng Việt
    acts = html.split('id="wFilesWrap"')[1].split('id="wFiles"')[0]
    assert acts.index("listFiles()") < acts.index("fltToggle")
    assert 'title="Tải lại danh sách tập tin"' in acts
    assert 'title="Lọc / Sắp xếp danh sách tập tin"' in acts
    assert html.index("js/workspace.js") < html.index("js/filetools.js")  # helper sau SSOT
    assert "epubDlg" in _src("app.js")  # Esc đóng cả 4 dialog mới
    assert ".dlgLog" in open(REPO / "web" / "css" / "app.css").read()  # log trong dialog
    s = _src("filetools.js")
    for fn in ("function ftSel", "function ftPost", "function ftAfter", "function ftDropGone",
               "function ftDlgLog", "function ftDlgResult",
               "function mergeOpen", "function mergeGo",
               "function splitOpen", "function splitGo",
               "function convertOpen", "function convertGo", "function epubOpen", "function epubGo"):
        assert fn in s, f"thiếu {fn} (mỗi tính năng 1 cặp Open/Go, chung 1 helper)"
    assert "delete_source" in s  # ghép + chuyển đổi đều có checkbox xóa gốc
    assert "mergeDel" in s and "convertWipe" in s
    assert "/info" in s  # EPUB prefill tiêu đề/tác giả theo dự án
    assert "document.createElement" in s and ".textContent" in s
    non_empty = [m for m in _re.findall(r"\.innerHTML\s*=\s*([^;]+);", s)
                 if m.strip() not in ("''", '""')]
    assert not non_empty, f"filetools.js gán innerHTML không rỗng: {non_empty}"


def test_portable_buttons_wiring():
    html = INDEX_HTML.read_text(encoding="utf-8")
    s = _src("projects.js")
    assert 'data-act="export"' in s and "exportProject(" in s  # delegation, không inline slug
    assert "importProject(" in s and 'id="importFile"' in html
    assert "policy" in s  # đủ 3 nhánh cancel/replace/rename
    assert 'id="archDlg"' in html and 'aria-labelledby="archTitle"' in html
    assert 'id="archRows"' in html and 'id="archEmpty"' in html  # tbody + p tách riêng
    assert "openArch" in html and "archRestore(" in s and "archDel(" in s
    css = open(REPO / "web" / "css" / "app.css").read()
    assert "#archTable" in css
    assert "#archDlg{width:75vw" in css  # kho 75% màn hình, căn giữa


def test_diff_wiring_and_safety():
    import re as _re
    html = INDEX_HTML.read_text(encoding="utf-8")
    assert "openDiff()" in html and 'id="diffDlg"' in html
    assert 'aria-labelledby="diffTitle"' in html and 'aria-label="Đóng so sánh"' in html
    assert "js/diff.js" in html
    s = _src("diff.js")
    assert "document.createElement" in s and ".textContent" in s
    non_empty = [m for m in _re.findall(r"\.innerHTML\s*=\s*([^;]+);", s)
                 if m.strip() not in ("''", '""')]
    assert not non_empty, f"diff.js gán innerHTML không rỗng: {non_empty}"
    assert "loadScriptOnce('vendor/diff_match_patch.js')" in s
    assert "diff_linesToChars_" in s and "Diff_Timeout" in s
    assert "<iframe" not in s
    assert 'id="diffWrapBtn"' in html and "diffWrapTog()" in s  # wrap content cạnh chọn cột


def test_sidebar_svg_no_color_emoji():
    import re as _re
    html = INDEX_HTML.read_text(encoding="utf-8")
    nav = html.split('<nav id="side">')[1].split('</nav>')[0]
    assert "<svg" in nav and 'stroke="currentColor"' in nav  # icon SVG đơn sắc, cùng họ icon có sẵn
    color_emoji = r'[\U0001F300-\U0001FAFF]'
    assert not _re.search(color_emoji, nav)  # sidebar không emoji màu
    assert not _re.search(color_emoji, html)  # cả trang không emoji màu
    assert not _re.search(color_emoji, _all_js())  # toast/tlog/text không emoji màu


def test_mobile_drawer():    # Màn hẹp: sidebar thành drawer (nút 3 gạch), không choán màn hình.
    html = INDEX_HTML.read_text(encoding="utf-8")
    assert 'id="navFab"' in html and "navToggle()" in html
    css = open(REPO / "web" / "css" / "app.css").read()
    assert "#navFab{display:none" in css.replace(" ", "")  # desktop ẩn
    assert "body.navopen #side" in css  # mở drawer
    assert "translateX(-105%)" in css  # drawer trượt ngoài màn hình
    assert "function navToggle" in _src("app.js")
    assert "classList.remove('navopen')" in _src("app.js")  # Esc + chọn menu đóng drawer


def test_icon_buttons_borderless():
    # Nút icon: bỏ border/box, icon to để nhận biết; EPUB là icon 100% không viền.
    html = INDEX_HTML.read_text(encoding="utf-8")
    assert 'class="icon-btn icon-epub"' in html
    css = open(REPO / "web" / "css" / "app.css").read()
    import re as _re2
    nospace = _re2.sub(r"\s+", "", css)
    assert ".icon-btn{display:inline-flex" in nospace
    assert "border:0" in nospace and "background:transparent" in nospace
    assert ".icon-btnsvg{width:20px" in nospace  # icon 16px -> 20px
    assert ".icon-btn.icon-epubsvg{width:28px" in nospace


def test_prompt_open_on_select_with_dirty_check():
    html = INDEX_HTML.read_text(encoding="utf-8")
    assert 'id="prList"' in html and 'onclick="loadPrompt()"' not in html  # bỏ nút Mở thừa thao tác
    s = _src("prompts.js")
    assert "openPrompt" in s and "_prOrig" in s and "confirm(" in s  # dirty-check: hỏi lưu hay bỏ
    assert "prList" in open(JS_DIR / "init.js").read()  # hook onchange dropdown


def test_project_dropdown_shows_title():
    s = _src("projects.js")
    assert "p.title||p.slug" in s  # dropdown hiện title (đổi tên là thấy ngay), value vẫn là slug
    assert "options" in s  # giữ lựa chọn đang mở khi rebuild sau đổi tên


def test_sprovsel_reloads_detail():
    i = _src("init.js")
    assert "$('sProvSel').onchange" in i and "loadProvDetail" in i  # đổi provider -> nạp lại form
    assert "sProvSel').onchange" not in _src("settings.js")  # không gán trùng lặp


def test_prompt_placeholder_info():
    html = INDEX_HTML.read_text(encoding="utf-8")
    assert "{{source_text}}" in html and "{{glossary_terms}}" in html  # khối thông tin dưới editor
    assert "assets/glossary.txt" in html  # nguồn thuật ngữ thật (main.py:_glossary_for_chunk)
    assert "translation_guidelines" not in html and "project_summary" not in html  # không bịa biến không tồn tại


def test_history_ids_and_safe_render():
    html = INDEX_HTML.read_text(encoding="utf-8")
    assert '<button data-v="logs">' in html and 'id="v-logs"' in html  # view Sidebar riêng, trên Tài liệu
    for i in ("histKind", "histStatus", "histQ", "histDay", "histBtn", "histRows",
              "histMsg", "histClear7", "histClearAll", "histWrap"):
        assert f'id="{i}"' in html  # luật dangling-ref: $() nào cũng phải có trong HTML
    assert html.index('id="histRows"') > html.index('id="v-logs"')  # card nằm trong view logs, không còn ở Dự Án
    assert "js/history.js" in html  # load trước init.js
    s = _src("history.js")
    assert ".textContent" in s and "innerHTML" not in s.replace("box.innerHTML = ''", "")
    assert "navigator.clipboard" in s and "execCommand('copy')" in s  # fallback copy
    assert ".sort(" in s  # sort chung runs+events theo ts, không render runs trước
    assert "slice(0, 200)" not in s and "slice(0, 20)" not in s  # hiện TẤT CẢ dòng đã tải (chỉ còn slice(0, 80) cắt chuỗi error)
    assert "limit=1000" in s and "lịch sử gần đây" in s  # phạm vi nói rõ, không giả vờ full-search
    assert 'value="cancelled"' not in html  # tool không sinh cancelled → không có option riêng
    assert "wProj" not in s  # không lọc project tự động (vòng 4: nguyên nhân vụ "11 dòng")
    css = open(REPO / "web" / "css" / "app.css").read()
    assert "#histWrap{overflow:auto" in css  # khung scroll vừa màn hình


def test_shift_select_shared_helper():
    batch, ws = _src("batch.js"), _src("workspace.js")
    for fn in ("function selRange", "function fileListTog", "function fileListSync",
               "function fileListSelAll", "function renderFileRows",
               "function createFileList", "function toolPruneSel"):
        assert fn in batch  # logic file-list + factory sống trong batch.js
    s = ws
    assert "function selRange" not in s  # cấm copy khối sang workspace
    assert "function renderFileRows" not in s
    assert "function fileListTog" not in s
    assert "function wsTog(" not in s  # toggle qua factory
    assert "function wsSelAll(" not in s
    assert "createFileList(" in s  # dựng list từ factory chung
    assert "const _sel" not in ws  # 1 store trung tâm
    assert "let _wsAnchor" not in ws  # anchor vào factory
    assert "function selEnsure" in _src("app.js")
    assert "function wsRow(" not in ws  # render chuỗi inline cũ đã xóa (wsRowClick ở lại)
    assert "_wsList.selAll()" in INDEX_HTML.read_text(encoding="utf-8")


def test_source_pane_is_full_editor():
    html = INDEX_HTML.read_text(encoding="utf-8")
    assert '<textarea class="pane" id="tSrc"' in html  # nguồn là textarea editor
    assert '<textarea class="pane" id="tOut"' in html  # kết quả là textarea editor
    assert 'contenteditable="true"' not in html  # Bước 2: bỏ contenteditable
    assert "copySrc()" in html  # nút copy nguồn cạnh preview/save
    ws = _src("workspace.js")
    assert "function copySrc()" in ws
    assert "getElementById('tSrc')" in html or 'placeholder="Nội dung nguồn' in html
    fr = _src("findreplace.js")
    assert "setSelectionRange" in fr  # textarea: selection thật, không <mark>/innerHTML
    assert "pane.innerHTML=html" not in fr
    css = open(REPO / "web" / "css" / "app.css").read()
    assert "textarea.pane" in css


def test_project_memory_and_dirty_guard():
    s = _src("projects.js")
    assert "function esc(s)" in s  # helper escape dùng chung (settings/workspace/findreplace đều gọi)
    assert "ct_proj" in s and "function persistProj" in s  # nhớ project qua F5/restart
    assert "removeItem('ct_proj')" in s  # neo trỏ project đã mất: xóa, về rỗng
    assert "function setProject" in s and "goProjects" not in s  # nút Đổi dự án đã bỏ: đi lại bằng sidebar
    assert "wsDirty()" in s  # đổi project khi pane bẩn: hỏi trước
    assert "if(setProject(slug))" in s  # goWS: set trước bấm tab sau, guard không nổ toast oan
    assert "_projTitles" in s and "function paintProjName" in s  # nhãn hiện tên sách, không hiện slug
    html = INDEX_HTML.read_text(encoding="utf-8")
    assert 'id="wProjName"' in html  # nhãn thay dropdown
    assert "Đổi dự án" not in html  # nút đã bỏ
    assert html.index('id="wProjName"') < html.index('id="wInfoBar"')  # tên dự án cùng hàng info Prompt
    assert 'id="wProj"' not in html  # dropdown đã gỡ
    i = open(JS_DIR / "init.js").read()
    assert "setProject(sv" in i  # boot mở đúng project đang làm
    assert "function bootProject" in i  # retry khi server chưa lên sau restart
    assert 'data-v="workspace"' not in i  # vào workspace từ card Dự án, không còn guard nút sidebar
    assert "beforeunload" in i and "_prOrig" in i  # F5/đóng/restart khi còn bẩn mới hỏi
    assert "_paneSaved" in _src("workspace.js")  # baseline pane Nguồn/Kết quả


def test_delete_scope_dialog():
    html = INDEX_HTML.read_text(encoding="utf-8")
    assert 'id="delDlg"' in html and 'aria-labelledby="delTitle"' in html
    assert 'name="delScope"' in html and 'value="pair"' in html
    for i in ("delCount", "delPairNote", "delSideLbl"):
        assert f'id="{i}"' in html  # luật dangling-ref
    assert "wsDelGo()" in html
    s = _src("workspace.js")
    assert "function wsDelGo" in s and "&side=${side}" in s  # side-only qua query
    assert "delScope" in s and "cả cặp cùng tên nếu có" not in s  # hết confirm 1 câu chung chung


def test_file_list_tabs_restored():
    # Khôi phục khối tập tin cũ: 2 tab Nguồn/Kết quả, một list, checkbox luôn hiện.
    html = INDEX_HTML.read_text(encoding="utf-8")
    assert 'id="wTabsRow"' in html and 'id="wTabSrc"' in html and 'id="wTabRes"' in html
    assert 'id="wFileList"' in html
    assert "wsTab('sources')" in html
    assert 'id="rnDlg"' in html and 'id="rnGo"' in html  # batch rename đầy đủ như cũ
    for gone in ("wBatchToggleBtn", "wBatchRow", "wSrcList", "wResList",
                 "mergeSide", "splitSide", "convertSide"):
        assert gone not in html, f"còn sót UI unified: {gone}"
    s = _src("workspace.js")
    assert "let _wsTab='sources'" in s and "function wsTab(t)" in s
    assert "function rnOpen" in s and "function rnExec" in s
    for gone in ("isBatchMode", "actionFiles", "wsSelSources", "_docList", "toggleBatchMode"):
        assert gone not in s, f"còn sót logic unified: {gone}"


def test_editor_download_and_rename_scope():
    html = INDEX_HTML.read_text(encoding="utf-8")
    assert "dlSrc()" in html and "dlRes()" in html
    # nút tải nằm giữa copy và lưu ở cả 2 header editor
    assert html.index("copySrc()") < html.index("dlSrc()") < html.index("saveSrc()")
    assert html.index("copyTl()") < html.index("dlRes()") < html.index("saveRes()")
    s = _src("workspace.js")
    assert "function dlSide" in s and "createObjectURL" in s  # tải client-side, không qua server
    assert "chưa lưu vào server" in s  # tải khi pane bẩn: hỏi trước
    assert "wsRenameOne(f,n,side)" in s and "CẢ CẶP" in s  # đổi 1 file: hỏi cả cặp hay 1 bên
    html = INDEX_HTML.read_text(encoding="utf-8")
    assert html.index("js/batch.js") < html.index("js/workspace.js")  # khối chung load trước
    assert "js/tools.js" not in html  # trang Công cụ đã gỡ (Bước 4)


def test_b7_accessibility_minimal():
    # B7-lite: focus-visible + aria-live cho trạng thái dịch/toast, không đổi markup rộng.
    css = (REPO / "web" / "css" / "app.css").read_text(encoding="utf-8")
    html = INDEX_HTML.read_text(encoding="utf-8")
    app = _src("app.js")
    assert ":focus-visible" in css
    assert 'id="wMsg" role="status" aria-live="polite"' in html
    assert 'id="wProg"' in html and 'aria-live="polite"' in html
    assert "setAttribute('aria-live','polite')" in app and "setAttribute('role','status')" in app
