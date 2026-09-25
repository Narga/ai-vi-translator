// --- Trang Công cụ: danh sách file riêng + panel tác vụ render theo plugin bật ---
// (vòng 4: nút Công cụ trong Biên dịch đã gỡ vì Sidebar đủ đường vào — không còn hàm goTools.)
let _toolPlugins = [];
async function loadToolPanel() {
    _toolPlugins = (await fetch('/api/plugins').then(J)).plugins || [];
    const box = $('toolBody');
    if (!box) return;
    box.innerHTML = '';
    if (!_toolPlugins.length) {
        const p = document.createElement('p');
        p.textContent = 'Chưa có plugin nào đang bật (xem Cài đặt → Plugin).';
        box.appendChild(p);
    }
    _toolPlugins.forEach(p => {
        const acts = Object.entries(p.actions || {});
        if (acts.length > 1) {
            acts.forEach(([act, a]) => {
                const sec = document.createElement('section');
                sec.className = 'card';
                const h = document.createElement('h4');
                h.textContent = a.label ? (a.label.includes('file') ? a.label : a.label + ' file') : p.name;
                sec.appendChild(h);
                const guide = document.createElement('p');
                guide.className = 'f7';
                let desc = a.description || p.description || '';
                if (p.id === 'splitmerge') {
                    if (act === 'split') desc = 'Chia nhỏ file theo số ký tự tối đa, giữ ngắt dòng tự nhiên.';
                    else if (act === 'merge') desc = 'Ghép nối các file đã chọn thành một file duy nhất.';
                }
                guide.textContent = desc;
                sec.appendChild(guide);
                (a.fields || []).forEach(f => sec.appendChild(renderToolField(p.id, act, f)));
                const b = document.createElement('button');
                b.className = 'btn pri';
                b.textContent = a.label || act;
                b.title = a.description || '';
                b.onclick = () => runToolAction(p.id, act);
                sec.appendChild(b);
                box.appendChild(sec);
            });
        } else {
            const sec = document.createElement('section');
            sec.className = 'card';
            const h = document.createElement('h4');
            h.textContent = p.name;
            sec.appendChild(h);
            const guide = document.createElement('p');
            guide.className = 'f7';
            guide.textContent = p.description || '';
            sec.appendChild(guide);
            acts.forEach(([act, a]) => {
                (a.fields || []).forEach(f => sec.appendChild(renderToolField(p.id, act, f)));
                const b = document.createElement('button');
                b.className = 'btn pri';
                b.textContent = a.label || act;
                b.title = a.description || '';
                b.onclick = () => runToolAction(p.id, act);
                sec.appendChild(b);
            });
            box.appendChild(sec);
        }
    });
    syncSideFields(); // mặc định theo tab đang mở, user vẫn sửa tay được
    // Prefill các field title/author từ info project (endpoint .../info đã có),
    // max_chars mặc định = Chunk Size cấu hình
    try {
        const info = await fetch('/api/projects/' + encodeURIComponent(wsProj()) + '/info').then(J);
        document.querySelectorAll('#toolBody [data-key="title"]').forEach(el => { if (!el.value) el.value = info.title || ''; });
        document.querySelectorAll('#toolBody [data-key="author"]').forEach(el => { if (!el.value) el.value = info.author || ''; });
    } catch (e) {}
    const mx = ($('sMax') && $('sMax').value) || 16000;
    document.querySelectorAll('#toolBody [data-key="max_chars"]').forEach(el => { if (!el.value) el.value = mx; });
    // Prefill tên file ghép: {stem_file_đầu}_gop{ext} (sửa được, §17.F4.5)
    const sel0 = _toolList.sel()[0];
    document.querySelectorAll('#toolBody [data-act="merge"][data-key="name"]').forEach(el => {
        if (!el.value && sel0) {
            const dot = sel0.lastIndexOf('.');
            el.value = (dot > 0 ? sel0.slice(0, dot) : sel0) + '_gop' + (dot > 0 ? sel0.slice(dot) : '.txt');
        }
    });
    renderScope();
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
// --- Logic thuần, test bằng node (tests/test_tool_logic.mjs), không chạm DOM ---
// toolPruneSel sống trong batch.js (dùng chung factory); test nạp batch.js trước tools.js.
function toolNeedsFiles(meta, files) {
    return !!(meta && meta.requires_files && (!files || !files.length));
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
// --- Danh sách file trang Công cụ: DOM riêng, selection + logic chung qua factory batch.js ---
let _toolTab = 'sources';
let _toolLists = { sources: [], results: [] };
const _toolList = createFileList({
    box: document.getElementById('toolFileList'),
    getNames: () => (_toolTab === 'sources' ? _toolLists.sources : _toolLists.results).slice(),
    getPaired: () => null,
    getActive: () => null,
    emptyText: 'Trống.',
    onName: (f, ev) => toolNameClick(f, ev),
    onCount: () => { toolUpdCount(); renderScope(); }});
function toolTab(t) { _toolTab = t; syncSideFields(); loadToolFiles(); } // giữ selection khi đảo tab
// side luôn theo tab đang chọn (selection lấy từ tab đó, tránh lệch thư mục)
function syncSideFields() {
    document.querySelectorAll('#toolBody [data-key="side"]').forEach(el => { el.value = _toolTab; });
}
async function loadToolFiles() {
    const s = wsProj();
    if (!s || !$('toolFileList')) return;
    const d = await fetch(`/api/projects/${encodeURIComponent(s)}/files`).then(J);
    _toolLists = { sources: d.sources || [], results: d.results || [] };
    // stale-guard: loại tên không còn tồn tại khỏi selection chung sau mỗi refresh
    // (delete_source, đổi tên/xóa ngoài, đổi project)
    _toolList.prune([..._toolLists.sources, ..._toolLists.results]);
    $('toolTabSrc').className = 'btn' + (_toolTab === 'sources' ? ' pri' : '');
    $('toolTabRes').className = 'btn' + (_toolTab === 'results' ? ' pri' : '');
    _toolList.render();
    renderScope();
}
function toolNameClick(f, ev) {
    if (ev && ev.shiftKey) { _toolList.tog(f, true, ev); return; }
    _toolList.tog(f, !selEnsure().has(f), null);
}
function toolUpdCount() {
    const sel = selEnsure();
    const el = $('toolSelCount');
    if (el) el.textContent = sel.size ? `${sel.size} đã chọn` : '';
    const all = $('toolSelAll');
    if (all) {
        const boxes = [...document.querySelectorAll('#toolFileList input[type=checkbox]')];
        const vis = boxes.filter(x => x.checked);
        all.checked = boxes.length > 0 && vis.length === boxes.length;
        all.indeterminate = vis.length > 0 && vis.length < boxes.length;
    }
}
// Scope thu gọn/mở rộng (§17.F1): (+N nữa) là link toggle, render bằng textContent
let _toolExpanded = false;
function renderScope() {
    const arr = _toolList.sel();
    const n = arr.length;
    if ($('toolScope')) $('toolScope').textContent = n ? `Đã chọn ${n} file` : 'Chưa chọn file nào';
    const box = $('toolFiles');
    if (!box) return;
    box.innerHTML = '';
    if (!n) {
        box.textContent = 'EPUB build toàn bộ results/; convert/chia cần chọn file trước.';
        return;
    }
    const show = _toolExpanded ? arr : arr.slice(0, 5);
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
    const fixed = { project: wsProj(), ...toolFieldValues(pid, act) };
    const files = _toolList.sel();
    if (toolNeedsFiles(meta, files)) {
        toast('Chọn file trước khi chạy tác vụ.', true);
        return; // không bắn request vô nghĩa (generic theo meta, không hardcode id)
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
    loadToolFiles();
}
// --- Khối bật/tắt ở Cài đặt đã chuyển sang settings.js (Card E) ---
// tools.js chỉ giữ logic trang Công cụ cũ cho tới khi 4 nút Biên dịch thay thế xong.
