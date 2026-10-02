// --- Quyết định skip/bỏ qua file lỗi trong batch tuần tự (hàm thuần, test bằng node) ---
// Dùng chung cho cả 2 điểm quyết định trong wsBulkTranslate (lỗi pre-SSE + lỗi SSE).
// Trả 'skip' (ghi failed, qua file sau) hoặc 'stop' (dừng cả loạt).
function batchOnFileError(skipErr, cancelled) {
    return (skipErr && !cancelled) ? 'skip' : 'stop';
}

// --- Document list thuần (single-source: bản này chạy trực tiếp; test nạp qua classic_loader.mjs) ---
function pairDocuments(sources, results){
const srcSet=new Set(sources||[]),resSet=new Set(results||[]);
const allNames=Array.from(new Set([...srcSet,...resSet])).sort((a,b)=>
a.localeCompare(b,undefined,{numeric:true,sensitivity:'base'}));
return allNames.map(name=>{const hasSource=srcSet.has(name),hasResult=resSet.has(name);
let status='both';
if(hasSource&&!hasResult)status='source_only';
else if(!hasSource&&hasResult)status='result_only';
return{name,hasSource,hasResult,status};});}
function filterDocuments(pairs, query, filterMode){
if(!pairs)return[];
let list=pairs;
if(query&&query.trim()){const q=query.trim().toLowerCase();
list=list.filter(p=>p.name.toLowerCase().includes(q));}
if(filterMode==='translated')list=list.filter(p=>p.hasResult);
else if(filterMode==='untranslated')list=list.filter(p=>p.hasSource&&!p.hasResult);
return list;}
function selectedSources(pairs, selSet){
if(!pairs||!selSet)return[];
return pairs.filter(p=>selSet.has(p.name)&&p.hasSource).map(p=>p.name);}
function selectedResults(pairs, selSet){
if(!pairs||!selSet)return[];
return pairs.filter(p=>selSet.has(p.name)&&p.hasResult).map(p=>p.name);}
// --- Shift-click chọn dãy file (hàm thuần duy nhất, dùng chung mọi file-list) ---
// names: thứ tự đang hiển thị; anchor: điểm neo click trước; clicked: file vừa click.
// Trả dãy [anchor..clicked] (bao gồm 2 đầu); neo/click lạ → chỉ [clicked].
// List mới chỉ cần gọi hàm này, không copy thuật toán.
function selRange(names, anchor, clicked) {
    const a = (names || []).indexOf(anchor), b = (names || []).indexOf(clicked);
    if (a < 0 || b < 0) return [clicked];
    return names.slice(Math.min(a, b), Math.max(a, b) + 1);
}

// Lọc selection stale sau refresh (delete_source, đổi tên/xóa ngoài, đổi project).
function toolPruneSel(sel, all) {
    const keep = new Set(all);
    return sel.filter(f => keep.has(f));
}

// --- Factory danh sách file (Biên dịch + Công cụ chung 1 logic, DOM riêng) ---
// sel dùng chung qua selEnsure() (store trung tâm app.js, key = project).
// Mỗi list giữ anchor Shift-click riêng (phụ thuộc thứ tự hiển thị).
// cfg: {box, getNames(), getPaired()->Set|null, getActive()->Set|null,
//       emptyText (str|fn), onName(f,ev), onCount(size)}
function createFileList(cfg) {
    let anchor = null;
    const api = {
        render() {
            const names = cfg.getNames();
            if (anchor && !names.includes(anchor)) anchor = null;
            const sel = selEnsure();
            renderFileRows(cfg.box, names, sel, {
                paired: cfg.getPaired ? cfg.getPaired() : null,
                active: cfg.getActive ? cfg.getActive() : null,
                emptyText: typeof cfg.emptyText === 'function' ? cfg.emptyText() : (cfg.emptyText || 'Trống.'),
                onCheck: (f, on, ev) => api.tog(f, on, ev),
                onName: (f, ev) => cfg.onName(f, ev)});
            fileListSync(cfg.box, sel);
            api.count();
        },
        tog(f, on, ev) {
            anchor = fileListTog(selEnsure(), cfg.getNames(), anchor, f, on, ev);
            fileListSync(cfg.box, selEnsure());
            api.count();
        },
        selAll() {
            fileListSelAll(cfg.box, selEnsure());
            anchor = null;
            api.count();
        },
        prune(all) {
            const sel = selEnsure();
            const keep = new Set(toolPruneSel([...sel], all));
            sel.forEach(f => { if (!keep.has(f)) sel.delete(f); });
        },
        count() { if (cfg.onCount) cfg.onCount(selEnsure().size); },
        sel() { return [...selEnsure()]; },
    };
    return api;
}
// Mọi trang hiện danh sách file đều render + toggle + Shift-range qua các hàm này.
// Điểm khác nhau thật ở lại caller: lọc/sắp xếp, chấm cặp, mở-file vs toggle, đếm/scope.
// State: sel (Set tên file, độc lập mỗi trang), anchor (neo Shift-click, chuỗi hoặc null).

// Đọc tên file từ 1 checkbox (renderer chung luôn gán value=encodeURIComponent).
function fileCheckName(x) {
    return x.value ? decodeURIComponent(x.value) : (x.nextSibling ? x.nextSibling.textContent : '');
}

// Toggle 1 file + Shift-range; trả về anchor mới (Shift-range giữ neo cũ để nối dãy).
// names: thứ tự đang hiển thị. Thuần — test bằng node.
function fileListTog(sel, names, anchor, f, on, ev) {
    if (ev && ev.shiftKey && anchor && anchor !== f) {
        selRange(names, anchor, f).forEach(x => { if (on) sel.add(x); else sel.delete(x); });
        return anchor;
    }
    if (on) sel.add(f); else sel.delete(f);
    return f;
}

// Đồng bộ trạng thái tick đang hiển thị theo sel.
function fileListSync(box, sel) {
    box.querySelectorAll('input[type=checkbox]').forEach(x => { x.checked = sel.has(fileCheckName(x)); });
}

// Chọn hết / bỏ hết các ô đang hiển thị.
function fileListSelAll(box, sel) {
    const boxes = [...box.querySelectorAll('input[type=checkbox]')];
    const allOn = boxes.length > 0 && boxes.every(x => x.checked);
    boxes.forEach(x => { const f = fileCheckName(x); if (allOn) sel.delete(f); else sel.add(f); x.checked = !allOn; });
}

// Render các hàng file (DOM API + textContent, an toàn XSS cả 2 trang).
// cfg: {paired:Set|null (chấm cặp), active:Set|null (file đang mở),
//       emptyText, onCheck(f,on,ev), onName(f,ev)}
function renderFileRows(box, names, sel, cfg) {
    box.innerHTML = '';
    if (!names.length) {
        const p = document.createElement('p');
        p.textContent = (cfg && cfg.emptyText) || 'Trống.';
        box.appendChild(p);
        return;
    }
    names.forEach(f => {
        const row = document.createElement('div');
        row.className = 'pfile' + (cfg && cfg.active && cfg.active.has(f) ? ' on' : '');
        if (cfg && cfg.paired) {
            const dot = document.createElement('span');
            dot.className = 'dot' + (cfg.paired.has(f) ? '' : ' off');
            dot.title = cfg.paired.has(f) ? 'Đã có cặp cùng tên' : 'Chưa có cặp';
            row.appendChild(dot);
        }
        const cb = document.createElement('input');
        cb.type = 'checkbox';
        cb.className = 'wSel';
        cb.value = encodeURIComponent(f);
        cb.checked = sel.has(f);
        cb.onchange = ev => cfg.onCheck(f, cb.checked, ev);
        const nm = document.createElement('span');
        nm.className = 'fname';
        nm.textContent = f;
        nm.title = f;
        nm.onclick = ev => cfg.onName(f, ev);
        row.appendChild(cb);
        row.appendChild(nm);
        box.appendChild(row);
    });
}
