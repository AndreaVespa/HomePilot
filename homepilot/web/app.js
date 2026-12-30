'use strict';
const $=id=>document.getElementById(id);
const token=document.querySelector('meta[name=homepilot-token]').content;
let layout=null, proposal=null, pinned=new Set(), busy=false;
function el(tag, text, cls){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;}
function status(text,error=false){$('status').textContent=text;$('status').className=error?'error':'';}
async function call(path,body={}){const res=await fetch('/api/'+path,{method:'POST',headers:{'Content-Type':'application/json','X-HomePilot-Token':token},body:JSON.stringify(body)});const result=await res.json();if(!res.ok)throw Error(result.error||'Errore');return result;}
function controls(){
 for(const id of ['usb','demo','import','mode','discover'])$(id).disabled=busy;
 $('plan').disabled=busy||!layout;$('snapshot').disabled=busy||!layout;$('export').disabled=busy||!proposal;
 $('preference').disabled=busy||$('mode').value!=='ollama';
 document.querySelectorAll('#current input[type=checkbox]').forEach(x=>x.disabled=busy);
}
async function run(message,action){if(busy)return;busy=true;controls();status(message);try{await action();}catch(e){status(e.message,true);}finally{busy=false;controls();}}
function appNode(app, selectable=false){const row=el(selectable?'label':'div',undefined,'item');if(selectable){const c=el('input');c.type='checkbox';c.checked=pinned.has(app.ref);c.setAttribute('aria-label','Mantieni '+app.name);c.addEventListener('change',()=>{c.checked?pinned.add(app.ref):pinned.delete(app.ref);clearProposal();controls();});row.append(c);}row.append(el('span',app.name.slice(0,1).toUpperCase(),'chip'),el('span',app.name));return row;}
function group(parent,name,items){const section=el('div',undefined,'group');section.append(el('h3',name));const list=el('div',undefined,'items');for(const item of items)list.append(appNode(item, parent.id==='current'&&!item.dock));section.append(list);parent.append(section);}
function clearProposal(){proposal=null;$('proposal').className='empty';$('proposal').textContent='Genera una nuova proposta.';}
function load(data){layout=data;pinned=new Set();clearProposal();const curr=$('current');curr.replaceChildren();curr.className='';const by=new Map();for(const a of data.apps){if(!by.has(a.location))by.set(a.location,[]);by.get(a.location).push(a);}for(const [name,items] of by)group(curr,name,items);if(data.protected.length){const protectedList=data.protected.map(a=>({...a,name:a.name+' · '+a.location,dock:true}));group(curr,'Elementi protetti / sconosciuti',protectedList);}
 $('count').textContent=data.apps.length+' app · '+data.pages+' pagine';status(data.source+' — '+data.protected.length+' elementi protetti. La Libreria app non è inclusa.');}
function showPlan(data){proposal=data;const target=$('proposal');target.replaceChildren();target.className='';target.append(el('p',data.folders.length+' cartelle suggerite · '+data.app_count+' app contabilizzate','muted'));
 if(data.retained.length)group(target,'Da mantenere',data.retained);
 for(const folder of data.folders){const section=el('div',undefined,'group');section.append(el('h3',folder.name+' · '+folder.apps.length));for(const [i,page] of folder.folder_pages.entries()){if(i) section.append(el('p','Pagina '+(i+1),'muted'));const grid=el('div',undefined,'folder');page.forEach(a=>grid.append(appNode(a)));section.append(grid);}target.append(section);}
 target.append(el('p',data.protected.length+' elementi protetti esclusi dalla proposta.','muted'));status('Proposta '+(data.mode==='ollama'?'Ollama locale':'offline')+' pronta. Nessuna modifica all’iPhone.');}
function download(name,data,type){const url=URL.createObjectURL(new Blob([data],{type}));const a=el('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),2000);}
async function refreshDiscovery(){
  const connection=$('connection');
  try{
    const d=await call('discover');
    if(!d.ok){
      connection.textContent='Rilevamento USB non riuscito ('+(d.error_type||'servizio non disponibile')+'). Verifica Apple Devices e il cavo.';
    }else if(d.usb){
      connection.textContent=d.usb===1?'✓ Dispositivo Apple USB rilevato. Premi Leggi iPhone USB.':d.usb+' dispositivi Apple USB rilevati. Collegane uno solo.';
    }else if(d.network){
      connection.textContent='Dispositivo rilevato via rete. Per acquisire la Home, collegalo tramite USB.';
    }else{
      connection.textContent='Servizio Apple attivo, nessun dispositivo USB rilevato. Collega l’iPhone sbloccato.';
    }
    if(!d.dependency)connection.textContent+=' Dipendenza di lettura non installata: esegui Setup-Windows.cmd.';
  }catch(error){connection.textContent='Impossibile controllare la connessione: '+error.message;}
}
$('discover').onclick=()=>run('Controllo connessione…',async()=>{await refreshDiscovery();status('Premi Leggi iPhone USB per acquisire la Home.');});
$('usb').onclick=()=>run('Lettura USB in corso. Controlla l’iPhone...',async()=>load(await call('usb')));
$('demo').onclick=()=>run('Carico dati simulati...',async()=>load(await call('demo')));
$('import').onchange=()=>{const f=$('import').files[0];if(!f)return;run('Importazione...',async()=>{if(f.size>5*1024*1024)throw Error('File troppo grande (massimo 5 MB).');const b=new Uint8Array(await f.arrayBuffer());let s='';for(let i=0;i<b.length;i+=8192)s+=String.fromCharCode(...b.subarray(i,i+8192));load(await call('import',{data:btoa(s)}));$('import').value='';});};
$('plan').onclick=()=>run($('mode').value==='ollama'?'Ollama sta classificando localmente. Può richiedere alcuni minuti.':'Genero la proposta...',async()=>{clearProposal();showPlan(await call('plan',{fingerprint:layout.fingerprint,pinned:[...pinned],mode:$('mode').value,preference:$('preference').value}));});
$('mode').onchange=()=>{clearProposal();controls();};$('preference').oninput=()=>{clearProposal();controls();};
$('snapshot').onclick=()=>run('Esporto il layout originale...',async()=>{const data=await call('snapshot',{fingerprint:layout.fingerprint});download('homepilot-original.plist',Uint8Array.from(atob(data.base64),c=>c.charCodeAt(0)),'application/octet-stream');status('Snapshot originale esportato. Non è ancora un backup ripristinabile sul dispositivo.');});
$('export').onclick=()=>{if(proposal)download('homepilot-proposal.json',JSON.stringify(proposal,null,2),'application/json');};
controls();
refreshDiscovery();
