'use strict';
const sleep=ms=>new Promise(resolve=>setTimeout(resolve,ms));
const clock=n=>[Math.floor(n/60),n%60].map(x=>String(x).padStart(2,'0')).join(':');
let pendingRun=false, focusPausing=false, busyPoll=false;
document.querySelectorAll('header a').forEach(a=>a.addEventListener('click',e=>{
  if(state.mode!=='idle'||view==='countdown'){e.preventDefault();return}
  if(a.hash===location.hash){e.preventDefault();navigate().catch(error)}
}));
actions.record=async()=>{
  const name=await ask('Record a new task','Task name','Start countdown');if(!name)return;
  show('countdown',`<section class="panel center"><h2>${esc(name)}</h2><div class="countdown">3</div><p>Scribe will hide the browser. Pause before entering private information.</p>${btn('cancelCount','Cancel','plain')}</section>`);
  for(let n=3;n>0;n--){if(view!=='countdown')return;$('.countdown').textContent=n;await sleep(1000)}
  if(view!=='countdown')return;
  try{await api('record/start',{name,focus:true});window.blur();await pollState()}
  catch(err){await home();throw err}
};
actions.cancelCount=()=>home();
actions.pause=async()=>{
  const resume=state.paused;
  const r=await api('record/pause',{paused:!resume,focus:resume});
  state.paused=r.paused;updateBar(state);
  if(resume)window.blur();
  await pollState();
};
window.addEventListener('focus',async()=>{
  if(state.mode!=='recording'||state.paused||focusPausing)return;
  focusPausing=true;
  try{
    const r=await api('record/pause',{paused:true});
    state.paused=r.paused;updateBar(state);
    await pollState();
  }catch(e){error(e)}finally{focusPausing=false}
});
actions.finish=async()=>{await api('record/stop',{});await pollState()};
actions.cancelAnnotate=async()=>{await api('annotate/cancel',{});await pollState()};
function updateBar(s){
  const busy=s.mode!=='idle';$('header').classList.toggle('busy',busy);
  let html='<span class="badge"><i class="dot"></i>Idle</span>';
  if(s.mode==='recording')html=`<span class="badge ${s.paused?'paused':''}"><i class="dot record"></i>${s.paused?'Paused':'Recording'}</span> ${clock(s.seconds)} · ${s.count} steps ${btn('pause',s.paused?'Resume':'Pause')}${btn('finish','Stop','stop')}`;
  if(s.mode==='annotating')html='<span class="badge">Writing descriptions…</span>';
  if(s.mode==='running')html=`<span class="badge"><i class="dot"></i>Running</span><strong>${esc(s.name)}</strong> Step ${s.step} of ${s.total} ${btn('control','Stop','stop','','stop')}`;
  if(lastBar!==html){$('#bar').innerHTML=html;lastBar=html}
}
actions.run=async id=>{
  const [r,s]=await Promise.all([api('recipes/'+id),api('settings')]);draft=r;
  show('form',heading('Run recipe',r.name,btn('back','Recipes','plain','back'))+`<section class="narrow panel stack"><h2>${esc(r.name)}</h2><p>${r.steps.length} steps · ${esc(r.appHint||'Open the starting screen before you run.')}</p>${r.variables.map((v,i)=>input(v.label||v.name,'value'+i,v.secret?'':v.example,v.secret?'password':'text')).join('')}${slider(s.tolerance)}<p>The browser will hide. Press F12 to stop at any time.</p>${btn('startRun','Start run','primary','play')}</section>`);
};
actions.startRun=async()=>{
  const values=Object.fromEntries(draft.variables.map((v,i)=>[v.name,$('#value'+i).value]));
  for(const v of draft.variables)if(v.secret&&!values[v.name])throw Error(`Enter ${v.label||v.name}.`);
  pendingRun=true;
  try{
    const result=await api('run/start',{recipeId:draft.id,values,tolerance:+$('#tolerance').value,focus:true});
    activeRun=result.runId;window.blur();
  }finally{pendingRun=false}
  await pollState();
};
actions.control=async action=>{await api('run/control',{action,focus:action!=='stop'});await pollState()};
function renderRun(s){
  const done=s.mode==='idle';
  if(view!=='live')show('live',`<div class="stack"><div class="panel stack"><div class="row spread"><h2>${esc(s.name)}</h2><strong id="progress"></strong></div><progress></progress></div><div id="compare"></div><section class="panel stack"><h2>Run log</h2><div class="log"></div></section><div id="return"></div></div>`);
  $('#progress').textContent=done?s.status:`Step ${s.step} of ${s.total}`;
  $('#progress').className=done?s.status:'';
  $('progress').max=s.total||1;$('progress').value=s.step;
  const m=s.mismatch;
  if($('#compare').dataset.id!==(m?.stepId||'')){
    $('#compare').dataset.id=m?.stepId||'';
    $('#compare').innerHTML=m?`<section class="panel stack"><h2 class="warn">The screen looks different</h2><p>Check step ${s.step}. The run stops after two minutes without an answer.</p><div class="pair"><div>Expected<img class="thumb" alt="Expected screen" src="${esc(m.expectThumb)}"></div><div>Now<img class="thumb" alt="Current screen" src="${esc(m.nowThumb)}"></div></div><div class="row">${btn('control','Continue','primary','','continue')}${btn('control','Skip','','','skip')}${btn('control','Stop','stop','','stop')}</div></section>`:'';
  }
  const log=$('.log'),text=s.log.join('\n');if(log.textContent!==text){log.textContent=text;log.scrollTop=log.scrollHeight}
  if(done){$('#return').innerHTML=btn('back','Back to recipes','','back');activeRun=null;if(s.status==='failed')error(s.log.at(-1))}
}
async function pollState(){
  if(busyPoll)return;
  busyPoll=true;
  try{
    const s=await api('run/state');state=s;updateBar(s);
    if(s.error&&$('#error').textContent!==s.error)error(s.error);
    if(s.mode!=='idle'&&dialog.open)dialog.close();
    if(s.mode==='recording'){
      if(view!=='recording'||$('#recordStatus')?.dataset.paused!==String(s.paused))show('recording',`<section class="panel center"><h2>${esc(s.name)}</h2><p id="recordStatus" data-paused="${s.paused}">${s.paused?'Paused. Hide private information before you resume.':'Recording clicks, typing and screenshots. Pause before you enter private information.'}</p><div class="row"><kbd>⇧ ⌘ P</kbd> Pause / resume <kbd>F9</kbd> Stop recording</div></section>`);
    }else if(s.mode==='annotating'){
      if(view!=='annotating')show('annotating',`<section class="panel center"><h2>Writing step descriptions…</h2><p>The recipe is saved. If AI is slow or unavailable, cancel now and edit simple descriptions. F9 also cancels.</p><div class="row">${btn('cancelAnnotate','Cancel AI descriptions','plain')}</div></section>`);
    }else if(s.mode==='running'||(activeRun&&activeRun===s.runId&&s.status)){
      activeRun=s.runId;renderRun(s);
    }else if(s.draft&&shownDraft!==s.draft){
      shownDraft=s.draft;await actions.open(s.draft);message(s.message);
    }else if(!view||['recording','annotating'].includes(view))await navigate(false);
  }finally{busyPoll=false}
}
async function tick(){try{await pollState()}catch(e){error(e)}finally{setTimeout(tick,400)}}
tick();
