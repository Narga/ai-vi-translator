
const $=id=>document.getElementById(id);
// selection trung tâm duy nhất (Biên dịch + Công cụ): key = project, value = tên file.
// Cùng tên ở 2 side là cùng 1 tài liệu (cặp paired) — action luôn giới hạn theo tab đang mở.
// Đổi project -> rỗng (setProject/init clear); đổi tab/side -> giữ (render lọc theo list hiện tại).
const _selStore={proj:null,files:new Set()};
function selEnsure(){if(_selStore.proj!==wsProj()){_selStore.proj=wsProj();_selStore.files.clear();}
return _selStore.files;}
document.querySelectorAll('#side [data-v]').forEach(b=>b.onclick=()=>{
document.querySelectorAll('#side [data-v]').forEach(x=>x.classList.remove('on'));
b.classList.add('on');document.querySelectorAll('.view').forEach(v=>v.classList.remove('on'));
$('v-'+b.dataset.v).classList.add('on');try{localStorage.setItem('ct_view',b.dataset.v);}catch(e){}
if(b.dataset.v==='docs'&&typeof loadDocList==='function')loadDocList();});
try{const _v0=localStorage.getItem('ct_view');
if(_v0){const _t=document.querySelector('#side [data-v="'+_v0+'"]');if(_t)_t.click();}}catch(e){}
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
// SSE reader dùng chung (startTl + bulk + merge)
async function readSSE(resp, h){
const rd=resp.body.getReader(),dec=new TextDecoder();let buf='';
while(true){const{done,value}=await rd.read();if(done)break;buf+=dec.decode(value,{stream:true});
let idx;while((idx=buf.indexOf('\n\n'))>=0){const blk=buf.slice(0,idx);buf=buf.slice(idx+2);
const ev=(blk.match(/event: (\w+)/)||[])[1],dt=(blk.match(/data: ([\s\S]*)/)||[])[1];if(!ev)continue;
const j=JSON.parse(dt);
if(ev==='chunk')h.onChunk&&h.onChunk(j);
else if(ev==='progress')h.onProgress&&h.onProgress(j);
else if(ev==='done'){h.onDone&&h.onDone(j);return {done:j};}
else if(ev==='error'){h.onError&&h.onError(j);return {error:j.error};}}}
return {done:false};}
// phím tắt trang Biên dịch (Cmd macOS lẫn Ctrl): Enter=Gửi, S=Lưu, F=Tìm, Esc=đóng dialog
document.addEventListener('keydown',e=>{
if(e.key==='Escape'){['sendDlg','findDlg','delDlg','rnDlg','prevDlg','diffDlg','mergeDlg','splitDlg','convertDlg','epubDlg'].forEach(id=>{const d=$(id);if(d&&d.open)d.close();});return;}
if(!(e.metaKey||e.ctrlKey))return;
if(!$('v-workspace')||!$('v-workspace').classList.contains('on'))return;
const k=e.key.toLowerCase();
if(k==='enter'){e.preventDefault();const b=$('wSendBtn');if(b&&!b.disabled)sendOpen();}
else if(k==='s'){e.preventDefault();saveRes();} // chặn Save Webpage của trình duyệt
else if(k==='f'){e.preventDefault();findDlg.showModal();}});
async function restartSrv(){if(!confirm('Khởi động lại server? Trang sẽ tự tải lại sau ~4 giây.'))return;
try{await fetch('/api/restart',{method:'POST'}).then(J);}catch(e){}
toast('Server đang khởi động lại — trang tự tải lại sau ~4 giây.');
setTimeout(()=>location.reload(),4000);}
