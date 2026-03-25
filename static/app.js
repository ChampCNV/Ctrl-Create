let state = { answers:{}, constraints:null, materials:[], selectedMat:null, matClass:null, specialtyPath:null };
let _fbRating = null;
let _fbResultSnapshot = null;

function toggleTheme() {
  const html = document.documentElement;
  const isDark = html.getAttribute('data-theme') === 'dark';
  const next = isDark ? 'light' : 'dark';
  html.setAttribute('data-theme', next);
  document.getElementById('toggle-label').textContent = isDark ? 'LIGHT' : 'DARK';
  document.querySelector('.toggle-icon').textContent   = isDark ? '☀️' : '🌙';
  try { localStorage.setItem('bidc-theme', next); } catch(e){}
}
(function(){
  try {
    const t = localStorage.getItem('bidc-theme');
    if (t && t !== 'dark') {
      document.documentElement.setAttribute('data-theme','light');
      document.getElementById('toggle-label').textContent = 'LIGHT';
      document.querySelector('.toggle-icon').textContent   = '☀️';
    }
  } catch(e){}
})();

/* ── Shared floating tooltip for pill descriptions ── */
const _tip = document.createElement('div');
_tip.className = 'pill-tip';
document.body.appendChild(_tip);
let _tipHide;

function _showTip(pill) {
  if (!pill.dataset.tooltip) return;
  clearTimeout(_tipHide);
  _tip.textContent = pill.dataset.tooltip;

  /* Reset position off-screen so we can measure cleanly */
  _tip.style.left = '-9999px';
  _tip.style.top  = '-9999px';
  _tip.classList.add('show');

  const tr = _tip.getBoundingClientRect();
  const pr = pill.getBoundingClientRect();
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const GAP = 10;

  /* Horizontal: centre on pill, clamp to viewport */
  let left = pr.left + pr.width / 2 - tr.width / 2;
  left = Math.max(8, Math.min(left, vw - tr.width - 8));

  /* Arrow points at pill centre */
  const arrowLeft = Math.max(12, Math.min(
    (pr.left + pr.width / 2) - left,
    tr.width - 12
  ));

  /* Vertical: prefer above, flip below if cramped */
  let top = pr.top - tr.height - GAP;
  if (top < 8) top = pr.bottom + GAP;

  _tip.style.left = left + 'px';
  _tip.style.top  = top  + 'px';
  _tip.style.setProperty('--tip-arrow', arrowLeft + 'px');
}

function _hideTip() {
  _tipHide = setTimeout(() => _tip.classList.remove('show'), 80);
}

function initPills() {
  document.querySelectorAll('.pill-group').forEach(group => {
    group.querySelectorAll('.pill').forEach(pill => {
      pill.addEventListener('click', () => {
        group.querySelectorAll('.pill').forEach(p => {
          p.classList.remove('selected');
          p.setAttribute('aria-pressed','false');
        });
        pill.classList.add('selected');
        pill.setAttribute('aria-pressed','true');
        _tip.classList.remove('show');
      });
      pill.addEventListener('keydown', e => {
        if (e.key==='Enter' || e.key===' ') { e.preventDefault(); pill.click(); }
      });
      if (pill.dataset.tooltip) {
        pill.addEventListener('mouseenter', () => _showTip(pill));
        pill.addEventListener('mouseleave',  _hideTip);
        pill.addEventListener('focus',       () => _showTip(pill));
        pill.addEventListener('blur',        _hideTip);
      }
    });
  });
}
function getPillVal(id) {
  const s = document.querySelector('#'+id+' .pill.selected');
  return s ? s.dataset.val : null;
}
function updateProgress(n) {
  for(let i=0;i<4;i++){
    const seg = document.getElementById('sp'+i);
    seg.className = 'sp-seg';
    if(i<n) seg.classList.add('done');
    if(i===n) seg.classList.add('active');
  }
}
function showStep(n) {
  document.querySelectorAll('.step-panel').forEach(s => s.classList.remove('active'));
  document.getElementById('step'+n).classList.add('active');
  document.getElementById('main-scroll').scrollTo({top:0,behavior:'smooth'});
  updateProgress(n);
  document.querySelectorAll('.nav-step').forEach((el,i) => {
    el.classList.remove('active','done','clickable');
    el.onclick=null; el.removeAttribute('tabindex'); el.removeAttribute('role'); el.removeAttribute('title');
    if(i<n){ el.classList.add('done','clickable'); el.setAttribute('role','button'); el.setAttribute('tabindex','0'); el.setAttribute('title','Go back'); el.onclick=()=>showStep(i); el.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();showStep(i);}}; }
    else if(i===n){ el.classList.add('active'); }
  });
}
function goBack(n){ showStep(n); }
function showError(id,msg){ const el=document.getElementById(id); el.textContent=msg; el.style.display='block'; }
function clearError(id){ document.getElementById(id).style.display='none'; }
function spin(id,on){ document.getElementById(id).classList.toggle('show',on); }
function countUp(el,target,dec,dur){
  dec=dec||1; dur=dur||900;
  const start=performance.now();
  const step=ts=>{ const t=Math.min((ts-start)/dur,1); const ease=t<.5?2*t*t:-1+(4-2*t)*t; el.textContent=(ease*target).toFixed(dec); if(t<1)requestAnimationFrame(step); };
  requestAnimationFrame(step);
}

function renderMaterialList(materials) {
  const list = document.getElementById('mat-list');
  list.innerHTML = '';
  materials.forEach((m, i) => {
    const card = document.createElement('div');
    card.className = 'mat-card';
    card.setAttribute('role','radio'); card.setAttribute('aria-checked','false');
    card.setAttribute('tabindex','0'); card.dataset.idx = i;
    card.innerHTML = `<div class="mat-rank" aria-hidden="true">0${i+1}</div><div class="mat-body"><div class="mat-name">${m.name}</div><div class="mat-stats"><span>⚡ ${m.yield_strength_MPa} MPa</span><span>⚖ ${m.density_g_cm3} g/cm³</span><span>💲 $${m.cost_usd_per_kg}/kg</span><span>🛡 Corrosion ${m.corrosion_rating}</span></div></div><div class="mat-badge">SCORE<span class="mat-badge-val">${m.predicted_score.toFixed(1)}</span></div><div class="mat-check" aria-hidden="true"><svg width="11" height="9" viewBox="0 0 12 10" fill="none"><path d="M1 5L4.5 8.5L11 1" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg></div>`;
    card.style.animationDelay = (i * 70) + 'ms';
    card.style.animation = 'fadeUp .4s ease both';
    card.addEventListener('click', () => selectMat(i));
    card.addEventListener('keydown', e => { if (e.key==='Enter'||e.key===' ') { e.preventDefault(); selectMat(i); } });
    list.appendChild(card);
  });
}

async function submitNeeds() {
  clearError('err0');
  const groups = { simple_machine_type:'pg-machine', load_type:'pg-load', environment:'pg-env', weight_sensitivity:'pg-weight', lifespan_cycles:'pg-life', cost_tier:'pg-cost', part_complexity:'pg-complexity' };
  const labels  = { simple_machine_type:"What does this part do?", load_type:"How is it loaded?", environment:"Where will it live?", weight_sensitivity:"Weight sensitivity", lifespan_cycles:"Expected service life", cost_tier:"Budget priority", part_complexity:"Part complexity" };
  const answers = {};
  for(const [key,gid] of Object.entries(groups)){ const v=getPillVal(gid); if(!v){showError('err0','Please answer: '+labels[key]);return;} answers[key]=v; }
  const budget = parseFloat(document.getElementById('q-budget').value);
  if(isNaN(budget)||budget<=0){showError('err0','Please enter a valid max material cost.');return;}
  answers.max_cost = budget;
  state.answers = answers;
  spin('spin0',true); document.getElementById('btn-needs').disabled=true;
  try {
    const res  = await fetch('/api/predict',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(answers)});
    const data = await res.json();
    if(data.error){showError('err0',data.error);return;}
    state.constraints=data.constraints; state.materials=data.materials;
    setTimeout(()=>countUp(document.getElementById('rc-strength'),data.constraints.target_strength,1),100);
    setTimeout(()=>countUp(document.getElementById('rc-density'),data.constraints.max_density,2,700),200);
    document.getElementById('rc-cost').textContent=data.constraints.max_cost.toFixed(2);
    renderMaterialList(data.materials);
    saveSession(1);
    showStep(1);
  } catch(e){showError('err0','Server error: '+e.message);}
  finally{spin('spin0',false);document.getElementById('btn-needs').disabled=false;}
}

function selectMat(idx){
  document.querySelectorAll('.mat-card').forEach(c=>{c.classList.remove('selected');c.setAttribute('aria-checked','false');});
  const card=document.querySelector('.mat-card[data-idx="'+idx+'"]');
  card.classList.add('selected'); card.setAttribute('aria-checked','true');
  state.selectedMat=state.materials[idx]; document.getElementById('btn-mat').disabled=false;
}
function confirmMaterial(){
  if(!state.selectedMat)return;
  state.matClass=state.selectedMat.mat_class||'metal_ferrous';
  document.getElementById('badge-mat-name').textContent=state.selectedMat.name;
  saveSession(2);
  showStep(2);
}
function selectSpecialty(path){
  state.specialtyPath=path; spin('spin2',true);
  fetch('/api/specialty',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({path})})
    .then(r=>r.json()).then(data=>{if(data.error){showError('err2',data.error);return;}renderSpecialtyResult(data);saveSession(3,data,null);showStep(3);})
    .catch(e=>showError('err2','Server error: '+e.message)).finally(()=>spin('spin2',false));
}

async function submitPartDetails(){
  clearError('err2');
  state.specialtyPath=null;
  document.querySelectorAll('.diag-panel').forEach(el=>el.remove());
  const purpose=getPillVal('pg-purpose'), priority=getPillVal('pg-priority'), stage=getPillVal('pg-stage');
  const shape=getPillVal('pg-shape'), tolerance=getPillVal('pg-tolerance'), joining=getPillVal('pg-joining');
  if(!purpose){showError('err2','Please select the primary purpose.');return;}
  if(!priority){showError('err2','Please select what matters most.');return;}
  if(!stage){showError('err2','Please select the project stage.');return;}
  if(!shape){showError('err2','Please select the part shape.');return;}
  if(!tolerance){showError('err2','Please select the required tolerance.');return;}
  if(!joining){showError('err2','Please select how this part will be attached.');return;}
  const dimL=parseFloat(document.getElementById('pd-length').value);
  const dimW=parseFloat(document.getElementById('pd-width').value);
  const dimH=parseFloat(document.getElementById('pd-height').value);
  const qty=parseInt(document.getElementById('pd-qty').value,10);
  if([dimL,dimW,dimH].some(v=>isNaN(v)||v<=0)){showError('err2','Please enter valid dimensions > 0 mm.');return;}
  if(isNaN(qty)||qty<1){showError('err2','Quantity must be at least 1.');return;}
  const payload={material:state.selectedMat,material_class:state.matClass,purpose,priority,stage,shape,dim_x:dimL,dim_y:dimW,dim_z:dimH,quantity:qty,tolerance,needs_joining:(joining==='welded')};
  spin('spin2',true);
  try {
    const res=await fetch('/api/machine-match',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
    const data=await res.json();
    if(data.error){showError('err2',data.error);return;}
    if(data.no_match){renderNoMatch(data);return;}
    renderResults(data,payload);
    saveSession(3,data,payload);
    showStep(3);
  } catch(e){showError('err2','Server error: '+e.message);}
  finally{spin('spin2',false);}
}

function renderNoMatch(data){
  document.querySelectorAll('.diag-panel').forEach(el=>el.remove());
  document.getElementById('err2').style.display='none';
  const allSugs=data.suggestions||[];
  const contactNote=allSugs.length?allSugs[allSugs.length-1]:'';
  const actionSugs=allSugs.length>1?allSugs.slice(0,-1):allSugs;
  const reasonsHtml=(data.reasons||[]).map(r=>`<li><span class="diag-icon">✕</span>${r}</li>`).join('');
  const suggestionsHtml=actionSugs.map(s=>`<li><span class="diag-icon">→</span>${s}</li>`).join('');
  let fixCardsHtml='';
  if(data.fixes&&data.fixes.length){
    const cards=data.fixes.map(fix=>{
      if(fix.type==='dimension')return`<div class="fix-card"><div class="fix-card-head">📏 Fix ${fix.axis} dimension</div><div class="fix-card-body">Current: <span class="fix-val fix-over">${fix.current_mm} mm</span><span class="fix-arrow">→</span>Max allowed: <span class="fix-val fix-max">${fix.max_mm} mm</span> &nbsp;(reduce by <strong>${fix.reduce_by} mm</strong>)<br><span style="font-size:12px;color:var(--muted)">Largest machine: ${fix.machine} · ${fix.lab} Lab</span></div></div>`;
      if(fix.type==='tolerance')return`<div class="fix-card"><div class="fix-card-head">📐 Relax Tolerance</div><div class="fix-card-body">Change from <span class="fix-val fix-over">${fix.current_label}</span><span class="fix-arrow">→</span><span class="fix-val fix-max">${fix.relax_label}</span> to unlock machines that fit your part.</div></div>`;
      if(fix.type==='operation'){const avail=(fix.available||[]).map(a=>a.label).join(', ');return`<div class="fix-card"><div class="fix-card-head">🔄 Change Manufacturing Process</div><div class="fix-card-body"><span class="fix-val fix-over">${fix.current_label}</span> is not available for this material at BIDC.<br><span style="font-size:12px">BIDC can do: <span class="fix-val">${avail||'see lab for options'}</span></span></div></div>`;}
      return '';
    }).join('');
    if(cards.trim())fixCardsHtml=`<div class="diag-section"><div class="diag-section-title diag-gold">Exact changes to unlock a match</div><div class="fix-cards">${cards}</div></div>`;
  }
  const panel=document.createElement('div'); panel.className='diag-panel';
  panel.innerHTML=`<div class="diag-headline"><span class="diag-x">✕</span><span>${data.headline}</span></div>${reasonsHtml?`<div class="diag-section"><div class="diag-section-title diag-red">Why it failed</div><ul class="diag-list diag-red">${reasonsHtml}</ul></div>`:''}${fixCardsHtml}${suggestionsHtml?`<div class="diag-section"><div class="diag-section-title diag-gold">Additional suggestions</div><ul class="diag-list diag-gold">${suggestionsHtml}</ul></div>`:''}<div class="diag-section diag-lab-section"><div class="diag-section-title diag-gold">Talk to a peer mentor</div><a class="diag-contact" href="${data.contact_url}" target="_blank" rel="noopener">🏛 ${data.contact_lab} — Visit &amp; Book a Session ↗</a>${contactNote?`<p class="diag-contact-note">${contactNote}</p>`:''}</div>`;
  const actions=document.querySelector('#step2 .actions');
  if(actions) actions.parentNode.insertBefore(panel,actions.nextSibling);
  else        document.getElementById('err2').parentNode.appendChild(panel);
  setTimeout(()=>panel.scrollIntoView({behavior:'smooth',block:'start'}),80);
}

function renderSpecialtyResult(data){
  document.getElementById('normal-result').style.display='none';
  document.getElementById('specialty-result').style.display='block';
  document.getElementById('sp-icon').textContent=data.icon;
  document.getElementById('sp-tag').textContent=data.lab;
  document.getElementById('sp-name').textContent=data.name;
  document.getElementById('sp-desc').textContent=data.description;
  document.getElementById('sp-tip').textContent=data.tip;
  const urlEl=document.getElementById('sp-url'); urlEl.href=data.lab_url; urlEl.textContent='Contact / Visit Lab ↗';
  const list=document.getElementById('sp-equip'); list.innerHTML='';
  (data.equipment||[]).forEach(item=>{const li=document.createElement('li');li.textContent=item;list.appendChild(li);});
}

function renderResults(data,payload){
  /* #2 — reset and show feedback widget */
  _fbRating = null; _fbResultSnapshot = data;
  const _fb = document.getElementById('feedback-block');
  if (_fb) {
    _fb.style.display = 'block';
    document.getElementById('feedback-btns').style.display = 'flex';
    document.getElementById('fb-note-wrap').classList.remove('show');
    document.getElementById('fb-thanks').classList.remove('show');
    document.getElementById('fb-yes').classList.remove('active');
    document.getElementById('fb-no').classList.remove('active');
  }
  document.getElementById('normal-result').style.display='block';
  document.getElementById('specialty-result').style.display='none';
  const badge=document.getElementById('inferred-op-badge');
  if(data.inferred_operation){
    document.getElementById('inferred-op-label').textContent=data.inferred_operation.replace(/_/g,' ').replace(/\b\w/g,c=>c.toUpperCase());
    document.getElementById('inferred-op-conf').textContent=(data.inferred_confidence*100).toFixed(0)+'%';
    badge.style.display='inline-flex';
  } else{badge.style.display='none';}
  const top=data.top_machine;
  document.getElementById('mh-icon').textContent=top.lab_icon;
  document.getElementById('mh-lab').textContent=top.lab+' Lab';
  document.getElementById('mh-name').textContent=top.full_name;
  document.getElementById('mh-process').textContent=top.process;
  document.getElementById('mh-desc').textContent=top.process_desc;
  document.getElementById('mh-equip').textContent=top.equipment_detail;
  document.getElementById('mh-matnote').textContent=top.material_note;
  document.getElementById('mh-tip').textContent=top.tip;
  const urlEl=document.getElementById('mh-url'); urlEl.href=top.lab_url; urlEl.textContent='Visit '+top.lab+' Lab ↗';
  urlEl.onclick = () => {
    fetch('/api/log-booking', {method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({ machine_id: top.id, machine_name: top.full_name,
        lab: top.lab, material_class: state.matClass || payload.material_class,
        operation: data.inferred_operation, shape: payload.shape })
    }).catch(()=>{});
  };
  const chips=document.getElementById('reason-chips'); chips.innerHTML='';
  (data.top_reasons||[]).forEach(r=>{const chip=document.createElement('span');chip.className='reason-chip';chip.textContent='✓ '+r;chips.appendChild(chip);});
  const chart=document.getElementById('bar-chart'); chart.innerHTML='';
  (data.all_matches||[]).forEach((m,i)=>{
    const row=document.createElement('div');row.className='bar-row';
    row.innerHTML=`<div class="bar-name">${m.name}</div><div class="bar-track"><div class="bar-fill${i===0?' winner':''}" data-pct="${m.score}" style="width:0%"></div></div><div class="bar-pct">${m.score}%</div>`;
    chart.appendChild(row);
  });
  setTimeout(()=>{chart.querySelectorAll('.bar-fill').forEach(b=>{b.style.width=b.dataset.pct+'%';});},80);
  const altGrid=document.getElementById('alt-grid'); altGrid.innerHTML='';
  const alts=(data.all_matches||[]).slice(1,5);
  if(!alts.length){altGrid.innerHTML='<p style="color:var(--muted);font-size:13px">No other compatible machines for these constraints.</p>';}
  else{alts.forEach(m=>{const card=document.createElement('div');card.className='alt-card';card.innerHTML=`<div class="alt-card-icon">${m.lab_icon}</div><div class="alt-card-body"><div class="alt-card-name">${m.name}</div><div class="alt-card-lab">${m.lab} Lab</div><div class="alt-card-process">${m.process}</div></div><div class="alt-score">${m.score}<span>% match</span></div><a class="alt-visit" href="${m.lab_url}" target="_blank" rel="noopener noreferrer">Visit Lab ↗</a>`;altGrid.appendChild(card);});}
  const mat=state.selectedMat||{};
  const costPanel=document.getElementById('cost-panel');
  if(data.cost){
    const c=data.cost;
    costPanel.innerHTML=`<div class="cost-row"><span class="cost-row-label">Selected Material</span><span class="cost-row-val">${mat.name||'—'}</span></div><div class="cost-row"><span class="cost-row-label">Recommended Machine</span><span class="cost-row-val">${top.name}</span></div><div class="cost-row"><span class="cost-row-label">Recommended Lab</span><span class="cost-row-val">${top.lab} Lab</span></div><div class="cost-row"><span class="cost-row-label">Quantity</span><span class="cost-row-val">${payload.quantity}</span></div><div class="cost-row"><span class="cost-row-label">Part Mass (est.)</span><span class="cost-row-val">${c.mass_kg.toFixed(4)} kg</span></div><div class="cost-row"><span class="cost-row-label">Material Cost / Part</span><span class="cost-row-val">$${c.material_cost_per_part.toFixed(2)}</span></div><div class="cost-row total"><span class="cost-row-label">Estimated Material Cost</span><span class="cost-row-val">$${c.total_material_cost.toFixed(2)}</span></div>`;
  } else{costPanel.innerHTML='<div class="cost-row"><span class="cost-row-label" style="color:var(--muted)">Select a material to see cost estimate.</span></div>';}
}

function restart(){
  clearSession();
  state={answers:{},constraints:null,materials:[],selectedMat:null,matClass:null,specialtyPath:null};
  _fbRating=null; _fbResultSnapshot=null;
  const _fb=document.getElementById('feedback-block'); if(_fb) _fb.style.display='none';
  document.querySelectorAll('.pill').forEach(p=>{p.classList.remove('selected');p.setAttribute('aria-pressed','false');});
  document.getElementById('btn-mat').disabled=true;
  document.getElementById('normal-result').style.display='block';
  document.getElementById('specialty-result').style.display='none';
  showStep(0);
}
initPills();
/* ════════════════════════════════════════════════════════════
   #7  Session persistence via sessionStorage
   ════════════════════════════════════════════════════════════ */
const _SESSION_KEY = 'bidc_ctrl_session';

function saveSession(step, resultData, resultPayload) {
  try {
    const session = {
      step,
      state:         JSON.parse(JSON.stringify(state)),
      lastResult:    resultData    || null,
      lastPayload:   resultPayload || null,
      savedAt:       Date.now()
    };
    sessionStorage.setItem(_SESSION_KEY, JSON.stringify(session));
  } catch(e) {}
}

function clearSession() {
  try { sessionStorage.removeItem(_SESSION_KEY); } catch(e) {}
}

function checkResume() {
  try {
    const raw = sessionStorage.getItem(_SESSION_KEY);
    if (!raw) return;
    const session = JSON.parse(raw);
    if (!session || session.step < 1) return;
    window._savedSession = session;
    document.getElementById('resume-banner').style.display = 'flex';
  } catch(e) {}
}

function dismissResume() {
  clearSession();
  document.getElementById('resume-banner').style.display = 'none';
}

function resumeSession() {
  const session = window._savedSession;
  if (!session) return;
  document.getElementById('resume-banner').style.display = 'none';

  // Restore state object
  state = session.state;

  if (session.step >= 1 && state.constraints && state.materials.length) {
    // Restore ML readouts
    const c = state.constraints;
    document.getElementById('rc-strength').textContent = c.target_strength.toFixed(1);
    document.getElementById('rc-density').textContent  = c.max_density.toFixed(2);
    document.getElementById('rc-cost').textContent     = c.max_cost.toFixed(2);
    // Re-render material cards
    renderMaterialList(state.materials);
    // Re-apply selection if one was made
    if (state.selectedMat) {
      const idx = state.materials.findIndex(m => m.name === state.selectedMat.name);
      if (idx >= 0) selectMat(idx);
    }
  }

  if (session.step >= 2 && state.selectedMat) {
    document.getElementById('badge-mat-name').textContent = state.selectedMat.name;
  }

  if (session.step === 3 && session.lastResult) {
    if (state.specialtyPath) {
      renderSpecialtyResult(session.lastResult);
    } else if (session.lastPayload) {
      renderResults(session.lastResult, session.lastPayload);
    }
  }

  showStep(session.step);
}

// Run resume check on load
checkResume();


/* ════════════════════════════════════════════════════════════
   #2  Feedback widget
   ════════════════════════════════════════════════════════════ */
function submitFeedback(rating) {
  _fbRating = rating;
  document.getElementById('fb-yes').classList.toggle('active', rating === 'positive');
  document.getElementById('fb-no').classList.toggle('active',  rating === 'negative');
  document.getElementById('fb-note-wrap').classList.add('show');
}

function sendFeedback() {
  if (!_fbRating) return;
  const note = (document.getElementById('fb-note').value || '').trim();
  fetch('/api/feedback', {
    method:  'POST',
    headers: { 'Content-Type': 'application/json' },
    body:    JSON.stringify({
      rating:        _fbRating,
      note:          note,
      material_name: state.selectedMat ? state.selectedMat.name : '',
      machine_name:  _fbResultSnapshot ? (_fbResultSnapshot.top_machine?.full_name || '') : '',
      operation:     _fbResultSnapshot ? (_fbResultSnapshot.inferred_operation || '') : '',
    })
  }).catch(() => {});

  document.getElementById('fb-note-wrap').classList.remove('show');
  document.getElementById('feedback-btns').style.display = 'none';
  document.getElementById('fb-thanks').classList.add('show');
}
