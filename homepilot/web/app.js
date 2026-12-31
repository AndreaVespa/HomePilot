'use strict';
const $=id=>document.getElementById(id);
const token=document.querySelector('meta[name=homepilot-token]').content;
const instance=document.querySelector('meta[name=homepilot-instance]').content;
let layout=null, proposal=null, pinned=new Set(), favorites=new Set(), busy=false;
let externalTimer=null,lastAppliedExternal=null,applyResult=null,applyingLayout=false,mirrorBusy=false;
let originalPage=0,proposedPage=0,folderPage=0,openFolder=null,folderOriginal=false;
let icons=new Map(),reference=null,attempted=new Set(),screenshots=new Map(),showScreenshot=false;
let assetBusy=false,referenceRequested=false,assetGeneration=0;
let discoverBusy=false,lastUsb=null,assetInterrupted=false,changes=new Map(),dragging=false;
function el(tag,text,cls){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;}
function status(text,error=false){$('status').textContent=text;$('status').className=error?'error':'';}
function backendNotice(message){
 $('backend-message').textContent=message;
 $('backend-banner').hidden=!message;
}
let healthBusy=false;
async function checkBackend(){
 if(healthBusy)return;
 healthBusy=true;
 const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),3000);
 try{
   const response=await fetch('/health',{cache:'no-store',signal:controller.signal});
   const info=await response.json();
   if(!response.ok||info.app!=='HomePilot'||!info.ok)throw Error('Servizio non valido');
   if(info.instance!==instance)backendNotice('Il servizio è stato riavviato. Ricarica l’interfaccia per collegarti alla nuova sessione.');
   else backendNotice('');
 }catch(e){backendNotice('Servizio HomePilot non raggiungibile. Lascia aperto il terminale di Start-HomePilot.cmd; se è chiuso riavvialo, poi ricarica.');}
 finally{clearTimeout(timer);healthBusy=false;}
}
async function call(path,body={}){
 if(body.fingerprint&&layout)body={...body,capture_id:layout.capture_id};
 let res;
 try{res=await fetch('/api/'+path,{method:'POST',headers:{'Content-Type':'application/json','X-HomePilot-Token':token},body:JSON.stringify(body)});}
 catch(e){await checkBackend();throw Error('Servizio locale non raggiungibile. Verifica che il terminale HomePilot sia ancora aperto. Nessuna azione è stata ripetuta.');}
 if(res.status===403){await checkBackend();throw Error('Sessione non autorizzata o scaduta. Ricarica l’interfaccia.');}
 let result;
 try{result=await res.json();}catch(e){await checkBackend();throw Error('Risposta del servizio locale non valida. Ricarica l’interfaccia.');}
 if(!res.ok)throw Error(result.error||'Errore del servizio');
 return result;
}
$('backend-reload').onclick=()=>window.location.reload();

function isReal(){return layout&&layout.source.startsWith('iPhone USB');}
function resetExternal(){
 clearTimeout(externalTimer);externalTimer=null;lastAppliedExternal=null;
 $('external-text').value='';$('external-result').value='';$('external-state').textContent='';
}
function externalValue(){return $('external-result').value.trim().replace(/^```(?:json)?\s*/i,'').replace(/\s*```$/,'').trim();}
function controls(){
 for(const id of ['usb','demo','import','mode','strategy','discover','ai-test'])$(id).disabled=busy;
 for(const id of ['remember-category','remember-favorites','reset-memory'])$(id).disabled=busy||!isReal();
 $('import-proposal').disabled=busy||!layout;
 $('plan').disabled=busy||!layout;$('snapshot').disabled=busy||!layout;$('export').disabled=busy||!proposal;
 $('assets').disabled=assetBusy||!isReal()||(layout.apps.every(a=>icons.has(a.id))&&!!reference);
 $('apply-changes').disabled=busy||!proposal||!changes.size;
 $('discard-changes').disabled=busy||!changes.size;
 $('changes-count').textContent=changes.size?changes.size+' modifiche in attesa':'';
 document.querySelectorAll('#classification-list select').forEach(x=>x.disabled=busy);
 $('native-reference').disabled=!reference;
 $('screenshot-input').disabled=busy||!layout;
 $('toggle-screenshot').disabled=busy||!screenshots.has(originalPage);
 $('toggle-screenshot').textContent=showScreenshot?'Mostra ricostruzione':'Mostra screenshot';
 $('preference').disabled=busy||$('mode').value==='offline';
 $('external-panel').hidden=$('mode').value!=='external';
 $('local-model-field').hidden=$('mode').value!=='ollama';$('local-model').disabled=busy;
 $('external-prompt').disabled=busy||!layout;
 $('external-result').disabled=busy;
 $('external-apply').disabled=busy||!layout||!externalValue();
 $('plan').textContent=$('mode').value==='external'?'Applica JSON':'Genera proposta';
 $('open-assistant').disabled=busy||!proposal;$('overview').disabled=busy||!proposal;
 $('verify').disabled=busy||!proposal||!isReal();
 $('auto-apply').disabled=busy||assetBusy||mirrorBusy||!proposal||!isReal()||!!applyResult||!!changes.size;
 $('restore-layout').disabled=busy||assetBusy||mirrorBusy||!isReal();
 document.querySelectorAll('#current input[type=checkbox]').forEach(x=>x.disabled=busy||x.dataset.dock==='true');
 document.querySelectorAll('[data-pinnable]').forEach(x=>x.disabled=busy);
 $('prev-original').disabled=!layout||originalPage===0;
 $('next-original').disabled=!layout||originalPage>=layout.visual.pages.length-1;
 $('prev-proposed').disabled=!proposal||proposedPage===0;
 $('next-proposed').disabled=!proposal||proposedPage>=proposal.visual.pages.length-1;
}
async function run(message,action){if(busy)return;busy=true;controls();status(message);try{await action();}catch(e){status(e.message,true);}finally{busy=false;controls();if(proposal&&!dragging)screen($('proposed-phone'),proposal.visual,proposedPage,false);}}
function removeScreenshots(){for(const url of screenshots.values())URL.revokeObjectURL(url);screenshots.clear();showScreenshot=false;}
function colorClass(node){let hash=0;for(const c of (node.id||node.name||''))hash=(hash*31+c.codePointAt(0))>>>0;return 'palette-'+(hash%8);}
function iconNode(node,mini=false){
 const icon=el('span',undefined,(mini?'mini':'icon')+' '+colorClass(node));
 if(node.widget&&!mini){icon.className='widget-card';icon.append(el('strong',node.name),el('small',node.widget.columns+' × '+node.widget.rows+' · forma indicativa'));}
 else if(node.kind==='folder'&&!mini){
   icon.className='icon folder-icon';
   for(const app of (node.pages[0]||[]).slice(0,9))if(app)icon.append(iconNode(app,true));
 }else if(node.kind==='protected'){
   icon.className=(mini?'mini':'icon')+' protected-icon';icon.textContent='◇';
 }else if(node.kind==='app'&&icons.has(node.id)){
   const img=el('img');img.src='data:image/png;base64,'+icons.get(node.id);img.alt='';icon.append(img);
 }else icon.textContent=(node.name||'?').slice(0,1).toUpperCase();
 return icon;
}
function togglePin(ref){
 if(busy)return;
 pinned.has(ref)?pinned.delete(ref):pinned.add(ref);resetExternal();
 clearProposal();renderInventory();renderAll();if($('folder-dialog').open)renderFolder();controls();
}
function toggleFavorite(ref){
 if(busy)return;
 favorites.has(ref)?favorites.delete(ref):favorites.add(ref);
 clearProposal();renderInventory();renderAll();
}
function tile(node,isOriginal,detail=false){
 if(!node)return el('div',undefined,'slot');
 const clickable=node.kind==='folder'||(isOriginal&&node.kind==='app'&&!layout.apps.find(a=>a.ref===node.ref)?.dock);
 const n=el(clickable?'button':'div',undefined,'phone-app'+(clickable?' clickable':''));
 n.append(iconNode(node),el('span',node.name,'app-name'));
 if(node.widget)n.classList.add('widget-tile','widget-c'+node.widget.columns,'widget-r'+node.widget.rows);
 n.title=node.kind==='protected'?node.name+' (elemento protetto)':node.name;
 if(node.kind==='folder'){n.setAttribute('aria-label','Apri cartella '+node.name);n.onclick=()=>openFolderDialog(node,isOriginal);}
 else if(clickable){n.dataset.pinnable='true';n.setAttribute('aria-label',(pinned.has(node.ref)?'Sblocca ':'Mantieni ')+node.name);n.setAttribute('aria-pressed',String(pinned.has(node.ref)));n.onclick=()=>togglePin(node.ref);if(pinned.has(node.ref))n.classList.add('pinned');}
 if(node.kind==='app'&&(favorites.has(node.ref)||(!isOriginal&&proposal?.favorites?.includes(node.ref)))&&!pinned.has(node.ref))n.classList.add('favorite');
 if(busy&&clickable&&node.kind==='app')n.disabled=true;
 return n;
}
function movableNode(node){
 return !!node&&((node.kind==='folder'&&node.ref.startsWith('suggested-'))||(proposal?.direct||[]).some(a=>a.ref===node.ref));
}
function attachMove(tileNode,node,pageIndex,slot){
 const movable=movableNode(node);
 if(movable&&!busy&&!changes.size){
   tileNode.draggable=true;tileNode.classList.add('movable');
   tileNode.ondragstart=e=>{dragging=true;e.dataTransfer.setData('text/plain',String(slot));e.dataTransfer.effectAllowed='move';};
   tileNode.ondragend=()=>{dragging=false;if(!busy)renderAll();};
 }
 if((!node||movable)&&!busy&&!changes.size){
   tileNode.ondragover=e=>{if(dragging){e.preventDefault();e.dataTransfer.dropEffect='move';tileNode.classList.add('drag-target');}};
   tileNode.ondragleave=()=>tileNode.classList.remove('drag-target');
   tileNode.ondrop=e=>{if(!dragging)return;e.preventDefault();dragging=false;tileNode.classList.remove('drag-target');const from=Number(e.dataTransfer.getData('text/plain'));if(!Number.isInteger(from)||from===slot)return;
     run('Sposto l’elemento nella proposta…',async()=>{
       const data=await call('move',{fingerprint:layout.fingerprint,revision:proposal.revision,page:pageIndex,from,to:slot});
       proposal=data;$('verify-result').hidden=true;renderAll();status('Posizione modificata solo nell’anteprima.');
     });
   };
 }
}
function screen(target,visual,index,isOriginal){
 target.replaceChildren();
 if(!visual){target.append(el('div',isOriginal?'Collega il tuo iPhone o prova la demo.':'La disposizione proposta comparirà qui.','phone-empty'));return;}
 if((isOriginal&&showScreenshot&&screenshots.has(index))||(!isOriginal&&visual.widget_pages?.includes(index)&&screenshots.has(index))){const img=el('img',undefined,'actual-screenshot');img.src=screenshots.get(index);img.alt='Riferimento reale associato alla pagina '+(index+1);target.append(img);return;}
 const meta=el('div',undefined,'screen-meta');meta.append(el('span','Home'),el('span',isOriginal?'Ricostruzione':'Simulazione'),el('span','●'));target.append(meta);
 const grid=el('div',undefined,'screen-grid');
 const rowCount=Math.max(6,Math.ceil(visual.capacity/4));
 // Class-based layout, no inline styles so the local CSP remains strict.
 if(rowCount>6)grid.classList.add('many-rows');
 const page=visual.pages[index]||[];
 const hasWidget=page.some(n=>n?.widget);if(hasWidget)grid.classList.add('widget-grid');
 const capacity=hasWidget?page.length:Math.max(24,page.length);
 for(let i=0;i<capacity;i++){if(hasWidget&&!page[i])continue;const node=page[i],cell=tile(node,isOriginal);if(!isOriginal&&!hasWidget)attachMove(cell,node,index,i);grid.append(cell);}
 target.append(grid);
 const dots=el('div',undefined,'page-dots');for(let i=0;i<Math.max(1,visual.pages.length);i++){const dot=el('button',undefined,'page-dot'+(i===index?' selected':''));dot.type='button';dot.setAttribute('aria-label','Vai alla pagina '+(i+1));dot.setAttribute('aria-current',i===index?'page':'false');dot.onclick=()=>{if(isOriginal){originalPage=i;showScreenshot=false;}else proposedPage=i;renderAll();};dots.append(dot);}target.append(dots);
 const dock=el('div',undefined,'dock');for(const node of visual.dock)dock.append(tile(node,false));target.append(dock,el('div',undefined,'home-line'));
}
function renderAll(){
 screen($('original-phone'),layout?.visual,originalPage,true);screen($('proposed-phone'),proposal?.visual,proposedPage,false);
 $('page-original').textContent=layout?'Pagina '+(originalPage+1)+' / '+Math.max(1,layout.visual.pages.length):'—';
 $('page-proposed').textContent=proposal?'Pagina '+(proposedPage+1)+' / '+Math.max(1,proposal.visual.pages.length):'—';
 const themeNav=$('theme-nav');themeNav.replaceChildren();themeNav.hidden=!proposal?.visual.page_titles;
 if(proposal?.visual.page_titles)proposal.visual.page_titles.forEach((name,i)=>{const b=el('button',name,'theme-tab'+(i===proposedPage?' active':''));b.setAttribute('aria-pressed',String(i===proposedPage));b.onclick=()=>{proposedPage=i;renderAll();};themeNav.append(b);});
 renderGuide();
 $('visual-source').textContent=showScreenshot?'Screenshot importato · puoi tornare alla ricostruzione.':layout?(isReal()?icons.size+' icone reali caricate'+' · ricostruzione su sfondo neutro':'Ricostruzione da '+layout.source)+(layout.protected.length?' · elementi speciali indicativi':''):'Ricostruzione delle icone e cartelle dalla Home acquisita.';
 $('pin-count').textContent='· '+pinned.size+' bloccate · '+favorites.size+' rapide';
 controls();
}
function renderFolder(){
 const node=openFolder;if(!node)return;const pages=node.pages.length?node.pages:[[]];folderPage=Math.min(folderPage,pages.length-1);
 $('folder-title').textContent=node.name;$('folder-subtitle').textContent=folderOriginal?'Cartella originale':'Cartella nella proposta';
 const content=$('folder-content');content.replaceChildren();const grid=el('div',undefined,'folder-detail');for(const child of pages[folderPage])grid.append(tile(child,folderOriginal,true));content.append(grid);
 $('page-folder').textContent='Pagina '+(folderPage+1)+' / '+pages.length;$('prev-folder').disabled=folderPage===0;$('next-folder').disabled=folderPage>=pages.length-1;
}
function openFolderDialog(node,isOriginal){openFolder=node;folderOriginal=isOriginal;folderPage=0;renderFolder();if(!$('folder-dialog').open)$('folder-dialog').showModal();}
$('close-folder').onclick=()=>$('folder-dialog').close();
$('prev-folder').onclick=()=>{folderPage--;renderFolder();};$('next-folder').onclick=()=>{folderPage++;renderFolder();};
function clearProposal(){lastAppliedExternal=null;$('external-state').textContent=externalValue()?'JSON presente: applicalo per generare una nuova anteprima.':'';changes.clear();$('verify-result').hidden=true;$('theme-nav').hidden=true;$('plan-warning').hidden=true;$('plan-warning').textContent='';for(const id of ['protected-review','classification-review']){$(id).hidden=true;$(id).open=false;}proposal=null;proposedPage=0;$('plan-count').textContent='Genera una nuova organizzazione';screen($('proposed-phone'),null,0,false);}
function renderInventory(){
 const curr=$('current');curr.replaceChildren();curr.className='';if(!layout){curr.textContent='Nessun layout acquisito.';return;}
 const by=new Map();for(const a of layout.apps){if(!by.has(a.location))by.set(a.location,[]);by.get(a.location).push(a);}
 const query=$('inventory-search').value.trim().toLocaleLowerCase('it');
 for(const [name,all] of by){const items=all.filter(a=>a.name.toLocaleLowerCase('it').includes(query));if(!items.length)continue;const section=el('div',undefined,'group');section.append(el('h3',name));const list=el('div',undefined,'items');
 for(const a of items){const row=el('div',undefined,'item pref-item');
 const pinLabel=el('label',undefined,'pin-label');const box=el('input');box.type='checkbox';box.dataset.dock=String(a.dock);box.disabled=a.dock||busy;box.checked=a.dock||pinned.has(a.ref);box.setAttribute('aria-label','Blocca posizione '+a.name);box.onchange=()=>togglePin(a.ref);pinLabel.append(box,el('span',a.name));
 const star=el('input');star.type='checkbox';star.dataset.dock=String(a.dock);star.checked=favorites.has(a.ref);star.disabled=a.dock||busy;star.setAttribute('aria-label','Accesso rapido '+a.name);star.onchange=()=>toggleFavorite(a.ref);const starLabel=el('label',undefined,'favorite-toggle');starLabel.title='Accesso rapido: '+a.name;starLabel.append(star,el('span','★'));row.append(pinLabel,starLabel);list.append(row);}section.append(list);curr.append(section);}
}
function load(data){
 applyResult=null;$('apply-result').hidden=true;assetGeneration++;assetInterrupted=false;layout=data;pinned=new Set();favorites=new Set();originalPage=0;resetExternal();$('inventory-search').value='';$('classification-search').value='';clearProposal();icons=new Map();attempted=new Set();reference=null;referenceRequested=false;removeScreenshots();$('asset-state').textContent='';
 $('memory-status').textContent=isReal()?'Leggo le preferenze locali…':'La demo e i file importati non modificano la memoria locale.';
 $('count').textContent=data.apps.length+' app · '+data.pages+' pagine · '+(isReal()?'iPhone USB':data.source);
 renderInventory();renderAll();status(data.source+' — '+data.protected.length+' elementi protetti. La Libreria app non è inclusa.');
}
function renderReview(data){
 const deferred=data.visual.deferred||[];
 $('protected-review').hidden=!deferred.length;
 $('protected-summary').textContent=deferred.length+' elementi da verificare separatamente';
 const list=$('protected-list');list.replaceChildren();
 const byPage=new Map();
 for(const node of deferred){const page=node.ref.split('.')[0];if(!byPage.has(page))byPage.set(page,new Map());const group=byPage.get(page);group.set(node.name,(group.get(node.name)||0)+1);}
 for(const [page,group] of byPage){const names=[...group].map(([name,count])=>name+(count>1?' × '+count:''));list.append(el('li','Pagina '+page+' · '+names.join(', ')));}
 const classes=data.classification||[];$('classification-review').hidden=!classes.length;
 const target=$('classification-list');target.replaceChildren();
 const query=$('classification-search').value.trim().toLocaleLowerCase('it');
 for(const row of [...classes].sort((a,b)=>a.category==='Altro'&&b.category!=='Altro'?-1:b.category==='Altro'&&a.category!=='Altro'?1:a.category.localeCompare(b.category,'it')||a.name.localeCompare(b.name,'it'))){
   if(query&&!((row.name+' '+row.category).toLocaleLowerCase('it').includes(query)))continue;
   const line=el('div',undefined,'review-row');
   const name=el('div',undefined,'review-name');name.append(el('span',row.name),el('small',row.source==='Da verificare'?'Da verificare':row.source,'muted'));
   const select=el('select');select.setAttribute('aria-label','Categoria per '+row.name);select.disabled=busy;
   for(const category of data.categories||[]){const option=el('option',category==='Altro'?'Altro · app singola':category);option.value=category;select.append(option);}
   select.value=changes.get(row.ref)||row.category;
   select.onchange=()=>{if(select.value===row.category)changes.delete(row.ref);else changes.set(row.ref,select.value);screen($('proposed-phone'),proposal.visual,proposedPage,false);controls();};
   line.append(name,select);target.append(line);
 }
 if(!target.children.length)target.append(el('p','Nessuna app corrispondente.','muted'));
}
$('classification-search').oninput=()=>{if(proposal)renderReview(proposal);};
$('inventory-search').oninput=renderInventory;
$('discard-changes').onclick=()=>{changes.clear();if(proposal){renderReview(proposal);renderAll();}controls();};
$('apply-changes').onclick=()=>run('Aggiorno la proposta senza usare Ollama…',async()=>{
 const data=await call('revise',{fingerprint:layout.fingerprint,revision:proposal.revision,changes:Object.fromEntries(changes),remember:$('remember-category').checked&&isReal()});
 changes.clear();showPlan(data);$('classification-review').open=true;status('Correzioni applicate all’anteprima. Nessuna modifica all’iPhone.');await refreshMemory(false);
});

function showPlan(data){changes.clear();$('verify-result').hidden=true;proposal=data;favorites=new Set(data.manual_favorites??(data.mode==='external'?[]:data.favorites||[]));if($('folder-dialog').open)$('folder-dialog').close();if($('overview-dialog').open)$('overview-dialog').close();openFolder=null;$('strategy').value=data.strategy;renderReview(data);renderInventory();proposedPage=data.visual.page_titles?.findIndex(t=>t!=='Widget · pagina mantenuta'&&t!=='Posizioni mantenute'&&t!=='Pagina mantenuta')??0;if(proposedPage<0)proposedPage=0;const warnings=[data.ai_warning,data.memory_warning].filter(Boolean);$('plan-warning').hidden=!warnings.length;$('plan-warning').textContent=warnings.join(' ');$('plan-count').textContent=data.folders.length+' cartelle · '+(data.direct||[]).length+' app singole · '+(data.quick_count||0)+' rapide · '+data.visual.pages.length+' pagine · '+(data.mode==='ollama'?'Ollama locale':data.mode==='external'?(data.designed?'Pagine AI progettate':'AI esterna · categorie'):'Offline');renderAll();status('Proposta '+data.revision+' pronta. Apri le cartelle o verifica le categorie. Gli elementi non identificati sono separati dalla griglia.');refreshAI();}
function visit(node,ids){if(!node)return;if(node.kind==='app')ids.add(node.id);else if(node.kind==='folder')for(const page of node.pages)for(const child of page)visit(child,ids);}
function priorityIDs(){const ids=new Set();for(const node of layout.visual.dock)visit(node,ids);for(const node of layout.visual.pages[originalPage]||[])visit(node,ids);return [...ids];}
function visibleIDs(){
 const out=new Set(priorityIDs());
 if(proposal)for(const node of proposal.visual.pages[proposedPage]||[])visit(node,out);
 if($('folder-dialog').open&&openFolder)for(const node of openFolder.pages[folderPage]||[])visit(node,out);
 return [...out];
}
async function fetchAssets(retry=false){
 if(!isReal()||assetBusy)return;
 if(retry){attempted=new Set([...icons.keys()]);if(!reference)referenceRequested=false;}
 assetInterrupted=false;
 const generation=assetGeneration;
 assetBusy=true;controls();
 try{
   while(generation===assetGeneration&&isReal()){
     const all=[...new Set(layout.apps.map(a=>a.id))];
     const remaining=[...new Set([...visibleIDs(),...all])].filter(id=>!attempted.has(id));
     if(!remaining.length&&referenceRequested)break;
     const batch=remaining.slice(0,12);
     $('asset-state').textContent='Caricamento icone: '+icons.size+' / '+all.length+' · puoi cambiare pagina.';
     const first=!referenceRequested;referenceRequested=true;
     let result;
     try{result=await call('assets',{fingerprint:layout.fingerprint,ids:batch,wallpaper:first});}
     catch(e){if(generation===assetGeneration){assetInterrupted=true;referenceRequested=!!reference;$('asset-state').textContent='Caricamento interrotto: '+e.message+' · premi Riprova icone.';}return;}
     if(generation!==assetGeneration)return;
     for(const id of batch)attempted.add(id);
     for(const [id,png] of Object.entries(result.icons||{}))icons.set(id,png);
     if(result.reference)reference=result.reference;
     if(!dragging)renderAll();
     if($('folder-dialog').open)renderFolder();if($('overview-dialog').open)renderOverview();
   }
   if(generation===assetGeneration&&isReal()){
     const total=new Set(layout.apps.map(a=>a.id)).size;
     $('asset-state').textContent=icons.size+' / '+total+' icone reali caricate'+(icons.size<total?' · '+(total-icons.size)+' mancanti; premi Riprova icone.':' · caricamento completato.');
   }
 }finally{
   assetBusy=false;controls();
   // If a new USB capture arrived while waiting, start its own queue.
   if(generation!==assetGeneration&&isReal())fetchAssets();
 }
}
$('native-reference').onclick=()=>{if(reference){$('reference-image').src='data:image/png;base64,'+reference;$('reference-dialog').showModal();}};
$('close-reference').onclick=()=>$('reference-dialog').close();
function download(name,data,type){const url=URL.createObjectURL(new Blob([data],{type}));const a=el('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),2000);}
async function refreshDiscovery(){
 if(discoverBusy)return;
 discoverBusy=true;
 const connection=$('connection'),indicator=$('usb-indicator');
 try{
   const d=await call('discover'),ready=d.ok&&d.usb===1;
   indicator.className='usb-indicator '+(ready?'ready':d.ok?'idle':'fault');
   if(!d.ok)connection.textContent='Servizio USB non raggiungibile. Verifica Apple Devices, cavo e porta USB.';
   else if(d.usb)connection.textContent=d.usb===1?'iPhone USB rilevato · '+(isReal()?'ultima Home acquisita disponibile':'sblocca e autorizza per leggere la Home'):'Collegati '+d.usb+' dispositivi; per acquisire usane uno.';
   else if(d.network)connection.textContent='Dispositivo via rete. Per acquisire la Home, collegalo via USB.';
   else connection.textContent='Nessun dispositivo USB rilevato.'+(isReal()?' Ultima acquisizione disponibile.':'');
   if(!d.dependency)connection.textContent+=' Dipendenza USB assente: esegui Setup-Windows.cmd.';
   const reconnect=ready&&lastUsb===false;
   lastUsb=ready;
   if(reconnect&&assetInterrupted&&isReal()&&!assetBusy&&!busy)fetchAssets(true);
 }catch(error){indicator.className='usb-indicator fault';connection.textContent='Rilevamento non disponibile: '+error.message;}
 finally{discoverBusy=false;}
}
$('discover').onclick=()=>run('Controllo connessione…',async()=>{await refreshDiscovery();status('Premi Leggi iPhone USB per acquisire la Home.');});
$('usb').onclick=()=>run('Lettura USB in corso. Controlla l’iPhone...',async()=>{load(await call('usb'));await refreshMemory(true);fetchAssets();refreshDiscovery();});
$('assets').onclick=()=>fetchAssets(true);
$('demo').onclick=()=>run('Carico dati simulati...',async()=>load(await call('demo')));
$('import').onchange=()=>{const f=$('import').files[0];if(!f)return;run('Importazione...',async()=>{if(f.size>5*1024*1024)throw Error('File troppo grande (massimo 5 MB).');const b=new Uint8Array(await f.arrayBuffer());let s='';for(let i=0;i<b.length;i+=8192)s+=String.fromCharCode(...b.subarray(i,i+8192));load(await call('import',{data:btoa(s)}));$('import').value='';});};
$('screenshot-input').onchange=()=>{const f=$('screenshot-input').files[0];if(!f||!layout)return;if(!['image/png','image/jpeg','image/webp'].includes(f.type)||f.size>15*1024*1024){status('Usa un’immagine PNG, JPEG o WebP fino a 15 MB.',true);return;}if(screenshots.has(originalPage))URL.revokeObjectURL(screenshots.get(originalPage));screenshots.set(originalPage,URL.createObjectURL(f));showScreenshot=true;$('screenshot-input').value='';renderAll();};
$('toggle-screenshot').onclick=()=>{showScreenshot=!showScreenshot;renderAll();};
$('prev-original').onclick=()=>{originalPage--;showScreenshot=false;renderAll();};
$('next-original').onclick=()=>{originalPage++;showScreenshot=false;renderAll();};
$('prev-proposed').onclick=()=>{proposedPage--;renderAll();};
$('next-proposed').onclick=()=>{proposedPage++;renderAll();};
$('external-prompt').onclick=()=>run('Preparo il prompt da copiare…',async()=>{
 const data=await call('external-prompt',{fingerprint:layout.fingerprint,pinned:[...pinned],favorites:[...favorites],preference:$('preference').value});
 $('external-text').value=data.prompt;$('external-text').focus();$('external-text').select();status('Prompt pronto: copialo in ChatGPT o Claude, poi incolla il JSON.');
});
async function generatePlan(){
 clearTimeout(externalTimer);externalTimer=null;
 const mode=$('mode').value;
 const raw=mode==='external'?externalValue():null;
 await run(mode==='ollama'?'Ollama sta classificando localmente. Può richiedere alcuni minuti.':mode==='external'?'Importo la nuova proposta JSON…':'Genero la proposta...',async()=>{
   let external=null;
   if(mode==='external'){
     $('external-state').textContent='Importazione in corso…';
     try{external=JSON.parse(raw);}
     catch(e){$('external-state').textContent='JSON non valido. La proposta precedente non è stata modificata.';throw Error('Incolla una risposta JSON valida.');}
   }
   let data;
   try{
     data=await call('plan',{fingerprint:layout.fingerprint,pinned:[...pinned],favorites:[...favorites],remember_favorites:$('remember-favorites').checked&&isReal(),mode,model:$('local-model').value,strategy:$('strategy').value,preference:$('preference').value,external});
   }catch(e){
     if(mode==='external')$('external-state').textContent='Non applicato: '+e.message+' La proposta precedente resta visibile.';
     throw e;
   }
   showPlan(data);
   if(mode==='external'){
     lastAppliedExternal=raw;
     $('external-state').textContent='✓ Proposta '+data.revision+' applicata all’anteprima.';
   }
   await refreshMemory(false);
 });
}
$('plan').onclick=generatePlan;
$('external-apply').onclick=generatePlan;
$('import-proposal').onchange=async()=>{
 const file=$('import-proposal').files[0];if(!file||!layout||busy)return;
 try{
   if(file.size>5*1024*1024)throw Error('Proposta troppo grande.');
   const raw=await file.text();JSON.parse(raw);
   $('mode').value='external';$('strategy').value='thematic';$('external-result').value=raw;controls();
   await generatePlan();
 }catch(e){status(e.message,true);}
 finally{$('import-proposal').value='';}
};
$('external-result').oninput=()=>{
 clearTimeout(externalTimer);externalTimer=null;controls();
 const raw=externalValue();
 if(!raw){$('external-state').textContent='Incolla una proposta JSON.';return;}
 if(raw===lastAppliedExternal){$('external-state').textContent='Questa proposta è già applicata.';return;}
 try{JSON.parse(raw);}catch(e){$('external-state').textContent='JSON incompleto o non valido.';return;}
 $('external-state').textContent='Nuova proposta pronta per l’importazione…';
 externalTimer=setTimeout(()=>{
   if(!busy&&layout&&$('mode').value==='external'&&externalValue()===raw&&raw!==lastAppliedExternal)generatePlan();
 },450);
};
$('strategy').onchange=()=>{clearProposal();renderAll();};
$('mode').onchange=()=>{clearProposal();renderAll();refreshAI();};$('local-model').onchange=()=>{clearProposal();renderAll();refreshAI();};$('preference').oninput=()=>{clearProposal();renderAll();};
$('snapshot').onclick=()=>run('Esporto il layout originale...',async()=>{const data=await call('snapshot',{fingerprint:layout.fingerprint});download('homepilot-original.plist',Uint8Array.from(atob(data.base64),c=>c.charCodeAt(0)),'application/octet-stream');status('Snapshot originale esportato. Non è ancora un backup ripristinabile sul dispositivo.');});
$('export').onclick=()=>{if(proposal)download('homepilot-proposal.json',JSON.stringify(proposal,null,2),'application/json');};
async function refreshAI(){
 const target=$('ai-state');try{
   const a=await call('ai-status',{model:$('local-model').value});
   if(!a.online)target.textContent='Ollama offline · avvia Ollama.';
   else if(!a.installed)target.textContent='Ollama online · modello '+a.model+' non trovato. Se lo desideri: ollama pull '+a.model;
   else target.textContent='✓ Ollama online · '+a.model+' installato'+(a.loaded?' · in memoria':a.loaded===false?' · pronto a partire':'');
 }catch(e){target.textContent='Stato AI non disponibile.';}
}
$('ai-test').onclick=()=>run('Test di inferenza locale in corso…',async()=>{const r=await call('ai-test',{model:$('local-model').value});status('✓ Inferenza locale riuscita: '+r.reply);await refreshAI();});
async function refreshMemory(applyFavorites=false){
 const id=layout?.capture_id;
 if(!isReal())return;
 try{
   const data=await call('memory');
   if(layout?.capture_id!==id)return;
   $('memory-status').textContent=data.warning||data.category_count+' categorie ricordate · '+data.favorite_count+' app rapide salvate sul PC.';
   if(applyFavorites){favorites=new Set(data.favorites||[]);renderInventory();renderAll();}
 }catch(e){if(layout?.capture_id===id)$('memory-status').textContent='Memoria non disponibile: '+e.message;}
}
$('reset-memory').onclick=()=>{
 if(!isReal()||!window.confirm('Cancellare tutte le categorie ricordate e le app rapide salvate su questo PC?'))return;
 run('Ripristino la memoria…',async()=>{await call('memory-reset',{confirm:true});favorites.clear();clearProposal();renderInventory();renderAll();await refreshMemory(false);status('Memoria locale azzerata. Nessuna modifica all’iPhone.');});
};
async function restoreSession(){
 await run('Ripristino la sessione locale…',async()=>{
   const saved=await call('session');
   if(!saved.layout){status('Premi Leggi iPhone USB per acquisire la Home.');return;}
   load(saved.layout);
   icons=new Map(Object.entries(saved.icons||{}));attempted=new Set(icons.keys());
   reference=saved.reference||null;referenceRequested=!!reference;
   pinned=new Set(saved.pinned||[]);renderInventory();
   if(saved.plan){$('mode').value=saved.plan.requested_mode||saved.plan.mode;$('local-model').value=saved.plan.model||'qwen3:4b';$('strategy').value=saved.plan.strategy;$('preference').value=saved.preference||'';showPlan(saved.plan);}
   else renderAll();
   if(saved.apply_result)displayApplyResult(saved.apply_result);
   await refreshMemory(!saved.plan);
   status('Ultima acquisizione ripristinata. Leggi nuovamente l’iPhone se la Home è cambiata.');
   if(isReal()&&(!layout.apps.every(a=>icons.has(a.id))||!reference))fetchAssets();
 });
}
controls();restoreSession();refreshDiscovery();refreshAI();checkBackend();
setInterval(()=>{if(!document.hidden)checkBackend();},5000);
setInterval(()=>{if(!document.hidden&&!busy)refreshDiscovery();},6000);

function renderOverview(){
 const grid=$('overview-grid');grid.replaceChildren();if(!proposal)return;
 for(const [index,page] of proposal.visual.pages.entries()){
   const card=el('button',undefined,'overview-card');card.type='button';
   const title=proposal.visual.page_titles?.[index]||'Pagina '+(index+1);
   card.append(el('strong',title),el('small','Pagina '+(index+1)+' · '+page.filter(Boolean).length+' elementi','muted'));
   const thumb=el('span',undefined,'overview-phone');
   if(proposal.visual.widget_pages?.includes(index)&&screenshots.has(index)){const img=el('img');img.src=screenshots.get(index);img.alt='Riferimento reale';thumb.append(img);}
   else{
     const cells=el('span',undefined,'overview-cells');
     for(const node of page.slice(0,24)){const cell=el('span',undefined,'overview-cell');if(node)cell.append(iconNode(node),el('small',node.name));cells.append(cell);}
     thumb.append(cells);
   }
   card.append(thumb);card.onclick=()=>{proposedPage=index;$('overview-dialog').close();renderAll();};grid.append(card);
 }
}
$('overview').onclick=()=>{renderOverview();$('overview-dialog').showModal();};
$('close-overview').onclick=()=>$('overview-dialog').close();
function renderGuide(){
 const list=$('guide-list');list.replaceChildren();
 if(!proposal){$('guide-title').textContent='Destinazione proposta';list.textContent='Genera una proposta per avere un riferimento.';return;}
 const title=proposal.visual.page_titles?.[proposedPage]||'Pagina '+(proposedPage+1);
 $('guide-title').textContent=title+' — destinazione';
 for(const node of (proposal.visual.pages[proposedPage]||[]).filter(Boolean)){
   const row=el('div',undefined,'guide-row');
   if(node.kind==='folder'){const apps=node.pages.flat().filter(x=>x?.kind==='app');row.append(el('strong',node.name),el('span',apps.map(x=>x.name).join(' · '),'muted'));}
   else row.append(el('strong',node.name),el('span',node.widget?'Widget mantenuto':node.kind==='protected'?'Elemento protetto':'App singola','muted'));
   list.append(row);
 }
}
function displayApplyResult(result){
 applyResult=result;const box=$('apply-result');box.replaceChildren();box.hidden=false;
 box.append(el('strong',result.match?'✓ Disposizione verificata':'Esito non verificato'),el('p',result.message));
 if(result.extra_pages)box.append(el('p',result.extra_pages+' pagine aggiuntive con elementi speciali originali.','muted'));
 if(result.backup)box.append(el('small','Backup locale: '+result.backup,'muted'));
 controls();
}
async function applyToPhone(restore=false){
 if(busy||!isReal()||(!restore&&(!proposal||applyResult||changes.size)))return;
 if(restore&&!window.confirm('Ripristinare l’ultimo backup di layout di questo iPhone?'))return;
 // Stop visual polling. Do not mix manual mirror input with the USB transaction.
 if(mirrorPlaying){mirrorPlaying=false;mirrorEpoch++;mirrorFrame=null;mirrorPoints=[];$('mirror-confirm').checked=false;mirrorControls();}
 applyingLayout=true;mirrorControls();
 try{
   await run(restore?'Ripristino backup e verifica USB…':'Salvo il backup, applico e verifico la disposizione USB. Attendi…',async()=>{
     const box=$('apply-result');box.hidden=false;box.textContent='Operazione in corso. Non scollegare l’iPhone e non modificare la Home.';
     try{
       const r=await call(restore?'restore-layout':'apply',{fingerprint:layout.fingerprint,revision:proposal?.revision,confirm:true});
       displayApplyResult(r);status(r.message,!r.match);
     }catch(e){box.textContent=e.message;throw e;}
   });
 }finally{applyingLayout=false;mirrorControls();controls();}
}
$('auto-apply').onclick=()=>applyToPhone(false);
$('restore-layout').onclick=()=>applyToPhone(true);
$('open-assistant').onclick=()=>{$('mirror-panel').scrollIntoView({behavior:'smooth'});};
$('verify').onclick=()=>run('Rileggo la Home dello stesso iPhone…',async()=>{
 const r=await call('verify',{fingerprint:layout.fingerprint,revision:proposal.revision});
 const box=$('verify-result');box.replaceChildren();box.hidden=false;
 box.append(el('strong',r.matched+' / '+r.expected+' app nella pagina/cartella prevista'),el('p',r.scope,'muted'));
 for(const item of r.missing.slice(0,30))box.append(el('div',item.name+' → '+(item.page?'Pagina '+item.page:'Dock')+(item.folder?' / '+item.folder:''),'guide-row'));
 if(r.missing.length>30)box.append(el('p','Altre '+(r.missing.length-30)+' differenze','muted'));
 if(r.unexpected.length)box.append(el('p',r.unexpected.length+' posizionamenti non previsti rispetto alla proposta.','muted'));
 status(r.match?'Corrispondenza logica verificata. Widget e posizione esatta non verificati.':'Verifica completata: restano differenze.');
});
let mirrorConnected=false,mirrorSelected=false,mirrorPlaying=false,mirrorEpoch=0,mirrorFrame=null,mirrorPoints=[];
function mirrorStatus(message){$('mirror-status').textContent=message;}
function mirrorControls(){
 $('mirror-connect').disabled=mirrorBusy;$('mirror-disconnect').disabled=!mirrorConnected||mirrorBusy;
 $('mirror-device').disabled=!mirrorConnected||mirrorBusy;
 $('mirror-live').disabled=!mirrorSelected||mirrorBusy;$('mirror-live').textContent=mirrorPlaying?'Ferma immagini live':'Avvia immagini live';
 $('mirror-freeze').disabled=!mirrorSelected||mirrorBusy;
 $('mirror-screenshot').disabled=!layout||!mirrorFrame||mirrorPlaying||mirrorBusy;
 const ready=!!mirrorFrame&&!mirrorPlaying&&!mirrorBusy&&!applyingLayout&&mirrorFrame.control;
 $('mirror-confirm').disabled=!ready;$('mirror-gesture').disabled=!ready;
 $('mirror-send').disabled=!ready||!$('mirror-confirm').checked||mirrorPoints.length!==(['swipe','drag'].includes($('mirror-gesture').value)?2:1);
 $('mirror-points').textContent=mirrorPoints.length?mirrorPoints.map((p,i)=>(i+1)+': '+p.x+', '+p.y).join(' → '):'Blocca un fotogramma e seleziona il punto sullo schermo.';
}
function resetMirrorFrame(){mirrorFrame=null;mirrorPoints=[];$('mirror-confirm').checked=false;$('mirror-image').hidden=true;$('mirror-image').removeAttribute('src');$('mirror-empty').hidden=false;}
async function getMirrorFrame(){
 const epoch=mirrorEpoch;mirrorBusy=true;mirrorControls();
 try{
   const data=await call('mirror-frame');
   if(epoch!==mirrorEpoch)return;
   const img=$('mirror-image');img.src='data:image/png;base64,'+data.png;
   await img.decode();if(epoch!==mirrorEpoch)return;
   img.hidden=false;$('mirror-empty').hidden=true;mirrorFrame=data;mirrorPoints=[];
   mirrorStatus(mirrorPlaying?'Fotogrammi aggiornati · modalità visione':'Fotogramma bloccato. Seleziona un gesto, poi confermalo.');
 }catch(e){if(epoch===mirrorEpoch){mirrorPlaying=false;resetMirrorFrame();mirrorStatus(e.message);}}
 finally{mirrorBusy=false;mirrorControls();if(epoch===mirrorEpoch&&mirrorPlaying)setTimeout(()=>{if(mirrorPlaying&&epoch===mirrorEpoch&&!mirrorBusy)getMirrorFrame();},800);}
}
$('mirror-connect').onclick=async()=>{
 if(mirrorBusy)return;mirrorEpoch++;mirrorPlaying=false;mirrorBusy=true;mirrorConnected=false;mirrorSelected=false;resetMirrorFrame();mirrorControls();
 try{
   const data=await call('mirror-connect',{port:Number($('mirror-port').value),key:$('mirror-key').value});$('mirror-key').value='';
   const select=$('mirror-device');select.replaceChildren();const blank=el('option','Seleziona');blank.value='';select.append(blank);
   for(const device of data.devices){const option=el('option',device.name+(device.connection?' · '+device.connection:'')+' · '+device.id.slice(-6));option.value=device.id;select.append(option);}
   mirrorConnected=true;mirrorStatus(data.devices.length?'Seleziona lo stesso iPhone che vuoi organizzare.':'Nessun dispositivo disponibile in iPhoneMirror.');
 }catch(e){mirrorStatus(e.message);}
 finally{mirrorBusy=false;mirrorControls();}
};
$('mirror-device').onchange=async()=>{
 mirrorEpoch++;mirrorPlaying=false;mirrorSelected=false;resetMirrorFrame();mirrorBusy=true;mirrorControls();
 try{if($('mirror-device').value){await call('mirror-select',{id:$('mirror-device').value});mirrorSelected=true;mirrorStatus('Dispositivo selezionato. Avvia le immagini live.');}}
 catch(e){mirrorStatus(e.message);}
 finally{mirrorBusy=false;mirrorControls();}
};
$('mirror-live').onclick=()=>{
 if(mirrorPlaying){mirrorPlaying=false;mirrorEpoch++;mirrorFrame=null;mirrorPoints=[];$('mirror-confirm').checked=false;mirrorStatus('Visione sospesa. Blocca un nuovo fotogramma per controllare.');mirrorControls();}
 else{mirrorPlaying=true;mirrorPoints=[];$('mirror-confirm').checked=false;getMirrorFrame();}
};
$('mirror-freeze').onclick=()=>{mirrorEpoch++;mirrorPlaying=false;mirrorPoints=[];$('mirror-confirm').checked=false;getMirrorFrame();};
$('mirror-image').onclick=e=>{
 if(!mirrorFrame||mirrorPlaying||mirrorBusy||!mirrorFrame.control)return;
 const rect=e.currentTarget.getBoundingClientRect();
 const x=Math.floor((e.clientX-rect.left)/rect.width*mirrorFrame.width),y=Math.floor((e.clientY-rect.top)/rect.height*mirrorFrame.height);
 if(x<0||y<0||x>=mirrorFrame.width||y>=mirrorFrame.height)return;
 const max=['swipe','drag'].includes($('mirror-gesture').value)?2:1;
 if(mirrorPoints.length>=max)mirrorPoints=[];mirrorPoints.push({x,y});mirrorControls();
};
$('mirror-confirm').onchange=mirrorControls;
$('mirror-gesture').onchange=()=>{mirrorPoints=[];mirrorControls();};
$('mirror-send').onclick=async()=>{
 if($('mirror-send').disabled)return;
 const [a,b]=mirrorPoints,kind=$('mirror-gesture').value;
 const data={frame:mirrorFrame.token,kind,confirm:true,x:a.x,y:a.y,...(b?{x2:b.x,y2:b.y}:{})};
 mirrorBusy=true;mirrorControls();mirrorFrame=null;mirrorPoints=[];$('mirror-confirm').checked=false;
 try{const response=await call('mirror-gesture',data);mirrorBusy=false;await getMirrorFrame();mirrorStatus(response.message+' Verifica prima di inviarne un altro.');}
 catch(e){mirrorStatus(e.message+' Nessun tentativo automatico. Acquisisci un nuovo fotogramma.');}
 finally{mirrorBusy=false;mirrorControls();}
};
$('mirror-screenshot').onclick=()=>{
 if(!layout||!mirrorFrame||mirrorPlaying||mirrorBusy)return;
 if(!window.confirm('Il fotogramma mostra davvero la pagina originale '+(originalPage+1)+' del tuo iPhone?'))return;
 const bytes=Uint8Array.from(atob(mirrorFrame.png),c=>c.charCodeAt(0));
 if(screenshots.has(originalPage))URL.revokeObjectURL(screenshots.get(originalPage));
 screenshots.set(originalPage,URL.createObjectURL(new Blob([bytes],{type:'image/png'})));showScreenshot=true;renderAll();
 mirrorStatus('Riferimento associato alla pagina originale '+(originalPage+1)+'.');
};
$('mirror-disconnect').onclick=async()=>{
 mirrorEpoch++;mirrorPlaying=false;mirrorBusy=true;mirrorControls();
 try{await call('mirror-disconnect');mirrorStatus('Disconnesso. Chiave eliminata dalla sessione HomePilot.');}
 catch(e){mirrorStatus(e.message);}
 finally{mirrorConnected=false;mirrorSelected=false;resetMirrorFrame();mirrorBusy=false;mirrorControls();}
};
mirrorControls();
