// --- Tìm/thay thế cho textarea (Bước 2): regex, hoa/thường, cả từ, $1 backref ---
// Highlight toàn văn = lớp nền backdrop mirror sau textarea trong suốt (chỉ bật khi
// đang tìm); selection hiện tại vẫn là setSelectionRange thật. Panel tìm kiếm là khối
// fullwidth trên nhật ký (toggleFindPanel), không phải modal.
let _fMatches=[],_fIdx=-1;
function toggleFindPanel(show){const p=$('findPanel');if(!p)return false;
const on=typeof show==='boolean'?show:p.style.display==='none';
p.style.display=on?'block':'none';
if(on){const f=$('fFind');if(f)f.focus();}
return on;}
function fPane(){return $($('fTarget').value==='tSrc'?'tSrc':'tOut');}
function fPaneText(pane){return ('value' in pane)?pane.value:pane.textContent;}
function fMsg(t){$('fMsg').textContent=t;}
function fBuild(){const pat=$('fFind').value;
if(!pat){fMsg('Nhập mẫu tìm.');return null;}
let src=$('fRegex').checked?pat:pat.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');
if($('fWord').checked)src='\\b(?:'+src+')\\b';
try{return new RegExp(src,'g'+($('fCase').checked?'':'i')+'u');}
catch(e){fMsg('Regex lỗi: '+e.message);return null;}}
function fSelect(pane,idx,len){try{pane.focus();pane.setSelectionRange(idx,idx+len);}catch(e){}
try{const lh=pane.scrollHeight/Math.max(1,(pane.value||'').split('\n').length);
pane.scrollTop=Math.max(0,(pane.value.slice(0,idx).split('\n').length-3)*lh-pane.clientHeight/2);}catch(e){}}
function fPaint(cur){const pane=fPane(),text=fPaneText(pane),re=fBuild();if(!re)return false;
_fMatches=[...text.matchAll(re)].filter(m=>m[0].length>0).map(m=>({index:m.index,len:m[0].length,text:m[0]}));
if(_fIdx>=_fMatches.length)_fIdx=_fMatches.length-1;
if(cur>=0&&_fMatches[cur])fSelect(pane,_fMatches[cur].index,_fMatches[cur].len);
fMsg(_fMatches.length?`${_fMatches.length} kết quả — ${cur+1}/${_fMatches.length}`:'Không thấy.');
fHitsRender();hlRender($('fTarget').value);
return true;}
// Tìm kiếm từ đầu (nút cạnh ô từ khóa): xả kết quả cũ rồi tìm cái đầu tiên.
function fSearch(){_fMatches=[];_fIdx=-1;fNext(1);}
// Danh sách vị trí thay cho highlight toàn văn: rẻ (không overlay, không chạm editor),
// click dòng nào nhảy tới đó. Textarea không có DOM con nên không <mark> được.
function fLineNo(text,idx){let l=1;for(let i=0;i<idx;i++)if(text[i]==='\n')l++;return l;}
function fLineAt(text,idx){const s=text.lastIndexOf('\n',idx-1)+1;let e=text.indexOf('\n',idx);if(e<0)e=text.length;return text.slice(s,e);}
function fHitsRender(){const box=$('fHits');if(!box)return;box.innerHTML='';
if(!_fMatches.length)return;
const text=fPaneText(fPane());
_fMatches.slice(0,100).forEach((m,i)=>{const b=document.createElement('button');
b.className='btn';b.style.cssText='display:block;width:100%;text-align:left;margin:2px 0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;';
b.textContent=`${i+1}. dòng ${fLineNo(text,m.index)}: ${fLineAt(text,m.index).trim().slice(0,80)}`;
b.onclick=()=>{_fIdx=i;const p2=fPane();fSelect(p2,m.index,m.len);
fMsg(`${_fMatches.length} kết quả — ${_fIdx+1}/${_fMatches.length}`);};
box.appendChild(b);});
if(_fMatches.length>100){const p=document.createElement('p');p.className='f7';
p.textContent=`…và ${_fMatches.length-100} kết quả nữa (dùng Tìm lên/xuống).`;box.appendChild(p);}}
function fHitsClear(){const box=$('fHits');if(box)box.innerHTML='';}
function fNext(dir){if(!_fMatches.length){if(!fPaint(0))return;if(!_fMatches.length)return;}
_fIdx=(_fIdx<0?0:(_fIdx+dir+_fMatches.length)%_fMatches.length);
const pane=fPane(),m=_fMatches[_fIdx];if(m)fSelect(pane,m.index,m.len);
fMsg(`${_fMatches.length} kết quả — ${_fIdx+1}/${_fMatches.length}`);
hlRender($('fTarget').value);}
function fReplace(){const pane=fPane();if(!fPaint(Math.max(_fIdx,0)))return;
if(!_fMatches.length||_fIdx<0)return;
const m=_fMatches[_fIdx],text=fPaneText(pane),single=new RegExp(fBuild().source,fBuild().flags.replace('g',''));
const rep=m.text.replace(single,$('fRepl').value);
const next=text.slice(0,m.index)+rep+text.slice(m.index+m.len);
if('value' in pane)pane.value=next;else pane.textContent=next;
try{pane.focus();pane.setSelectionRange(m.index,m.index+rep.length);}catch(e){}
_fIdx=-1;fPaint(0);}
function fReplaceAll(){if($('fScope').value!=='one'){fReplaceAllScope();return;}
const pane=fPane(),re=fBuild();if(!re)return;
const text=fPaneText(pane),ms=[...text.matchAll(re)].filter(m=>m[0].length>0);
const next=text.replace(re,$('fRepl').value);
if('value' in pane)pane.value=next;else pane.textContent=next;
_fMatches=[];_fIdx=-1;fHitsClear();hlClearAll();fMsg(`Đã thay ${ms.length} chỗ.`);}
async function fReplaceAllScope(){const scope=$('fScope').value,p=wsProj();
if(!p){fMsg('Chọn dự án trước.');return;}
const d=await fetch(`/api/projects/${encodeURIComponent(p)}/files`).then(J);
const n=(scope==='sources'?d.sources:d.results).length;
if(!n||!confirm(`Thay hết trong ${n} file ${scope}? Không hoàn tác được.`))return;
try{const r=await fetch('/api/find-replace',{method:'POST',headers:{'Content-Type':'application/json'},
body:JSON.stringify({project:p,side:scope,pattern:$('fFind').value,repl:$('fRepl').value,
regex:$('fRegex').checked,case:$('fCase').checked,word:$('fWord').checked})}).then(J);
fMsg(`Đã thay ${r.total} chỗ trong ${Object.keys(r.files).length} file.`);
if(_wsSrc)wsOpen(encodeURIComponent(_wsSrc),{skipDirtyGuard:true});listFiles();}
catch(e){fMsg(e.message);}}
['tSrc','tOut'].forEach(id=>$(id).addEventListener('input',()=>{if($('fTarget').value===id&&_fMatches.length){_fMatches=[];_fIdx=-1;fHitsClear();}hlClear(id);}));
['fTarget','fScope','fFind'].forEach(id=>$(id).addEventListener('input',()=>{_fMatches=[];_fIdx=-1;fHitsClear();hlClearAll();}));
$('fTarget').addEventListener('change',()=>{_fMatches=[];_fIdx=-1;fHitsClear();hlClearAll();});
$('fScope').addEventListener('change',()=>{_fMatches=[];_fIdx=-1;fHitsClear();hlClearAll();});
// --- Highlight nền backdrop: mirror text + <mark> sau textarea trong suốt.
// Chỉ bật khi đang tìm pane này (có matches); gõ thường thì tắt hẳn để editor
// giữ nguyên 100% hành vi/giao diện. Đang gõ IME thì ẩn lớp nền.
function hlRender(id){const el=$(id),b=$(id+'Hl');if(!el||!b)return;
if($('fTarget').value!==id||!_fMatches.length){el.classList.remove('hlon');b.innerHTML='';return;}
const text=fPaneText(el);let html='',last=0;
_fMatches.slice(0,1000).forEach((m,i)=>{html+=esc(text.slice(last,m.index))+`<mark${i===_fIdx?' class="cur"':''}>${esc(m.text)}</mark>`;last=m.index+m.len;});
html+=esc(text.slice(last));b.innerHTML=html;
el.classList.add('hlon');hlSync(id);}
function hlSync(id){const el=$(id),b=$(id+'Hl');if(el&&b){b.scrollTop=el.scrollTop;b.scrollLeft=el.scrollLeft||0;}}
function hlClear(id){const el=id&&$(id),b=el&&$(el.id+'Hl');
if(el)el.classList.remove('hlon');if(b)b.innerHTML='';}
function hlClearAll(){hlClear('tSrc');hlClear('tOut');}
['tSrc','tOut'].forEach(id=>{const el=$(id);if(!el)return;
el.addEventListener('scroll',()=>hlSync(id));
el.addEventListener('compositionstart',()=>{el.classList.add('composing');const b=$(id+'Hl');if(b)b.classList.add('composing');});
el.addEventListener('compositionend',()=>{el.classList.remove('composing');const b=$(id+'Hl');if(b)b.classList.remove('composing');hlRender(id);});});
