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
        sec.className = 'card';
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
    _toolSel = _sel ? [..._sel] : [];
    _toolExpanded = false;
    // Prefill các field title/author từ info project (endpoint .../info đã có),
    // max_chars mặc định = Chunk Size cấu hình
    try {
        const info = await fetch('/api/projects/' + encodeURIComponent($('wProj').value) + '/info').then(J);
        document.querySelectorAll('#toolBody [data-key="title"]').forEach(el => { if (!el.value) el.value = info.title || ''; });
        document.querySelectorAll('#toolBody [data-key="author"]').forEach(el => { if (!el.value) el.value = info.author || ''; });
    } catch (e) {}
    const mx = ($('sMax') && $('sMax').value) || 16000;
    document.querySelectorAll('#toolBody [data-key="max_chars"]').forEach(el => { if (!el.value) el.value = mx; });
    // Prefill tên file ghép: {stem_file_đầu}_gop{ext} (sửa được, §17.F4.5)
    document.querySelectorAll('#toolBody [data-act="merge"][data-key="name"]').forEach(el => {
        if (!el.value && _toolSel.length) {
            const f0 = _toolSel[0], dot = f0.lastIndexOf('.');
            el.value = (dot > 0 ? f0.slice(0, dot) : f0) + '_gop' + (dot > 0 ? f0.slice(dot) : '.txt');
        }
    });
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
// Đóng dialog: CHỈ qua nút + hỏi xác nhận (chặn cả phím Esc ở init.js)
function toolDlgClose() {
    if (confirm('Đóng dialog Công cụ? Tác vụ đang chạy dở sẽ không hiện kết quả tiếp.'))
        toolDlg.close();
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
    const meta = ((_toolPlugins.find(p => p.id === pid) || {}).actions || {})[act] || {};
    const fixed = { project: $('wProj').value, ...toolFieldValues(pid, act) };
    const files = _toolSel.slice();
    if (pid === 'convert' && !files.length) {
        toast('Chọn file trước khi chuyển đổi.', true);
        return; // không bắn request vô nghĩa (§14.P2)
    }
    // per_file: 1 POST/file để log tiến trình dần (§17.F5); ngược lại 1 POST gộp
    const jobs = (meta.per_file && files.length ? files.map(f => [f]) : [files])
        .map(fs => ({ ...fixed, files: fs }));
    toolLog(`▶ ${pid}/${act}: ${files.length ? files.length + ' file' : 'toàn bộ results/'}`);
    const acc = { converted: [], deleted: [], split: [], merged: [], skipped: [], errors: {} };
    let dl = null; // artifact tải về (epub): chỉ có ở gọi gộp
    for (let i = 0; i < jobs.length; i++) {
        const body = jobs[i];
        const tag = jobs.length > 1 ? `[${i + 1}/${jobs.length}] ${body.files[0]}: ` : '';
        try {
            const r = await fetch(`/api/plugins/${encodeURIComponent(pid)}/${encodeURIComponent(act)}`,
                { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).then(J);
            if (r.path) { dl = { r, body }; break; }
            if (r.merged) acc.merged.push({ name: r.merged, parts: r.parts });
            ['converted', 'deleted', 'split', 'skipped'].forEach(k => { (r[k] || []).forEach(x => acc[k].push(x)); });
            Object.assign(acc.errors, r.errors || {});
            if (jobs.length > 1) toolLog(tag + 'xong');
        } catch (e) {
            acc.errors[body.files[0] || '(chung)'] = e.message;
            toolLog(tag + `LỖI — ${e.message}`, true);
        }
    }
    if (dl) { // plugin sinh file → link tải
        const a = document.createElement('a');
        a.href = `/api/plugins/${encodeURIComponent(pid)}/download?project=${encodeURIComponent(dl.body.project)}&file=${encodeURIComponent(dl.r.path.split('/').pop())}`;
        a.textContent = 'Tải ' + dl.r.path.split('/').pop() + (dl.r.chapters ? ` (${dl.r.chapters} chương)` : '');
        a.className = 'btn pri';
        $('toolResult').innerHTML = '';
        $('toolResult').appendChild(a);
        toolLog(`Xong: ${dl.r.path}` + (dl.r.chapters ? ` (${dl.r.chapters} chương)` : ''));
    } else { // render chi tiết từng file (§14.A) thay vì chỉ toast count
        const lines = acc.converted.map(c => `${c.old} → ${c.new}`)
            .concat(acc.deleted.map(d => `đã xóa ${d}`))
            .concat(acc.split.map(s => `${s.old} → ${s.new.length} phần`))
            .concat(acc.merged.map(m => `Đã ghép ${m.parts} file → ${m.name}`))
            .concat(Object.entries(acc.errors).map(([f, e]) => `${f}: LỖI — ${e}`))
            .concat(acc.skipped.map(f => `${f}: bỏ qua`));
        const box = $('toolResult');
        box.innerHTML = '';
        const ul = document.createElement('ul');
        (lines.length ? lines : ['Không có gì để làm.']).forEach(t => {
            const li = document.createElement('li');
            li.textContent = t;
            ul.appendChild(li);
        });
        box.appendChild(ul);
        const nErr = Object.keys(acc.errors).length;
        toolLog(`Xong: ${acc.converted.length} chuyển, ${acc.split.length} chia` + (nErr ? `, ${nErr} lỗi` : ''), nErr > 0);
        toast(`Xong: ${acc.converted.length} chuyển, ${acc.split.length} chia.`);
    }
    listFiles();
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
