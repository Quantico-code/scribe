'use strict';
const field=(title,value,attr,extra='')=>`<label>${title}<input value="${esc(value)}" ${attr} ${extra}></label>`;
function editor(){
  const vars=draft.variables.map((v,i)=>{
    const attr=`data-var="${i}" data-key=`;
    return `<div class="variable">${field('Name',v.name,attr+'name')}${field('Label',v.label,attr+'label')}${field('Example',v.secret?'':v.example,attr+'example',v.secret?'disabled':'')}<label class="row"><input type="checkbox" ${attr}secret ${v.secret?'checked':''}> Secret</label>${btn('removeVar','Remove variable','icon plain danger','trash',i)}</div>`;
  }).join('');
  const steps=draft.steps.map((s,i)=>{
    const a=s.action;
    const info=a.type==='type'?field('Type',a.text,`data-step="${i}" data-key="text"`):a.type==='wait'?field('Wait (ms)',a.ms,`data-step="${i}" data-key="ms"`,'type="number" min="0"'):`<div class="detail">${esc(a.type)} · ${esc(a.key??(a.clicks!==undefined?a.clicks+' clicks':`${a.x}, ${a.y}`))}</div>`;
    return `<article class="step panel"><span class="num">${i+1}</span>${s.before?`<img class="thumb" alt="Before step ${i+1}" src="/api/thumb/${esc(draft.id)}/${esc(s.before)}">`:`<div class="stamp">${icon('history')}</div>`}<div class="stack">${field('Description',s.description,`data-step="${i}" data-key="description"`)}${info}<div class="row">${btn('up','Move up','icon','up',i)}${btn('down','Move down','icon','down',i)}${btn('wait','Insert Wait after','','plus',i)}${a.type==='type'?btn('make','Make variable','link','',i):''}${btn('remove','Delete','icon plain danger','trash',i)}</div></div></article>`;
  }).join('');
  const y=scrollY;
  show('editor',heading('Recipe editor','Review each step before you run the recipe.',btn('back','Recipes','plain','back')+btn('testRun','Test run','','play')+btn('save','Save','primary','check'))+`<div class="stack"><section class="panel pair">${input('Recipe name','name',draft.name)}${input('App hint','appHint',draft.appHint)}</section><section class="panel stack"><div class="row spread"><h2>Variables</h2>${btn('addVar','Add variable','link','plus')}</div>${vars||'<p>Make a typed value a variable to change it each time you run.</p>'}</section><h2>Steps · ${draft.steps.length}</h2>${steps||'<p>No steps recorded.</p>'}</div>`);
  window.scrollTo(0,y);
}
function updateField(el){
  const {step,key,var:index}=el.dataset;
  if(['name','appHint'].includes(el.id))draft[el.id]=el.value;
  if(step!==undefined){
    const s=draft.steps[step];
    if(key==='description')s.description=el.value;
    else s.action[key]=key==='ms'?Number(el.value):el.value;
  }
  if(index!==undefined){
    const v=draft.variables[index];
    if(key==='name'){
      for(const s of draft.steps){if(s.action.type==='type')s.action.text=s.action.text.replaceAll('{{'+v.name+'}}',()=> '{{'+el.value+'}}')}
      document.querySelectorAll('[data-key=text]').forEach(input=>input.value=draft.steps[input.dataset.step].action.text);
    }
    v[key]=key==='secret'?el.checked:el.value;
    if(key==='secret'){v.example='';editor()}
  }
}
actions.open=async id=>{draft=await api('recipes/'+id);window.scrollTo(0,0);editor()};
actions.save=async()=>{draft=await api('recipes/'+draft.id,draft,'PUT');editor();message('Recipe saved.')};
actions.testRun=async()=>{await actions.save();message('');await actions.run(draft.id)};
function move(i,dir){const j=i+dir;if(j>=0&&j<draft.steps.length){[draft.steps[i],draft.steps[j]]=[draft.steps[j],draft.steps[i]];editor()}}
actions.up=i=>move(+i,-1);actions.down=i=>move(+i,1);
actions.remove=i=>{draft.steps.splice(i,1);editor()};
actions.wait=async i=>{
  const ms=await ask('Insert a wait','Milliseconds','Insert','1000','number','min="0" step="1"');
  if(ms!==null){draft.steps.splice(+i+1,0,{id:crypto.randomUUID(),action:{type:'wait',ms:Number(ms)},description:`Wait ${ms} ms`,before:'',after:'',expectBefore:null});editor()}
};
async function addVar(step){
  const name=await ask('Add a variable','Name (a-z, 0-9 and _)','Add',step?'name':'','text','pattern="[a-z0-9_]+"');
  if(!name)return;
  if(draft.variables.some(v=>v.name===name))throw Error('Choose a different variable name.');
  const example=step?.action.text||'';
  draft.variables.push({name,label:name.replaceAll('_',' '),example,secret:false});
  if(step)step.action.text='{{'+name+'}}';
  editor();
}
actions.make=i=>addVar(draft.steps[i]);actions.addVar=()=>addVar();
actions.removeVar=i=>{
  const v=draft.variables[i];
  for(const s of draft.steps)if(s.action.type==='type')s.action.text=s.action.text.replaceAll('{{'+v.name+'}}',()=>v.example);
  draft.variables.splice(i,1);editor();
};

async function historyPage(){
  const runs=await api('runs');
  show('history',heading('History','Your last 50 runs.')+`<div class="stack">${runs.map(r=>`<details class="panel"><summary><span class="row"><strong class="grow">${esc(r.recipeName)}</strong><span class="mute">${new Date(r.startedAt).toLocaleString()}</span><span class="${r.status}">${esc(r.status)}</span></span><small>${esc(r.log.at(-1)||'No steps')}</small></summary><div class="rule log">${esc(r.log.join('\n'))}</div></details>`).join('')||'<div class="panel center"><h2>No runs yet</h2><p>Run a recipe to see the result here.</p></div>'}</div>`);
}
const providers={ollama:['Ollama local','http://localhost:11434/v1','qwen2.5vl'],studio:['LM Studio local','http://localhost:1234/v1',''],byok:['BYOK','https://api.openai.com/v1','']};
async function preferences(){
  const [s,setup]=await Promise.all([api('settings'),api('setup')]);
  selectedProvider=s.provider;
  show('settings',heading('Settings','Only the selected AI endpoint receives step images and actions.',btn('saveSettings','Save settings','primary','check'))+`<div class="stack"><section class="panel stack"><h2>AI provider</h2><div class="providers">${Object.entries(providers).map(([id,[name]])=>btn('provider',name,s.provider===id?'selected':'','',id)).join('')}</div>${input('Base URL','baseUrl',s.baseUrl,'url')}<div class="row"><div class="grow">${input('API key','apiKey',s.apiKey,'password')}</div>${btn('showKey','Show')}</div><small>The key stays on this Mac in settings.json in the data folder (file mode 0600).</small><div class="row"><div class="grow">${input('Vision model','model',s.model,'text','list="models"')}<datalist id="models"></datalist></div>${btn('models','Load models')}${btn('test','Test connection')}</div><div id="testResult" role="status"></div></section><section class="panel stack"><h2>Replay</h2>${slider(s.tolerance)}<small>A lower number requires a closer screen match.</small></section><section class="panel row spread"><div><h2>Data folder</h2><code class="mute">${esc(setup.home)}</code></div>${btn('folder','Open data folder')}</section></div>`);
}
function readSettings(){return {provider:selectedProvider,baseUrl:$('#baseUrl').value.trim(),apiKey:$('#apiKey').value,model:$('#model').value,tolerance:+$('#tolerance').value}}
actions.provider=id=>{
  if(id===selectedProvider)return;
  selectedProvider=id;
  document.querySelectorAll('.providers button').forEach(b=>b.classList.toggle('selected',b.dataset.id===id));
  $('#baseUrl').value=providers[id][1];$('#model').value=providers[id][2];$('#apiKey').value='';$('#models').innerHTML='';$('#testResult').textContent='';
};
actions.showKey=()=>{const k=$('#apiKey');k.type=k.type==='password'?'text':'password';$('[data-action=showKey]').textContent=k.type==='password'?'Show':'Hide'};
actions.saveSettings=async()=>{await api('settings',readSettings(),'PUT');message('Settings saved.')};
actions.models=async()=>{
  const list=await api('settings/models',readSettings());
  $('#models').innerHTML=list.map(m=>`<option value="${esc(m)}"></option>`).join('');
  if(list.length&&!list.includes($('#model').value))$('#model').value=list[0];
  $('#testResult').textContent=`${list.length} models found. Select a vision model.`;
};
actions.test=async()=>{const el=$('#testResult');el.textContent='Testing…';const r=await api('settings/test',readSettings());el.textContent=r.ok?'The model replied.':r.message;el.className=r.ok?'ok':'bad'};
actions.folder=()=>api('settings/folder',{});
