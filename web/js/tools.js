// --- Dialog Công cụ: render động từ /api/plugins (chỉ plugin đang bật) ---
let _toolPlugins = [];
async function openToolDlg() {
    _toolPlugins = (await fetch('/api/plugins').then(J)).plugins || [];
    const box = $('toolBody');
    box.innerHTML = '';
    if (!_toolPlugins.length) {
        const p = document.createElement('p');
        p.textContent = 'Chưa có plugin nào đang bật (xem Cài đặt → Plugin).';
        box.appendChild(p);
    }
    _toolPlugins.forEach(p => {
        const h = document.createElement('h4');
        h.textContent = p.name;
        box.appendChild(h);
        Object.entries(p.actions || {}).forEach(([act, a]) => {
            const b = document.createElement('button');
            b.className = 'btn';
            b.textContent = a.label || act;
            b.title = a.description || '';
            b.onclick = () => runToolAction(p.id, act);
            box.appendChild(b);
        });
    });
    // Prefill EPUB từ info project (endpoint .../info đã có)
    try {
        const info = await fetch('/api/projects/' + encodeURIComponent($('wProj').value) + '/info').then(J);
        if ($('toolTitle')) $('toolTitle').value = info.title || '';
        if ($('toolAuthor')) $('toolAuthor').value = info.author || '';
    } catch (e) {}
    const n = _sel ? _sel.size : 0;
    _toolSel = _sel ? [..._sel] : [];
    _toolExpanded = false;
    renderScope();
    toolDlg.showModal();
}
// Scope thu gọn/mở rộng (§17.F1): (+N nữa) là link toggle, render bằng textContent
let _toolSel = [], _toolExpanded = false;
function renderScope() {
    const n = _toolSel.length;
    if ($('toolScope')) $('toolScope').textContent = n ? `Đã chọn ${n} file` : 'Chưa chọn file nào';
    const box = $('toolFiles');
    if (!box) return;
    box.innerHTML = '';
    if (!n) {
        box.textContent = 'EPUB build toàn bộ results/; convert cần chọn file trước.';
        return;
    }
    const show = _toolExpanded ? _toolSel : _toolSel.slice(0, 5);
    box.textContent = show.join(', ');
    if (n > 5) {
        const b = document.createElement('button');
        b.type = 'button';
        b.style.cssText = 'background:none;border:none;color:#2563eb;cursor:pointer;padding:0';
        b.textContent = _toolExpanded ? ' (gộp lại)' : `… (+${n - 5} nữa)`;
        b.onclick = () => { _toolExpanded = !_toolExpanded; renderScope(); };
        box.appendChild(b);
    }
}
async function runToolAction(pid, act) {
    const body = { project: $('wProj').value, files: _sel ? [..._sel] : [],
        side: $('toolSide') ? $('toolSide').value : 'sources',
        target: $('toolTarget') ? $('toolTarget').value : 'md',
        title: $('toolTitle') ? $('toolTitle').value : '',
        author: $('toolAuthor') ? $('toolAuthor').value : '',
        delete_source: $('toolDelete') ? $('toolDelete').checked : false };
    if (pid === 'convert' && !body.files.length) {
        toast('Chọn file trước khi chuyển đổi.', true);
        return; // không bắn request vô nghĩa (§14.P2)
    }
    try {
        const r = await fetch(`/api/plugins/${encodeURIComponent(pid)}/${encodeURIComponent(act)}`,
            { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).then(J);
        if (r.path) { // plugin sinh file → link tải
            const a = document.createElement('a');
            a.href = `/api/plugins/${encodeURIComponent(pid)}/download?project=${encodeURIComponent(body.project)}&file=${encodeURIComponent(r.path.split('/').pop())}`;
            a.textContent = 'Tải ' + r.path.split('/').pop() + (r.chapters ? ` (${r.chapters} chương)` : '');
            a.className = 'btn pri';
            $('toolResult').innerHTML = '';
            $('toolResult').appendChild(a);
        } else { // convert: render chi tiết từng file (§14.A) thay vì chỉ toast count
            const lines = (r.converted || []).map(c => `${c.old} → ${c.new}`)
                .concat((r.deleted || []).map(d => `đã xóa ${d}`))
                .concat(Object.entries(r.errors || {}).map(([f, e]) => `${f}: LỖI — ${e}`))
                .concat((r.skipped || []).map(f => `${f}: bỏ qua (không phải text)`));
            const box = $('toolResult');
            box.innerHTML = '';
            const ul = document.createElement('ul');
            (lines.length ? lines : ['Không có gì để chuyển.']).forEach(t => {
                const li = document.createElement('li');
                li.textContent = t;
                ul.appendChild(li);
            });
            box.appendChild(ul);
            toast(`Xong: ${r.converted ? r.converted.length : 0} chuyển.`);
        }
        listFiles();
    } catch (e) { toast(e.message, true); }
}
// --- Khối bật/tắt ở Cài đặt: render cả plugin bật lẫn tắt (contract §12.4) ---
async function loadPluginToggles() {
    const box = $('plugList');
    if (!box) return;
    const d = await fetch('/api/plugins').then(J);
    box.innerHTML = '';
    const rows = [...(d.plugins || []).map(p => ({ ...p, on: true })),
                  ...(d.disabled || []).map(p => ({ ...p, on: false })),
                  ...(d.broken || []).map(p => ({ ...p, on: false, broken: true }))];
    rows.forEach(p => {
        const lab = document.createElement('label');
        const cb = document.createElement('input');
        cb.type = 'checkbox'; cb.checked = p.on;
        if (p.broken) cb.disabled = true; // import hỏng: không bật được, xem log server
        cb.onchange = async () => {
            await fetch('/api/plugins/' + encodeURIComponent(p.id),
                { method: 'PUT', headers: { 'Content-Type': 'application/json' },
                  body: JSON.stringify({ enabled: cb.checked }) }).then(J);
            toast(p.name + (cb.checked ? ' đã bật.' : ' đã tắt.')); // hot-toggle, không restart
        };
        lab.appendChild(cb);
        lab.appendChild(document.createTextNode(' ' + p.name + (p.broken ? ' (lỗi import — xem log server)' : '') + (p.description ? ' — ' + p.description : '')));
        box.appendChild(lab);
    });
}
