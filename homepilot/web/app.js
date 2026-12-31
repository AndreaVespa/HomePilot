'use strict';
const $=id=>document.getElementById(id);
const token=document.querySelector('meta[name=homepilot-token]').content;
const instance=document.querySelector('meta[name=homepilot-instance]').content;
let layout=null, proposal=null, pinned=new Set(), favorites=new Set(), busy=false;
let externalTimer=null,lastAppliedExternal=null,applyResult=null;
let originalPage=0,proposedPage=0,folderPage=0,openFolder=null,folderOriginal=false;
let icons=new Map(),reference=null,attempted=new Set(),screenshots=new Map(),showScreenshot=false;
let assetBusy=false,referenceRequested=false,assetGeneration=0;
let discoverBusy=false,lastUsb=null,assetInterrupted=false,changes=new Map(),dragging=false;
let view='now',stage='organize',selected=null;
const STRATEGY_HINTS={thematic:'A page for each part of your day. Folders only where they help.',balanced:'A folder when there are at least three similar apps. The rest stay out.',compact:'Everything in folders, on as few pages as possible.'};
// Simple line glyphs for the demo apps. A real iPhone supplies its own icons.
const GLYPHS={
 'com.apple.mobilephone':'M7 4l3 5-2 2a11 11 0 0 0 5 5l2-2 5 3-2 4C10 22 2 14 3 6z',
 'com.apple.mobilesafari':'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM15.5 8.5l-2 5-5 2 2-5z',
 'net.whatsapp.WhatsApp':'M4 20l1.5-4A8 8 0 1 1 9 19z',
 'demo.repvara':'M3 10v4M6 7v10M18 7v10M21 10v4M6 12h12',
 'demo.amazon':'M3 4h3l2 11h10l2-8H7M9 20h.1M17 20h.1',
 'demo.teams':'M9 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM3 19a6 6 0 0 1 12 0M16 11a3 3 0 0 0 0-6M17 14a5 5 0 0 1 4 5',
 'demo.revolut':'M4 8h13l-3-3M20 16H7l3 3',
 'demo.instagram':'M4 8h4l2-3h4l2 3h4v11H4zM12 16a3 3 0 1 0 0-6 3 3 0 0 0 0 6z',
 'demo.spotify':'M5 9q7-3 14 1M6 13q6-2 11 1M7 17q4-1 8 1',
 'demo.trenitalia':'M7 3h10v14H7zM7 10h10M9 21l2-4M15 21l-2-4M10 13.5h.1M14 13.5h.1',
 'demo.chatgpt':'M12 3l2 7 7 2-7 2-2 7-2-7-7-2 7-2z',
 'demo.netflix':'M4 5h16v14H4zM10 9l5 3-5 3z',
 'com.apple.calculator':'M5 3h14v18H5zM8 7h8M9 12h.1M15 12h.1M9 17h.1M15 17h.1',
 'demo.strava':'M14 5h.1M8 11l5-2 2 4 4 1M13 9l-3 6 4 3v3M10 15l-4 4',
 'demo.paypal':'M3 7h18v11H3zM3 11h18',
 'demo.booking':'M3 19V6M3 15h18v4M21 15v-4a3 3 0 0 0-3-3h-7v7M7 12h.1'
};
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
   if(!response.ok||info.app!=='HomePilot'||!info.ok)throw Error('Invalid service');
   if(info.instance!==instance)backendNotice('HomePilot was restarted. Reload to continue.');
   else backendNotice('');
 }catch(e){backendNotice('HomePilot is not running anymore. Open it again; you can close this window.');}
 finally{clearTimeout(timer);healthBusy=false;}
}
async function call(path,body={}){
 if(body.fingerprint&&layout)body={...body,capture_id:layout.capture_id};
 let res;
 try{res=await fetch('/api/'+path,{method:'POST',headers:{'Content-Type':'application/json','X-HomePilot-Token':token},body:JSON.stringify(body)});}
 catch(e){await checkBackend();throw Error('HomePilot is not responding. Open it again. Nothing was repeated.');}
 if(res.status===403){await checkBackend();throw Error('This session has expired. Reload the window.');}
 let result;
 try{result=await res.json();}catch(e){await checkBackend();throw Error('Unexpected answer from HomePilot. Reload the window.');}
 if(!res.ok)throw Error(result.error||'Something went wrong');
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
 $('plan').disabled=busy||!layout||($('mode').value==='external'&&!externalValue());$('snapshot').disabled=busy||!layout;$('export').disabled=busy||!proposal;
 $('assets').disabled=assetBusy||!isReal()||(layout.apps.every(a=>icons.has(a.id))&&!!reference);
 $('apply-changes').disabled=busy||!proposal||!changes.size;
 $('discard-changes').disabled=busy||!changes.size;
 $('changes-count').textContent=changes.size?changes.size+(changes.size===1?' pending change':' pending changes'):'';
 document.querySelectorAll('#classification-list select').forEach(x=>x.disabled=busy);
 $('native-reference').disabled=!reference;
 $('screenshot-input').disabled=busy||!layout;
 $('toggle-screenshot').disabled=busy||!screenshots.has(originalPage);
 $('toggle-screenshot').textContent=showScreenshot?'Show reconstruction':'Show screenshot';
 $('preference').disabled=busy||$('mode').value==='offline';
 $('external-panel').hidden=$('mode').value!=='external';
 $('ollama-tools').hidden=$('mode').value!=='ollama';$('preference-field').hidden=$('mode').value==='offline';
 $('local-model-field').hidden=$('mode').value!=='ollama';$('local-model').disabled=busy;
 $('external-prompt').disabled=busy||!layout;
 $('external-result').disabled=busy;
 $('plan').textContent=$('mode').value==='external'?'Apply JSON':'Create proposal';
 $('open-assistant').disabled=busy||!proposal;$('overview').disabled=busy||!proposal;
 $('verify').disabled=busy||!proposal||!isReal();
 $('auto-apply').disabled=busy||assetBusy||!proposal||!isReal()||!!applyResult||!!changes.size;
 $('restore-layout').disabled=busy||assetBusy||!isReal();
 document.querySelectorAll('#current input[type=checkbox]').forEach(x=>x.disabled=busy||x.dataset.dock==='true');
 document.querySelectorAll('[data-pinnable]').forEach(x=>x.disabled=busy);
 // The action bar holds exactly one primary button, always in the same place.
 const ready=!!proposal,place=!layout?'connect':stage;
 const appOpen=place==='organize'&&!!selected&&!!layout?.apps.some(a=>a.ref===selected);
 const primary=place==='connect'?'usb':place==='apply'?(!isReal()?'go-connect':applyResult?'usb':ready?'auto-apply':'plan'):appOpen?'app-done':ready?'next':'plan';
 for(const id of ['usb','plan','next','app-done','auto-apply','go-connect'])$(id).hidden=id!==primary;
 $('usb').textContent=place==='apply'?'Read again':'Read iPhone';
 $('back').hidden=place!=='apply';$('back').disabled=busy;$('go-connect').disabled=busy;
 $('next').disabled=busy;$('next').textContent=view==='new'?'Continue':'See the proposal';
 $('replan').disabled=busy;$('replan').hidden=!ready;
 // What cannot be used now is not shown.
 for(const id of ['assets','overview','export','toggle-screenshot','native-reference','apply-changes','discard-changes'])$(id).hidden=$(id).disabled&&!busy;
 $('overview').hidden=!ready||view!=='new';
 $('verify').hidden=!ready||!isReal();$('restore-layout').hidden=!isReal();$('open-assistant').hidden=!ready;
 $('reset-memory').hidden=!isReal();
 $('step-connect').disabled=busy;$('step-organize').disabled=busy||!layout;$('step-apply').disabled=busy||!layout;
 $('view-now').disabled=!layout;$('view-new').disabled=!proposal;
 for(const b of document.querySelectorAll('[data-strategy]')){b.disabled=busy;b.setAttribute('aria-pressed',String(b.dataset.strategy===$('strategy').value));}
 $('strategy-hint').textContent=STRATEGY_HINTS[$('strategy').value]||'';
 for(const id of ['app-fav','app-pin'])$(id).disabled=busy||$(id).dataset.dock==='true';
 document.querySelectorAll('#app-cats button').forEach(x=>x.disabled=busy);
}
async function run(message,action){if(busy)return;busy=true;controls();status(message);try{await action();}catch(e){status(e.message,true);}finally{busy=false;controls();if(layout&&!dragging)renderAll();}}
function removeScreenshots(){for(const url of screenshots.values())URL.revokeObjectURL(url);screenshots.clear();showScreenshot=false;}
function colorClass(node){let hash=0;for(const c of (node.id||node.name||''))hash=(hash*31+c.codePointAt(0))>>>0;return 'palette-'+(hash%8);}
function glyph(path){
 const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg'),line=document.createElementNS(ns,'path');
 svg.setAttribute('viewBox','0 0 24 24');line.setAttribute('d',path);svg.append(line);return svg;
}
function iconNode(node,mini=false){
 const icon=el('span',undefined,(mini?'mini':'icon')+' '+colorClass(node));
 if(node.kind==='app')icon.dataset.key=node.id;
 if(node.widget&&!mini){icon.className='widget-card';icon.append(el('strong',node.name),el('small',node.widget.columns+' × '+node.widget.rows+' · approximate'));}
 else if(node.kind==='folder'&&!mini){
   icon.className='icon folder-icon';
   for(const app of (node.pages[0]||[]).slice(0,9))if(app)icon.append(iconNode(app,true));
 }else if(node.kind==='protected'){
   icon.className=(mini?'mini':'icon')+' protected-icon';icon.textContent='◇';
 }else if(node.kind==='app'&&icons.has(node.id)){
   const img=el('img');img.src='data:image/png;base64,'+icons.get(node.id);img.alt='';icon.append(img);
 }else if(node.kind==='app'&&layout&&!isReal()&&GLYPHS[node.id])icon.append(glyph(GLYPHS[node.id]));
 else icon.textContent=(node.name||'?').slice(0,1).toUpperCase();
 return icon;
}
function regenerate(){
 // Offline planning is instant, so the preview follows the change. AI modes wait for the button.
 if(layout&&$('mode').value==='offline')generatePlan();
}
function togglePin(ref){
 if(busy)return;
 const had=!!proposal;
 pinned.has(ref)?pinned.delete(ref):pinned.add(ref);resetExternal();
 clearProposal();renderInventory();renderAll();if($('folder-dialog').open)renderFolder();
 if(had)regenerate();
}
function toggleFavorite(ref){
 if(busy)return;
 const had=!!proposal;
 favorites.has(ref)?favorites.delete(ref):favorites.add(ref);
 clearProposal();renderInventory();renderAll();
 if(had)regenerate();
}
function selectApp(ref){
 if($('folder-dialog').open)$('folder-dialog').close();
 selected=ref;stage='organize';renderAll();
}
function tile(node,isOriginal,detail=false){
 if(!node)return el('div',undefined,'slot');
 const clickable=node.kind==='folder'||node.kind==='app';
 const n=el(clickable?'button':'div',undefined,'phone-app'+(clickable?' clickable':''));
 if(clickable)n.type='button';
 const icon=iconNode(node);
 n.append(icon,el('span',node.name,'app-name'));
 if(node.widget)n.classList.add('widget-tile');
 n.title=node.kind==='protected'?node.name+' (protected item)':node.name;
 if(node.kind==='folder'){n.setAttribute('aria-label','Open folder '+node.name);n.onclick=()=>openFolderDialog(node,isOriginal);}
 else if(clickable){
   n.onclick=()=>selectApp(node.ref);
   if(node.ref===selected)n.classList.add('selected');
   if(pinned.has(node.ref))n.classList.add('pinned');
   else if(favorites.has(node.ref)||(!isOriginal&&proposal?.favorites?.includes(node.ref)))n.classList.add('favorite');
 }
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
     run('Moving the item in the proposal…',async()=>{
       const data=await call('move',{fingerprint:layout.fingerprint,revision:proposal.revision,page:pageIndex,from,to:slot});
       proposal=data;$('verify-result').hidden=true;renderAll();status('Moved in the preview only.');
     });
   };
 }
}
function goPage(isOriginal,index){
 if(isOriginal){originalPage=index;showScreenshot=false;}else proposedPage=index;
 renderAll();
}
function pageName(visual,index){return visual.page_titles?.[index]||'Page '+(index+1);}
function phoneNode(visual,index,isOriginal,current){
 const out=[el('div',undefined,'phone-body')];
 if((isOriginal&&showScreenshot&&screenshots.has(index))||(!isOriginal&&visual.widget_pages?.includes(index)&&screenshots.has(index))){const img=el('img',undefined,'actual-screenshot');img.src=screenshots.get(index);img.alt='Real screenshot of page '+(index+1);out.push(img);return out;}
 out.push(el('div',undefined,'phone-wall'),el('span',undefined,'island'));
 const grid=el('div',undefined,'screen-grid');
 if(Math.ceil(visual.capacity/4)>6)grid.classList.add('many-rows');
 const page=visual.pages[index]||[];
 const hasWidget=page.some(n=>n?.widget);
 const capacity=hasWidget?page.length:Math.max(24,page.length);
 for(let i=0;i<capacity;i++){
   if(hasWidget&&!page[i])continue;
   const node=page[i],cell=tile(node,isOriginal);
   if(node?.widget){cell.style.gridColumn='span '+Math.min(4,node.widget.columns);cell.style.gridRow='span '+node.widget.rows;}
   if(!isOriginal&&!hasWidget&&current)attachMove(cell,node,index,i);
   grid.append(cell);
 }
 const dots=el('div',undefined,'page-dots');
 for(let i=0;i<Math.max(1,visual.pages.length);i++){const dot=el('button',undefined,'page-dot'+(i===index?' selected':''));dot.type='button';dot.setAttribute('aria-label','Go to page '+(i+1));dot.setAttribute('aria-current',i===index?'page':'false');dot.onclick=()=>goPage(isOriginal,i);dots.append(dot);}
 const dock=el('div',undefined,'dock');for(const node of visual.dock)dock.append(tile(node,isOriginal));
 out.push(grid,dots,dock);
 return out;
}
// One phone per page: the current one in front, its neighbours at the sides.
function screen(target,visual,index,isOriginal){
 if(!visual){target.replaceChildren(el('div',isOriginal?'Connect your iPhone or try the demo.':'The proposed layout will appear here.','phone-empty'));return;}
 const total=Math.max(1,visual.pages.length);
 let phones=[...target.children].filter(n=>n.classList.contains('phone'));
 if(phones.length!==total){phones=Array.from({length:total},()=>el('div',undefined,'phone'));target.replaceChildren(...phones);}
 const shift=total<2?0:index===0?-1:index===total-1?1:0;
 phones.forEach((phone,i)=>{
   const d=i-index,near=Math.abs(d)===1;
   const inner=el('div',undefined,'phone-inner');inner.append(...phoneNode(visual,i,isOriginal,d===0));
   inner.inert=d!==0;
   const parts=[inner];
   if(near){const hit=el('button',undefined,'side-hit');hit.type='button';hit.setAttribute('aria-label','Show '+pageName(visual,i));hit.onclick=()=>goPage(isOriginal,i);parts.push(hit);}
   phone.replaceChildren(...parts);
   const off=d===0?0:Math.sign(d)*(318+(Math.abs(d)-1)*284);
   phone.style.transform='translateX(calc(var(--edge) * '+shift+' + '+off+'px)) scale('+(d?0.86:1)+')';
   phone.style.zIndex=String(10-Math.abs(d));
   phone.style.opacity=Math.abs(d)>1?'0':'1';
   phone.style.visibility=Math.abs(d)>1?'hidden':'visible';
 });
}
function activeDeck(){return view==='new'&&proposal?$('proposed-phone'):$('original-phone');}
// Icons travel from where they were to where they end up.
function showView(next){
 if(next==='new'&&!proposal)return;
 const before=new Map();
 for(const n of activeDeck().querySelectorAll('[data-key]')){const box=n.getBoundingClientRect();if(box.width&&!before.has(n.dataset.key))before.set(n.dataset.key,box);}
 view=next;renderAll();
 if(matchMedia('(prefers-reduced-motion: reduce)').matches)return;
 let i=0;
 for(const n of activeDeck().querySelectorAll('[data-key]')){
   const a=before.get(n.dataset.key),b=n.getBoundingClientRect();
   if(!a||!b.width||(Math.abs(a.left-b.left)<1&&Math.abs(a.top-b.top)<1))continue;
   const k=b.width/n.offsetWidth;
   n.animate([{transformOrigin:'0 0',transform:'translate('+(a.left-b.left)/k+'px,'+(a.top-b.top)/k+'px) scale('+a.width/b.width+')'},{transformOrigin:'0 0',transform:'none'}],{duration:700,delay:(i++%14)*16,easing:'cubic-bezier(.3,.9,.25,1)',fill:'backwards'});
 }
}
function fitStage(){
 const scale=Math.max(.6,Math.min(1,(window.innerHeight-64-190)/660));
 document.documentElement.style.setProperty('--fit',String(Math.round(scale*100)/100));
}
function where(visual,ref){
 for(const node of visual.dock)if(node?.ref===ref)return 'Dock';
 for(const [index,page] of visual.pages.entries())for(const node of page){
   if(!node)continue;
   if(node.ref===ref)return pageName(visual,index);
   if(node.kind==='folder'&&node.pages.some(p=>p.some(c=>c?.ref===ref)))return pageName(visual,index)+', in '+node.name;
 }
 return '—';
}
function pageOf(visual,ref){
 const has=node=>!!node&&(node.ref===ref||(node.kind==='folder'&&node.pages.some(p=>p.some(c=>c?.ref===ref))));
 return visual.pages.findIndex(page=>page.some(has));
}
function changeCategory(ref,category){
 if(busy||!proposal)return;
 changes.set(ref,category);
 $('apply-changes').onclick();
}
function renderApp(){
 const app=layout.apps.find(a=>a.ref===selected);if(!app)return;
 const icon=iconNode({kind:'app',id:app.id,name:app.name});$('app-icon').replaceChildren(icon);
 $('app-name').textContent=app.name;
 $('app-from').textContent=where(layout.visual,app.ref);
 $('app-to').textContent=proposal?where(proposal.visual,app.ref):'Not created yet';
 const row=proposal?.classification?.find(x=>x.ref===app.ref);
 $('app-category').hidden=!row;
 $('app-note').hidden=!!row;
 $('app-note').textContent=app.dock?'Apps in the Dock stay where they are.':!proposal?'Create a proposal to choose the category.':'This app stays in its original position.';
 const cats=$('app-cats');cats.replaceChildren();
 if(row)for(const category of proposal.categories||[]){const b=el('button',category);b.type='button';b.setAttribute('aria-pressed',String(category===row.category));b.onclick=()=>{if(category!==row.category)changeCategory(app.ref,category);};cats.append(b);}
 for(const [id,on] of [['app-fav',favorites.has(app.ref)],['app-pin',app.dock||pinned.has(app.ref)]]){$(id).checked=on;$(id).dataset.dock=String(app.dock);}
}
function renderApplyStats(){
 const box=$('apply-stats');box.replaceChildren();box.hidden=!proposal;if(!proposal)return;
 const folders=visual=>visual.pages.flat().filter(n=>n?.kind==='folder').length;
 const unsure=(proposal.classification||[]).filter(x=>x.category==='Other').length;
 for(const [label,value] of [['pages',layout.visual.pages.length+' → '+proposal.visual.pages.length],['folders',folders(layout.visual)+' → '+folders(proposal.visual)],['to review',String(unsure)]]){
   const cell=el('div');cell.append(el('dt',label),el('dd',value));box.append(cell);
 }
}
function deviceLabel(){
 $('device-short').textContent=isReal()?($('usb-indicator').classList.contains('ready')?'iPhone connected':'iPhone disconnected'):layout?(layout.source.startsWith('DEMO')?'Sample data':'Imported file'):$('usb-indicator').classList.contains('ready')?'iPhone found':'No iPhone';
}
function renderAll(){
 const connect=!layout||stage==='connect';
 if(!proposal)view='now';
 document.body.classList.toggle('is-connect',connect);
 $('connect-view').hidden=!connect;$('organize-view').hidden=connect;
 const appOpen=!connect&&stage==='organize'&&!!selected&&!!layout.apps.find(a=>a.ref===selected);
 $('panel-connect').hidden=!connect;$('panel-organize').hidden=connect||stage!=='organize'||appOpen;
 $('panel-app').hidden=!appOpen;$('panel-apply').hidden=connect||stage!=='apply';
 const current=connect?'connect':stage,order=['connect','organize','apply'];
 order.forEach((name,i)=>{const b=$('step-'+name);b.classList.toggle('done',i<order.indexOf(current));if(name===current)b.setAttribute('aria-current','step');else b.removeAttribute('aria-current');});
 const showingNew=view==='new'&&!!proposal;
 $('original-phone').hidden=showingNew;$('proposed-phone').hidden=!showingNew;
 $('view-now').setAttribute('aria-pressed',String(!showingNew));$('view-new').setAttribute('aria-pressed',String(showingNew));
 $('stage-title').textContent=applyResult?.match?'Your Home Screen is in order':showingNew?'Your new Home Screen':'Your Home Screen now';
 $('count').hidden=showingNew;$('plan-count').hidden=!showingNew;
 screen($('original-phone'),layout?.visual,originalPage,true);screen($('proposed-phone'),proposal?.visual,proposedPage,false);
 const visual=showingNew?proposal.visual:layout?.visual,index=showingNew?proposedPage:originalPage;
 const themeNav=$('theme-nav');themeNav.hidden=false;themeNav.replaceChildren();
 if(visual)visual.pages.forEach((page,i)=>{const b=el('button',pageName(visual,i),'theme-tab'+(i===index?' active':''));b.type='button';b.setAttribute('aria-pressed',String(i===index));b.onclick=()=>goPage(!showingNew,i);themeNav.append(b);});
 const unsure=(proposal?.classification||[]).filter(x=>x.category==='Other');
 $('unsure').hidden=!unsure.length;
 if(unsure.length){$('unsure').replaceChildren(document.createTextNode(unsure.length===1?'1 app without a category':unsure.length+' apps without a category'),el('span','Choose where they go'));
   $('unsure').onclick=()=>{const page=pageOf(proposal.visual,unsure[0].ref);if(page>=0)proposedPage=page;view='new';selectApp(unsure[0].ref);};}
 if(appOpen)renderApp();
 if(layout)renderApplyStats();
 $('apply-note').textContent=layout&&!isReal()?'To apply a layout, read a real iPhone first. This is sample or imported data.':'Keep the iPhone unlocked and connected. No app is deleted.';
 $('apply-title').textContent=applyResult?(applyResult.match?'Done and verified':'Check the result'):layout&&!isReal()?'Preview ready':'Ready to apply';
 $('apply-tasks').classList.toggle('complete',!!applyResult?.match);
 deviceLabel();
 renderGuide();
 $('visual-source').textContent=showScreenshot?'Showing your screenshot. You can go back to the reconstruction.':layout?(isReal()?icons.size+' real icons loaded, shown on a neutral wallpaper':'Rebuilt from: '+layout.source)+(layout.protected.length?' · special items are approximate':''):'Icons and folders rebuilt from the layout that was read.';
 $('pin-count').textContent='· '+pinned.size+' fixed · '+favorites.size+' favorites';
 controls();
}
function renderFolder(){
 const node=openFolder;if(!node)return;const pages=node.pages.length?node.pages:[[]];folderPage=Math.min(folderPage,pages.length-1);
 $('folder-title').textContent=node.name;$('folder-subtitle').textContent=folderOriginal?'Original folder':'Folder in the proposal';
 const content=$('folder-content');content.replaceChildren();const grid=el('div',undefined,'folder-detail');for(const child of pages[folderPage])grid.append(tile(child,folderOriginal,true));content.append(grid);
 $('page-folder').textContent='Page '+(folderPage+1)+' / '+pages.length;$('prev-folder').disabled=folderPage===0;$('next-folder').disabled=folderPage>=pages.length-1;
}
function openFolderDialog(node,isOriginal){openFolder=node;folderOriginal=isOriginal;folderPage=0;renderFolder();if(!$('folder-dialog').open)$('folder-dialog').showModal();}
$('close-folder').onclick=()=>$('folder-dialog').close();
$('prev-folder').onclick=()=>{folderPage--;renderFolder();};$('next-folder').onclick=()=>{folderPage++;renderFolder();};
function clearProposal(){lastAppliedExternal=null;$('external-state').textContent=externalValue()?'JSON ready: apply it to create a new preview.':'';changes.clear();$('verify-result').hidden=true;$('theme-nav').hidden=true;$('plan-warning').hidden=true;$('plan-warning').textContent='';for(const id of ['protected-review','classification-review']){$(id).hidden=true;$(id).open=false;}proposal=null;proposedPage=0;view='now';$('plan-count').textContent='Create a new proposal';screen($('proposed-phone'),null,0,false);}
function renderInventory(){
 const curr=$('current');curr.replaceChildren();curr.className='';if(!layout){curr.textContent='No layout loaded.';return;}
 const by=new Map();for(const a of layout.apps){if(!by.has(a.location))by.set(a.location,[]);by.get(a.location).push(a);}
 const query=$('inventory-search').value.trim().toLocaleLowerCase('en');
 for(const [name,all] of by){const items=all.filter(a=>a.name.toLocaleLowerCase('en').includes(query));if(!items.length)continue;const section=el('div',undefined,'group');section.append(el('h3',name));const list=el('div',undefined,'items');
 for(const a of items){const row=el('div',undefined,'item pref-item');
 const pinLabel=el('label',undefined,'pin-label');const box=el('input');box.type='checkbox';box.dataset.dock=String(a.dock);box.disabled=a.dock||busy;box.checked=a.dock||pinned.has(a.ref);box.setAttribute('aria-label','Keep in place '+a.name);box.onchange=()=>togglePin(a.ref);pinLabel.append(box,el('span',a.name));
 const star=el('input');star.type='checkbox';star.dataset.dock=String(a.dock);star.checked=favorites.has(a.ref);star.disabled=a.dock||busy;star.setAttribute('aria-label','Favorite '+a.name);star.onchange=()=>toggleFavorite(a.ref);const starLabel=el('label',undefined,'favorite-toggle');starLabel.title='Favorite: '+a.name;starLabel.append(star,el('span','★'));row.append(pinLabel,starLabel);list.append(row);}section.append(list);curr.append(section);}
}
function load(data){
 applyResult=null;selected=null;stage='organize';view='now';$('apply-result').hidden=true;assetGeneration++;assetInterrupted=false;layout=data;pinned=new Set();favorites=new Set();originalPage=0;resetExternal();$('inventory-search').value='';$('classification-search').value='';clearProposal();icons=new Map();attempted=new Set();reference=null;referenceRequested=false;removeScreenshots();$('asset-state').textContent='';
 $('memory-status').textContent=isReal()?'Reading your saved preferences…':'The demo and imported files don’t change what is saved on this PC.';
 $('count').textContent=data.apps.length+' apps · '+data.pages+(data.pages===1?' page · ':' pages · ')+(isReal()?'iPhone USB':data.source);
 renderInventory();renderAll();status(data.source+'. Protected items: '+data.protected.length+'. The App Library is not included.');
}
function renderReview(data){
 const deferred=data.visual.deferred||[];
 $('protected-review').hidden=!deferred.length;
 $('protected-summary').textContent=deferred.length+(deferred.length===1?' item':' items')+' to check separately';
 const list=$('protected-list');list.replaceChildren();
 const byPage=new Map();
 for(const node of deferred){const page=node.ref.split('.')[0];if(!byPage.has(page))byPage.set(page,new Map());const group=byPage.get(page);group.set(node.name,(group.get(node.name)||0)+1);}
 for(const [page,group] of byPage){const names=[...group].map(([name,count])=>name+(count>1?' × '+count:''));list.append(el('li','Page '+page+' · '+names.join(', ')));}
 const classes=data.classification||[];$('classification-review').hidden=!classes.length;
 const target=$('classification-list');target.replaceChildren();
 const query=$('classification-search').value.trim().toLocaleLowerCase('en');
 for(const row of [...classes].sort((a,b)=>a.category==='Other'&&b.category!=='Other'?-1:b.category==='Other'&&a.category!=='Other'?1:a.category.localeCompare(b.category,'en')||a.name.localeCompare(b.name,'en'))){
   if(query&&!((row.name+' '+row.category).toLocaleLowerCase('en').includes(query)))continue;
   const line=el('div',undefined,'review-row');
   const name=el('div',undefined,'review-name');name.append(el('span',row.name),el('small',row.source==='To review'?'To review':row.source,'muted'));
   const select=el('select');select.setAttribute('aria-label','Category for '+row.name);select.disabled=busy;
   for(const category of data.categories||[]){const option=el('option',category==='Other'?'Other · no folder':category);option.value=category;select.append(option);}
   select.value=changes.get(row.ref)||row.category;
   select.onchange=()=>{if(select.value===row.category)changes.delete(row.ref);else changes.set(row.ref,select.value);renderAll();};
   line.append(name,select);target.append(line);
 }
 if(!target.children.length)target.append(el('p','No matching apps.','muted'));
}
$('classification-search').oninput=()=>{if(proposal)renderReview(proposal);};
$('inventory-search').oninput=renderInventory;
$('discard-changes').onclick=()=>{changes.clear();if(proposal){renderReview(proposal);renderAll();}controls();};
$('apply-changes').onclick=()=>run('Updating the proposal…',async()=>{
 const data=await call('revise',{fingerprint:layout.fingerprint,revision:proposal.revision,changes:Object.fromEntries(changes),remember:$('remember-category').checked&&isReal()});
 const open=$('classification-review').open;changes.clear();showPlan(data);if(selected){const page=pageOf(data.visual,selected);if(page>=0){proposedPage=page;renderAll();}}$('classification-review').open=open;status('Preview updated. Nothing changed on the iPhone.');await refreshMemory(false);
});

function showPlan(data){changes.clear();$('verify-result').hidden=true;proposal=data;view='new';favorites=new Set(data.manual_favorites??(data.mode==='external'?[]:data.favorites||[]));if($('folder-dialog').open)$('folder-dialog').close();if($('overview-dialog').open)$('overview-dialog').close();openFolder=null;$('strategy').value=data.strategy;renderReview(data);renderInventory();proposedPage=data.visual.page_titles?.findIndex(t=>t!=='Widgets · kept as is'&&t!=='Kept in place'&&t!=='Kept page')??0;if(proposedPage<0)proposedPage=0;const warnings=[data.ai_warning,data.memory_warning].filter(Boolean);$('plan-warning').hidden=!warnings.length;$('plan-warning').textContent=warnings.join(' ');$('plan-count').textContent=data.visual.pages.length+(data.visual.pages.length===1?' page · ':' pages · ')+data.folders.length+(data.folders.length===1?' folder · ':' folders · ')+(data.mode==='ollama'?'Local Ollama':data.mode==='external'?(data.designed?'Designed by AI':'AI categories'):'Built-in list');renderAll();status('Proposal '+data.revision+' is ready. Click an app to change it.');refreshAI();}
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
     $('asset-state').textContent='Loading icons: '+icons.size+' / '+all.length+'. You can keep working.';
     const first=!referenceRequested;referenceRequested=true;
     let result;
     try{result=await call('assets',{fingerprint:layout.fingerprint,ids:batch,wallpaper:first});}
     catch(e){if(generation===assetGeneration){assetInterrupted=true;referenceRequested=!!reference;$('asset-state').textContent='Loading stopped: '+e.message+' Press Retry icons.';}return;}
     if(generation!==assetGeneration)return;
     for(const id of batch)attempted.add(id);
     for(const [id,png] of Object.entries(result.icons||{}))icons.set(id,png);
     if(result.reference)reference=result.reference;
     if(!dragging)renderAll();
     if($('folder-dialog').open)renderFolder();if($('overview-dialog').open)renderOverview();
   }
   if(generation===assetGeneration&&isReal()){
     const total=new Set(layout.apps.map(a=>a.id)).size;
     $('asset-state').textContent=icons.size+' / '+total+' real icons loaded'+(icons.size<total?' · '+(total-icons.size)+' missing. Press Retry icons.':'.');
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
   if(!d.ok)connection.textContent='Can’t reach the Apple USB service. Check that Apple Devices is installed, then the cable and the USB port.';
   else if(d.usb)connection.textContent=d.usb===1?'iPhone found. '+(isReal()?'The last layout is still loaded.':'Unlock it and tap Trust, then read it.'):d.usb+' devices connected. Leave only one plugged in.';
   else if(d.network)connection.textContent='Device found over Wi-Fi. Connect it with a USB cable.';
   else connection.textContent='No iPhone found over USB.'+(isReal()?' The last layout is still loaded.':'');
   if(!d.dependency)connection.textContent+=' USB support is missing: download HomePilot again.';
   const reconnect=ready&&lastUsb===false;
   lastUsb=ready;
   if(reconnect&&assetInterrupted&&isReal()&&!assetBusy&&!busy)fetchAssets(true);
 }catch(error){indicator.className='usb-indicator fault';connection.textContent='Detection not available: '+error.message;}
 finally{discoverBusy=false;if(!busy&&!dragging)deviceLabel();}
}
$('discover').onclick=()=>run('Checking the connection…',async()=>{await refreshDiscovery();status('Reading doesn’t change anything on your iPhone.');});
$('usb').onclick=()=>run('Reading… check your iPhone.',async()=>{load(await call('usb'));await refreshMemory(true);fetchAssets();refreshDiscovery();}).then(firstPreview);
$('assets').onclick=()=>fetchAssets(true);
$('demo').onclick=()=>run('Loading sample data…',async()=>load(await call('demo'))).then(firstPreview);
function firstPreview(){if(layout&&!proposal&&$('mode').value==='offline')return generatePlan(true);}
$('import').onchange=()=>{const f=$('import').files[0];if(!f)return;run('Importing…',async()=>{if(f.size>5*1024*1024)throw Error('File too large (5 MB maximum).');const b=new Uint8Array(await f.arrayBuffer());let s='';for(let i=0;i<b.length;i+=8192)s+=String.fromCharCode(...b.subarray(i,i+8192));load(await call('import',{data:btoa(s)}));$('import').value='';}).then(firstPreview);};
$('screenshot-input').onchange=()=>{const f=$('screenshot-input').files[0];if(!f||!layout)return;if(!['image/png','image/jpeg','image/webp'].includes(f.type)||f.size>15*1024*1024){status('Use a PNG, JPEG or WebP image up to 15 MB.',true);return;}if(screenshots.has(originalPage))URL.revokeObjectURL(screenshots.get(originalPage));screenshots.set(originalPage,URL.createObjectURL(f));showScreenshot=true;$('screenshot-input').value='';renderAll();};
$('toggle-screenshot').onclick=()=>{showScreenshot=!showScreenshot;renderAll();};
$('external-prompt').onclick=()=>run('Preparing the prompt…',async()=>{
 const data=await call('external-prompt',{fingerprint:layout.fingerprint,pinned:[...pinned],favorites:[...favorites],preference:$('preference').value});
 $('external-text').value=data.prompt;$('external-text').focus();$('external-text').select();status('Prompt ready: copy it into ChatGPT or Claude, then paste the JSON answer.');
});
async function generatePlan(){
 const quiet=arguments[0]===true; // automatic first preview never writes memory
 clearTimeout(externalTimer);externalTimer=null;
 const mode=$('mode').value;
 const raw=mode==='external'?externalValue():null;
 await run(mode==='ollama'?'Ollama is sorting your apps on this PC. This can take a few minutes.':mode==='external'?'Importing the new proposal…':'Creating the proposal…',async()=>{
   let external=null;
   if(mode==='external'){
     $('external-state').textContent='Importing…';
     try{external=JSON.parse(raw);}
     catch(e){$('external-state').textContent='Invalid JSON. The previous proposal is unchanged.';throw Error('Paste a valid JSON answer.');}
   }
   let data;
   try{
     data=await call('plan',{fingerprint:layout.fingerprint,pinned:[...pinned],favorites:[...favorites],remember_favorites:!quiet&&$('remember-favorites').checked&&isReal(),mode,model:$('local-model').value,strategy:$('strategy').value,preference:$('preference').value,external});
   }catch(e){
     if(mode==='external')$('external-state').textContent='Not applied: '+e.message+' The previous proposal is still shown.';
     throw e;
   }
   showPlan(data);
   if(mode==='external'){
     lastAppliedExternal=raw;
     $('external-state').textContent='✓ Proposal '+data.revision+' applied to the preview.';
   }
   await refreshMemory(false);
 });
}
$('plan').onclick=generatePlan;
$('replan').onclick=()=>generatePlan();
$('import-proposal').onchange=async()=>{
 const file=$('import-proposal').files[0];if(!file||!layout||busy)return;
 try{
   if(file.size>5*1024*1024)throw Error('Proposal file too large.');
   const raw=await file.text();JSON.parse(raw);
   $('mode').value='external';$('strategy').value='thematic';$('external-result').value=raw;controls();
   await generatePlan();
 }catch(e){status(e.message,true);}
 finally{$('import-proposal').value='';}
};
$('external-result').oninput=()=>{
 clearTimeout(externalTimer);externalTimer=null;controls();
 const raw=externalValue();
 if(!raw){$('external-state').textContent='Paste the JSON answer.';return;}
 if(raw===lastAppliedExternal){$('external-state').textContent='This proposal is already applied.';return;}
 try{JSON.parse(raw);}catch(e){$('external-state').textContent='Incomplete or invalid JSON.';return;}
 $('external-state').textContent='New proposal ready to import…';
 externalTimer=setTimeout(()=>{
   if(!busy&&layout&&$('mode').value==='external'&&externalValue()===raw&&raw!==lastAppliedExternal)generatePlan();
 },450);
};
$('strategy').onchange=()=>{const had=!!proposal;clearProposal();renderAll();if(had)regenerate();};
$('mode').onchange=()=>{clearProposal();renderAll();refreshAI();};$('local-model').onchange=()=>{clearProposal();renderAll();refreshAI();};$('preference').oninput=()=>{clearProposal();renderAll();};
$('snapshot').onclick=()=>run('Saving the original layout…',async()=>{const data=await call('snapshot',{fingerprint:layout.fingerprint});download('homepilot-original.plist',Uint8Array.from(atob(data.base64),c=>c.charCodeAt(0)),'application/octet-stream');status('Original layout saved. This file is a copy, not a backup you can restore from.');});
$('export').onclick=()=>{if(proposal)download('homepilot-proposal.json',JSON.stringify(proposal,null,2),'application/json');};
async function refreshAI(){
 const target=$('ai-state');try{
   const a=await call('ai-status',{model:$('local-model').value});
   if(!a.online)target.textContent='Ollama is not running. Start it first.';
   else if(!a.installed)target.textContent='Ollama is running, but '+a.model+' is not installed. To add it: ollama pull '+a.model;
   else target.textContent='✓ Ollama is running · '+a.model+(a.loaded?' loaded':' installed');
 }catch(e){target.textContent='AI status not available.';}
}
$('ai-test').onclick=()=>run('Testing the local AI…',async()=>{const r=await call('ai-test',{model:$('local-model').value});status('✓ The local AI answered: '+r.reply);await refreshAI();});
async function refreshMemory(applyFavorites=false){
 const id=layout?.capture_id;
 if(!isReal())return;
 try{
   const data=await call('memory');
   if(layout?.capture_id!==id)return;
   $('memory-status').textContent=data.warning||'Categories: '+data.category_count+' · Favorites: '+data.favorite_count;
   if(applyFavorites){favorites=new Set(data.favorites||[]);renderInventory();renderAll();}
 }catch(e){if(layout?.capture_id===id)$('memory-status').textContent='Saved data not available: '+e.message;}
}
$('reset-memory').onclick=()=>{
 if(!isReal()||!window.confirm('Delete all saved categories and favorite apps from this PC?'))return;
 run('Clearing saved data…',async()=>{await call('memory-reset',{confirm:true});favorites.clear();clearProposal();renderInventory();renderAll();await refreshMemory(false);status('Saved data cleared. Nothing changed on the iPhone.');});
};
async function restoreSession(){
 await run('Loading…',async()=>{
   const saved=await call('session');
   if(!saved.layout){status('Reading doesn’t change anything on your iPhone.');return;}
   load(saved.layout);
   icons=new Map(Object.entries(saved.icons||{}));attempted=new Set(icons.keys());
   reference=saved.reference||null;referenceRequested=!!reference;
   pinned=new Set(saved.pinned||[]);renderInventory();
   if(saved.plan){$('mode').value=saved.plan.requested_mode||saved.plan.mode;$('local-model').value=saved.plan.model||'qwen3:4b';$('strategy').value=saved.plan.strategy;$('preference').value=saved.preference||'';showPlan(saved.plan);}
   else renderAll();
   if(saved.apply_result)displayApplyResult(saved.apply_result);
   await refreshMemory(!saved.plan);
   status('Last layout loaded. Read the iPhone again if you changed something on it.');
   if(isReal()&&(!layout.apps.every(a=>icons.has(a.id))||!reference))fetchAssets();
 });
}
renderAll();restoreSession();refreshDiscovery();refreshAI();checkBackend();
setInterval(checkBackend,5000); // also tells the packaged app that its window is still open
setInterval(()=>{if(!document.hidden&&!busy)refreshDiscovery();},6000);

function renderOverview(){
 const grid=$('overview-grid');grid.replaceChildren();if(!proposal)return;
 for(const [index,page] of proposal.visual.pages.entries()){
   const card=el('button',undefined,'overview-card');card.type='button';
   const title=proposal.visual.page_titles?.[index]||'Page '+(index+1);
   card.append(el('strong',title),el('small','Page '+(index+1)+' · '+page.filter(Boolean).length+' items','muted'));
   const thumb=el('span',undefined,'overview-phone');
   if(proposal.visual.widget_pages?.includes(index)&&screenshots.has(index)){const img=el('img');img.src=screenshots.get(index);img.alt='Real screenshot';thumb.append(img);}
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
 if(!proposal){$('guide-title').textContent='Proposed position';list.textContent='Create a proposal to see the guide.';return;}
 const title=proposal.visual.page_titles?.[proposedPage]||'Page '+(proposedPage+1);
 $('guide-title').textContent=title;
 for(const node of (proposal.visual.pages[proposedPage]||[]).filter(Boolean)){
   const row=el('div',undefined,'guide-row');
   if(node.kind==='folder'){const apps=node.pages.flat().filter(x=>x?.kind==='app');row.append(el('strong',node.name),el('span',apps.map(x=>x.name).join(' · '),'muted'));}
   else row.append(el('strong',node.name),el('span',node.widget?'Widget, kept':node.kind==='protected'?'Protected item':'App','muted'));
   list.append(row);
 }
}
function displayApplyResult(result){
 $('panels').scrollTop=0;applyResult=result;const box=$('apply-result');box.replaceChildren();box.hidden=false;
 box.append(el('strong',result.match?'✓ Layout verified':'Result not verified'),el('p',result.message));
 if(result.extra_pages)box.append(el('p',result.extra_pages+' extra page(s) with your original special items.','muted'));
 if(result.backup)box.append(el('small','Backup file: '+result.backup,'muted'));
 controls();
}
async function applyToPhone(restore=false){
 if(busy||!isReal()||(!restore&&(!proposal||applyResult||changes.size)))return;
 if(restore&&!window.confirm('Restore the last layout backup of this iPhone?'))return;
   await run(restore?'Restoring the backup and checking it…':'Saving a backup, applying and checking the layout. Please wait…',async()=>{
     $('panels').scrollTop=0;const box=$('apply-result');box.hidden=false;box.textContent='In progress. Don’t unplug the iPhone or touch its Home Screen.';
     try{
       const r=await call(restore?'restore-layout':'apply',{fingerprint:layout.fingerprint,revision:proposal?.revision,confirm:true});
       displayApplyResult(r);status(r.message,!r.match);
     }catch(e){box.textContent=e.message;throw e;}
   });

}
$('auto-apply').onclick=()=>applyToPhone(false);
$('restore-layout').onclick=()=>applyToPhone(true);
$('open-assistant').onclick=()=>{$('manual-panel').open=true;view='new';renderAll();$('manual-panel').scrollIntoView({behavior:'smooth'});};
$('verify').onclick=()=>{$('panels').scrollTop=0;return run('Reading the same iPhone again…',async()=>{
 const r=await call('verify',{fingerprint:layout.fingerprint,revision:proposal.revision});
 const box=$('verify-result');box.replaceChildren();box.hidden=false;
 box.append(el('strong',r.matched+' / '+r.expected+' apps on the expected page or folder'),el('p',r.scope,'muted'));
 for(const item of r.missing.slice(0,30))box.append(el('div',item.name+' → '+(item.page?'Page '+item.page:'Dock')+(item.folder?' / '+item.folder:''),'guide-row'));
 if(r.missing.length>30)box.append(el('p',(r.missing.length-30)+' more differences','muted'));
 if(r.unexpected.length)box.append(el('p',r.unexpected.length+' apps are somewhere the proposal didn’t put them.','muted'));
 status(r.match?'Pages and folders match. Widgets and exact positions are not checked.':'Check complete: there are still differences.');
});};

$('connection-guide').onclick=()=>$('setup-dialog').showModal();
$('close-setup').onclick=()=>$('setup-dialog').close();
$('theme-toggle').onclick=()=>{
 const root=document.documentElement;
 const dark=root.dataset.theme?root.dataset.theme==='dark':matchMedia('(prefers-color-scheme: dark)').matches;
 root.dataset.theme=dark?'light':'dark';
};
$('step-connect').onclick=()=>{stage='connect';selected=null;renderAll();};
$('step-organize').onclick=()=>{stage='organize';renderAll();};
$('step-apply').onclick=()=>{stage='apply';selected=null;if(proposal)view='new';renderAll();};
$('back').onclick=()=>{stage='organize';renderAll();};
$('go-connect').onclick=()=>$('step-connect').onclick();
$('next').onclick=()=>{if(view==='new')$('step-apply').onclick();else showView('new');};
$('view-now').onclick=()=>showView('now');
$('view-new').onclick=()=>showView('new');
for(const b of document.querySelectorAll('[data-strategy]'))b.onclick=()=>{if($('strategy').value===b.dataset.strategy)return;$('strategy').value=b.dataset.strategy;$('strategy').onchange();};
$('app-done').onclick=()=>{selected=null;renderAll();};
$('app-fav').onchange=()=>{if(pinned.has(selected))pinned.delete(selected);toggleFavorite(selected);};
$('app-pin').onchange=()=>{favorites.delete(selected);togglePin(selected);};
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&selected&&!document.querySelector('dialog[open],:popover-open')){selected=null;renderAll();}});
// The menu lives in the top layer, so it is placed under its button by hand.
$('more-menu').addEventListener('toggle',e=>{
 if(e.newState!=='open')return;
 const box=$('more').getBoundingClientRect(),menu=$('more-menu');
 menu.style.top=Math.round(box.bottom+6)+'px';
 menu.style.left=Math.round(Math.max(8,box.right-menu.offsetWidth))+'px';
});
for(const type of ['click','change'])$('more-menu').addEventListener(type,e=>{if(type==='change'||e.target.closest('button'))$('more-menu').hidePopover();});
window.addEventListener('resize',()=>{if($('more-menu').matches(':popover-open'))$('more-menu').hidePopover();});
window.addEventListener('resize',fitStage);
fitStage();
