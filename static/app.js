'use strict';
const $ = s => document.querySelector(s);
const page = $('#page'), dialog = $('dialog');
const esc = v => String(v ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const paths = {
  home:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
  history:'M3 5v5h5 M3 10a9 9 0 1 1 2 8 M12 7v5l3 2',
  settings:'M4 6h6m4 0h6M4 18h10m4 0h2M4 12h2m4 0h10M10 4v4m6 8v4M8 10v4',
  record:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M16 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0',
  play:'M6 3l14 9-14 9z', trash:'M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7',
  keys:'M2 5h20v14H2z M6 9h.1m4 0h.1m4 0h.1m4 0h.1M6 12h.1m4 0h.1m4 0h.1m4 0h.1M9 16h6',
  setup:'M12 2l9 4v6q-1 7-9 10Q3 19 3 12V6z M8 12l3 3 5-6',
  check:'M4 12l5 5L20 6', cross:'M6 6l12 12M6 18L18 6',
  refresh:'M20 5v5h-5 M20 10a8 8 0 1 0 0 5',
  file:'M5 2h10l5 5v15H5z M14 2v6h6M9 12h7M9 16h5',
  up:'M12 20V4m-7 7 7-7 7 7',down:'M12 4v16m-7-7 7 7 7-7',back:'M20 12H4m7-7-7 7 7 7',plus:'M12 4v16M4 12h16'
};
const icon = (name,size=19) => `<svg width="${size}" height="${size}" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[name]}"/></svg>`;
function btn(action,label,cls='',symbol='',id='') {
  const hide=cls.includes('icon');
  return `<button type="button" class="${cls}" data-action="${action}" data-id="${esc(id)}" ${hide?`aria-label="${esc(label)}" title="${esc(label)}"`:''}>${symbol?icon(symbol):''}${hide?'':esc(label)}</button>`;
}
const heading=(title,sub,actions='')=>`<div class="row spread heading"><div><h1>${esc(title)}</h1><p>${esc(sub)}</p></div><div class="row">${actions}</div></div>`;
const input=(label,id,value='',type='text',attrs='')=>`<label>${esc(label)}<input id="${id}" value="${esc(value)}" type="${type}" autocomplete="off" ${attrs}></label>`;
const slider=v=>`<label>Image tolerance: <output id="level">${v}</output><input id="tolerance" type="range" min="0" max="24" value="${v}"></label>`;
const message=text=>$('#message').textContent=text||'';
const error=text=>$('#error').textContent=text?.message||text||'';
async function api(path,body,method=body===undefined?'GET':'POST') {
  const response=await fetch('/api/'+path,{method,headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  const data=await response.json();
  if(!response.ok) throw Error(typeof data.detail==='string'?data.detail:'Check the fields and try again.');
  return data;
}
let state={mode:'idle'}, view='', draft, settings, activeRun, lastBar='', shownDraft, selectedProvider;
const actions={};
const tabs={home:'Recipes',history:'History',settings:'Settings'};
$('nav').innerHTML=Object.entries(tabs).map(([id,label])=>`<a href="#${id}">${icon(id)}${label}</a>`).join('');
function show(name,html){
  view=name;
  document.querySelectorAll('nav a').forEach(a=>a.classList.toggle('active',a.hash==='#'+(tabs[name]?name:'home')));
  page.innerHTML=html;
  window.scrollTo(0,0);
}
async function navigate(clear=true){
  if(state.mode!=='idle')return;
  if(clear){message('');error('')}
  switch(location.hash){case '#settings':return preferences();case '#history':return historyPage();default:return home()}
}
function back(){if(location.hash==='#home')return navigate(); location.hash='home'}
actions.back=back;
window.addEventListener('hashchange',()=>navigate().catch(error));
document.addEventListener('click',async e=>{
  const b=e.target.closest('[data-action]');if(!b)return;
  b.disabled=true;error('');message('');
  try{await actions[b.dataset.action](b.dataset.id)}catch(err){error(err)}finally{b.disabled=false}
});
document.addEventListener('input',e=>{
  if(e.target.id==='tolerance')$('#level').value=e.target.value;
  if(view==='editor')updateField(e.target);
});
function ask(title,label,ok,initial='',type='text',attrs=''){
  $('#fields').innerHTML=`<h2>${esc(title)}</h2>${input(label,'answer',initial,type,'required '+attrs)}`;
  $('#confirm').textContent=ok;
  return new Promise(resolve=>{
    dialog.onclose=()=>resolve(null);
    $('#cancel').onclick=()=>dialog.close();
    $('#form').onsubmit=e=>{e.preventDefault();const val=$('#answer').value.trim();if(val){resolve(val);dialog.close()}};
    dialog.showModal();$('#answer').focus();
  });
}
function emptyArt(){return `<svg class="illustration" viewBox="0 0 300 170" aria-hidden="true">
<defs><pattern id="dots" width="15" height="15" patternUnits="userSpaceOnUse"><circle cx="7" cy="7" r="1" fill="#425074"/></pattern><radialGradient id="fade"><stop offset=".42" stop-color="white"/><stop offset="1" stop-color="black"/></radialGradient><mask id="mask"><rect width="300" height="170" fill="url(#fade)"/></mask></defs>
<rect width="300" height="170" fill="url(#dots)" mask="url(#mask)"/>
<g stroke-width="1.6"><rect x="83" y="37" width="126" height="88" rx="11" fill="#202943" stroke="#405080" transform="rotate(-11 146 81)"/><rect x="96" y="44" width="126" height="88" rx="11" fill="#273457" stroke="#6e8bff"/>
<path d="M96 65H222" stroke="#5066a3"/><path d="M109 54h1m7 0h1m7 0h1" stroke="#90a8ff" stroke-width="4" stroke-linecap="round"/>
<rect x="111" y="80" width="24" height="24" rx="6" fill="#6E8BFF"/><path d="M120 86l9 6-9 6z" fill="#151e34"/><path d="M148 85h51m-51 13h31m-65 18h63" stroke-width="5" stroke-linecap="round" stroke="#657cb9"/>
<path d="M190 101l42 19-17 5-6 17z" fill="#90a8ff" stroke="#dfe6ff" stroke-linejoin="round"/><path d="M59 80h12m-6-6v12m167-54h10m-5-5v10" stroke="#839cff" stroke-linecap="round"/></g></svg>`}
async function home(){
  const recipes=await api('recipes');
  const cards=recipes.map(r=>`<article class="panel card"><div class="row"><div class="stamp">${icon('file',24)}</div><div class="grow"><h2>${esc(r.name)}</h2><p>${r.stepCount} steps · ${esc(r.appHint||'No app hint')} · <span class="${r.lastRun||'mute'}">${r.lastRun?'Last run: '+esc(r.lastRun):'Not run yet'}</span></p></div></div><div class="row rule">${btn('open','Open','','',r.id)}${btn('run','Run','primary','play',r.id)}<div class="grow"></div>${btn('delete','Delete','plain danger','trash',r.id)}</div></article>`).join('');
  show('home',heading('Recipes','Record a task once, then run it again with new values.',btn('record','Record a new task','primary','record'))+`<div class="layout"><section class="stack">${cards||`<div class="panel empty">${emptyArt()}<h2>No recipes yet</h2><p>Record your clicks and typing. Scribe will turn them into steps you can review and replay.</p></div>`}</section><aside class="stack"><section class="panel setup"><div class="row spread"><h2 class="row">${icon('setup',21)} Setup</h2>${btn('refresh','Check permissions','plain icon','refresh')}</div><div id="permissions"><p>Checking permissions…</p></div></section><section class="panel"><h2 class="row">${icon('keys',22)} Shortcuts</h2>${[['Start / stop recording','F9'],['Pause / resume','⇧ ⌘ P'],['Stop a run','F12']].map(([label,key])=>`<div class="row spread shortcut">${label}<span>${key.split(' ').map(k=>`<kbd>${k}</kbd>`).join(' ')}</span></div>`).join('')}</section></aside></div>`);
  await actions.refresh();
}
actions.refresh=async()=>{
  const setup=await api('setup');if(!$('#permissions'))return;
  $('#permissions').innerHTML=[['access','Accessibility'],['screen','Screen Recording']].map(([k,label])=>`<div class="rule"><h3 class="row"><span class="${setup[k]?'ok':'bad'}">${icon(setup[k]?'check':'cross')}</span>${label}</h3><small>System Settings &gt; Privacy &amp; Security &gt; ${label}</small></div>`).join('');
  if(setup.notes)error(setup.notes);
};
actions.delete=async id=>{if(confirm('Delete this recipe and all its screenshots?')){await api('recipes/'+id,undefined,'DELETE');await home()}};
