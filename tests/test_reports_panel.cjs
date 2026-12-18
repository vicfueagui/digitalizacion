const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');
const here=__dirname,code=fs.readFileSync(path.join(here,'../webapp/static/reports.js'),'utf8');
const defaults=['id','folio','fecha_folio','digitalizador','sistema','nombre','curp','legajo','fecha_fisicos','cantidad_fisicos','fecha_digitales','cantidad_digitales','fecha_codificado','cantidad_paginas'];
let focused=null;
class Item{
 constructor(key){this.dataset={column:key};this.input={checked:defaults.includes(key),focus:()=>{focused=key;}};this.up={dataset:{reportMove:'up'},disabled:true,closest:s=>s==='li'?this:this.up};this.down={dataset:{reportMove:'down'},disabled:true,closest:s=>s==='li'?this:this.down};}
 querySelector(s){return s==='input'?this.input:s.includes('up')?this.up:this.down;}
 get previousElementSibling(){return list.children[list.children.indexOf(this)-1]||null;}
 get nextElementSibling(){return list.children[list.children.indexOf(this)+1]||null;}
}
const list={children:[],dataset:{defaults:defaults.join(' ')},events:{},addEventListener(n,fn){this.events[n]=fn;},
 appendChild(row){const i=this.children.indexOf(row);if(i>=0)this.children.splice(i,1);this.children.push(row);},
 insertBefore(row,before){const i=this.children.indexOf(row);if(i>=0)this.children.splice(i,1);this.children.splice(this.children.indexOf(before),0,row);}};
list.children=[...defaults,'estado','prioridad','etapa_revision_en_curso_ultima_entrada'].map(k=>new Item(k));
const status={textContent:''},buttons=['all','none','defaults'].map(mode=>({dataset:{reportSelect:mode},disabled:true,addEventListener(n,fn){this[n]=fn;}}));
const search={value:'',events:{},addEventListener(n,fn){this.events[n]=fn;}};
const document={getElementById:id=>id==='report-columns'?list:id==='report-search'?search:status,querySelectorAll:()=>buttons};
vm.runInNewContext(code,{document});let checks=[];
function check(name,value){assert.ok(value,name);checks.push(name);}
const selected=()=>list.children.filter(r=>r.input.checked).map(r=>r.dataset.column);
check('Predeterminadas iniciales',JSON.stringify(selected())===JSON.stringify(defaults));
check('Controles activados y límites deshabilitados',buttons.every(b=>!b.disabled)&&list.children[0].up.disabled&&list.children.at(-1).down.disabled);
buttons[0].click();check('Todas seleccionadas',selected().length===17);
buttons[1].click();check('Ninguna seleccionada sin reactivar predeterminadas',selected().length===0&&status.textContent.startsWith('0 columnas'));
buttons[2].click();check('Restablecer catorce columnas',JSON.stringify(selected())===JSON.stringify(defaults));
const first=list.children[0];list.events.click({target:first.down});check('Bajar cambia orden y enfoca columna',list.children[1]===first&&focused==='id');
list.events.click({target:first.up});check('Subir revierte orden',list.children[0]===first);
list.events.click({target:first.up});check('No sale de límite superior',list.children[0]===first);
const extra=list.children.at(-1);extra.input.checked=true;list.events.change();check('Cambio manual actualiza contador',status.textContent.startsWith('15 columnas'));
list.events.click({target:extra.up});buttons[2].click();check('Restablecer después de reordenar',JSON.stringify(selected())===JSON.stringify(defaults)&&!extra.input.checked);
search.value='REVISIÓN';search.events.input();
check('Buscar sin distinguir acentos muestra la etapa',list.children.filter(r=>!r.hidden).length===1&&list.children.find(r=>!r.hidden).dataset.column.startsWith('etapa_revision'));
check('Buscar no desmarca otras columnas',selected().length===14);
check('Orden protegido durante búsqueda',list.children.every(r=>r.up.disabled&&r.down.disabled));
buttons[2].click();check('Predeterminadas limpia búsqueda y restaura lista',search.value===''&&list.children.every(r=>!r.hidden));
const result={ok:true,count:checks.length,checks,visual_review:false};
console.log(JSON.stringify(result));module.exports=result;
