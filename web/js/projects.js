async function mkProject(){const body={title:$('npTitle').value.trim(),author:$('npAuthor').value.trim(),description:$('npDesc').value.trim()};
if(!body.title){toast('Nhập tên sách.',true);return;}
try{const r=await fetch('/api/projects',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}).then(J);
toast('Đã tạo dự án: '+r.slug);}catch(e){toast(e.message,true);return;}
$('npTitle').value=$('npAuthor').value=$('npDesc').value='';projDlg.close();listProjects();}
let _infoSlug=null;
async function openInfo(eslug){const slug=decodeURIComponent(eslug);_infoSlug=slug;
try{const d=await fetch('/api/projects/'+encodeURIComponent(slug)+'/info').then(J);
$('ipTitle').value=d.title||'';$('ipAuthor').value=d.author||'';$('ipDesc').value=d.description||'';}
catch(e){toast(e.message,true);return;}
infoDlg.showModal();}
async function saveInfo(){if(!_infoSlug)return;
try{const r=await fetch('/api/projects/'+encodeURIComponent(_infoSlug)+'/info',{method:'PUT',headers:{'Content-Type':'application/json'},
body:JSON.stringify({title:$('ipTitle').value,author:$('ipAuthor').value,description:$('ipDesc').value})}).then(J);
if(r&&r.slug&&r.slug!==_infoSlug){ // đổi tên sách = đổi slug: bám theo slug mới
if(_curProj===_infoSlug){_curProj=r.slug;persistProj();}
_infoSlug=r.slug;}
toast('Đã lưu thông tin.');}catch(e){toast(e.message,true);return;}
infoDlg.close();await listProjects();
if(_curProj)listFiles();}
async function listProjects(){const d=await fetch('/api/projects').then(J);
$('pCards').innerHTML=d.projects.map(p=>{const e=encodeURIComponent(p.slug);
const n=p.sources||0,m=p.results||0,dn=p.done||0;
const pct=n?Math.min(100,Math.round(dn/n*100)):0;
const title=esc(p.title||p.slug);
return `<div class="pcard"><h3 class="${pct>=100&&n>0?'done':''}">`
+`<svg viewBox="0 0 16 16" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M3 2h6l4 4v8H3z"/><path d="M9 2v4h4"/></svg> `
+`<span class="pname" onclick="goWS('${e}')" title="Mở workspace">${title}</span></h3>`
+(p.author?`<div class="pauthor">${esc(p.author)}</div>`:'')
+(p.description?`<div class="pdesc">${esc(p.description)}</div>`:'')
+`<div class="row spread"><span><svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M4 2h5l3 3v9H4z"/><path d="M9 2v3h3"/></svg> ${dn}/${n} tập tin</span>`
+`<span><button class="icon-btn" onclick="openInfo('${e}')" title="Sửa thông tin dự án"><svg viewBox="0 0 16 16" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.6"><circle cx="8" cy="8" r="6"/><path d="M8 7v4M8 5v.5"/></svg></button> `
+`<button class="icon-btn" data-act="export" data-slug="${esc(p.slug)}" title="Tải về bản sao lưu (.zip)"><svg viewBox="0 0 16 16" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M8 2v8M5 7l3 3 3-3M3 12v2h10v-2"/></svg></button> `
+`<button class="icon-btn" onclick="archiveProject('${e}')" title="Nén + lưu trữ dự án vào archive/"><svg viewBox="0 0 16 16" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M2 5h12v8H2z"/><path d="M2 5l2-2h8l2 2M6 9h4"/></svg></button> `
+`<button class="icon-btn" onclick="delProject('${e}')" title="Xóa toàn bộ dự án"><svg viewBox="0 0 16 16" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M2 4h12M6 4V2h4v2M4 4l1 10h6l1-10"/></svg></button></span></div>`
+`<div class="row spread"><span>Tiến độ</span><span>${pct}%</span></div>`
+`<div class="pbar"><i style="width:${pct}%"></i></div></div>`;}).join('')
||'<p>Chưa có dự án — tạo ở trên.</p>';
const _curP=$('prProj').value;
const _opts=d.projects.map(p=>`<option value="${esc(p.slug)}">${esc(p.title||p.slug)}</option>`).join('');
$('prProj').innerHTML=_opts;
if([...$('prProj').options].some(o=>o.value===_curP))$('prProj').value=_curP;
_projTitles={};d.projects.forEach(p=>{_projTitles[p.slug]=p.title||p.slug;});
validCurProj(d.projects); // rename/xóa giữa chừng: dọn neo stale, cập nhật nhãn
paintProjName();if(_curProj)persistProj();} // boot: không ghi đè ct_proj đã lưu bằng rỗng trước khi bootProject() kịp đọc
// Chủ sở hữu project hiện tại (nav 1-project: không đa nhiệm, vào qua card Dự án;
// chuyển project khác = bấm sidebar Dự Án — không còn nút "Đổi dự án" ở Biên dịch)
let _curProj='';
let _projTitles={}; // slug -> tên sách (nhãn Biên dịch hiện tên, không hiện slug)
function projTitle(slug){return _projTitles[slug]||slug;}
function paintProjName(){const lbl=$('wProjName');if(lbl)lbl.textContent=_curProj?projTitle(_curProj):'Chưa chọn dự án';}
function validCurProj(projects){ // project mất/rename -> về rỗng + toast 1 lần, không kẹt tên ma
if(_curProj&&!(projects||[]).some(p=>p.slug===_curProj)){_curProj='';
try{localStorage.removeItem('ct_proj');}catch(e){}
paintProjName();
toast('Dự án đang làm không còn — chọn lại ở tab Dự án.',true);}}
function persistProj(){try{localStorage.setItem('ct_proj',_curProj);}catch(e){}}
function setProject(slug){slug=slug||'';
if(slug&&slug!==_curProj&&wsDirty()&&!confirm('Nội dung đang sửa chưa lưu vào server.\nOK = chuyển project (mất nháp).\nCancel = ở lại để bấm Lưu trước.'))return false;
_curProj=slug;_wsSrc=null;_wsRes=null;_selStore.files.clear();_selStore.proj=null;
persistProj();
Object.assign(_flt,{sortBy:'name',sortOrder:'asc',keyword:''});
const kw=$('fltKw');if(kw)kw.value='';
paintProjName();
if(slug){listFiles();loadToolFiles();}
return true;}
function goWS(eslug){const slug=decodeURIComponent(eslug);
// setProject TRƯỚC, showView SAU (Bước 4): vào thẳng workspace, không phụ thuộc nút sidebar.
if(setProject(slug))showView('workspace');}
function esc(s){return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');}
async function delProject(eslug){const slug=decodeURIComponent(eslug);
if(!confirm('Xóa toàn bộ dự án '+slug+'?'))return;
try{await fetch('/api/projects/'+encodeURIComponent(slug),{method:'DELETE'}).then(J);}
catch(e){toast(e.message,true);return;}
listProjects();}
async function archiveProject(eslug){const slug=decodeURIComponent(eslug);
if(!confirm('Nén + lưu trữ toàn bộ dự án '+slug+' vào archive/?'))return;
try{const r=await fetch('/api/projects/'+encodeURIComponent(slug)+'/archive',{method:'POST'}).then(J);
toast('Đã lưu trữ: '+r.archive_file);}catch(e){toast(e.message,true);return;}
listProjects();}
async function openArch() {
    try {
        const d = await fetch('/api/archives').then(J);
        const tb = $('archRows');
        tb.innerHTML = '';
        $('archEmpty').style.display = d.archives.length ? 'none' : '';
        d.archives.forEach(a => {
            const tr = document.createElement('tr');
            const tdN = document.createElement('td');
            tdN.textContent = a.filename;
            tdN.title = new Date(a.mtime * 1000).toLocaleString('vi-VN');
            const tdS = document.createElement('td');
            tdS.textContent = a.size < 1048576 ? (a.size / 1024).toFixed(1) + ' KB' : (a.size / 1048576).toFixed(1) + ' MB';
            const tdB = document.createElement('td');
            [['Tải', () => archDownload(a.filename)], ['Khôi phục', () => archRestore(a.filename)], ['Xóa', () => archDel(a.filename)]].forEach(([label, fn]) => {
                const b = document.createElement('button');
                b.className = 'btn';
                b.textContent = label;
                b.onclick = fn;
                tdB.appendChild(b);
            });
            tr.appendChild(tdN); tr.appendChild(tdS); tr.appendChild(tdB);
            tb.appendChild(tr);
        });
        $('archMsg').textContent = `${d.archives.length} bản lưu.`;
        archDlg.showModal();
    } catch (e) { toast(e.message, true); }
}
function archDownload(f) {
    window.location.href = '/api/archives/download?file=' + encodeURIComponent(f);
}
async function archRestore(f) {
    if (!confirm(`Khôi phục ${f} về Dashboard?`)) return;
    try {
        const r = await fetch('/api/archives/restore', { method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ filename: f }) }).then(J);
        toast('Đã khôi phục: ' + r.slug);
    } catch (e) { toast(e.message, true); return; }
    archDlg.close(); listProjects();
}
async function archDel(f) {
    if (!confirm(`Xóa VĨNH VIỄN bản lưu ${f}? Không hoàn tác được.`)) return;
    try {
        await fetch('/api/archives?filename=' + encodeURIComponent(f), { method: 'DELETE' }).then(J);
        toast('Đã xóa bản lưu.');
    } catch (e) { toast(e.message, true); return; }
    openArch(); listProjects();
}
document.querySelector('#pCards').addEventListener('click', e => {  // delegation cho nút export (slug có ' vẫn an toàn)
    const b = e.target.closest('[data-act]');
    if (!b) return;
    if (b.dataset.act === 'export') exportProject(b.dataset.slug);
});
function exportProject(slug) {
    toast('Đang tạo gói sao lưu cho ' + slug + '…');
    window.location.href = '/api/projects/' + encodeURIComponent(slug) + '/export';
}
async function importProject(input) {
    const f = input.files && input.files[0];
    input.value = '';
    if (!f) return;
    const send = async (policy, slug) => {
        const fd = new FormData();
        fd.append('file', f, f.name);
        fd.append('policy', policy);
        if (slug) fd.append('slug', slug);
        return fetch('/api/projects/import', { method: 'POST', body: fd }).then(J);
    };
    try {
        const r = await send('cancel');
        toast('Đã nhập project: ' + r.slug);
    } catch (e) {
        if (!/tồn tại/.test(e.message)) { toast(e.message, true); return; }
        if (confirm(`Project đã tồn tại. Ghi đè toàn bộ nội dung?`)) {
            try {
                const r = await send('replace');
                toast('Đã ghi đè project: ' + r.slug);
            } catch (e2) { toast(e2.message, true); return; }
        } else {
            const slug = prompt('Nhập slug mới (để trống = hủy):', '');
            if (!slug || !slug.trim()) { toast('Đã hủy nhập.'); return; }
            try {
                const r = await send('rename', slug.trim());
                toast('Đã nhập project: ' + r.slug);
            } catch (e3) { toast(e3.message, true); return; }
        }
    }
    listProjects();
}
