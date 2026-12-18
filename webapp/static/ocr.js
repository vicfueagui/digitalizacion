'use strict';
document.addEventListener('DOMContentLoaded',()=>{
 const desk=window.OCRDesk,root=document.querySelector('#coding-desk');if(!desk||!root)return;
 const $=id=>document.getElementById(id),results=$('ocr-results'),message=t=>$('ocr-status').textContent=t;
 const base=`/expedientes/${desk.state().work}/ocr/`;let token=null,serial=0,currentJob=null,currentResult=null,timer=null,operating=false;
 const jobs=new Map(),signature=s=>JSON.stringify([s.file?.id,s.expected]),same=s=>signature(desk.state())===signature(s);
 const reasons={REGLAS_FUERA_DE_ALCANCE:'Las reglas disponibles requieren páginas que este análisis no examina.',SIN_TEXTO:'No se recuperó texto legible de la primera página. Revisa su orientación y calidad.',SIN_REGLAS_ACTIVAS:'Hay texto, pero no hay reglas publicadas para este catálogo ni un ejemplo similar. Los borradores requieren pruebas, aprobación y publicación.',CATALOGO_CAMBIADO:'El catálogo cambió desde la publicación de las reglas. Se necesita revisar y probar otro conjunto.',EVIDENCIA_INSUFICIENTE:'Hay texto, pero no cumple las condiciones de las reglas vigentes.',SIN_EVIDENCIA_SUFICIENTE:'El texto no aporta evidencia suficiente para proponer un código.',CONFLICTO_EJEMPLOS:'Hay decisiones anteriores contradictorias. Elige el código tras revisar.',CONFLICTO_MULTIPAGINA:'Las páginas apuntan a tipos documentales distintos. Revisa el TIFF completo.',EMPATE:'Dos o más códigos tienen el mismo puntaje. Revisa sus evidencias.',CONFLICTO:'Hay evidencia para varios códigos. Revisa sus evidencias.',LIMITE_TIEMPO:'La clasificación alcanzó su límite de tiempo. Puedes continuar manualmente.',ORIGEN_NO_VALIDADO:'Las reglas disponibles no tienen una procedencia validada.',CODIGO_NO_VIGENTE:'La evidencia apunta a un código que ya no está vigente.'};
 function tab(assistant){$('ocr-panel').hidden=!assistant;$('desk-catalog').hidden=assistant;$('ocr-tab-catalog').setAttribute('aria-pressed',String(!assistant));$('ocr-tab-assistant').setAttribute('aria-pressed',String(assistant));}
 $('ocr-tab-catalog').onclick=()=>tab(false);$('ocr-tab-assistant').onclick=()=>tab(true);
 function update(){const s=desk.state(),enabled=Boolean(token&&s.canAct&&s.file?.active&&!operating);$('ocr-analyze').disabled=!enabled;$('ocr-pending').disabled=!token||operating||!s.canAct;results.querySelectorAll('button,select,input').forEach(e=>e.disabled=!enabled);}
 function clear(){serial++;clearTimeout(timer);currentResult=null;currentJob=null;results.replaceChildren();$('ocr-cancel').hidden=true;message('Selecciona Analizar para consultar sugerencias del TIFF actual.');update();}
 function text(tag,value,cls){const n=document.createElement(tag);n.textContent=value;if(cls)n.className=cls;return n;}
 async function get(url){const r=await fetch(url);const a=await desk.jsonReply(r);if(!r.ok)throw Error(a.error||'No se pudo consultar el análisis.');return a;}
 async function send(url,values){const {response,answer}=await desk.post(url,values);if(!response.ok)throw Error(answer.error||'No se pudo confirmar la acción.');return answer;}
 async function analyze(s,show=true){
  if(!s.file?.active||!s.canAct)return;
  const generation=serial;const job=await send(base+'analizar/',{ticket:token,file_id:s.file.id,expected:s.expected});
  jobs.set(signature(s),job.id);
  if(show&&generation===serial&&same(s)){currentJob=job.id;poll(s,job.id,generation);}
 }
 async function poll(s,job,generation){
  try{
   const state=await get(base+job+'/');if(generation!==serial||!same(s))return;
   currentJob=job;$('ocr-cancel').hidden=!['queued','running'].includes(state.state);
   message(`${state.scope==='physical-first-page-v1'?'OCR: solo página 1 de '+state.physical_total+' · ':'Análisis histórico · '}${state.state==='queued'?'En espera':state.state==='running'?'Leyendo página 1':state.state==='done'?'Análisis terminado':'Análisis detenido'} · ${state.completed}/${state.total}`);
   if(state.state==='done'){
    const proposal=await get(base+job+'/sugerencias/');if(generation!==serial||!same(s))return;
    currentResult=proposal;render(s,proposal);update();
   }else if(['queued','running'].includes(state.state)){timer=setTimeout(()=>poll(s,job,generation),900);}
   else{results.replaceChildren();message((state.completed>0&&state.completed<state.total?`Lectura parcial: ${state.completed}/${state.total} páginas. No se generan sugerencias con una lectura incompleta. `:'No hay resultado utilizable. ')+(state.error||state.state)+'. La codificación manual sigue disponible.');if(state.attempts<3&&state.scope==='physical-first-page-v1'){const b=text('button','Reintentar análisis');b.type='button';b.onclick=async()=>{if(generation!==serial||!same(s))return;try{await send(base+job+'/accion/',{ticket:token,action:'retry'});if(generation===serial&&same(s)){results.replaceChildren();poll(s,job,generation);}}catch(e){if(generation===serial)message(e.message);}};results.append(b);}}
  }catch(e){if(generation===serial)message(e.message);update();}
 }
 function render(s,p){
  results.replaceChildren();
  if(p.reading){const r=p.reading;results.append(text('p',`OCR: solo página 1 de ${r.physical_total}. Lectura ${r.processed===1?'completa para este alcance':'pendiente'}; ${r.with_text?'con texto.':'sin texto legible.'}`));const o=r.orientation||{};results.append(text('p',o.status==='confirmed'?(o.rotation_cw?`Giro OCR aplicado: ${o.rotation_cw}° en sentido horario.`:'Orientación OCR confirmada; sin giro adicional.'):'Orientación no confirmada. Se conservó la orientación entregada por el lector TIFF.'));}
  if(p.ruleset_id&&p.ruleset_id!=='none')results.append(text('small','Conjunto de reglas: '+p.ruleset_id.slice(0,12)+' · '+(p.rule_versions||[]).map(r=>r.id+' r'+r.revision).join(', ')));
  if(p.abstention)results.append(text('p',(reasons[p.abstention]||'No hay una propuesta única suficientemente sustentada.')+' Puedes elegir el código manualmente.','ocr-warning'));
  p.candidates.forEach(c=>{const card=text('div','', 'ocr-candidate');card.append(text('strong',c.code+' · '+c.title));card.append(text('small',c.source==='memory'?`Basado en ${new Set(c.examples).size} decisión(es) humana(s) anterior(es). Similitud de encabezados, no porcentaje de acierto.`:'Coincide con una regla revisada.'));
   (c.evidence||[]).slice(0,3).forEach(e=>card.append(text('small',`Página ${e.page}: ${e.terms.join(' · ')}`)));
   (c.rule_evidence||[]).slice(0,3).forEach(e=>card.append(text('small',`Página ${e.page}, regla ${e.rule_id}: ${e.excerpt}`)));
   if(!p.abstention){const b=text('button','Aceptar '+c.code);b.type='button';b.onclick=()=>decide(s,p,'accept',c.code);card.append(b);}results.append(card);});
  const label=text('label','Código elegido por mí'),select=document.createElement('select');select.id='ocr-correction';select.append(new Option('Selecciona un código…',''));s.catalog.forEach(c=>select.append(new Option(c.code+' · '+c.title,c.code)));label.append(select);results.append(label);
  const confirmation=text('label','', 'ocr-check'),check=document.createElement('input');check.type='checkbox';check.id='ocr-reviewed';confirmation.append(check,document.createTextNode('Revisé este TIFF y confirmo mi decisión.'));results.append(confirmation);
  const noteLabel=text('label','Motivo o evidencia'),note=document.createElement('textarea');note.id='ocr-comment';note.maxLength=500;note.rows=2;note.value='Cotejé el documento visible y registro mi elección de código.';noteLabel.append(note);results.append(noteLabel);
  [['correct','Elegir otro código'],['reject','Rechazar propuesta'],['skip','Omitir por ahora'],['report','Reportar regla o ejemplo']].forEach(([action,label])=>{const b=text('button',label);b.type='button';b.onclick=()=>decide(s,p,action,select.value);results.append(b);});
 }
 async function decide(s,p,choice,code){
  if(operating||!same(s)||currentResult?.id!==p.id||!desk.state().canAct){message('La selección cambió; revisa el TIFF actual.');return;}
  if(!$('ocr-reviewed')?.checked){message('Marca la casilla de revisión antes de confirmar.');return;}
  if(['accept','correct'].includes(choice)&&!code){message('Elige un código.');return;}
  operating=true;desk.lock(true);update();
  try{
   const answer=await send(base+'decision/',{ticket:p.ticket,suggestion:p.id,choice,code,expected:s.expected,file_id:s.file.id,integration:s.integration,confirmed:true,remember:$('ocr-remember').checked,comment:$('ocr-comment').value});
   if(same(s))await desk.apply(answer);clear();message(answer.result.message);
  }catch(e){currentResult=null;results.replaceChildren();message(e.message+' Revisa el historial antes de repetir una escritura.');}
  finally{operating=false;desk.lock(false);update();}
 }
 $('ocr-analyze').onclick=async()=>{const s=desk.state();clear();operating=true;update();try{await analyze(s);}catch(e){message(e.message);}finally{operating=false;update();}};
 $('ocr-pending').onclick=async()=>{const s=desk.state(),pending=s.files.filter(f=>f.active&&!f.code).slice(0,20);if(!pending.length){message('No hay TIFF pendientes de código.');return;}operating=true;update();let count=0;try{for(const f of pending){if(desk.state().sessionLost)break;await analyze({...s,file:f,expected:[f.version_id,f.version,f.code||null,f.active?1:0]},false);count++;}message(`${count} TIFF enviados a análisis (máximo 20 por lote). Selecciona uno y pulsa Analizar para ver su avance.`);}catch(e){message(`${count} en cola. `+e.message);}finally{operating=false;update();}};
 $('ocr-cancel').onclick=async()=>{if(!currentJob)return;try{await send(base+currentJob+'/accion/',{ticket:token,action:'cancel'});message('Cancelación solicitada.');}catch(e){message(e.message);}};
 root.addEventListener('desk-selection',clear);root.addEventListener('desk-busy',update);
 get(base).then(r=>{token=r.available?r.ticket:null;$('ocr-remember').disabled=!token;message(r.available?'OCR local listo: solo primera página de cada TIFF. La memoria histórica anterior se conserva, pero requiere una lectura compatible para nuevas sugerencias.':r.message);update();}).catch(e=>{$('ocr-remember').disabled=true;message(e.message);update();});
 update();
});
