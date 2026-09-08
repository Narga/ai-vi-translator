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
    if ($('toolScope')) $('toolScope').textContent = n ? `${n} file đã chọn` : 'toàn bộ results/';
    toolDlg.showModal();
}
async function runToolAction(pid, act) {
    const body = { project: $('wProj').value, files: _sel ? [..._sel] : [],
        side: $('toolSide') ? $('toolSide').value : 'sources',
        target: $('toolTarget') ? $('toolTarget').value : 'md',
        title: $('toolTitle') ? $('toolTitle').value : '',
        author: $('toolAuthor') ? $('toolAuthor').value : '' };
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
        } else {
            toast(`Xong: ${r.converted ? r.converted.length : 0} chuyển, bỏ qua ${r.skipped ? r.skipped.length : 0}.`);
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
