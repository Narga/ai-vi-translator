// --- Preview Markdown/HTML on-demand (modal <dialog>, xem docs/18 §3) ---
// .md → marked + DOMPurify trong .doc-markdown; .html → iframe sandbox câm script.
// Mọi chuỗi động (title/filename) gán bằng textContent, KHÔNG innerHTML.
async function openPreview(paneId, label) {
    const pane = $(paneId);
    if (!pane) return;
    const text = ('value' in pane ? pane.value : pane.textContent) || '';
    if (!text.trim()) { toast('Không có nội dung để preview', true); return; }
    const fname = (typeof _wsSrc !== 'undefined' && _wsSrc) ? _wsSrc
        : (typeof _wsRes !== 'undefined' && _wsRes) ? _wsRes : '';
    // 1. Nhận dạng định dạng: đuôi xác định trước, heuristic dự phòng cho ext lạ/trống
    let format = 'markdown';
    const ext = fname ? (fname.split('.').pop() || '').toLowerCase() : '';
    if (ext === 'md' || ext === 'markdown') {
        format = 'markdown';
    } else if (ext === 'html' || ext === 'htm' || ext === 'xhtml') {
        format = 'html';
    } else {
        // .txt / không đuôi / ext lạ: soi nội dung (file webnovel lưu .txt chứa HTML)
        const hasDoc = /<!DOCTYPE html>|<html[\s>]|<body[\s>]/i.test(text);
        const nStruct = (text.match(/<(div|p|h[1-6]|section|article|table|ul|ol)[>\s]/gi) || []).length;
        if (hasDoc || nStruct >= 3) format = 'html';
    }
    // 2. Lazy-load vendor đúng nhánh cần (lỗi tải → fallback <pre> + toast, không crash)
    const prevBtn = document.activeElement;
    const body = $('prevBody');
    $('prevTitle').textContent = 'Preview — ' + label;
    $('prevSub').textContent = (fname ? fname + ' • ' : '') + (format === 'html' ? 'HTML' : 'Markdown');
    body.innerHTML = '';
    const fallbackPre = msg => {
        toast(msg, true);
        const pre = document.createElement('pre');
        pre.style.whiteSpace = 'pre-wrap';
        pre.textContent = text;
        body.appendChild(pre);
        prevDlg.showModal();
        $('prevClose').focus();
        prevDlg.onclose = () => { if (prevBtn && prevBtn.focus) prevBtn.focus(); };
    };
    try {
        await loadScriptOnce('vendor/marked.min.js');
        if (format === 'markdown') await loadScriptOnce('vendor/dompurify.min.js');
    } catch (e) { fallbackPre('Không tải được vendor, hiển thị văn bản thô: ' + e.message); return; }
    // 3. Dựng dialog (textContent cho mọi chuỗi động)
    body.innerHTML = '';
    if (format === 'markdown') {
        const div = document.createElement('div');
        div.className = 'doc-markdown';
        // Khớp backend (core/convert.py): mỗi dòng không rỗng = 1 <p>, không <br/>.
        // marked gộp \n đơn trong 1 khối nên tách trước khi parse.
        const norm = text.split(/\n{2,}/).map(b => b.split(/\n/).join('\n\n')).join('\n\n');
        div.innerHTML = DOMPurify.sanitize(marked.parse(norm));
        body.appendChild(div);
    } else {
        const fr = document.createElement('iframe');
        fr.setAttribute('sandbox', '');
        fr.setAttribute('referrerpolicy', 'no-referrer');
        fr.style.cssText = 'width:100%;height:60vh;border:none;display:block;';
        body.appendChild(fr);
        prevDlg.showModal();
        $('prevClose').focus();
        fr.srcdoc = text; // gán sau khi vào DOM (tránh timing issue)
        prevDlg.onclose = () => { if (prevBtn && prevBtn.focus) prevBtn.focus(); };
        return;
    }
    prevDlg.showModal();
    $('prevClose').focus();
    prevDlg.onclose = () => { if (prevBtn && prevBtn.focus) prevBtn.focus(); };
}
