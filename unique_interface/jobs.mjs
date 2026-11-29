const el=(tag,text)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;return n};
async function request(url,method='GET',body){
 const res=await fetch(url,{method,headers:body?{'Content-Type':'application/json'}:{},body:body&&JSON.stringify(body)});
 if(!res.ok)throw Error('Request failed ('+res.status+')');
 return res.status===204?null:res.json()
}
export function tools(schema,status){
 let last=null;const records=[];
 const area=el('section'),record=el('button','Start API recording'),save=el('button','Download recorded requests');save.hidden=true;let recording=false;
 record.onclick=()=>{recording=!recording;record.textContent=recording?'Stop recording':'Start API recording';save.hidden=!records.length};
 save.onclick=()=>{const url=URL.createObjectURL(new Blob([JSON.stringify(records,null,2)],{type:'application/json'}));const a=el('a');a.href=url;a.download='unique-requests.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)};
 area.append(record,save);
 if(schema.feedback){const note=el('input'),flag=el('button','Flag last output');note.setAttribute('aria-label','Feedback note');flag.onclick=async()=>{if(!last)return;try{await request('./feedback','POST',{...last,note:note.value});status.textContent='Feedback saved'}catch(e){status.textContent=e.message}};area.append(note,flag)}
 if(schema.rtc){
  const start=el('button','Start live audio and video'),stop=el('button','Stop live media'),preview=el('video');preview.autoplay=true;preview.playsInline=true;preview.controls=true;let pc,stream;
  function close(){pc?.close();pc=null;stream?.getTracks().forEach(t=>t.stop());stream=null;preview.srcObject=null;start.disabled=false}
  stop.onclick=close;addEventListener('pagehide',close,{once:true});
  start.onclick=async()=>{start.disabled=true;try{
   stream=await navigator.mediaDevices.getUserMedia({audio:true,video:true});pc=new RTCPeerConnection();const peer=pc;
   const remote=new MediaStream();preview.srcObject=remote;peer.ontrack=e=>remote.addTrack(e.track);
   stream.getTracks().forEach(t=>peer.addTrack(t,stream));await peer.setLocalDescription(await peer.createOffer());
   if(peer.iceGatheringState!=='complete')await new Promise(resolve=>{const timer=setTimeout(resolve,5000);peer.onicegatheringstatechange=()=>{if(peer.iceGatheringState==='complete'){clearTimeout(timer);resolve()}}});
   await peer.setRemoteDescription(await request('./rtc','POST',peer.localDescription.toJSON()))
  }catch(e){close();status.textContent=e.message}};area.append(start,stop,preview)
 }
 document.querySelector('main').append(area);
 const translate=schema.translations||{};const dict=translate[navigator.language]||translate[navigator.language.split('-')[0]]||{};
 for(const node of document.querySelectorAll('button,summary,legend,h1,label>span,a'))if(dict[node.textContent])node.textContent=dict[node.textContent];
 return async function execute(name,values,onOutput){
  if(recording){records.push({event:name,inputs:values});save.hidden=false}
  const start=performance.now(),{id}=await request('./jobs','POST',{event:name,inputs:values});
  const url='./jobs/'+encodeURIComponent(id),cancel=el('button','Cancel job'),bar=el('progress'),line=el('div');bar.max=1;
  cancel.onclick=async()=>{cancel.disabled=true;try{await request(url,'DELETE')}catch(e){status.textContent=e.message}};line.append(bar,cancel);area.prepend(line);
  let revision=0;
  try{while(true){const job=await request(url);
   bar.value=job.progress;status.textContent=job.position?'Queue position '+job.position:job.message||job.status;
   if(job.revision!==revision){onOutput(job.outputs);revision=job.revision}
   if(job.status==='done'){last={event:name,outputs:job.outputs};return {outputs:job.outputs||[],duration_ms:Math.round(performance.now()-start)}}
   if(job.status==='cancelled'||job.status==='failed')throw Error('Job '+job.status);
   await new Promise(r=>setTimeout(r,150))
  }}finally{line.remove()}
 }
}
