// --- File trong workspace: nạp vào editor, liên kết cùng tên (2.5b-sửa) ---
let _wsSrc=null,_wsRes=null;
let _paneSaved={}; // baseline để beforeunload hỏi khi pane còn edit chưa lưu
// --- Run state machine (Bước 5, P0-2/3/4): idle | preparing | running | cancelling ---
// preparing chặn click kép nhưng vẫn cho internal save; running/cancelling chặn mọi mutating.
let _runState='idle';
let _runActive=false; // mirror _runState!=='idle' để tương thích code cũ
let _cancelRequested=false;
let _runAbort=null;
// B0: single-flight reservation — chiếm slot đồng bộ TRƯỚC await đầu tiên.
// rejectWhileRunning() chỉ là check UX, không phải acquire.
let _sendPending=false;
function _syncRunFlag(){_runActive=_runState!=='idle'||_sendPending;}
function resetRun(){_runState='idle';_sendPending=false;_syncRunFlag();_runAbort=null;}
function reserveSend(){if(_sendPending||_runState!=='idle'){toast('AI đang chạy — chờ xong hoặc bấm Hủy.',true);return false;}
_sendPending=true;_syncRunFlag();return true;}
function releaseSend(){_sendPending=false;_syncRunFlag();}
function enterRun(){_sendPending=false;_runState='preparing';_syncRunFlag();}
function rejectWhileRunning(opts){
opts=opts||{};
if(opts.internalRun&&_runState==='preparing')return false;
if(_runState==='idle'&&!_sendPending)return false;
toast('AI đang chạy — chờ xong hoặc bấm Hủy.',true);
return true;}
function sourceDirty(){const t=$('tSrc');if(!t)return false;
const cur=('value'in t)?t.value:t.textContent;
return _paneSaved['tSrc']!==undefined&&cur!==_paneSaved['tSrc'];}
function resultDirty(){const o=$('tOut');if(!o)return false;
const cur=('value'in o)?o.value:o.textContent;
return _paneSaved['tOut']!==undefined&&cur!==_paneSaved['tOut'];}
// Dialog 3 lựa chọn Lưu/Bỏ/Hủy (Bước 4/5). Esc/đóng = cancel an toàn.
function askDirty(opt){
opt=opt||{};
return new Promise(resolve=>{
const dlg=$('dirtyDlg');
if(!dlg){resolve('cancel');return;}
let settled=false;
const finish=c=>{if(settled)return;settled=true;
try{dlg.oncancel=null;dlg.onclose=null;}catch(e){}
try{if(dlg.open)dlg.close();}catch(e){}
resolve(c);};
$('dirtyTitle').textContent=opt.title||'Nội dung chưa lưu';
$('dirtyMsg').textContent=opt.msg||'Tài liệu có chỉnh sửa chưa được lưu vào ổ đĩa.';
const btnSave=$('dirtySaveBtn');
if(btnSave)btnSave.style.display=opt.canSave===false?'none':'inline-block';
const btnDiscard=$('dirtyDiscardBtn');if(btnDiscard)btnDiscard.textContent=opt.okLabel||'Bỏ thay đổi';
$('dirtyCancelBtn').onclick=()=>finish('cancel');
$('dirtyDiscardBtn').onclick=()=>finish('discard');
if(btnSave)btnSave.onclick=()=>finish('save');
dlg.oncancel=e=>{e.preventDefault();finish('cancel');};
dlg.onclose=()=>finish('cancel');
try{dlg.showModal();}catch(e){resolve('cancel');}});}
function setStatus(t){const el=$('wMsg');if(el&&t!==undefined)el.textContent=t;}
// Accessor tương thích cả div[contenteditable] (cũ) và textarea (mới, Bước 2).
function paneGet(id){const el=$(id);if(!el)return '';return('value'in el)?el.value:el.textContent;}
function paneSet(id,v){const el=$(id);if(!el)return;if('value'in el)el.value=v;else el.textContent=v;
if(typeof hlClearAll==='function')hlClearAll();} // nội dung đổi từ ngoài → highlight cũ vô hiệu
function wsProj(){return _curProj;} // nav 1-project: project hiện tại do setProject() giữ
function wsDirty(){return sourceDirty()||resultDirty();}
// B2: tên file đang mở + dấu ● khi chưa lưu (một nguồn paint, gọi ở mọi chỗ đổi nội dung/pane).
function paintDirty(){
const s=document.getElementById('wSrcName'),o=document.getElementById('wOutName');
if(s)s.textContent=(_wsSrc||'Nguồn')+(sourceDirty()?' ●':'');
if(o)o.textContent=(_wsRes||'Kết quả')+(resultDirty()?' ●':'');}
let _wsTab='sources';
const _flt={sortBy:'name',sortOrder:'asc',keyword:''};
let _lists={sources:[],results:[]};
// selection dùng chung store trung tâm (app.js selEnsure, key = project);
// list Biên dịch render qua factory batch.js (anchor Shift-click riêng trong factory)
const _wsList=createFileList({
box:document.getElementById('wFileList'),
getNames:()=>applyFlt(_wsTab==='sources'?_lists.sources:_lists.results),
getPaired:()=>new Set(_wsTab==='sources'?_lists.results:_lists.sources),
getActive:()=>new Set([_wsSrc,_wsRes].filter(Boolean)),
emptyText:()=>_flt.keyword?'Không có file nào khớp lọc.':'Trống.',
onName:(f,ev)=>wsRowClick(f,ev),
onCount:()=>updSelUI()});
function wsTab(t){_wsTab=t;listFiles();} // giữ selection khi đảo tab (store key = project)
function applyFlt(names){let r=names.slice();
const kw=_flt.keyword.toLowerCase().trim();
if(kw)r=r.filter(f=>f.toLowerCase().includes(kw));
r.sort((a,b)=>{let c=0;
if(_flt.sortBy==='ext'){const ea=(a.split('.').pop()||'').toLowerCase(),eb=(b.split('.').pop()||'').toLowerCase();
c=ea.localeCompare(eb,'vi');if(!c)c=a.localeCompare(b,'vi');}
else c=a.localeCompare(b,'vi');
return _flt.sortOrder==='desc'?-c:c;});
return r;}
async function listFiles(){const s=wsProj();if(!s)return;
const d=await fetch(`/api/projects/${encodeURIComponent(s)}/files`).then(J);
_lists={sources:d.sources||[],results:d.results||[]};
$('wTabSrc').className='btn'+(_wsTab==='sources'?' pri':'');
$('wTabRes').className='btn'+(_wsTab==='results'?' pri':'');
_wsList.render();}
function wsRowClick(f,ev){if(ev&&ev.shiftKey){_wsList.tog(f,true,ev);return;}wsOpen(encodeURIComponent(f));}
function updSelUI(){const boxes=[...document.querySelectorAll('#wFileList .wSel')];
const sel=selEnsure();
const vis=boxes.filter(x=>sel.has(decodeURIComponent(x.value)));
const all=boxes.length>0&&vis.length===boxes.length;
$('wSelAll').checked=all;
$('wSelAll').indeterminate=!all&&vis.length>0; // chọn một phần → gạch ngang
const allF=_wsTab==='sources'?_lists.sources:_lists.results;
const shown=new Set(applyFlt(allF));
const hid=[...sel].filter(f=>!shown.has(f)).length;
$('wSelCount').textContent=sel.size?`${sel.size} đã chọn`+(hid?` (${hid} ẩn bởi filter/tab khác)`:''):'';
updFileInfo();}
function wsSel(){return _wsList.sel();}
function fStats(name,text){const c=text.length,w=text.split(/\s+/).filter(Boolean).length;
return `Tập tin: ${name} | gồm có: ${c.toLocaleString()} ký tự | ${w.toLocaleString()} từ | ước lượng ~${Math.round(c/4).toLocaleString()} tokens`;}
let _wsStats='';
function updFileInfo(){$('wFileInfo').textContent=_wsStats||'Chưa chọn tập tin.';}
function wrapTog(){const off=$('tSrc').classList.toggle('nowrap');$('tOut').classList.toggle('nowrap',off);
const h1=$('tSrcHl'),h2=$('tOutHl');if(h1)h1.classList.toggle('nowrap',off);if(h2)h2.classList.toggle('nowrap',off);
try{localStorage.setItem('ct_wrap',off?'0':'1');}catch(e){}
if(typeof hlRender==='function'){hlRender('tSrc');hlRender('tOut');}}
['tSrc','tOut'].forEach(id=>$(id).addEventListener('paste',e=>{  // plain-text tại caret, GIỮ undo qua execCommand (setRangeText đã thử 30/09: Chrome không hoàn tác được)
e.preventDefault();
const text=(e.clipboardData||window.clipboardData).getData('text/plain');
if(!document.execCommand('insertText',false,text)){const el=$(id); // fallback khi execCommand thất bại
try{el.setRangeText(text,el.selectionStart??el.value.length,el.selectionEnd??el.value.length,'end');}catch(_){}}
$(id).focus();}));
['tSrc','tOut'].forEach(id=>$(id).addEventListener('input',()=>{if(typeof paintDirty==='function')paintDirty();}));
async function wsOpen(ef,opts){if(rejectWhileRunning())return;const f=decodeURIComponent(ef),p=wsProj();if(!p)return;
if(!(opts&&opts.skipDirtyGuard)&&wsDirty()){
const c=await askDirty({title:'Nội dung chưa lưu',
msg:'Còn thay đổi chưa lưu ở Nguồn/Kết quả. Lưu / Bỏ thay đổi / Hủy trước khi mở file khác?'});
if(c==='cancel')return;
if(c==='save'){
if(sourceDirty())await saveSide('tSrc','sources');
if(resultDirty())await saveSide('tOut','results');}}
_wsStats='';
try{const s=await fetch(`/api/projects/${encodeURIComponent(p)}/file?filename=${encodeURIComponent(f)}&side=sources`).then(J);
_wsSrc=f;paneSet('tSrc',s.content);
_wsStats=fStats(f,s.content);}catch(e){_wsSrc=null;}
try{const r=await fetch(`/api/projects/${encodeURIComponent(p)}/file?filename=${encodeURIComponent(f)}&side=results`).then(J);
_wsRes=f;paneSet('tOut',r.content);
if(!_wsStats)_wsStats=fStats(f,r.content);}catch(e){_wsRes=null;paneSet('tOut','');toast('Chưa có kết quả — bấm Gửi AI.');}
_fMatches=[];updFileInfo();_paneSaved={tSrc:paneGet('tSrc'),tOut:paneGet('tOut')};listFiles();paintDirty();}
function wsPick(){$('wFileInput').click();}
async function wsUpload(files){if(rejectWhileRunning())return;const p=wsProj();if(!p||!files.length)return;let ok=0,fail=0;const saved=[];
for(const f of files){try{const r=await fetch(`/api/projects/${encodeURIComponent(p)}/upload?filename=${encodeURIComponent(f.name)}&side=${_wsTab}`,{method:'POST',body:f}).then(J);
saved.push(r.filename);ok++;}catch(e){fail++;}}
$('wUpMsg').textContent=`Đã tải ${ok} file${fail?`, lỗi ${fail}`:''}.`+(saved.length===1&&saved[0]!==files[0].name?` Lưu thành ${saved[0]} (trùng tên — upload luôn vào Nguồn).`:'');
$('wFileInput').value='';
listFiles();listProjects();}
async function wsDelOne(f,side){const p=wsProj();
try{await fetch(`/api/projects/${encodeURIComponent(p)}/files?filename=${encodeURIComponent(f)}`+(side?`&side=${side}`:''),{method:'DELETE'}).then(J);}
catch(e){toast(e.message,true);return false;}
if(_wsSrc===f)_wsSrc=null;if(_wsRes===f)_wsRes=null;selEnsure().delete(f);return true;}
function wsDelSel(){if(rejectWhileRunning())return;const fs=wsSel();if(!fs.length){toast('Chọn file trước.');return;}
const other=new Set(_wsTab==='sources'?_lists.results:_lists.sources);
const paired=fs.filter(f=>other.has(f));
$('delCount').textContent=`${fs.length} file ở tab ${_wsTab==='sources'?'Nguồn':'Kết quả'}.`;
$('delPairNote').textContent=paired.length?`Có cặp cùng tên (xóa cả cặp sẽ mất luôn bên kia): ${paired.join(', ')}`:'Không file nào có cặp bên kia.';
$('delSideLbl').textContent=`Chỉ xóa bên ${_wsTab==='sources'?'Nguồn':'Kết quả'} đang xem (giữ bên kia).`;
const rPair=document.querySelector('input[name=delScope][value=pair]');
rPair.disabled=!paired.length;
document.querySelector('input[name=delScope][value=side]').checked=true;
delDlg.showModal();}
async function wsDelGo(){if(rejectWhileRunning())return;const pair=document.querySelector('input[name=delScope]:checked').value==='pair';
delDlg.close();const side=pair?null:_wsTab;
for(const f of wsSel()){await wsDelOne(f,side).catch(e=>toast(f+': '+e.message,true));}
listFiles();listProjects();}
async function wsRenameOne(f,newName,side){const p=wsProj();
const body={old:f,new:newName};if(side)body.side=side;  // vắng side = cả cặp (tương thích cũ)
const r=await fetch(`/api/projects/${encodeURIComponent(p)}/rename`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}).then(J);
const got=r.renames&&r.renames.length?r.renames[0].new:r.filename;
if(_wsSrc===f)_wsSrc=got;if(_wsRes===f)_wsRes=got;
return r;}
async function wsRenameSel(){if(rejectWhileRunning())return;const fs=wsSel();if(!fs.length){toast('Chọn file trước.');return;}
if(fs.length===1){const f=fs[0];
const n=prompt('Tên mới:',f);if(!n||n===f)return;
let side=_wsTab;  // mặc định chỉ bên đang xem (an toàn)
const other=new Set(_wsTab==='sources'?_lists.results:_lists.sources);
if(other.has(f)&&confirm(`"${f}" có cặp bên kia.\nOK = đổi tên CẢ CẶP (nguồn + kết quả).\nCancel = chỉ bên ${_wsTab==='sources'?'Nguồn':'Kết quả'} đang xem.`))side=null;
try{const r=await wsRenameOne(f,n,side);
const got=r.renames&&r.renames.length?r.renames[0].new:r.filename;
toast(got===n?'Đã đổi tên.':`Tên đã tồn tại, đã lưu thành ${got}.`);}catch(e){toast(e.message,true);return;}
listFiles();return;}
rnOpen(fs);}
// sync-scroll dual-pane theo tỷ lệ (pane lệch độ dài) + khóa đệ quy
let _scrolling=false;
function syncScroll(from,to){if(_scrolling)return;_scrolling=true;
try{const maxFrom=from.scrollHeight-from.clientHeight,maxTo=to.scrollHeight-to.clientHeight;
if(maxFrom>0&&maxTo>0)to.scrollTop=(from.scrollTop/maxFrom)*maxTo;}catch(e){}
requestAnimationFrame(()=>{_scrolling=false;});}
$('tSrc').onscroll=()=>syncScroll($('tSrc'),$('tOut'));
$('tOut').onscroll=()=>syncScroll($('tOut'),$('tSrc'));
function toggleResultFull(){const on=document.body.classList.toggle('resfull');
const b=$('btnFullRes');if(b)b.classList.toggle('pri',on);
toast(on?'Kết quả toàn màn hình (đã ẩn tập tin + nguồn).':'Đã hiện lại đầy đủ.');}
// Nạp lại kết quả từ đĩa (DOM button an toàn, không javascript: link, không dirty guard).
async function reloadResult(project,file){
try{const r=await fetch(`/api/projects/${encodeURIComponent(project)}/file?filename=${encodeURIComponent(file)}&side=results`).then(J);
if(wsProj()!==project)return;
if(_wsSrc===file||_wsRes===file){paneSet('tOut',r.content||'');_paneSaved['tOut']=paneGet('tOut');paintDirty();}
$('wMsg').textContent=`Đã nạp lại results/${file}`;}catch(err){toast('Lỗi nạp lại: '+err.message,true);}}
function showReloadButton(project,file){
try{
let btn=document.getElementById('wReloadBtn');
if(!btn){btn=document.createElement('button');btn.id='wReloadBtn';btn.type='button';btn.className='btn';
btn.textContent='Nạp lại kết quả';btn.style.marginLeft='8px';
const msg=$('wMsg');if(msg)msg.appendChild(btn);}
btn.onclick=()=>reloadResult(project,file);}catch(e){}}
// Đối chiếu sau khi mất sự kiện terminal (rớt mạng/hủy/F5 giữa chừng):
// server persist TRƯỚC khi emit done (main.py), nên UI báo lỗi nhưng đĩa có thể đã lưu.
// Chỉ dùng endpoint GET file có sẵn (không thêm API): 'confirmed' (đĩa == buffer đủ chunk),
// 'stale' (đĩa có nội dung khác — kiểm tra tay), 'missing' (không có gì để đối chiếu).
async function reconcileAfterRun(runProject,runFile,buf){
try{
if(!buf||!buf.length)return 'missing';
const total=buf._total||0,got=buf.filter(Boolean);
if(!(total>0&&got.length===total&&buf.length===total))return 'stale';
const r=await fetch(`/api/projects/${encodeURIComponent(runProject)}/file?filename=${encodeURIComponent(runFile)}&side=results`);
if(!r.ok)return 'missing';
const d=await r.json();
return (d.content||'')===got.join('\n\n')?'confirmed':'stale';
}catch(e){return 'missing';}}
// Báo kết thúc lỗi/hủy cho luồng đơn: đối chiếu đĩa trước khi kết luận (tránh oan
// "thất bại" khi server đã lưu). Không bao giờ throw.
async function finishRunError(runProject,runFile,runChunks,wasCancel,errText){
try{
clearInterval(window._progT);
const inScope=wsProj()===runProject&&_wsSrc===runFile;
if(inScope&&runChunks.length>0){
const st=await reconcileAfterRun(runProject,runFile,runChunks);
if(st==='confirmed'){
paneSet('tOut',runChunks.filter(Boolean).join('\n\n'));
_paneSaved['tOut']=paneGet('tOut');listFiles();paintDirty();
if(wasCancel){$('wMsg').textContent='⏹ Đã hủy — nhưng server đã lưu xong trước đó, đang hiển thị bản mới.';tlog('Hủy muộn: file đã lưu, đã nạp bản mới.','err');}
else{$('wMsg').textContent='✅ Xong! Đã lưu vào results/'+runFile+' (xác nhận từ đĩa sau khi rớt sự kiện).';tlog(`Hoàn tất muộn ${runFile} → results/ (xác nhận từ đĩa).`,'ok');}
return;}
if(st==='stale'){
const extra=' Trên đĩa có file kết quả khác bản vừa stream — bấm Nạp lại để xem, hoặc gửi lại.';
if(wasCancel){$('wMsg').textContent='⏹ Đã hủy (giữ kết quả cũ).';tlog('Đã hủy phiên (kết quả cũ giữ nguyên).');}
else{$('wMsg').innerHTML='<span class=err>'+esc(errText||'Lỗi phiên dịch')+'</span>';tlog(`LỖI phiên: ${errText||'?'}`,'err');}
showReloadButton(runProject,runFile);
try{$('wMsg').appendChild(document.createTextNode(extra));}catch(e2){}
return;}}
if(wasCancel){$('wMsg').textContent='⏹ Đã hủy — không ghi output dở (giữ kết quả cũ).';tlog('Đã hủy phiên (kết quả cũ giữ nguyên).');}
else{$('wMsg').innerHTML='<span class=err>'+esc(errText||'Lỗi phiên dịch')+'</span>';tlog(`LỖI phiên: ${errText||'?'}`,'err');}
}catch(e){}}
let lastSSE=[];
// B1: dirty guard dùng chung, gọi SAU reserveSend() và trước mọi action.
async function guardBeforeSend(){
if(sourceDirty()){setStatus('Đang lưu nguồn trước khi gửi…');
await saveSide('tSrc','sources',{internalRun:true});}
if(resultDirty()){
const choice=await askDirty({title:'Kết quả đang chỉnh sửa',
msg:'Kết quả có thay đổi chưa lưu. Gửi AI sẽ thay bản mới. Lưu / Bỏ thay đổi / Hủy?'});
if(choice==='cancel')return false;
if(choice==='save')await saveSide('tOut','results',{internalRun:true});}
return true;}
async function startTl(){
if(!reserveSend())return;
if(!_wsSrc){releaseSend();$('wMsg').innerHTML='<span class=err>Chọn file nguồn ở cột trái trước.</span>';return;}
// Cổng đã được chiếm đồng bộ trong reserveSend() — không tạo khóa thứ hai.
enterRun();_cancelRequested=false;
_runAbort=new AbortController();
setRunning(true);
const runProject=wsProj(),runFile=_wsSrc;
try{
if(!await guardBeforeSend())return;
const body={project:runProject,file:runFile,provider_id:$('wProv').value,
model:curModel()||undefined,prompt:$('wPrompt').value,
extra_prompts:[...document.querySelectorAll('#wExtra input:checked')].map(x=>x.value)};
setStatus('⏳ Đang dịch…');
const runChunks=[];lastSSE=runChunks;
_runState='running';_syncRunFlag();
tlog(`Gửi AI: ${runFile} @ ${$('wProv').selectedOptions[0].textContent}/${curModel()} [${$('wPrompt').value}]`);
clearInterval(window._progT);window._progT0=Date.now();window._progLast=null;
window._progT=setInterval(()=>{if(window._progLast)progPaint();},1000);
const r=await fetch('/api/translate',{method:'POST',headers:{'Content-Type':'application/json'},signal:_runAbort.signal,body:JSON.stringify(body)});
if(r.status===409){$('wMsg').innerHTML='<span class=err>Đang có 1 phiên chạy.</span>';return;}
if(!r.ok){const j=await r.json();$('wMsg').innerHTML='<span class=err>'+esc(j.error||r.status)+'</span>';return;}
// P0-2: gom chunk vào buffer, KHÔNG xóa/ghi tOut trong lúc stream.
const res0=await readSSE(r,{
onChunk:j=>{if(wsProj()!==runProject||_wsSrc!==runFile)return;
runChunks[j.i-1]=j.text;runChunks._total=j.n;lastSSE=runChunks;$('wMsg').textContent=`⏳ chunk ${j.i}/${j.n} xong (chưa ghi vào editor)`;},
onProgress:j=>{window._progLast=j;progPaint();},
onDone:d=>{clearInterval(window._progT);
if(wsProj()!==runProject||_wsSrc!==runFile)return;
paneSet('tOut',runChunks.filter(Boolean).join('\n\n'));
$('wMsg').textContent='✅ Xong! Đã lưu vào results/'+runFile+'.';tlog(`Xong ${runFile} → results/ (server đã lưu).`,'ok');
_paneSaved['tOut']=paneGet('tOut');listFiles();paintDirty();
const w=(d&&d.warnings||[]).filter(x=>x.warnings&&x.warnings.length);
if(w.length){const t=`Cảnh báo output: ${w.map(x=>`chunk ${x.i} (${x.warnings.join(',')})`).join('; ')} — chỉ cảnh báo, không tự sửa.`;
$('wMsg').innerHTML+='<br><span class=err>'+esc(t)+'</span>';tlog(t,'err');}},
onError:j=>{finishRunError(runProject,runFile,runChunks,(j&&j.cancelled)||_cancelRequested,(j&&j.error)||j);}});
if(res0&&res0.error&&!res0.error.cancelled&&!_cancelRequested){
// finishRunError trong onError đã báo + đối chiếu; giữ editor nguyên khi không confirm.
}
}catch(err){
if(err&&err.name==='AbortError'){await finishRunError(runProject,runFile,runChunks,true,'Aborted');}
else{await finishRunError(runProject,runFile,runChunks,false,err&&err.message);}
// Buffer chưa ghi vào pane nên không cần khôi phục khi không confirm; giữ nguyên bản cũ.
}finally{
clearInterval(window._progT);
resetRun();setRunning(false);}}
// Alias theo kế hoạch 32 (§4.6): single-file direct flow.
async function translateActiveDocument(){return startTl();}
function copyTl(){navigator.clipboard.writeText(paneGet('tOut'));$('wMsg').textContent='Đã copy.'}
function copySrc(){navigator.clipboard.writeText(paneGet('tSrc'));$('wMsg').textContent='Đã copy nguồn.'}
// Tải nội dung đang hiển thị về máy (Blob client-side, không qua server)
function dlSide(paneId,side){const cur=paneGet(paneId);
if(_paneSaved[paneId]!==undefined&&cur!==_paneSaved[paneId]
&&!confirm('Nội dung còn edit chưa lưu vào server.\nOK = tải bản đang hiển thị.\nCancel = hủy để bấm Lưu trước.'))return;
const f=side==='sources'?_wsSrc:_wsRes;
const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([cur],{type:'text/plain;charset=utf-8'}));
a.download=f||(side==='sources'?'nguon.txt':'ketqua.txt');
document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),4000);}
function dlSrc(){dlSide('tSrc','sources')}function dlRes(){dlSide('tOut','results')}
// terminal log hệ thống (ô đen dưới editor)
function tlog(msg,cls){const t=$('wTerm');if(!t)return;
const d=document.createElement('div');if(cls)d.className=cls;
d.textContent=`[${new Date().toLocaleTimeString('vi-VN')}] ${msg}`;
t.appendChild(d);while(t.children.length>200)t.removeChild(t.firstChild);
t.scrollTop=t.scrollHeight;}
// Gửi AI: 1 nút, 2 chế độ (gộp-chia-chunk / tuần tự) — tối ưu limit ngày/giờ
let _sendFiles=[];
let _sendToken=0; // token của reservation giữ trong lúc sendDlg mở; 0 = không có
async function sendOpen(){if(!reserveSend())return;const fs=wsSel(),p=wsProj();if(!fs.length){releaseSend();toast('Chọn file ở cột Tập tin trước.');return;}
if(_wsTab!=='sources'){releaseSend();toast('Chuyển tab Nguồn để gửi AI.',true);return;}
const tok=++_sendToken; // reserveSend đã chiếm cổng — guard/đọc file không nhả cổng
try{
if(!await guardBeforeSend()){_sendToken=0;releaseSend();return;}
if(fs.length===1){_sendToken=0;releaseSend();wsBulkTranslate(fs,true);return;} // 1 file: gửi ngay, không dialog
_sendFiles=fs.slice();
let total=0;for(const f of fs){try{const d=await fetch(`/api/projects/${encodeURIComponent(p)}/file?filename=${encodeURIComponent(f)}&side=sources`).then(J);
total+=d.content.length;}catch(e){_sendToken=0;releaseSend();toast('Không đọc được '+f+': '+e.message,true);return;}}
const max=+$('sMax').value||16000,est=Math.max(1,Math.ceil(total/max));
window._sendTotal=total;window._sendMax=max;
$('sendCount').textContent=`${fs.length} file`;
$('sendInfo').textContent=`${fs.join(', ')} — ${total.toLocaleString()} ký tự, ~${est} chunk.`
+` Provider: ${$('wProv').selectedOptions[0].textContent}, model: ${curModel()||'(chưa chọn)'}, prompt: ${$('wPrompt').value}.`
+(est>2?' Quá 2 chunk dễ giảm chất lượng.':'');
const mMerge=document.querySelector('input[name=sendMode][value=merge]');
const mSeq=document.querySelector('input[name=sendMode][value=seq]');
if(fs.length<2){mMerge.disabled=true;mSeq.checked=true;
$('sendInfo').textContent+=` Chỉ 1 file${total<=max?' (dưới ngưỡng chia chunk)':''} → dịch trực tiếp, không gộp.`;}
else{mMerge.disabled=false;}
const dlg=$('sendDlg');
_sendToken=tok; // chỉ hợp lệ khi còn cổng; đóng dialog không bấm Gửi → nhả cổng
dlg.onclose=()=>{if(_sendToken===tok){_sendToken=0;releaseSend();}};
dlg.oncancel=e=>{e.preventDefault();_sendToken=0;releaseSend();dlg.close();};
dlg.showModal();}
catch(err){_sendToken=0;releaseSend();throw err;}}
async function sendGo(){if(!_sendToken)return; // không có reservation (stale) → không chạy
const tok=_sendToken;_sendToken=0;
const mode=document.querySelector('input[name=sendMode]:checked').value;
const dlg=$('sendDlg');
if(dlg.close){dlg.onclose=null;dlg.close();} // tiêu thụ token; onclose cũ không nhả cổng
const fs=_sendFiles.slice();
const go=()=>mode==='merge'?wsMergeTranslate(fs,true):wsBulkTranslate(fs,true);
if(mode==='merge'&&fs.length<2){tlog(`1 file (${(window._sendTotal||0).toLocaleString()} ký tự) → bỏ qua gộp, dịch trực tiếp.`);}
releaseSend(); // chuyển cổng cho wsBulkTranslate/wsMergeTranslate tự acquire
go();}
async function saveSide(paneId,side,{internalRun}={}){if(rejectWhileRunning({internalRun}))return;
const f=side==='sources'?_wsSrc:_wsRes;if(!f){toast('Chưa mở file '+(side==='sources'?'nguồn':'kết quả')+'.',true);return;}
await fetch('/api/save',{method:'POST',headers:{'Content-Type':'application/json'},
body:JSON.stringify({project:wsProj(),file:f,side,content:paneGet(paneId)})}).then(J);
$('wMsg').textContent=`Đã lưu ${side}/`+f+'.';tlog(`Đã lưu ${side}/${f} (ghi đè chủ đích).`,'ok');_paneSaved[paneId]=paneGet(paneId);listFiles();paintDirty();}
function saveSrc(){return saveSide('tSrc','sources')}function saveRes(){return saveSide('tOut','results')}
function retryTl(){startTl()} // dịch lại toàn bộ file đang mở từ chunk đầu (không resume)
async function cancelTl(){if(_runState!=='preparing'&&_runState!=='running')return;
if(!confirm('Hủy phiên dịch đang chạy? Kết quả cũ giữ nguyên.'))return;
_cancelRequested=true;_runState='cancelling';_syncRunFlag();
try{if(_runAbort)_runAbort.abort();}catch(e){}
try{await fetch('/api/translate/cancel',{method:'POST'}).then(J);
toast('Đã gửi lệnh hủy.');tlog('Đã gửi lệnh hủy (giữ kết quả cũ, không ghi output dở).');}
catch(e){toast(e.message,true);}}
// B6: setRunning một nguồn (visual only; guard thật là rejectWhileRunning/reserveSend).
function setRunning(b){try{document.body.classList.toggle('running',!!b);}catch(e){}
const s=$('wSendBtn');if(s)s.disabled=!!b;}
function progPaint(){const j=window._progLast;if(!j)return;
const s=Math.round((Date.now()-window._progT0)/1000);
const el=$('wProg');if(el)el.textContent=`chunk ${j.i}/${j.n} · attempt ${j.attempt} · key ${j.key}/${j.keys}`+(j.file?` · ${j.file}`:'')+` · đã chờ ${s}s`;}
// Module-scope progress renderer (Bước 1.4) — dùng chung single/batch/merge.
function renderTranslateProgress(cur,total,pct,el){const tgt=el||$('wProg');if(!tgt)return;
if(cur&&typeof cur==='object'){const j=cur;
const s=Math.round((Date.now()-(window._progT0||Date.now()))/1000);
tgt.textContent=`chunk ${j.i}/${j.n} · attempt ${j.attempt} · key ${j.key}/${j.keys}`+(j.file?` · ${j.file}`:'')+` · ${s}s`;return;}
tgt.textContent=`${cur}/${total} (${pct}%)`;}
// bulk dịch tuần tự (gọi từ dialog Gửi AI; confirmed=true bỏ confirm riêng)
async function wsBulkTranslate(fs,inConfirmed){
if(!reserveSend())return;
const p=wsProj();
if(!fs||!fs.length){releaseSend();toast('Chọn file trước.');return;}
if(_wsTab!=='sources'){releaseSend();toast('Chuyển tab Nguồn để dịch.',true);return;}
if(!inConfirmed&&!confirm(`Dịch tuần tự ${fs.length} file? Lỗi thì dừng cả loạt.`)){releaseSend();return;}
enterRun();_cancelRequested=false;_runAbort=new AbortController();
setRunning(true);
const prov=$('wProv').value,model=curModel()||undefined,prompt=$('wPrompt').value;
const extra=[...document.querySelectorAll('#wExtra input:checked')].map(x=>x.value);
const skipErr=$('sendSkipErr')&&$('sendSkipErr').checked;
const failed=[];
try{const pv=await fetch('/api/settings/providers').then(J);
const pi=(pv.providers||[]).find(x=>x.id===prov);
const nk=pi?((pi.api_keys||[]).length||(pi.api_key?1:0)):0;
tlog(`${nk} API key · ${prov}/${model||'(mặc định)'} · prompt ${prompt}`+(extra.length?` +${extra.length} bổ sung`:'')+`.`);
}catch(e){}
for(const f of fs){try{const c=await fetch(`/api/chunks?project=${encodeURIComponent(p)}&file=${encodeURIComponent(f)}`).then(J);
tlog(`${f}: ${(c.chunks.reduce((a,x)=>a+x.chars,0)).toLocaleString()} ký tự (~${c.chunks.length} chunk).`);}catch(e){}}
clearInterval(window._progT);window._progT0=Date.now();window._progLast=null;
window._progT=setInterval(()=>{if(window._progLast)progPaint();},1000);
const doneOk=[];
let curF=null,curTexts=[];
try{
for(let k=0;k<fs.length;k++){if(_cancelRequested)break;const f=fs[k];curF=f;
$('wBulkMsg').textContent=`⏳ file ${k+1}/${fs.length}: ${f}`;
tlog(`file ${k+1}/${fs.length}: ${f}…`);
const r=await fetch('/api/translate',{method:'POST',headers:{'Content-Type':'application/json'},signal:_runAbort.signal,
body:JSON.stringify({project:p,file:f,provider_id:prov,model,prompt,extra_prompts:extra})});
    if(!r.ok){const j=await r.json();
    if(batchOnFileError(skipErr,false)==='skip'){failed.push(f);tlog(`Bỏ qua ${f}: ${j.error}`,'err');continue;}
$('wBulkMsg').innerHTML='<span class=err>Dừng ở '+esc(f)+': '+esc(j.error)+'</span>';tlog(`LỖI ở ${f}: ${j.error}`,'err');clearInterval(window._progT);resetRun();setRunning(false);return;}
const textsB=[];curTexts=textsB;
const resB=await readSSE(r,{onChunk:j=>{textsB[j.i-1]=j.text;textsB._total=j.n;
tlog(`chunk ${j.i}/${j.n} xong (${f}).`);},
onProgress:j=>{window._progLast=j;progPaint();}});
    if(resB.error){
    if(await reconcileAfterRun(p,f,textsB)==='confirmed'){doneOk.push(f);tlog(`${f} → results/ (xác nhận từ đĩa sau khi rớt sự kiện).`,'ok');continue;}
    const ce=resB.error.cancelled?'Đã hủy':resB.error.error||resB.error;
    if(batchOnFileError(skipErr,!!resB.error.cancelled)==='skip'){failed.push(f);tlog(`Bỏ qua ${f}: ${ce}`,'err');continue;}
$('wBulkMsg').innerHTML='<span class=err>Dừng ở '+esc(f)+': '+esc(ce)+'</span>';tlog(`Dừng ở ${f}: ${ce}`,'err');clearInterval(window._progT);resetRun();setRunning(false);return;}
doneOk.push(f); // server đã persist ở _persist_output: không gọi /api/save nữa (gọi lại ghi đè chunk_count thật thành 0)
tlog(`${f} → results/ (${textsB.filter(Boolean).length} chunk).`);}
if(_cancelRequested){$('wBulkMsg').textContent=`Đã dừng batch theo lệnh hủy sau ${doneOk.length}/${fs.length} file.`;}
else{$('wBulkMsg').textContent=`Xong ${fs.length-failed.length}/${fs.length} file.`+(failed.length?` Bỏ qua: ${failed.join(', ')}.`:'');}
tlog(`Hoàn tất tuần tự (${failed.length?`bỏ qua ${failed.join(', ')}`:'đủ'}).`);
}catch(err){
if(err&&err.name==='AbortError'){$('wBulkMsg').textContent=`Đã dừng batch theo lệnh hủy sau ${doneOk.length}/${fs.length} file.`;}
else{
const rec=curF?await reconcileAfterRun(p,curF,curTexts||[]):'missing';
if(rec==='confirmed'){doneOk.push(curF);tlog(`${curF} → results/ (xác nhận từ đĩa sau khi rớt stream).`,'ok');
$('wBulkMsg').textContent=`Dừng batch, nhưng ${curF} đã lưu (xác nhận từ đĩa). Xong ${doneOk.length}/${fs.length} file.`;}
else{$('wBulkMsg').innerHTML='<span class=err>Batch lỗi: '+esc(err.message)+'</span>';tlog(`Batch lỗi: ${err.message}`,'err');}}
}finally{
clearInterval(window._progT);
resetRun();setRunning(false);listFiles();
if(doneOk.length&&!_cancelRequested){await wsOpen(encodeURIComponent(doneOk[doneOk.length-1]),{skipDirtyGuard:true});
toast(`Đã nạp kết quả: ${doneOk[doneOk.length-1]}`);}}}
// gộp nhiều file -> 1 phiên, server tách đúng về từng file (gọi từ dialog Gửi AI)
async function wsMergeTranslate(fs,inConfirmed){
if(!reserveSend())return;
const p=wsProj();
if(!fs||!fs.length){releaseSend();toast('Chọn file trước.');return;}
if(_wsTab!=='sources'){releaseSend();toast('Chuyển tab Nguồn để gộp dịch.',true);return;}
if(!inConfirmed&&!confirm(`Gộp dịch ${fs.length} file?`)){releaseSend();return;}
const prov=$('wProv').value,model=curModel()||undefined,prompt=$('wPrompt').value;
const extra=[...document.querySelectorAll('#wExtra input:checked')].map(x=>x.value);
$('wBulkMsg').textContent=`⏳ Đang gộp dịch ${fs.length} file…`;
enterRun();_cancelRequested=false;_runAbort=new AbortController();
setRunning(true);
try{const pv=await fetch('/api/settings/providers').then(J);
const pi=(pv.providers||[]).find(x=>x.id===prov);
const nk=pi?((pi.api_keys||[]).length||(pi.api_key?1:0)):0;
tlog(`${nk} API key · ${prov}/${model||'(mặc định)'} · prompt ${prompt}`+(extra.length?` +${extra.length} bổ sung`:'')+`.`);
}catch(e){}
let mTotal=0;for(const f of fs){try{const d=await fetch(`/api/projects/${encodeURIComponent(p)}/file?filename=${encodeURIComponent(f)}&side=sources`).then(J);
mTotal+=d.content.length;tlog(`${f}: ${d.content.length.toLocaleString()} ký tự.`);}catch(e){}}
try{const c=await fetch('/api/settings').then(J);
const mx=+c.max_chunk_chars||window._sendMax||16000;
tlog(`Gộp ${fs.length} file, tổng ~${mTotal.toLocaleString()} ký tự (~${Math.max(1,Math.ceil(mTotal/mx))} chunk, ngưỡng ${mx.toLocaleString()}).`);}catch(e){
tlog(`Bắt đầu gộp ${fs.length} file: ${fs.join(', ')}`);}
clearInterval(window._progT);window._progT0=Date.now();window._progLast=null;
window._progT=setInterval(()=>{if(window._progLast)progPaint();},1000);
const r=await fetch('/api/translate/merge',{method:'POST',headers:{'Content-Type':'application/json'},signal:_runAbort.signal,
body:JSON.stringify({project:p,files:fs,provider_id:prov,model,prompt,extra_prompts:extra})});
if(!r.ok){const j=await r.json();$('wBulkMsg').innerHTML='<span class=err>'+esc(j.error)+'</span>';tlog(`LỖI gộp: ${j.error}`,'err');clearInterval(window._progT);resetRun();setRunning(false);return;}
const texts=[];
const resM=await readSSE(r,{
onChunk:j=>{texts[j.i-1]=j.text;
const lbl=`⏳ chunk ${j.i}/${j.n}`+(j.files&&j.files.length>1?` · ${j.files.join('+')}`:(j.file?` · ${j.file}`:''));
$('wBulkMsg').textContent=lbl;tlog(lbl);},
onProgress:j=>{window._progLast=j;progPaint();}});
if(resM.error){const ce=resM.error.cancelled?'Đã hủy':(resM.error.error||resM.error);
$('wBulkMsg').innerHTML='<span class=err>'+esc(ce)+'</span>';tlog(`Dừng gộp: ${ce}`,'err');clearInterval(window._progT);resetRun();setRunning(false);return;}
const saved=resM.done&&resM.done.files?resM.done.files:[];
const gTag=x=>x.guessed?' — gán theo vị trí, kiểm tra lại':'';
$('wBulkMsg').textContent=`Gộp xong → results/: ${saved.map(x=>x.file+gTag(x)).join(', ')||fs.join(', ')}.`;
tlog(`Hoàn tất gộp: ${saved.map(x=>`${x.file} (${x.chars} ký tự)${gTag(x)}`).join(', ')}.`);
const mw=saved.filter(x=>x.warnings&&x.warnings.length);
if(mw.length)tlog(`Cảnh báo: ${mw.map(x=>`${x.file} (${x.warnings.join(',')})`).join('; ')}.`,'err');
if(saved.filter(x=>x.guessed).length)tlog('Lưu ý: file gán theo vị trí có thể sai đoạn — mở Diff kiểm tra trước khi dùng.','err');
if(saved.length){_wsSrc=null;_wsRes=saved[0].file;
try{const d=await fetch(`/api/projects/${encodeURIComponent(p)}/file?filename=${encodeURIComponent(saved[0].file)}&side=results`).then(J);
paneSet('tOut',d.content);_paneSaved['tOut']=paneGet('tOut');paintDirty();}catch(e){}}
clearInterval(window._progT);
resetRun();setRunning(false);listFiles();listProjects();}
// --- Batch rename: preview + xác nhận (không auto-sync, không ghi đè) ---
let _rnFiles=[];
function rnOpen(fs){_rnFiles=fs.slice();
const m=fs[0].match(/^(.*?)(\d+)(.*)$/);
if(m){$('rnPat').value=m[1]+'{N}'+m[3];$('rnStart').value=parseInt(m[2],10);$('rnPad').value=m[2].length;}
else{$('rnPat').value='{N}';$('rnStart').value=1;$('rnPad').value=2;}
rnPreview();rnDlg.showModal();}
function rnPlan(){const pat=$('rnPat').value,start=+$('rnStart').value||0,pad=+$('rnPad').value||0;
return _rnFiles.map((old,idx)=>{
const num=String(start+idx).padStart(pad,'0');
let nw=pat.split('{N}').join(num);
if(!nw.includes('.')&&old.includes('.'))nw=nw+'.'+old.split('.').pop();
return {old,new:nw};});}
function rnPreview(){const pat=$('rnPat').value;
const side=_wsTab,cur=new Set(side==='sources'?_lists.sources:_lists.results);
const other=new Set(side==='sources'?_lists.results:_lists.sources);
const plan=rnPlan();
const counts={};plan.forEach(r=>{counts[r.new]=(counts[r.new]||0)+1;});
let shape=true;
if(pat.includes('{N}')){const t=pat.split('{N}').join('0');
if(!t.trim()||/[\\/]/.test(t)||t.includes('..'))shape=false;}
let html='';
plan.forEach(r=>{
const dupBatch=counts[r.new]>1,exists=cur.has(r.new),pair=other.has(r.old);
const st=!pat.includes('{N}')?'thiếu {N}':(dupBatch?'trùng trong batch':(exists?'đã tồn tại':(pair?'có cặp bên kia':'ok')));
html+=`<div class="${(!pat.includes('{N}')||dupBatch||exists)?'bad':'ok'}">${esc(r.old)} → ${esc(r.new)} <i>(${st})</i></div>`;});
$('rnPrev').innerHTML=html;
$('rnCount').textContent=`File đã chọn (${_rnFiles.length} file)`;
$('rnGo').disabled=!pat.includes('{N}')||!_rnFiles.length||!shape;}
async function rnExec(){const p=wsProj();
const r=await fetch(`/api/projects/${encodeURIComponent(p)}/rename-batch`,{method:'POST',
headers:{'Content-Type':'application/json'},body:JSON.stringify({side:_wsTab,
pattern:$('rnPat').value,start:+$('rnStart').value||0,zeropad:+$('rnPad').value||0,
old_names:_rnFiles})}).then(J).catch(e=>{toast(e.message,true);return null;});
if(!r)return;
const bad=r.results.filter(x=>!x.ok);
toast(`Đã đổi ${r.renamed}/${_rnFiles.length} file.`+(bad.length?` Lỗi: ${bad.map(x=>x.old).join(', ')}.`:''));
_selStore.files.clear();rnDlg.close();listFiles();}
// --- Bộ lọc hiển thị (client-side, giữ khi đổi tab, reset khi đổi project) ---
function fltToggle(ev){ev.stopPropagation();const p=$('fltPanel');p.style.display=p.style.display==='none'?'block':'none';}
function fltSet(){const s=document.querySelector('input[name=fltSort]:checked'),o=document.querySelector('input[name=fltOrd]:checked');
if(s)_flt.sortBy=s.value;if(o)_flt.sortOrder=o.value;_flt.keyword=$('fltKw').value;listFiles();}
document.addEventListener('click',e=>{const p=$('fltPanel');if(!p||p.style.display==='none')return;
if(!e.target.closest('#fltPanel')&&!e.target.closest('#fltToolBtn'))p.style.display='none';});
document.addEventListener('keydown',e=>{if(e.key==='Escape'){const p=$('fltPanel');if(p)p.style.display='none';}});
// --- Dropdown +prompts: bấm mở checklist checkbox, không nút chọn ---
function extraToggle(ev){ev.stopPropagation();const p=$('wExtraPanel');p.style.display=p.style.display==='none'?'block':'none';}
document.addEventListener('click',e=>{const p=$('wExtraPanel');if(!p||p.style.display==='none')return;
if(!e.target.closest('#wExtraPanel')&&!e.target.closest('#wExtraBtn'))p.style.display='none';});
document.addEventListener('keydown',e=>{if(e.key==='Escape'){const p=$('wExtraPanel');if(p)p.style.display='none';}});
