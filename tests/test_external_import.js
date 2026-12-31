// Test the real JS import handler and showPlan with stubbed rendering/network.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const script=fs.readFileSync(require('node:path').join(__dirname,'../homepilot/web/app.js'),'utf8');
const parts=[
 script.slice(script.indexOf('function externalValue()'),script.indexOf('function controls()')),
 script.slice(script.indexOf('function showPlan(data)'),script.indexOf('function visit(node')),
 script.slice(script.indexOf('async function generatePlan()'),script.indexOf(" $('strategy').onchange=")>0?script.indexOf(" $('strategy').onchange="):script.indexOf("$('strategy').onchange="))
];
const elements=new Map(),$=id=>{if(!elements.has(id))elements.set(id,{value:'',textContent:'',open:false});return elements.get(id);};
$('mode').value='external';$('strategy').value='balanced';
let applied=[],revision=0,requests=[],timer;
const raw=id=>JSON.stringify({capture:'capture',favorites:id===1?['wallet']:['claude'],pages:[{title:String(id)}]});
const context=vm.createContext({
 $,layout:{fingerprint:'test'},pinned:new Set(),favorites:new Set(['chatgpt']),changes:new Map(),
 busy:false,externalTimer:null,lastAppliedExternal:null,proposal:null,proposedPage:0,openFolder:null,
 controls(){},status(){},renderReview(){},renderInventory(){},renderAll(){},refreshAI(){},refreshMemory:async()=>{},
 isReal:()=>false,run:async(_,action)=>action(),
 setTimeout:cb=>(timer=cb,1),clearTimeout:()=>{timer=null;},
 call:async(path,body)=>{
  requests.push(body);const id=body.external.pages[0].title;
  if(id==='invalid')throw Error('Acquisizione scaduta');
  const data={revision:++revision,mode:'external',strategy:'thematic',designed:true,favorites:[...body.favorites,...body.external.favorites],
    manual_favorites:body.favorites,folders:[],direct:[],visual:{page_titles:[id],pages:[[]]}};
  applied.push(data);return data;
 }
});
vm.runInContext(parts.join('\n'),context);
async function submit(value){$('external-result').value=value;$('external-result').oninput();const callback=timer;assert(callback);callback();await new Promise(r=>setImmediate(r));}
(async()=>{
 await submit(raw(1));
 assert.equal(context.proposal.revision,1);
 assert.deepEqual([...context.favorites],['chatgpt']);
 assert.equal($('strategy').value,'thematic');
 await submit(raw(2));
 assert.equal(context.proposal.revision,2);
 assert.equal(context.proposal.visual.page_titles[0],'2');
 assert.deepEqual([...requests[1].favorites],['chatgpt']); // wallet was AI-only
 assert.equal($('external-state').textContent,'✓ Proposta 2 applicata all’anteprima.');
 $('external-result').value='incomplete';$('external-result').oninput();assert.equal(timer,null);
 assert.equal(context.proposal.revision,2);
 console.log('External JSON replacement JS passed');
})().catch(err=>{console.error(err);process.exitCode=1;});
