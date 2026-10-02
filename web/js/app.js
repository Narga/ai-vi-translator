
const $=id=>document.getElementById(id);
// selection trung tâm duy nhất (Biên dịch + Công cụ): key = project, value = tên file.
// Cùng tên ở 2 side là cùng 1 tài liệu (cặp paired) — action luôn giới hạn theo tab đang mở.
// Đổi project -> rỗng (setProject/init clear); đổi tab/side -> giữ (render lọc theo list hiện tại).
const _selStore={proj:null,files:new Set()};
function selEnsure(){if(_selStore.proj!==wsProj()){_selStore.proj=wsProj();_selStore.files.clear();}
return _selStore.files;}
document.querySelectorAll('#side [data-v]').forEach(b=>b.onclick=()=>{
document.body.classList.remove('navopen'); // đóng drawer mobile sau khi chọn
document.querySelectorAll('#side [data-v]').forEach(x=>x.classList.remove('on'));
b.classList.add('on');document.querySelectorAll('.view').forEach(v=>v.classList.remove('on'));
$('v-'+b.dataset.v).classList.add('on');try{localStorage.setItem('ct_view',b.dataset.v);}catch(e){}
if(b.dataset.v==='docs'&&typeof loadDocList==='function')loadDocList();});
try{const _v0=localStorage.getItem('ct_view');
if(_v0&&document.getElementById('v-'+_v0)){const _t=document.querySelector('#side [data-v="'+_v0+'"]');
if(_t)_t.click();else showView(_v0);}}catch(e){}
$('tog').onclick=()=>$('side').classList.toggle('mini');
const J=r=>{if(!r.ok)return r.json().then(j=>{throw new Error(j.error||r.status)});return r.json()};

// lazy-load script dùng chung (vendor preview/docs chỉ tải khi cần, không defer toàn app)
const _loadedScripts={};
function loadScriptOnce(src){if(_loadedScripts[src])return _loadedScripts[src];
_loadedScripts[src]=new Promise((resolve,reject)=>{const s=document.createElement('script');
s.src=src;s.onload=resolve;s.onerror=()=>reject(new Error('Không tải được '+src));
document.head.appendChild(s);});return _loadedScripts[src];}
// toast dùng chung (thay alert; restart chỉ confirm 1 lần rồi toast + tự reload)
function toast(msg, isErr){let d=$('toast');if(!d){d=document.createElement('div');d.id='toast';d.className='toast';document.body.appendChild(d);}
d.textContent=msg;d.className='toast show'+(isErr?' err':'');clearTimeout(window._toastT);window._toastT=setTimeout(()=>{d.className='toast';},3000);}
// SSE thuần — single-source: bản này chạy trực tiếp trên browser;
// Node test nạp chính các hàm này qua tests/classic_loader.mjs (không VM/DOM).
function parseSSEChunk(buffer, chunkText, onEvent){
buffer=(buffer||'')+(chunkText||'').replace(/\r\n/g,'\n');
let idx;
while((idx=buffer.indexOf('\n\n'))>=0){
const blk=buffer.slice(0,idx);buffer=buffer.slice(idx+2);
if(!blk.trim()||blk.startsWith(':'))continue;
const evMatch=blk.match(/^event:\s*(\w+)/m),ev=evMatch?evMatch[1]:'message';
const dtMatches=[...blk.matchAll(/^data:\s*(.*)$/gm)].map(m=>m[1]);
if(!dtMatches.length)continue;
const dtStr=dtMatches.join('\n');
let j;
try{j=JSON.parse(dtStr);}catch(e){throw new Error(`Dữ liệu SSE sự kiện "${ev}" không phải JSON hợp lệ: ${dtStr}`);}
if(onEvent)onEvent(ev,j);}
return buffer;}
function _sseHandle(ev,j,h,state){
if(ev==='chunk'&&h.onChunk)h.onChunk(j);
else if(ev==='progress'&&h.onProgress)h.onProgress(j);
else if(ev==='done'){if(h.onDone)h.onDone(j);state.terminal={done:j};}
else if(ev==='error'){if(h.onError)h.onError(j);state.terminal={error:j};}}
// SSE reader dùng chung (startTl + bulk + merge)
async function readSSE(resp, h){
h=h||{};
if(!resp||!resp.body)throw new Error('Response không có body stream.');
const rd=resp.body.getReader(),dec=new TextDecoder('utf-8');let buf='';
const state={terminal:null};
try{
while(true){const{done,value}=await rd.read();if(done)break;
const text=dec.decode(value,{stream:true});
buf=parseSSEChunk(buf,text,(ev,j)=>_sseHandle(ev,j,h,state));
if(state.terminal)return state.terminal;}
const tail=dec.decode();
if(tail){buf=parseSSEChunk(buf,tail,(ev,j)=>_sseHandle(ev,j,h,state));
if(state.terminal)return state.terminal;}
if(!state.terminal)throw new Error('Luồng AI kết thúc mà không có sự kiện done hoặc error.');
return state.terminal;
}finally{try{rd.releaseLock();}catch(e){}}}
// Điều hướng tập trung (Bước 4): không phụ thuộc nút sidebar còn tồn tại hay không.
function showView(name){
if(typeof document==='undefined')return;
const target=document.getElementById('v-'+name);
if(!target)return;
document.querySelectorAll('.view').forEach(v=>v.classList.remove('on'));
target.classList.add('on');
document.querySelectorAll('#side [data-v]').forEach(b=>{b.classList.toggle('on',b.dataset.v===name);});
try{localStorage.setItem('ct_view',name);}catch(e){}
if(name==='docs'&&typeof loadDocList==='function')loadDocList();}
// Drawer mobile: nút 3 gạch bật/tắt sidebar phủ toàn màn hẹp.
function navToggle(){try{document.body.classList.toggle('navopen');}catch(e){}}
// Khóa/mở controls khi AI chạy — visual only, guard thật nằm ở rejectWhileRunning() (workspace.js).
function setRunning(b){
try{document.body.classList.toggle('running',!!b);}catch(e){}
document.querySelectorAll('[data-run-lock]').forEach(x=>{x.disabled=!!b;});
const s=$('wSendBtn');if(s)s.disabled=!!b;}
// phím tắt trang Biên dịch (Cmd macOS lẫn Ctrl): Enter=Gửi, S=Lưu, F=Tìm, Esc=đóng dialog
document.addEventListener('keydown',e=>{
if(e.key==='Escape'){document.body.classList.remove('navopen');const fp=$('findPanel');if(fp&&fp.style.display!=='none')fp.style.display='none';
['sendDlg','delDlg','rnDlg','prevDlg','diffDlg','mergeDlg','splitDlg','convertDlg','epubDlg','dirtyDlg'].forEach(id=>{const d=$(id);if(d&&d.open)d.close();});return;}
if(!(e.metaKey||e.ctrlKey))return;
if(!$('v-workspace')||!$('v-workspace').classList.contains('on'))return;
const k=e.key.toLowerCase();
if(k==='enter'){e.preventDefault();const b=$('wSendBtn');if(b&&!b.disabled)sendOpen();}
else if(k==='s'){e.preventDefault();saveRes();} // chặn Save Webpage của trình duyệt
else if(k==='f'){e.preventDefault();toggleFindPanel(true);}});
async function restartSrv(){if(!confirm('Khởi động lại server? Trang sẽ tự tải lại sau ~4 giây.'))return;
try{await fetch('/api/restart',{method:'POST'}).then(J);}catch(e){}
toast('Server đang khởi động lại — trang tự tải lại sau ~4 giây.');
setTimeout(()=>location.reload(),4000);}
