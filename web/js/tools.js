// --- Dialog Công cụ: render động từ /api/plugins (chỉ plugin đang bật) ---
let _toolPlugins = [];
async function openToolDlg() {
    _toolPlugins = (await fetch('/api/plugins').then(J)).plugins || [];
    const box = $('toolBody');
    box.innerHTML = '';
    if ($('toolLog')) $('toolLog').innerHTML = '';
    if ($('toolResult')) $('toolResult').innerHTML = '';
    if (!_toolPlugins.length) {
        const p = document.createElement('p');
        p.textContent = 'Chưa có plugin nào đang bật (xem Cài đặt → Plugin).';
        box.appendChild(p);
    }
    _toolPlugins.forEach(p => {
        const sec = document.createElement('section');
        const h = document.createElement('h4');
        h.textContent = p.name;
        sec.appendChild(h);
        Object.entries(p.actions || {}).forEach(([act, a]) => {
            (a.fields || []).forEach(f => sec.appendChild(renderToolField(p.id, act, f)));
            const b = document.createElement('button');
            b.className = 'btn pri';
            b.textContent = a.label || act;
            b.title = a.description || '';
            b.onclick = () => runToolAction(p.id, act);
            sec.appendChild(b);
        });
        box.appendChild(sec);
    });
    // Prefill các field title/author từ info project (endpoint .../info đã có)
    try {
        const info = await fetch('/api/projects/' + encodeURIComponent($('wProj').value) + '/info').then(J);
        document.querySelectorAll('#toolBody [data-key="title"]').forEach(el => { if (!el.value) el.value = info.title || ''; });
        document.querySelectorAll('#toolBody [data-key="author"]').forEach(el => { if (!el.value) el.value = info.author || ''; });
    } catch (e) {}
    _toolSel = _sel ? [..._sel] : [];
    _toolExpanded = false;
    renderScope();
    toolDlg.showModal();
}
// Field theo khai báo meta (§17.F2): text | number (text+inputmode, không spinner) | checkbox | select
function renderToolField(pid, act, f) {
    const wrap = document.createElement('label');
    wrap.textContent = (f.label || f.key) + ' ';
    let input;
    if (f.type === 'checkbox') {
        input = document.createElement('input');
        input.type = 'checkbox';
        input.checked = !!f.default;
    } else if (f.type === 'select') {
        input = document.createElement('select');
        (f.options || []).forEach(([v, t]) => {
            const o = document.createElement('option');
            o.value = v; o.textContent = t;
            if (v === f.default) o.selected = true;
            input.appendChild(o);
        });
    } else {
        input = document.createElement('input');
        input.type = 'text';
        if (f.type === 'number') input.inputMode = 'numeric';
        if (f.default !== undefined && f.default !== null) input.value = f.default;
    }
    input.dataset.pid = pid; input.dataset.act = act; input.dataset.key = f.key;
    wrap.appendChild(input);
    return wrap;
}
function toolFieldValues(pid, act) {
    const out = {};
    document.querySelectorAll('#toolBody [data-key]').forEach(el => {
        if (el.dataset.pid !== pid || el.dataset.act !== act) return;
        out[el.dataset.key] = el.type === 'checkbox' ? el.checked : el.value;
    });
    return out;
}
// Log kiểu Nhật ký hệ thống (§17.F5): div + textContent + autoscroll, cap 200 dòng
function toolLog(msg, isErr) {
    const t = $('toolLog');
    if (!t) return;
    const d = document.createElement('div');
    if (isErr) d.className = 'err';
    d.textContent = msg;
    t.appendChild(d);
    while (t.children.length > 200) t.removeChild(t.firstChild);
    t.scrollTop = t.scrollHeight;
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
    const body = { project: $('wProj').value, files: _toolSel.slice(),
        ...toolFieldValues(pid, act) };
    if (pid === 'convert' && !body.files.length) {
        toast('Chọn file trước khi chuyển đổi.', true);
        return; // không bắn request vô nghĩa (§14.P2)
    }
    toolLog(`▶ ${pid}/${act}: ${body.files.length ? body.files.length + ' file' : 'toàn bộ results/'}`);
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
            toolLog(`Xong: ${r.path}` + (r.chapters ? ` (${r.chapters} chương)` : ''));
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
            const nErr = Object.keys(r.errors || {}).length;
            toolLog(`Xong: ${r.converted ? r.converted.length : 0} chuyển` + (nErr ? `, ${nErr} lỗi` : ''), nErr > 0);
            toast(`Xong: ${r.converted ? r.converted.length : 0} chuyển.`);
        }
        listFiles();
    } catch (e) { toast(e.message, true); toolLog(`LỖI: ${e.message}`, true); }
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
