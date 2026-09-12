listProjects().then(listFiles);loadMeta().then(loadProvDetail);loadPluginToggles();
// vào tab Công cụ thì nạp lại file + panel (selection trang này độc lập workspace)
document.querySelector('#side [data-v="tools"]').addEventListener('click', () => { loadToolFiles(); loadToolPanel(); });
// Nhật ký ở view riêng: chỉ nạp khi mở tab (vòng 4), không nạp kèm boot
document.querySelector('#side [data-v="logs"]').addEventListener('click', loadHistory);
$('prList').onchange = openPrompt;  // chọn dropdown là mở ngay (vòng 5), dirty-check trong openPrompt
$('histBtn').onclick = loadHistory;
$('histClear7').onclick = () => histClear(false);
$('histClearAll').onclick = () => histClear(true);
$('wProj').onchange=()=>{_wsSrc=null;_wsRes=null;_sel.clear();_toolSel.clear();
Object.assign(_flt,{sortBy:'name',sortOrder:'asc',keyword:''});
const kw=$('fltKw');if(kw)kw.value='';listFiles();loadToolFiles();};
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
