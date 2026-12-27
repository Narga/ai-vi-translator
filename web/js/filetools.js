// --- Khối công cụ file cạnh nút Gửi AI: 1 helper chung + 4 tác vụ ---
// Selection duy nhất (SSOT) là _wsList (workspace.js); backend plugins/* giữ nguyên
// trừ merge thêm delete_source. Mỗi dialog có log tiến trình riêng, ở lại mở khi xong.
function ftSel() {
    return { files: wsSel(), side: _wsTab };
}
async function ftPost(pid, act, body) {
    return fetch(`/api/plugins/${encodeURIComponent(pid)}/${encodeURIComponent(act)}`,
        { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).then(J);
}
// Log terminal + toast + refresh list tại chỗ sau mỗi tác vụ.
function ftAfter(msg, isErr) {
    tlog(msg, isErr ? 'err' : 'ok');
    toast(msg, isErr);
    listFiles();
}
// Log tiến trình trong dialog (div + textContent + autoscroll, cap 100 dòng).
function ftDlgLog(id, msg, isErr) {
    const box = $(id);
    if (!box) return;
    const d = document.createElement('div');
    if (isErr) d.className = 'err';
    d.textContent = msg;
    box.appendChild(d);
    while (box.children.length > 100) box.removeChild(box.firstChild);
    box.scrollTop = box.scrollHeight;
}
// Gỡ file đã mất khỏi selection + tham chiếu editor (tránh editor mồ côi,
// cùng logic wsDelOne: giữ nội dung nháp, bấm Lưu lúc này sẽ báo chưa mở file).
function ftDropGone(names) {
    const sel = selEnsure();
    (names || []).forEach(f => {
        sel.delete(f);
        if (_wsSrc === f) _wsSrc = null;
        if (_wsRes === f) _wsRes = null;
    });
}
// Chi tiết từng file vào log dialog (convert/chia/ghép chung 1 dạng).
function ftDlgResult(id, r) {
    (r.converted || []).forEach(c => ftDlgLog(id, `${c.old} → ${c.new}`));
    (r.split || []).forEach(s => ftDlgLog(id, `${s.old} → ${s.new.length} phần`));
    (r.deleted || []).forEach(f => ftDlgLog(id, `đã xóa ${f}`));
    (r.skipped || []).forEach(f => ftDlgLog(id, `${f}: bỏ qua`));
    Object.entries(r.errors || {}).forEach(([f, e]) => ftDlgLog(id, `${f}: LỖI — ${e}`, true));
}
// --- Ghép file ---
function mergeOpen() {
    if (rejectWhileRunning()) return;
    const { files } = ftSel();
    if (files.length < 2) { toast('Chọn ít nhất 2 file để ghép.', true); return; }
    $('mergeCount').textContent = `${files.length} file`;
    $('mergeInfo').textContent = files.join(', ');
    $('mergeLog').innerHTML = '';
    const f0 = files[0], dot = f0.lastIndexOf('.');
    $('mergeName').value = (dot > 0 ? f0.slice(0, dot) : f0) + '_gop' + (dot > 0 ? f0.slice(dot) : '.txt');
    mergeDlg.showModal();
}
async function mergeGo() {
    if (rejectWhileRunning()) return;
    const { files, side } = ftSel();
    const order = document.querySelector('input[name=mergeOrder]:checked').value;
    const body = { project: wsProj(), files, side, order,
        name: $('mergeName').value.trim(), delete_source: $('mergeDel').checked };
    ftDlgLog('mergeLog', `▶ Bắt đầu ghép ${files.length} file…`);
    try {
        const r = await ftPost('splitmerge', 'merge', body);
        const sel = selEnsure(); // selection trỏ đúng file vừa sinh
        sel.clear(); sel.add(r.merged);
        ftDropGone(r.deleted); // xóa gốc: gỡ tham chiếu editor kẻo mồ côi
        ftDlgLog('mergeLog', `Xong: ${r.parts} file → ${r.merged}.`);
        ftDlgResult('mergeLog', r);
        ftAfter(`Đã ghép ${r.parts} file → ${r.merged}.`, Object.keys(r.errors || {}).length > 0);
    } catch (e) {
        ftDlgLog('mergeLog', `LỖI — ${e.message}`, true);
        ftAfter(`Ghép lỗi: ${e.message}`, true);
    }
}
// --- Chia file ---
function splitOpen() {
    if (rejectWhileRunning()) return;
    const { files } = ftSel();
    if (!files.length) { toast('Chọn file trước khi chia.', true); return; }
    $('splitCount').textContent = `${files.length} file`;
    $('splitInfo').textContent = files.join(', ');
    $('splitLog').innerHTML = '';
    if (!$('splitMax').value) $('splitMax').value = ($('sMax') && $('sMax').value) || 16000;
    splitDlg.showModal();
}
async function splitGo() {
    if (rejectWhileRunning()) return;
    const { files, side } = ftSel();
    const max_chars = parseInt($('splitMax').value, 10);
    ftDlgLog('splitLog', `▶ Bắt đầu chia ${files.length} file…`);
    try {
        const r = await ftPost('splitmerge', 'split', { project: wsProj(), files, side, max_chars });
        const sel = selEnsure(); // selection trỏ các phần vừa sinh
        sel.clear();
        (r.split || []).forEach(s => (s.new || []).forEach(n => sel.add(n)));
        ftDlgLog('splitLog', `Xong: chia ${r.split.length} file.`);
        ftDlgResult('splitLog', r);
        ftAfter(`Chia xong ${r.split.length} file.`, Object.keys(r.errors || {}).length > 0);
    } catch (e) {
        ftDlgLog('splitLog', `LỖI — ${e.message}`, true);
        ftAfter(`Chia lỗi: ${e.message}`, true);
    }
}
// --- Chuyển đổi định dạng ---
function convertOpen() {
    if (rejectWhileRunning()) return;
    const { files } = ftSel();
    if (!files.length) { toast('Chọn file trước khi chuyển đổi.', true); return; }
    $('convertCount').textContent = `${files.length} file`;
    $('convertInfo').textContent = files.join(', ');
    $('convertLog').innerHTML = '';
    convertDlg.showModal();
}
async function convertGo() {
    if (rejectWhileRunning()) return;
    const { files, side } = ftSel();
    const body = { project: wsProj(), files, side,
        target: document.querySelector('input[name=convertTarget]:checked').value,
        delete_source: $('convertWipe').checked };
    ftDlgLog('convertLog', `▶ Bắt đầu chuyển ${files.length} file…`);
    try {
        const r = await ftPost('convert', 'convert', body);
        const sel = selEnsure(); // old → new, giữ các chọn khác
        (r.converted || []).forEach(c => { sel.delete(c.old); sel.add(c.new); });
        ftDropGone(r.deleted); // xóa gốc: gỡ tham chiếu editor kẻo mồ côi
        ftDlgLog('convertLog', `Xong: chuyển ${r.converted.length} file.`);
        ftDlgResult('convertLog', r);
        ftAfter(`Chuyển xong ${r.converted.length} file.`, Object.keys(r.errors || {}).length > 0);
    } catch (e) {
        ftDlgLog('convertLog', `LỖI — ${e.message}`, true);
        ftAfter(`Chuyển đổi lỗi: ${e.message}`, true);
    }
}
// --- Đóng sách EPUB: dialog sửa tiêu đề/tác giả, prefill theo dự án ---
async function epubOpen() {
    if (rejectWhileRunning()) return;
    const sel = new Set(wsSel());
    const files = _lists.results.filter(f => sel.has(f));
    if (!files.length) { toast('Chọn ít nhất 1 file ở tab Kết quả để đóng EPUB.', true); return; }
    $('epubCount').textContent = `${files.length} file`;
    $('epubInfo').textContent = files.join(', ');
    $('epubLog').innerHTML = '';
    try { // prefill tiêu đề/tác giả theo dự án, sửa được trước khi tạo
        const info = await fetch('/api/projects/' + encodeURIComponent(wsProj()) + '/info').then(J);
        $('epubTitleIn').value = info.title || '';
        $('epubAuthorIn').value = info.author || '';
    } catch (e) {}
    epubDlg.showModal();
}
async function epubGo() {
    if (rejectWhileRunning()) return;
    const sel = new Set(wsSel());
    const files = _lists.results.filter(f => sel.has(f));
    if (!files.length) { toast('Chọn ít nhất 1 file ở tab Kết quả để đóng EPUB.', true); return; }
    ftDlgLog('epubLog', `▶ Đóng sách từ ${files.length} file…`);
    try {
        const r = await ftPost('epub', 'build', { project: wsProj(), files,
            title: $('epubTitleIn').value.trim(), author: $('epubAuthorIn').value.trim() });
        const a = document.createElement('a');
        a.href = `/api/plugins/epub/download?project=${encodeURIComponent(wsProj())}&file=${encodeURIComponent(r.path.split('/').pop())}`;
        a.textContent = 'Tải ' + r.path.split('/').pop() + ` (${r.chapters} chương)`;
        a.className = 'btn pri';
        $('epubLog').appendChild(a);
        ftDlgLog('epubLog', `Xong: ${r.path} (${r.chapters} chương).`);
        $('wBulkMsg').innerHTML = '';
        $('wBulkMsg').appendChild(a.cloneNode(true));
        ftAfter(`EPUB xong: ${r.path} (${r.chapters} chương).`);
    } catch (e) {
        ftDlgLog('epubLog', `LỖI — ${e.message}`, true);
        ftAfter(`EPUB lỗi: ${e.message}`, true);
    }
}
