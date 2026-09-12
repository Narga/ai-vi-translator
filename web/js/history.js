// Nhật ký vận hành (view Sidebar riêng, D9): đọc GET /api/history, gộp runs+events ở client.
// Hiển thị TẤT CẢ dòng đã tải (cap 1000/nguồn ở server là lưới an toàn, dọn tay là chính) —
// lọc khi cần, khung #histWrap scroll (CSS) chứ không cắt bớt ở JS.
// Không lọc project tự động (vòng 4: đó là lý do bảng chỉ hiện 11 dòng — user tưởng mất log);
// project hiện trong từng dòng + tìm được bằng ô search.
async function loadHistory() {
    const box = $('histRows');
    if (!box) return;
    const kind = $('histKind').value, status = $('histStatus').value;
    const kw = $('histQ').value.trim().toLowerCase();
    const day = $('histDay').value;  // 'yyyy-mm-dd' hoặc ''
    let d;
    try { d = await fetch('/api/history?limit=1000').then(J); }
    catch (e) { $('histMsg').textContent = 'Không tải được lịch sử: ' + e.message; return; }
    // runs (AI, từ app.db) → chuẩn hóa về cùng shape events để render 1 bảng
    const fromRuns = (d.runs || []).map(r => ({ ts: r.finished_at || r.started_at || '',
        kind: 'ai', project: r.project, label: (r.provider || '') + '/' + (r.model || '') + ': ' + (r.file || ''),
        status: r.status === 'success' ? 'ok' : r.status, error: r.error || '' }));
    // 'cancelled' không có trong dropdown: tool action không có cơ chế hủy,
    // trạng thái này chỉ sinh từ AI runs (hủy phiên dịch) → các dòng đó hiện khi
    // không lọc status. Không thêm option cho trạng thái không có nguồn sinh ở tool.
    const rows = fromRuns.concat(d.events || [])
        .filter(r => (!kind || r.kind === kind)
                 && (!status || r.status === status)
                 && (!kw || ((r.project || '') + ' ' + (r.label || '') + ' ' + (r.error || '')).toLowerCase().includes(kw))
                 && (!day || (r.ts || '').indexOf(day) === 0))
        .sort((a, b) => ((b.ts || '') < (a.ts || '') ? -1 : ((b.ts || '') > (a.ts || '') ? 1 : 0)));
    box.innerHTML = '';
    // Nói rõ phạm vi: lịch sử gần đây (≤1000 dòng/nguồn, cũ hơn tự prune), không phải tìm kiếm toàn bộ.
    $('histMsg').textContent = rows.length
        ? rows.length + ' dòng (lịch sử gần đây: tối đa 1000 dòng mỗi loại, cũ hơn tự prune — xóa tay khi đầy).'
        : 'Chưa có lịch sử.';
    rows.forEach(r => box.appendChild(histRow(r)));
}
function histRow(r) {
    const tr = document.createElement('tr');
    const tdT = document.createElement('td'); tdT.textContent = r.ts || ''; tr.appendChild(tdT);
    const tdL = document.createElement('td');
    tdL.textContent = (r.kind === 'ai' ? '[AI] ' : '[Tool] ') + (r.project ? r.project + '/' : '') + r.label;
    tr.appendChild(tdL);
    const tdS = document.createElement('td');
    tdS.textContent = r.status + (r.error ? ' — ' + r.error.slice(0, 80) : ''); tr.appendChild(tdS);
    const tdC = document.createElement('td');
    const b = document.createElement('button');
    b.type = 'button'; b.className = 'btn'; b.textContent = 'Copy'; b.title = 'Copy dòng log để gửi dev';
    b.onclick = () => histCopy(r, b);
    tdC.appendChild(b); tr.appendChild(tdC);
    return tr;
}
async function histCopy(r, btn) {
    const text = `[${r.ts}] ${r.kind} ${r.project || ''}/${r.label} ${r.status}` + (r.error ? `\n${r.error}` : '');
    try { await navigator.clipboard.writeText(text); }
    catch (e) { // fallback khi clipboard API bị chặn
        const ta = document.createElement('textarea');
        ta.value = text; document.body.appendChild(ta); ta.select();
        try { document.execCommand('copy'); } catch (_e) {}
        ta.remove();
    }
    const old = btn.textContent; btn.textContent = 'Đã copy';
    setTimeout(() => { btn.textContent = old; }, 1200);
}
async function histClear(all) {
    // Chỉ xóa tool events (D9) — nhãn nút và message đã nói rõ, không dùng chữ "toàn bộ lịch sử".
    if (!confirm(all ? 'Xóa hết log Tool? Lịch sử AI giữ lại. Không hoàn tác được.'
                     : 'Xóa log Tool cũ hơn 7 ngày? Lịch sử AI giữ lại.')) return;
    try {
        const r = await fetch('/api/history', { method: 'DELETE',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(all ? { all: true } : { before_days: 7 }) }).then(J);
        toast('Đã xóa ' + r.deleted_count + ' dòng log Tool.');
    } catch (e) { toast(e.message, true); return; }
    loadHistory();
}
