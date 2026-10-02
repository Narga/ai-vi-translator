async function bootProject(){ // F5/restart: mở đúng project đang làm; retry khi server chưa lên
let ok=false;
for(let i=0;i<8 && !ok;i++){
try{await listProjects();ok=true;}
catch(e){await new Promise(r=>setTimeout(r,1000));}
}
if(!ok){toast('Không tải được danh sách dự án — bấm Làm mới ở tab Dự án.',true);return;}
let sv=null;try{sv=localStorage.getItem('ct_proj');}catch(e){}
setProject(sv||'');} // neo stale do validCurProj dọn trong listProjects
bootProject();
loadMeta().then(loadProvDetail);loadPluginToggles();
// sidebar Biên dịch = vào nhanh project đang làm (nav 1-project, không đa nhiệm)
document.querySelector('#side [data-v="workspace"]').addEventListener('click',()=>{
if(!_curProj){document.querySelector('[data-v=projects]').click();toast('Chọn dự án đang làm trước.');}
else{listFiles();}});
// vào tab Công cụ thì nạp lại file + panel (selection trang này độc lập workspace)
document.querySelector('#side [data-v="tools"]').addEventListener('click', () => { loadToolFiles(); loadToolPanel(); });
// Nhật ký ở view riêng: chỉ nạp khi mở tab (vòng 4), không nạp kèm boot
document.querySelector('#side [data-v="logs"]').addEventListener('click', loadHistory);
$('prList').onchange = openPrompt;  // chọn dropdown là mở ngay (vòng 5), dirty-check trong openPrompt
$('histBtn').onclick = loadHistory;
$('histClear7').onclick = () => histClear(false);
$('histClearAll').onclick = () => histClear(true);
$('wProv').onchange=fillModels;
try{if(localStorage.getItem('ct_wrap')==='0'){$('tSrc').classList.add('nowrap');$('tOut').classList.add('nowrap');}}catch(e){}
$('wPrompt').onchange=updExtraEst;
$('wExtra').onchange=updExtraEst;
// panel Tập tin (tiêu đề + hint + card) là drop target
const _dz=$('wFilesWrap');
['dragover','dragenter'].forEach(e=>_dz.addEventListener(e,ev=>{ev.preventDefault();$('wFiles').style.outline='2px dashed #2563eb';}));
['dragleave','drop'].forEach(e=>_dz.addEventListener(e,ev=>{ev.preventDefault();$('wFiles').style.outline='';}));
_dz.addEventListener('drop',ev=>{if(ev.dataTransfer.files.length)wsUpload(ev.dataTransfer.files);});
$('wFileInput').onchange=()=>wsUpload($('wFileInput').files);
// F5 đúng tab Tài liệu: app.js restore tab trước khi docs.js định nghĩa loadDocList (defer theo thứ tự),
// nên nạp bù ở đây (chạy cuối cùng, mọi hàm đã tồn tại) — xem BAO_CAO_DANH_GIA_CHAT_LUONG_PHASE_4 §5.1
try{if(localStorage.getItem('ct_view')==='docs'&&typeof loadDocList==='function')loadDocList();}catch(e){}
// F5/restart/đóng tab khi còn edit chưa lưu (pane Nguồn/Kết quả, prompt): hỏi giữ lại, chỉ hỏi khi thật sự bẩn
window.addEventListener('beforeunload',e=>{
const dirtyPane=id=>typeof _paneSaved!=='undefined'&&_paneSaved[id]!==undefined&&$(id)&&((('value'in $(id))?$(id).value:$(id).textContent)!==_paneSaved[id]);
const dirtyPr=typeof _prOrig!=='undefined'&&_prOrig!==null&&$('prBody')&&$('prBody').value!==_prOrig;
if(dirtyPane('tSrc')||dirtyPane('tOut')||dirtyPr){e.preventDefault();e.returnValue='';}});
