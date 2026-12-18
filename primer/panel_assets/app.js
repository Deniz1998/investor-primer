'use strict';
const $ = id => document.getElementById(id);
const E = value => String(value ?? '').replace(/[&<>"']/g, x => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[x]));
let token = new URLSearchParams(location.hash.slice(1)).get('token') || sessionStorage.getItem('panel-token') || '';
if (token) sessionStorage.setItem('panel-token', token);
history.replaceState(null, '', location.pathname);
let state, tab = 'overview', packet, packetKind = 'trust', caseIndex = 0, lastJobs = '', pollBusy = false;
const names = {overview:'Overview',research:'Research',sources:'Sources',evidence:'Evidence ledger',decisions:'Decisions',runs:'Runs & costs',evaluation:'Your evaluation',operations:'Cloud & operations'};
const company = () => $('company').value.trim() || 'Microsoft';
const money = n => '$' + Number(n || 0).toFixed(2);
const link = (url,label) => /^https?:\/\//.test(url || '') ? `<a href="${E(url)}" target="_blank" rel="noopener noreferrer">${E(label || url)} ↗</a>` : E(label || url);
const badge = text => `<span class="tag ${['failed','quarantined','disabled','degraded','unavailable'].includes(text)?'bad':['passed','succeeded','available','success'].includes(text)?'good':''}">${E(text)}</span>`;
const list = values => '<ul>' + (values || []).map(v=>`<li>${E(v)}</li>`).join('') + '</ul>';
const json = value => `<pre>${E(JSON.stringify(value,null,2))}</pre>`;
const button = (action,label,primary=false) => `<button data-action="${E(action)}" ${primary?'class="primary"':''}>${E(label)}</button>`;
function message(text,error=false) { $('notice').innerHTML = text ? `<div class="notice ${error?'error':''}">${E(text)}</div>` : ''; }
async function api(path, body) {
  const response = await fetch(path,{method:body?'POST':'GET',headers:{'X-Panel-Token':token,...(body?{'Content-Type':'application/json'}:{})},body:body?JSON.stringify(body):undefined});
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || 'Request failed');
  return result;
}
async function load() {
  try {
    state = await api('/api/state?company='+encodeURIComponent(company()));
    $('companies').innerHTML = state.companies.map(c=>`<option value="${E(c)}">`).join('');
    $('snapshot').innerHTML = `Snapshot: ${E(state.snapshot.origin)} · synchronized ${E(state.snapshot.synced_at)} · live cloud status checked ${E(state.cloud.checked_at || 'not yet')} ${button('sync','Sync cloud state')}`;
    active(); render();
  } catch (error) { message(error.message,true); $('content').innerHTML='<div class="empty">Open the session URL from the launch command. No credentials or data are exposed without it.</div>'; }
}
function active() {
  const job = (state.jobs || []).find(j=>j.status==='running');
  $('active').classList.toggle('hidden',!job);
  if (job) $('active').innerHTML=`<div class="row between"><strong><span class="dot"></span>${E(job.action)} · ${E(job.company)}</strong>${job.run_url?link(job.run_url,'Open cloud run'):''}</div><div>${E(job.message)}</div><small>Started ${E(job.started_at)}. Closing this panel does not cancel dispatched cloud work.</small>${job.steps?'<div class="steps">'+job.steps.map(s=>`<span>${E(s.name)} · ${E(s.conclusion || s.status)}</span>`).join('')+'</div>':''}`;
  document.querySelectorAll('[data-action]').forEach(b=>b.disabled=!!job);
}
function refs(ids) { return (ids||[]).map(i=>`<button class="ref" data-claim="${i}">[${i}]</button>`).join(' '); }
function overview() {
  const p=state.primer, latest=state.runs[0];
  let html=`<div class="stats"><div class="stat"><strong>${state.sources.length}</strong><small>discovered sources</small></div><div class="stat"><strong>${state.claims.length}</strong><small>versioned claims</small></div><div class="stat"><strong>${state.versions.length}</strong><small>retained publications (up to 20 shown)</small></div><div class="stat"><strong>${money(state.budget.accounted_usd)}</strong><small>estimated + unresolved reservations</small></div></div>`;
  if (latest) html+=`<div class="row">Latest research ${badge(latest.status)} <small>${E(latest.started_at)}</small></div>`;
  if (!p) return html+`<div class="empty">No accepted primer for ${E(company())}. Open Research to start from the company name.</div>`;
  const cited=new Set([...p.overview_claims,...p.sections.flatMap(s=>[...s.supporting,...s.opposing])]);
  if(state.claims.some(c=>c.state==='quarantined'&&cited.has(c.id))) html+='<div class="notice error">This publication cites evidence quarantined by a later audit. Rebuild before relying on it.</div>';
  html+=`<article class="card"><div class="eyebrow">Investor overview</div><h2>${E(p.company)}</h2><small>Published ${E(p.created_at)} · ${p.demo?'SYNTHETIC DEMO':'real-source research'}</small><p class="lead">${E(p.overview)}</p>${refs(p.overview_claims)}</article>`;
  html+=p.sections.map(s=>`<article class="card"><h3>${E(s.heading)}</h3><p>${E(s.assessment)}</p><div class="grid"><div><strong>Supporting evidence</strong><p>${refs(s.supporting)}</p></div><div><strong>Opposing evidence</strong><p>${s.opposing.length?refs(s.opposing):'No direct counterevidence included; this is a coverage gap.'}</p></div></div><details><summary>Unknowns & watch items</summary><div class="grid"><div>${list(s.unknowns)}</div><div>${list(s.watch)}</div></div></details></article>`).join('');
  html+=`<article class="card"><h3>Coverage gaps</h3>${list(p.coverage_gaps)}</article><article class="card"><h3>What changed</h3>${(p.changes?.new_claims||[]).slice(0,12).map(c=>`<p>${E(c.statement)} ${refs([c.id])}<br><small>Why it matters: ${E(c.why_it_matters)}</small></p>`).join('')||'<p>No new claims in this publication.</p>'}<details><summary>Full change record</summary>${json(p.changes)}</details></article>`;
  return html;
}
function research() { return `<div class="card"><div class="eyebrow">One authoritative pipeline</div><h2>Research ${E(company())}</h2><p>All paid actions are dispatched to the private GitHub workflow. State is restored before research and synchronized here afterward. No second local spending ledger is created.</p><div class="row">${button('refresh','Discover & refresh',true)}${button('rebuild','Rebuild from saved evidence')}${button('sync','Sync latest cloud state')}</div><p class="muted">A new company starts from its name. Existing companies refresh sources and discover alternatives. Jobs can take several minutes; follow progress above or open the cloud run.</p></div><div class="grid"><article class="card"><h3>Publication gates remain active</h3><p>Exact passages, numeric support, company-scoped references, semantic quarantine and model review. A rejected draft does not replace the last accepted report.</p></article><article class="card"><h3>Before spending</h3><p>Current snapshot accounts for <strong>${money(state.budget.accounted_usd)}</strong>, including <strong>${money(state.budget.unresolved_reserved_usd)}</strong> in unresolved reservations. Cloud checks the authoritative ledger before each request.</p><p class="muted">Provider billing remains authoritative. Current run costs appear after state synchronization.</p></article></div>`; }
function sources() { return `<div class="toolbar"><input id="source-search" placeholder="Filter URL, title, health or discovery…" aria-label="Filter sources"><span>${state.sources.length} discovered URLs; not all are vetted</span></div><div id="source-table"></div>`; }
function sourceTable(query='') {
  const clean=value=>String(value||'').split('?')[0];
  const rows=state.sources.filter(s=>[s.id,clean(s.url),clean(s.title),s.health.state,s.health.reason].join(' ').toLowerCase().includes(query.toLowerCase()));
  $('source-table').innerHTML=`<div class="scroll"><table><thead><tr><th>Source</th><th>Health</th><th>Checked / changed</th><th>Control</th></tr></thead><tbody>${rows.map(s=>`<tr><td class="url">${link(s.url,s.title)}<br><small>ID ${s.id}</small><details><summary>Discovery & health rationale</summary><p>${E(s.discovery)}</p><p>${E(s.health.reason)}</p>${s.error?`<p>${E(s.error)}</p>`:''}</details></td><td>${badge(s.health.state)}</td><td>${E(s.checked_at||'Not fetched')}<br><small>Changed: ${E(s.changed_at||'Unknown')}</small></td><td><button data-source="${s.id}" data-source-action="${s.disabled?'source-enable':'source-disable'}">${s.disabled?'Enable':'Disable'}</button></td></tr>`).join('')}</tbody></table></div>`;
}
function evidence() { return `<div class="toolbar"><input id="evidence-search" placeholder="Search claim, metric, passage or URL…" aria-label="Search evidence"><select id="evidence-state" aria-label="Filter evidence state"><option value="">All versions / states</option>available</option><option>unavailable</option><option>stale</option><option>superseded</option><option>quarantined</option></select></div><div id="evidence-list"></div>`; }
function evidenceList(query='',filter='',focus) {
  const claims=state.claims.filter(c=>(!filter||c.state===filter)&&JSON.stringify(c).toLowerCase().includes(query.toLowerCase()));
  $('evidence-list').innerHTML=claims.slice().reverse().map(c=>`<details class="card" id="claim-${c.id}" ${focus===c.id?'open':''}><summary>[${c.id}] ${E(c.statement)}</summary><p>${badge(c.kind)}${badge(c.trust_tier)}${badge(c.state)}${badge(c.included_by_rule?'relevant':'excluded by rule')}</p><blockquote>${E(c.quote)}</blockquote><p>${link(c.url,c.title)}</p><div class="grid"><div><strong>Trust rationale</strong><p>${E(c.trust_reason)}</p><strong>Incentives</strong><p>${E(c.incentives)}</p></div><div><strong>Investor relevance</strong><p>${E(c.relevance_reason)}</p><small>Metric: ${E(c.metric)} · Value: ${E(c.value||'qualitative')} · Unit: ${E(c.unit||'unknown')}<br>Period: ${E(c.period||'unknown')} · Scope: ${E(c.scope||'unknown')}<br>Published: ${E(c.published_at||'unknown')}<br>Retrieved: ${E(c.fetched_at)} · Checked: ${E(c.checked_at)}</small></div></div>${c.semantic_review?`<details><summary>Semantic review record</summary>${json(c.semantic_review)}</details>`:''}</details>`).join('')||'<p class="empty">No matching evidence.</p>';
}
function decisions() { return `<div class="grid"><article class="card"><h3>Which sources to trust</h3><p>Direct primary facts → primary evidence. Direct expert facts → expert evidence. Opinion remains interpretation. Everything else needs corroboration.</p><p class="muted">Tiers are not probabilities. Model-produced annotations can be wrong.</p></article><article class="card"><h3>What the investor needs</h3><p>High-impact claims are included. Medium-impact claims need durability or relevance to an open question. Other claims remain in the ledger.</p><p class="muted">Synthesis caps and missing coverage are disclosed.</p></article></div><article class="card"><h3>What to believe when sources disagree</h3><p>Compare metric, period, unit and scope before treating values as contradictory. A unique available primary source is provisionally preferred; unresolved conflicts stay unresolved.</p>${state.conflicts.length?state.conflicts.map(c=>`<details open><summary>${E(c.key.join(' / '))}</summary><p>${refs(c.claim_ids)}</p><p>${E(c.reason)}</p>${c.preferred?`<p>Preferred ${refs([c.preferred])}</p>`:''}</details>`).join(''):'<p class="muted">No comparable numeric conflicts detected in this snapshot. This does not establish that all sources agree.</p>'}</article><article class="card"><h3>Publication history</h3>${state.versions.map(v=>`<p>Version ${v.id} · ${E(v.created_at)} <small>${E(v.fingerprint.slice(0,12))}</small></p>`).join('')}</article>`; }
function runs() { return `<div class="stats"><div class="stat"><strong>${money(state.budget.estimated_usd)}</strong><small>completed usage estimate</small></div><div class="stat"><strong>${money(state.budget.unresolved_reserved_usd)}</strong><small>unresolved reservations, not charges</small></div><div class="stat"><strong>${money(state.budget.accounted_usd)}</strong><small>conservative accounted amount</small></div><div class="stat"><strong>${state.budget.api_attempts}</strong><small>recorded API events</small></div></div><p class="muted">Figures reflect the synchronized artifact, not live provider billing. Cached/resumed requests and failed calls have explicitly different accounting.</p><h2>Research history</h2>${state.runs.map(r=>`<details class="card"><summary>#${r.id} ${E(r.company)} ${badge(r.status)} · ${E(r.started_at)}</summary><p>Finished: ${E(r.finished_at||'pending')}</p>${json(r.details)}</details>`).join('')}<h2>Panel actions</h2>${jobHistory()}`; }
function jobHistory() { return (state.jobs||[]).map(j=>`<details class="card"><summary>${E(j.action)} · ${E(j.company)} ${badge(j.status)}</summary><p>${E(j.message)}</p><small>${E(j.started_at)}</small>${j.run_url?`<p>${link(j.run_url,'Cloud run')}</p>`:''}${j.result?json(j.result):''}</details>`).join('')||'<p class="muted">No panel actions yet.</p>'; }
function operations() { return `<article class="card"><div class="row between"><h3>Cloud research loop</h3>${badge(state.cloud.schedule_enabled===null?'not checked':state.cloud.schedule_enabled?'schedule enabled':'schedule disabled')}</div><p>Scheduled refresh: every six hours at minute 17 UTC. A separate watchdog checks for missed research. This panel does not change the schedule.</p><div class="row">${button('cloud-status','Check cloud status',true)}${button('sync','Sync latest state')}${button('alert-test','Test private alert')}</div><small>Cloud status checked: ${E(state.cloud.checked_at||'not checked')}</small></article><div class="grid"><article class="card"><h3>Evidence & recovery</h3><p>These checks run locally against the selected synchronized snapshot without API spend.</p><div class="row">${button('audit','Audit claims')}${button('restore','Verify restore')}</div></article><article class="card"><h3>Adversarial smoke test</h3><p>Runs the bounded injected-document fixture in the cloud using the configured model. One pass is not proof of immunity.</p>${button('injection-check','Run live injection check')}</article></div><h2>Cloud runs</h2>${(state.cloud.runs||[]).map(r=>`<p>${badge(r.conclusion||r.status)} ${link(r.url,r.displayTitle||String(r.databaseId))} <small>${E(r.createdAt)}</small></p>`).join('')||'<p>Choose Check cloud status.</p>'}<h2>Alerts</h2>${(state.cloud.issues||[]).map(i=>`<p>${link(i.url,'#'+i.number+' '+i.title)} ${badge(i.state)}</p>`).join('')||'<p class="muted">No fetched alerts yet. Issue creation does not prove email receipt.</p>'}<h2>Verification results</h2>${Object.entries(state.results).map(([k,v])=>`<details class="card"><summary>${E(k)}</summary>${json(v)}</details>`).join('')}`; }
async function evaluation() {
  $('content').innerHTML=`<div class="notice">These are your independent judgments. Read the original evidence before scoring. Model predictions are withheld from this form until you request scoring.</div><div class="toolbar"><select id="packet-kind" aria-label="Evaluation type"><option value="trust">Trust & investor relevance</option><option value="disagreement">Disagreement resolution</option></select>${button(packetKind==='trust'?'create-packet':'create-disagreements','Create packet if missing')}${button(packetKind==='trust'?'score':'score-disagreement','Score completed labels')}</div><div id="case"></div><div id="evaluation-results"></div>`;
  $('packet-kind').value=packetKind;
  try {
    packet=(await api('/api/packet?company='+encodeURIComponent(company())+'&kind='+packetKind)).packet;
    if (!packet) { $('case').innerHTML='<div class="empty">No packet for this company. Create one from the stored evidence.</div>'; return; }
    caseIndex=Math.min(caseIndex,packet.cases.length-1); showCase();
    const result=state.results[packetKind==='trust'?'human-trust':'human-disagreement'];
    if(result) $('evaluation-results').innerHTML='<details class="card"><summary>Previously requested score — includes system predictions</summary>'+json(result)+'</details>';
  } catch(error) { message(error.message,true); }
}
function showCase() {
  const c=packet.cases[caseIndex], disagreement=packetKind==='disagreement';
  const options=(values,selected)=>values.map(([v,label])=>`<option value="${E(v)}" ${String(selected??'')===v?'selected':''}>${E(label)}</option>`).join('');
  let body=`<div class="case-nav"><button id="previous-case" ${caseIndex===0?'disabled':''}>← Previous</button><strong>Case ${caseIndex+1} of ${packet.cases.length}</strong><button id="next-case" ${caseIndex===packet.cases.length-1?'disabled':''}>Next →</button></div><small>Save before changing cases. Your labels are stored outside cloud snapshots.</small>`;
  const passages=disagreement?c.claims:[c];
  body+=passages.map(p=>`<article class="card"><strong>[${p.id||p.claim_id}] ${E(p.statement)}</strong><blockquote>${E(p.quote)}</blockquote>${link(p.url,'Open original source')}<p class="muted">Period: ${E(p.period||'unknown')} · Scope: ${E(p.scope||'unknown')}${p.unit?' · Unit: '+E(p.unit):''}</p></article>`).join('');
  body+='<article class="card"><div class="grid">';
  if(disagreement) body+=`<label class="field"><span>Do these claims actually conflict?</span><select id="label-first">${options([['','Unlabeled'],['true','Yes'],['false','No — not comparable or consistent']],c.your_conflict)}</select></label><label class="field"><span>Preferred claim (leave unresolved when appropriate)</span><select id="label-second">${options([['','None / unresolved'],...c.claim_ids.map(id=>[String(id),'Claim '+id])],c.your_preferred)}</select></label>`;
  else body+=`<label class="field"><span>Your trust tier</span><select id="label-first">${options([['','Unlabeled'],['primary-evidence','Primary evidence'],['expert-evidence','Expert evidence'],['needs-corroboration','Needs corroboration'],['interpretation','Interpretation / opinion']],c.your_trust_tier)}</select></label><label class="field"><span>Would you include this for the investor?</span><select id="label-second">${options([['','Unlabeled'],['true','Include'],['false','Exclude']],c.your_include)}</select></label>`;
  body+=`</div><label class="field"><span>Your rationale</span><textarea id="label-rationale" maxlength="5000">${E(c.your_rationale||'')}</textarea></label><button id="save-label" class="primary">Save my judgment</button><small id="saved-label"></small></article>`;
  $('case').innerHTML=body;
}
function render() {
  if(!state) return;
  $('title').textContent=names[tab];
  document.querySelectorAll('[data-tab]').forEach(b=>b.classList.toggle('selected',b.dataset.tab===tab));
  if(tab==='evaluation') { evaluation(); return; }
  $('content').innerHTML=({overview,research,sources,evidence,decisions,runs,operations})[tab]();
  if(tab==='sources') sourceTable();
  if(tab==='evidence') evidenceList();
  active();
}
async function action(name,source) {
  const paid=['refresh','rebuild','injection-check'].includes(name);
  if(paid && !confirm(`This will use paid API credit in the cloud for ${company()}. The cloud budget guard applies. Continue?`)) return;
  if(['source-disable','source-enable'].includes(name) && !confirm(`${name==='source-disable'?'Disable':'Enable'} source ${source} in the authoritative cloud state? Refresh research afterward to rebuild the primer.`)) return;
  if(name==='alert-test' && !confirm('Create a test alert issue in your private repository?')) return;
  try { const result=await api('/api/action',{action:name,company:company(),source_id:source,confirmed:paid}); state.jobs.unshift(result.job); state.active_job=result.job.id; active(); message('Action started. Progress appears above.'); }
  catch(error) { message(error.message,true); }
}
document.addEventListener('click',async event=>{
  const b=event.target.closest('button'); if(!b) return;
  if(b.dataset.tab) {tab=b.dataset.tab;message('');render();}
  else if(b.dataset.action) await action(b.dataset.action);
  else if(b.dataset.source) await action(b.dataset.sourceAction,Number(b.dataset.source));
  else if(b.dataset.claim) {tab='evidence';render();const id=Number(b.dataset.claim);evidenceList('','',id);$('claim-'+id)?.scrollIntoView({behavior:'smooth',block:'center'});}
  else if(b.id==='load') {caseIndex=0;await load();}
  else if(b.id==='previous-case') {caseIndex--;showCase();}
  else if(b.id==='next-case') {caseIndex++;showCase();}
  else if(b.id==='save-label') {
    const first=$('label-first').value,second=$('label-second').value,rationale=$('label-rationale').value;
    const tri=v=>v===''?null:v==='true';
    const values=packetKind==='disagreement'?{your_conflict:tri(first),your_preferred:second===''?null:Number(second),your_rationale:rationale}:{your_trust_tier:first||null,your_include:tri(second),your_rationale:rationale};
    try {await api('/api/labels',{company:company(),kind:packetKind,index:caseIndex,values});Object.assign(packet.cases[caseIndex],values);$('saved-label').textContent=' Saved locally.';message('');}catch(error){message(error.message,true);}
  }
});
document.addEventListener('input',event=>{
  if(event.target.id==='source-search') sourceTable(event.target.value);
  if(event.target.id==='evidence-search') evidenceList(event.target.value,$('evidence-state').value);
});
document.addEventListener('change',event=>{
  if(event.target.id==='evidence-state') evidenceList($('evidence-search').value,event.target.value);
  if(event.target.id==='packet-kind') {packetKind=event.target.value;caseIndex=0;evaluation();}
});
$('company').addEventListener('keydown',event=>{if(event.key==='Enter')load();});
async function poll() {
  if(pollBusy || !token) return; pollBusy=true;
  try {
    const current=await api('/api/jobs');
    const signature=JSON.stringify(current.jobs.map(j=>[j.id,j.status,j.updated_at]));
    if(state) {const wasActive=state.active_job;state.jobs=current.jobs;state.active_job=current.active_job;state.cloud=current.cloud;active();if(wasActive&&!current.active_job) {message('Action finished. Inspect its status and results.');await load();}else if(tab==='runs'&&signature!==lastJobs)render();}
    lastJobs=signature;
  } catch(error) { message('Panel connection lost: '+error.message,true); }
  finally {pollBusy=false;}
}
load(); setInterval(poll,4000);