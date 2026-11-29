const el=(tag,text)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;return n};
const button=(name,fn)=>{const n=el('button',name);n.type='button';n.onclick=fn;return n};
function frame(html,script=false){
 const n=el('iframe');n.title='Embedded widget';n.setAttribute('sandbox',script?'allow-scripts':'');
 n.referrerPolicy='no-referrer';n.srcdoc=html;n.style.cssText='width:100%;height:320px;border:0';return n
}
function img(f){
 if(!/^image\/(png|jpeg|gif|webp)$/.test(f.mime))throw Error('Unsupported image format');
 const n=el('img');n.alt=f.name;n.src='data:'+f.mime+';base64,'+f.data;return n
}
async function fileValue(f){
 if(f.size>10*1024*1024)throw Error('File limit: 10 MiB');
 const data=await new Promise((ok,no)=>{const r=new FileReader();r.onload=()=>ok(r.result.split(',')[1]);r.onerror=no;r.readAsDataURL(f)});
 return {name:f.name,mime:f.type,data}
}
function canvasInput(edit){
 const n=el('div'),c=el('canvas'),ctx=c.getContext('2d');c.width=640;c.height=360;c.style.cssText='width:100%;touch-action:none;border:1px solid #aaa';
 const clear=()=>{ctx.fillStyle='white';ctx.fillRect(0,0,640,360)};clear();
 const coords=e=>{const r=c.getBoundingClientRect();return [(e.clientX-r.left)*640/r.width,(e.clientY-r.top)*360/r.height]};
 c.onpointerdown=e=>{c.setPointerCapture(e.pointerId);ctx.beginPath();ctx.moveTo(...coords(e))};
 c.onpointermove=e=>{if(c.hasPointerCapture(e.pointerId)){ctx.lineTo(...coords(e));ctx.stroke()}};
 c.onpointerup=()=>n.dispatchEvent(new Event('change',{bubbles:true}));
 if(edit){const file=el('input');file.type='file';file.accept='image/*';file.onchange=async()=>{if(!file.files[0])return;const image=await createImageBitmap(file.files[0]);clear();ctx.drawImage(image,0,0,640,360);image.close()};n.append(file)}
 const color=el('input');color.type='color';color.setAttribute('aria-label','Pen color');color.oninput=()=>ctx.strokeStyle=color.value;
 n.append(c,color,button('Clear',clear));n.getValue=()=>({name:'drawing.png',mime:'image/png',data:c.toDataURL().split(',')[1]});return n
}
function webcam(){
 const n=el('div'),v=el('video'),msg=el('span');v.muted=true;v.playsInline=true;let photo;
 function stop(){v.srcObject?.getTracks().forEach(t=>t.stop());v.srcObject=null}
 n.append(v,button('Start camera',async()=>{try{stop();v.srcObject=await navigator.mediaDevices.getUserMedia({video:true});await v.play()}catch(e){stop();msg.textContent=e.message}}),
 button('Capture',()=>{if(!v.videoWidth)return;const c=el('canvas');c.width=v.videoWidth;c.height=v.videoHeight;c.getContext('2d').drawImage(v,0,0);photo={name:'frame.jpg',mime:'image/jpeg',data:c.toDataURL('image/jpeg').split(',')[1]};stop();msg.textContent='Captured';n.dispatchEvent(new Event('change',{bubbles:true}))}),button('Stop camera',stop),msg);
 addEventListener('pagehide',stop,{once:true});n.getValue=()=>{if(!photo)throw Error('Capture an image first');return photo};return n
}
export function customInput(f){
 if(f.type==='state'){const n=el('span');let value=structuredClone(f.initial);n.getValue=()=>value;n.setValue=v=>value=v;return n}
 if(f.type==='sketch'||f.type==='imageeditor')return canvasInput(f.type==='imageeditor');
 if(f.type==='webcam')return webcam();
 if(f.type==='multimodal'){const n=el('div'),text=el('textarea'),files=el('input');files.type='file';files.multiple=true;n.append(text,files);n.getValue=async()=>({text:text.value,files:await Promise.all([...files.files].map(fileValue))});return n}
 if(f.type==='widget'){const n=el('div'),child=frame(f.document,true);let value=null;n.append(child);addEventListener('message',e=>{if(e.source===child.contentWindow&&e.data?.type==='unique:value'){value=e.data.value;n.dispatchEvent(new Event('change',{bubbles:true}))}});n.getValue=()=>value;n.setValue=v=>{value=v;child.contentWindow.postMessage({type:'unique:set',value:v},'*')};return n}
 if(f.type==='chatbot'){const n=el('div');let conversation=[];n.getValue=()=>conversation;n.setValue=v=>{conversation=structuredClone(v);n.replaceChildren();conversation.forEach(m=>{renderMessage(n,m);if(m.role==='user'){const edit=el('textarea');edit.value=m.content;edit.setAttribute('aria-label','Edit message');edit.onchange=()=>{m.content=edit.value;n.dispatchEvent(new Event('change',{bubbles:true}))};n.append(edit)}})};return n}
}
function renderMessage(parent,m){
 const box=el('article');box.append(el('b',m.role));
 const lines=String(m.content??'').split('\n');let fenced=null;
 for(const line of lines){
  if(line.startsWith('```')){if(fenced){fenced=null}else{fenced=el('pre');box.append(fenced)}continue}
  if(fenced){fenced.append(document.createTextNode(line+'\n'));continue}
  const tag=line.startsWith('### ')?'h3':line.startsWith('## ')?'h2':line.startsWith('# ')?'h1':line.startsWith('> ')?'blockquote':line.startsWith('- ')?'li':'div';
  const row=el(tag);
  for(const token of line.replace(/^(?:#{1,3} |> |- )/,'').split(/(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`|\[[^\]]+\]\(https?:\/\/[^)]+\))/g)){
   if(token.startsWith('**')&&token.endsWith('**'))row.append(el('strong',token.slice(2,-2)));
   else if(token.startsWith('*')&&token.endsWith('*'))row.append(el('em',token.slice(1,-1)));
   else if(token.startsWith('`')&&token.endsWith('`'))row.append(el('code',token.slice(1,-1)));
   else if(token.startsWith('[')&&token.includes('](')&&token.endsWith(')')){const end=token.indexOf(']('),url=token.slice(end+2,-1);if(/^https?:\/\//.test(url)){const a=el('a',token.slice(1,end));a.href=url;a.rel='noopener noreferrer';a.target='_blank';row.append(a)}else row.append(document.createTextNode(token))}
   else row.append(document.createTextNode(token))
  }
  box.append(row)
 }
 for(const file of m.attachments||[])box.append(el('small',file.name));
 if(m.tool)box.append(el('pre',JSON.stringify(m.tool,null,2)));
 if(m.media){if(m.media.mime.startsWith('image/'))box.append(img(m.media));else if(/^(audio|video)\/[a-z0-9.+-]+$/i.test(m.media.mime)){const player=el(m.media.mime.split('/')[0]);player.controls=true;player.src='data:'+m.media.mime+';base64,'+m.media.data;box.append(player)}}
 parent.append(box)
}
export function customOutput(n,k,v){
 if(k==='dynamic'){
  function walk(part,depth){if(depth>32)throw Error('View too deeply nested');if(typeof part==='string')return el('span',part);
   const tag={group:'section',heading:'h3',paragraph:'p',list:'ul',item:'li',code:'pre'}[part.type];
   if(!tag)throw Error('Unknown dynamic element');const item=el(tag,part.text);
   for(const child of part.children||[])item.append(walk(child,depth+1));return item}
  n.append(walk(v,0))
 }else if(k==='gallery')n.append(...v.map(img));
 else if(k==='highlight'){for(const [text,label] of v){const part=el(label?'mark':'span',text);part.title=label||'';n.append(part)}}
 else if(k==='figure')n.append(v.image?img(v.image):frame(v.html,true));
 else if(k==='html')n.append(frame(String(v)));
 else if(k==='progress'){const bar=el('progress');bar.max=1;bar.value=v;n.append(bar)}
 else if(k==='alert'){const msg=el('p',v);msg.setAttribute('role','alert');n.append(msg)}
 else if(k==='chatbot')v.forEach(m=>renderMessage(n,m));
 else if(['imageeditor','sketch','webcam'].includes(k))n.append(img(v));
 else if(k==='pdf'){
  if(n.dataset.url)URL.revokeObjectURL(n.dataset.url);
  const url=URL.createObjectURL(new Blob([Uint8Array.from(atob(v.data),c=>c.charCodeAt(0))],{type:'application/pdf'}));n.dataset.url=url;
  const a=el('a','Open PDF');a.href=url;a.rel='noopener noreferrer';a.target='_blank';const f=el('iframe');f.title='PDF';f.src=url;f.setAttribute('sandbox','');n.append(a,f)
 }else if(k==='annotation'){
  const c=el('canvas'),image=img(v.image);c.style.maxWidth='100%';image.onload=()=>{c.width=image.naturalWidth;c.height=image.naturalHeight;const g=c.getContext('2d');g.drawImage(image,0,0);g.strokeStyle=g.fillStyle='red';for(const [x,y,w,h,label] of v.boxes){g.strokeRect(x,y,w,h);g.fillText(label||'',x,y+12)}};n.append(c)
 }else if(k==='map'||k==='mesh'){
  const c=el('canvas');c.width=600;c.height=300;c.style.maxWidth='100%';c.tabIndex=0;const g=c.getContext('2d');n.append(c);
  if(k==='map'){g.fillStyle='#e3eef3';g.fillRect(0,0,600,300);g.strokeStyle='#9baab2';for(let x=0;x<=600;x+=50){g.strokeRect(x,0,0,300);g.strokeRect(0,x,600,0)}for(const [lat,lon,label] of v){const x=(lon+180)*600/360,y=(90-lat)*300/180;g.fillStyle='#222';g.fillRect(x-2,y-2,4,4);g.fillText(label||'',x+4,y)}}
  else{let angle=0;const scale=125/v.vertices.reduce((m,p)=>Math.max(m,...p.map(Math.abs)),1);
   const draw=()=>{g.clearRect(0,0,600,300);g.strokeStyle='#777';const pts=v.vertices.map(([x,y,z])=>[300+scale*(x*Math.cos(angle)-z*Math.sin(angle)),150-scale*y]);for(const face of v.faces){g.beginPath();face.forEach((j,i)=>i?g.lineTo(...pts[j]):g.moveTo(...pts[j]));g.closePath();g.stroke()}};
   draw();c.setAttribute('aria-label','Mesh: use the arrow keys to rotate');c.onkeydown=e=>{if(e.key==='ArrowRight'||e.key==='ArrowLeft'){e.preventDefault();angle+=(e.key==='ArrowRight'?1:-1)*.15;draw()}};c.onpointermove=e=>{if(e.buttons){angle+=e.movementX*.01;draw()}}
  }
 }else return false;return true
}
