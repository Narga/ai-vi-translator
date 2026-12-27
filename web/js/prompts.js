// Quản lý prompt: chọn dropdown là mở ngay (vòng 5, bỏ nút Mở thừa thao tác).
// Dirty-check: editor khác nội dung đã mở → hỏi Lưu-rồi-mở hay Bỏ-thay-đổi-và-mở.
let _prOrig = null; // nội dung prompt đang mở trong editor; null = chưa mở gì
async function openPrompt() {
    const n = $('prList').value, cur = $('prBody').dataset.name || '';
    if (!n) return;  // chưa có prompt nào
    if (n === cur && _prOrig !== null) return;
    if (_prOrig !== null && $('prBody').value !== _prOrig) {
        if (confirm(`Prompt "${cur}" đã thay đổi.\nOK = Lưu rồi mở "${n}".\nCancel = Bỏ thay đổi và mở.`)) {
            try {
                await fetch('/api/prompts/' + encodeURIComponent(cur),
                    { method: 'PUT', headers: { 'Content-Type': 'application/json' },
                      body: JSON.stringify({ content: $('prBody').value }) }).then(J);
            } catch (e) {
                toast('Lưu thất bại: ' + e.message + ' — giữ nguyên editor.', true);
                $('prList').value = cur;
                return;
            }
        }
    }
    await loadPrompt();
}
async function loadPrompt(){const n=$('prList').value;
try{const d=await fetch('/api/prompts/'+encodeURIComponent(n)).then(J);$('prBody').value=d.content;$('prBody').dataset.name=n;_prOrig=d.content;}
catch(e){toast(e.message,true);}}
async function newPrompt(){const n=$('prNew').value.trim();if(!n)return;
const dup=[...$('prList').options].some(o=>o.value===n);
if(dup){const ok=await askDirty({title:'Prompt đã tồn tại',msg:`Ghi đè nội dung prompt "${n}"?`,canSave:false,okLabel:'Ghi đè',cancelLabel:'Hủy'});
if(ok!=='discard')return;}
try{await fetch('/api/prompts/'+encodeURIComponent(n),{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({content:''})}).then(J);}
catch(e){toast(e.message,true);return;}
await loadMeta();$('prList').value=n;await loadPrompt();}
async function savePrompt(){const n=$('prList').value;
try{await fetch('/api/prompts/'+encodeURIComponent(n),{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({content:$('prBody').value})}).then(J);}
catch(e){toast(e.message,true);return;}
_prOrig=$('prBody').value;
toast('Đã lưu '+n);}
async function renamePrompt(){const o=$('prList').value;
const n=prompt('Tên mới:',o);if(!n||n===o)return;
try{await fetch('/api/prompts/rename',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({old:o,new:n})}).then(J);}
catch(e){toast(e.message,true);return;}
await loadMeta();$('prList').value=n;$('prBody').dataset.name=n;_prOrig=$('prBody').value;
toast('Đã đổi thành '+n);}
async function delPrompt(){const n=$('prList').value;
if(!confirm('Xóa prompt '+n+'?'))return;
try{await fetch('/api/prompts/'+encodeURIComponent(n),{method:'DELETE'}).then(J);}
catch(e){toast(e.message,true);return;}
await loadMeta();await loadPrompt();  // list reset về đầu → mở luôn prompt đầu, editor không treo nội dung file đã xóa
toast('Đã xóa '+n);}
async function backupPrompt(){const n=$('prList').value,p=$('prProj').value;if(!p){toast('Chọn dự án đích trước.',true);return;}
try{const r=await fetch('/api/projects/'+encodeURIComponent(p)+'/prompt-backup',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name:n})}).then(J);
toast('Đã lưu vào '+p+'/'+r.path);}catch(e){toast(e.message,true);}}
async function setDefault(){const n=$('prList').value;
try{await fetch('/api/settings',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({default_prompt:n})}).then(J);
toast('Đã đặt mặc định: '+n);}catch(e){toast(e.message,true);}}
