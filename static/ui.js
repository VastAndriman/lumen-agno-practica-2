const $=s=>document.querySelector(s);let sessionId=null;const messages=$('#messages');
async function api(path,opts={}){const r=await fetch(path,opts);if(r.status===401){location.href='/';throw Error('Sesión caducada')}if(!r.ok){let m='Error de API';try{m=(await r.json()).detail||m}catch{}throw Error(m)}return r}
function view(which){const lib=which==='library';$('#chat').classList.toggle('hidden',lib);$('#library').classList.toggle('hidden',!lib);$('#title').textContent=lib?'Base de conocimiento':'Conversación';document.querySelectorAll('.nav-item').forEach(x=>x.classList.toggle('active',x.dataset.view===which))}
document.querySelectorAll('.nav-item').forEach(b=>b.onclick=()=>view(b.dataset.view));
function bindPrompts(){document.querySelectorAll('[data-prompt]').forEach(b=>b.onclick=()=>{$('#prompt').value=b.dataset.prompt;send()})}
function reset(){sessionId=null;messages.innerHTML=`<div class="welcome"><div class="welcome-icon">✳</div><p class="eyebrow">TU TUTOR DE HISTORIA</p><h1>Hola, Javier.<br><em>¿Qué época exploramos hoy?</em></h1><p class="welcome-copy">Exploremos historia universal, América Latina y Ecuador con cronologías, documentos y fuentes.</p><div class="suggestions"><button class="suggestion" data-prompt="Explica las causas y consecuencias de la Revolución francesa y cita fuentes fiables."><span>↗</span><b>Explorar un acontecimiento</b><small>Comprende causas y consecuencias</small></button><button class="suggestion" data-prompt="¿Qué información relevante hay en los documentos de mi biblioteca?"><span>▧</span><b>Consultar mis documentos</b><small>Pregunta sobre tu base de conocimiento</small></button><button class="suggestion" data-prompt="Crea una cronología de la independencia de Ecuador, verifica las fechas y cita las fuentes consultadas."><span>⌘</span><b>Historia de Ecuador</b><small>Construye una línea de tiempo</small></button></div></div>`;bindPrompts();$('#prompt').focus()}
$('#new-chat').onclick=reset;bindPrompts();
function add(role,text){const row=document.createElement('div');row.className='message-row '+role;if(role==='assistant'){const icon=document.createElement('div');icon.className='message-avatar';icon.textContent='✳';row.append(icon)}const bubble=document.createElement('div');bubble.className='bubble';bubble.textContent=text;row.append(bubble);messages.append(row);messages.scrollTop=messages.scrollHeight;return bubble}
function temporaryError(error){return /503|502|504|500|Service Unavailable|overload|timed? ?out|timeout/i.test(String(error.message||error))}
function friendlyError(error){const text=String(error.message||error);if(temporaryError(error))return 'Google está temporalmente ocupado. No se completó la respuesta; vuelve a intentarlo en un momento.';if(/429|quota|RESOURCE_EXHAUSTED/i.test(text))return 'Se alcanzó la cuota de Gemini. Revisa los límites de tu proyecto en Google AI Studio.';if(/401|403|API.key|permission/i.test(text))return 'Gemini no aceptó el acceso. Revisa tu clave en Conectar modelo.';return 'No se pudo completar la consulta. Inténtalo otra vez; si continúa, revisaremos la conexión.'}
async function send(){
 const input=$('#prompt'),text=input.value.trim();if(!text||$('#send').disabled)return;
 view('chat');if(messages.querySelector('.welcome'))messages.innerHTML='';add('user',text);input.value='';input.style.height='auto';
 const bubble=add('assistant','Buscando fuentes y preparando respuesta…');bubble.classList.add('typing');$('#send').disabled=true;
 const form=new URLSearchParams({message:text,stream:'true'});if(sessionId)form.set('session_id',sessionId);
 let answer='';
 function show(){bubble.classList.remove('typing');bubble.innerHTML=markdown(answer)}
 async function request(stream){form.set('stream',String(stream));if(sessionId)form.set('session_id',sessionId);return api('/api/os/agents/investigador/runs',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded','Accept':stream?'text/event-stream':'application/json'},body:form})}
 try{
  try{
   const r=await request(true),reader=r.body.getReader(),decoder=new TextDecoder();let buffer='';
   function event(block){const data=block.split('\n').filter(x=>x.startsWith('data:')).map(x=>x.slice(5).trimStart()).join('\n');if(!data)return;let d;try{d=JSON.parse(data)}catch{return}if(d.session_id)sessionId=d.session_id;if(d.event==='RunError')throw Error(d.content||'Error de Gemini');if(d.event==='RunContent'&&typeof d.content==='string'){answer+=d.content;show()}}
   try{while(true){const {value,done}=await reader.read();if(done)break;buffer+=decoder.decode(value,{stream:true}).replace(/\r\n/g,'\n');const blocks=buffer.split('\n\n');buffer=blocks.pop();blocks.forEach(event)}if(buffer)event(buffer)}finally{await reader.cancel().catch(()=>{})}
  }catch(error){
   if(answer||!temporaryError(error))throw error;
   bubble.textContent='Gemini está ocupado; intentando recibir la respuesta completa…';
   const data=await(await request(false)).json();if(data.session_id)sessionId=data.session_id;
   if(data.status==='ERROR'||!data.content)throw Error(data.content||'503 Service Unavailable');
   answer=typeof data.content==='string'?data.content:JSON.stringify(data.content);show();
  }
  if(!answer)throw Error('Respuesta vacía');await loadSessions();
 }catch(error){bubble.classList.remove('typing');bubble.textContent=(answer?answer+'\n\nLa respuesta se interrumpió. ': '')+friendlyError(error)}
 finally{$('#send').disabled=false;messages.scrollTop=messages.scrollHeight}
}
function markdown(s){let x=s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');x=x.replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g,'<a target="_blank" rel="noopener" href="$2">$1</a>').replace(/\*\*(.+?)\*\*/g,'<b>$1</b>').replace(/`([^`]+)`/g,'<code>$1</code>').replace(/\n/g,'<br>');return x}
$('#send').onclick=send;$('#prompt').onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();send()}};$('#prompt').oninput=e=>{e.target.style.height='auto';e.target.style.height=Math.min(e.target.scrollHeight,130)+'px'};
async function openSession(id){
 const d=await(await api('/api/os/sessions/'+encodeURIComponent(id))).json();sessionId=id;messages.innerHTML='';
 for(const message of d.chat_history||[]){if((message.role==='user'||message.role==='assistant')&&typeof message.content==='string'&&message.content)add(message.role,message.content)}
 if(!messages.children.length)add('assistant','Esta sesión aún no tiene mensajes.');view('chat')
}
async function loadSessions(){try{const d=await(await api('/api/os/sessions?limit=50')).json();$('#sessions').innerHTML='';(d.data||d.sessions||[]).forEach(s=>{
 const row=document.createElement('div');row.className='session-entry';const b=document.createElement('button');b.className='session-row';b.textContent=s.session_name||s.title||s.session_id;b.title=s.session_id;b.onclick=()=>openSession(s.session_id).catch(err=>alert(err.message));
 const rename=document.createElement('button');rename.textContent='✎';rename.title='Renombrar';rename.onclick=async()=>{const name=prompt('Nuevo nombre',b.textContent);if(!name?.trim())return;await api('/api/os/sessions/'+encodeURIComponent(s.session_id)+'/rename',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({session_name:name.trim()})});await loadSessions()};
 const del=document.createElement('button');del.textContent='×';del.title='Eliminar';del.onclick=async()=>{if(!confirm('¿Eliminar esta conversación?'))return;await api('/api/os/sessions/'+encodeURIComponent(s.session_id),{method:'DELETE'});if(sessionId===s.session_id)reset();await loadSessions()};
 row.append(b,rename,del);$('#sessions').append(row)
})}catch(err){$('#sessions').textContent=err.message}}
async function vectorStatus(){try{const d=await(await api('/api/knowledge/status')).json();$('#vector-status').textContent=`ChromaDB · ${d.collection} · ${d.fragments} fragmentos · ${d.dimensions} dimensiones`}catch(e){$('#vector-status').textContent='No se pudo consultar la base vectorial'}}
$('#refresh').onclick=loadSessions;loadSessions();vectorStatus();
$('#file').onchange=async e=>{const f=e.target.files[0];if(!f)return;$('#upload-status').textContent='Indexando documento…';const fd=new FormData();fd.append('file',f);try{await api('/api/knowledge/upload',{method:'POST',body:fd});$('#upload-status').textContent='✓ '+f.name+' añadido a la biblioteca.';await vectorStatus()}catch(err){$('#upload-status').textContent='No se pudo cargar: '+err.message}e.target.value=''};
$('#logout').onclick=async()=>{await fetch('/api/logout',{method:'POST'});location.href='/'};
