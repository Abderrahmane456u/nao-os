// NAO-OS Dashboard — app.js
const API = '';
let currentUser = null;
let allDecisions = [];
let lastDecisionIndex = null;

// ══════════════════════════════════════════════════════════
// INIT
// ══════════════════════════════════════════════════════════
async function init() {
  const r = await fetch(`${API}/api/auth/me`, {credentials:'include'});
  const d = await r.json();
  if (!d.authenticated) { window.location.href = '/login.html'; return; }
  currentUser = d;
  document.getElementById('user-avatar').textContent = d.name[0].toUpperCase();
  document.getElementById('user-name').textContent = d.name;
  document.getElementById('user-role').textContent = d.role === 'admin' ? 'Administrateur' : 'Utilisateur';
  if (d.role === 'admin') document.getElementById('admin-nav').style.display = 'flex';
  loadAll();
}

async function logout() {
  await fetch(`${API}/api/auth/logout`, {method:'POST', credentials:'include'});
  window.location.href = '/login.html';
}

// ══════════════════════════════════════════════════════════
// NAVIGATION
// ══════════════════════════════════════════════════════════
const tabTitles = {dashboard:'Dashboard',decide:'Décider',history:'Historique',feedback:'Feedback',metrics:'Métriques',admin:'Utilisateurs'};
function showTab(name) {
  document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
  document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
  document.getElementById(`tab-${name}`).classList.add('active');
  event.currentTarget.classList.add('active');
  document.getElementById('page-title').textContent = tabTitles[name] || name;
  document.getElementById('bc').textContent = tabTitles[name] || name;
  if (name === 'history') loadHistory();
  if (name === 'feedback') loadFeedback();
  if (name === 'metrics') loadMetrics();
  if (name === 'admin') loadUsers();
}

// ══════════════════════════════════════════════════════════
// LOAD ALL
// ══════════════════════════════════════════════════════════
async function loadAll() {
  await Promise.all([loadState(), loadDecisions(), loadSmartRouterScores()]);
}

async function loadState() {
  try {
    const r = await fetch(`${API}/api/state`, {credentials:'include'});
    const d = await r.json();
    const badge = document.getElementById('mode-badge');
    badge.textContent = d.mode === 'LIVE' ? 'LIVE — Gemini' : 'LOCAL ENGINE';
    badge.className = 'mode-badge ' + (d.mode === 'LIVE' ? 'live' : 'stub');
    const pm = document.getElementById('p-model');
    if (pm) pm.textContent = d.mode === 'LIVE' ? d.model : 'Local Engine';
    const sl = document.getElementById('state-list');
    if (sl) sl.innerHTML = Object.entries({
      'Mode': d.mode,
      'Modèle': d.model || 'local',
      'Utilisateur': d.current_user || '—',
      'Total runs': d.total_runs ?? '—',
      'Dernier run': d.last_run ? d.last_run.substring(0,16).replace('T',' ') : '—',
    }).map(([k,v]) => `<div class="state-row"><span class="state-key">${k}</span><span class="stat-val" style="font-weight:600;font-family:monospace;font-size:13px">${v}</span></div>`).join('');
  } catch(e) { console.error(e); }
}

async function loadDecisions() {
  try {
    const r = await fetch(`${API}/api/decisions?limit=50`, {credentials:'include'});
    allDecisions = await r.json();
    renderStats();
    renderRecent();
  } catch(e) { console.error(e); }
}

function renderStats() {
  const total = allDecisions.length;
  const auto  = allDecisions.filter(d => d.routing === 'AUTO').length;
  const rev   = allDecisions.filter(d => d.routing === 'REVIEW').length;
  const esc   = allDecisions.filter(d => d.routing === 'ESCALATE').length;
  const acc   = total ? Math.round((allDecisions.filter(d => d.human_override !== 'YES').length / total) * 100) : 100;
  document.getElementById('s-total').textContent = total;
  document.getElementById('s-auto').textContent = auto;
  document.getElementById('s-review').textContent = rev;
  document.getElementById('s-accuracy').textContent = acc + '%';
  const setBar = (id, pctId, n) => {
    const pct = total ? Math.round((n/total)*100) : 0;
    document.getElementById(id).style.width = pct + '%';
    document.getElementById(pctId).textContent = pct + '%';
  };
  setBar('bar-auto','pct-auto',auto);
  setBar('bar-review','pct-review',rev);
  setBar('bar-esc','pct-esc',esc);
}

function renderRecent() {
  const el = document.getElementById('recent-list');
  if (!allDecisions.length) { el.innerHTML = '<div class="empty">Aucune décision enregistrée</div>'; return; }
  const rows = allDecisions.slice(0,5);
  el.innerHTML = `<table class="data-table"><thead><tr>
    <th>Date</th><th>Décision</th><th>Route</th><th>Confiance</th><th>Statut</th>
  </tr></thead><tbody>${rows.map(r => `<tr>
    <td style="white-space:nowrap;color:#8b8fa8;font-size:12px">${(r.timestamp||'').substring(0,16).replace('T',' ')}</td>
    <td class="cell-truncate">${r.decision||''}</td>
    <td><span class="route-tag ${r.routing}">${r.routing||''}</span></td>
    <td><span style="font-family:monospace;font-size:13px;font-weight:600">${parseFloat(r.confidence||0).toFixed(2)}</span></td>
    <td><span style="font-size:12px;color:${r.human_override==='YES'?'#ef4444':'#22c55e'}">${r.human_override==='YES'?'Corrigé':'Validé'}</span></td>
  </tr>`).join('')}</tbody></table>`;
}

// ══════════════════════════════════════════════════════════
// DECIDE
// ══════════════════════════════════════════════════════════
async function submitDecision() {
  const input = document.getElementById('decide-input').value.trim();
  if (!input) { showToast('Entrez une question', 'error'); return; }
  const btn = document.getElementById('decide-btn');
  btn.disabled = true; btn.textContent = '⏳ NAO analyse...';
  animatePipeline();
  try {
    const r = await fetch(`${API}/api/decide`, {
      method:'POST', credentials:'include',
      headers:{'Content-Type':'application/json'},
      body: JSON.stringify({input})
    });
    const d = await r.json();
    if (d.error) { showToast(d.error, 'error'); return; }
    showResult(d);
    await loadDecisions();
    lastDecisionIndex = allDecisions.length - 1;
  } catch(e) { showToast('Erreur réseau', 'error'); }
  finally { btn.disabled = false; btn.textContent = '⚡ Analyser avec NAO'; }
}

function showResult(d) {
  document.getElementById('result-card').style.display = 'block';
  const rt = document.getElementById('res-route');
  rt.textContent = d.routing; rt.className = 'route-tag ' + d.routing;
  const pct = Math.round((d.confidence||0)*100);
  document.getElementById('conf-bar').style.width = pct + '%';
  document.getElementById('conf-val').textContent = pct + '%';
  document.getElementById('res-risk').textContent = d.risk_level || '—';
  document.getElementById('res-status').textContent = d.status || '—';
  document.getElementById('res-decision').textContent = d.decision || '—';
  document.getElementById('res-reasoning').textContent = d.reasoning || '—';
}

function setEx(el) { document.getElementById('decide-input').value = el.textContent; }

async function quickFeedback(isOverride) {
  if (lastDecisionIndex === null) { showToast('Lancez une décision d\'abord', 'error'); return; }
  const idx = allDecisions.length > 0 ? allDecisions.length - 1 - (allDecisions.length - 1 - lastDecisionIndex) : 0;
  const body = {index: idx, override: isOverride, outcome: isOverride ? 'Corrigé par utilisateur' : 'Validé'};
  const r = await fetch(`${API}/api/feedback`, {method:'POST',credentials:'include',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  const d = await r.json();
  showToast(isOverride ? '✗ Correction enregistrée' : '✓ Validation enregistrée', isOverride ? 'error' : 'success');
  await loadDecisions();
}

// ══════════════════════════════════════════════════════════
// HISTORY
// ══════════════════════════════════════════════════════════
async function loadHistory() {
  const el = document.getElementById('history-table');
  el.innerHTML = '<div class="loading">Chargement...</div>';
  await loadDecisions();
  filterHistory();
}

function filterHistory() {
  const q = document.getElementById('hist-search').value.toLowerCase();
  const f = document.getElementById('hist-filter').value;
  const rows = allDecisions.filter(r =>
    (!f || r.routing === f) &&
    (!q || (r.decision||'').toLowerCase().includes(q) || (r.input||'').toLowerCase().includes(q))
  );
  const el = document.getElementById('history-table');
  if (!rows.length) { el.innerHTML = '<div class="empty">Aucun résultat</div>'; return; }
  el.innerHTML = `<table class="data-table"><thead><tr>
    <th>#</th><th>Date</th><th>Question</th><th>Décision</th><th>Route</th><th>Conf.</th><th>Override</th>
  </tr></thead><tbody>${rows.map((r,i) => `<tr>
    <td style="color:#8b8fa8;font-size:12px">${allDecisions.indexOf(r)}</td>
    <td style="white-space:nowrap;color:#8b8fa8;font-size:12px">${(r.timestamp||'').substring(0,16).replace('T',' ')}</td>
    <td class="cell-truncate" style="max-width:160px">${r.input||''}</td>
    <td class="cell-truncate">${r.decision||''}</td>
    <td><span class="route-tag ${r.routing}">${r.routing||''}</span></td>
    <td style="font-family:monospace;font-size:12px">${parseFloat(r.confidence||0).toFixed(2)}</td>
    <td style="font-size:12px;color:${r.human_override==='YES'?'#ef4444':'#22c55e'}">${r.human_override==='YES'?'Oui':'Non'}</td>
  </tr>`).join('')}</tbody></table>`;
}

// ══════════════════════════════════════════════════════════
// FEEDBACK
// ══════════════════════════════════════════════════════════
let fbIndex = null;
async function loadFeedback() {
  await loadDecisions();
  const el = document.getElementById('feedback-table');
  if (!allDecisions.length) { el.innerHTML = '<div class="empty">Aucune décision</div>'; return; }
  el.innerHTML = `<table class="data-table"><thead><tr>
    <th>#</th><th>Décision NAO</th><th>Route</th><th>Statut</th><th>Action</th>
  </tr></thead><tbody>${allDecisions.map((r,i) => `<tr>
    <td style="color:#8b8fa8;font-size:12px">${i}</td>
    <td class="cell-truncate">${r.decision||''}</td>
    <td><span class="route-tag ${r.routing}">${r.routing||''}</span></td>
    <td style="font-size:12px;color:${r.human_override==='YES'?'#ef4444':'#22c55e'}">${r.human_override==='YES'?'Corrigé':'En attente'}</td>
    <td><button class="action-btn" onclick="openFb(${i})">Donner feedback</button></td>
  </tr>`).join('')}</tbody></table>`;
}

function openFb(i) {
  fbIndex = i;
  const r = allDecisions[i];
  document.getElementById('fb-decision').textContent = r.decision || '—';
  const rt = document.getElementById('fb-route');
  rt.textContent = r.routing; rt.className = 'route-tag ' + r.routing;
  document.getElementById('override-area').style.display = 'none';
  document.getElementById('override-text').value = '';
  document.getElementById('outcome-text').value = '';
  document.getElementById('fb-modal').style.display = 'flex';
}

function showOverride() { document.getElementById('override-area').style.display = 'block'; }
function closeFb() { document.getElementById('fb-modal').style.display = 'none'; }

async function submitFb(isOverride) {
  const body = {
    index: fbIndex,
    override: isOverride,
    human_decision: document.getElementById('override-text').value,
    outcome: document.getElementById('outcome-text').value,
  };
  const r = await fetch(`${API}/api/feedback`, {method:'POST',credentials:'include',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  const d = await r.json();
  closeFb();
  showToast(isOverride ? '✗ Correction enregistrée' : '✓ Validation enregistrée', isOverride ? 'error' : 'success');
  loadFeedback();
}

// ══════════════════════════════════════════════════════════
// METRICS
// ══════════════════════════════════════════════════════════
async function loadMetrics() {
  try {
    const r = await fetch(`${API}/api/metrics`, {credentials:'include'});
    const {metrics, patterns} = await r.json();
    document.getElementById('m-acc').textContent = (metrics.accuracy ?? 100) + '%';
    document.getElementById('m-conf').textContent = parseFloat(metrics.avg_confidence ?? 0).toFixed(2);
    document.getElementById('m-drift').textContent = parseFloat(metrics.drift_score ?? 0).toFixed(4);
    document.getElementById('m-ovr').textContent = metrics.overrides ?? 0;
    const ep = document.getElementById('error-patterns');
    if (!patterns || !patterns.length) { ep.innerHTML = '<div class="empty">Aucun pattern détecté</div>'; return; }
    ep.innerHTML = patterns.map(p => `<div style="padding:12px;background:#1a1d26;border-radius:8px;margin-bottom:8px;font-size:13px">
      <div style="font-weight:600;margin-bottom:4px">${p.type||'—'}</div>
      <div style="color:#8b8fa8;font-size:12px">${p.count} occurrence(s) — ${p.description||''}</div>
    </div>`).join('');
  } catch(e) { console.error(e); }
}

// ══════════════════════════════════════════════════════════
// ADMIN — USERS
// ══════════════════════════════════════════════════════════
async function loadUsers() {
  if (currentUser?.role !== 'admin') return;
  const r = await fetch(`${API}/api/admin/users`, {credentials:'include'});
  const users = await r.json();
  const el = document.getElementById('users-list');
  el.innerHTML = users.map(u => `
    <div class="user-card">
      <div class="user-card-left">
        <div class="ua ${u.role==='admin'?'admin-ua':''}">${u.name[0].toUpperCase()}</div>
        <div><div class="u-name">${u.name}</div><div class="u-role">${u.username}</div></div>
      </div>
      <div class="user-card-actions">
        <span class="role-badge ${u.role}">${u.role}</span>
        ${u.username !== currentUser.username ? `<button class="action-btn" style="color:#ef4444;border-color:rgba(239,68,68,.3)" onclick="deleteUser('${u.username}','${u.name}')">Supprimer</button>` : ''}
      </div>
    </div>`).join('');
}

async function createUser() {
  const body = {
    username: document.getElementById('new-username').value.trim(),
    password: document.getElementById('new-password').value,
    name:     document.getElementById('new-name').value.trim(),
    role:     document.getElementById('new-role').value,
  };
  if (!body.username || !body.password) { showToast('Remplir tous les champs', 'error'); return; }
  const r = await fetch(`${API}/api/admin/users`, {method:'POST',credentials:'include',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  const d = await r.json();
  if (d.error) { showToast(d.error, 'error'); return; }
  showToast(`✓ Utilisateur ${body.username} créé`, 'success');
  document.getElementById('new-username').value='';
  document.getElementById('new-password').value='';
  document.getElementById('new-name').value='';
  loadUsers();
}

async function deleteUser(username, name) {
  if (!confirm(`Supprimer l'utilisateur "${name}" ?`)) return;
  const r = await fetch(`${API}/api/admin/users/${username}`, {method:'DELETE',credentials:'include'});
  const d = await r.json();
  if (d.error) { showToast(d.error, 'error'); return; }
  showToast(`Utilisateur ${name} supprimé`, 'info');
  loadUsers();
}

// ══════════════════════════════════════════════════════════
// PIPELINE ANIMATION
// ══════════════════════════════════════════════════════════
function animatePipeline() {
  const steps = ['p-input','p-brain','p-router','p-exec','p-memory'];
  steps.forEach(s => document.getElementById(s).className = 'pipe-step');
  let i = 0;
  const iv = setInterval(() => {
    if (i > 0) document.getElementById(steps[i-1]).className = 'pipe-step done';
    if (i < steps.length) { document.getElementById(steps[i]).className = 'pipe-step active'; i++; }
    else clearInterval(iv);
  }, 400);
}

// ══════════════════════════════════════════════════════════
// TOAST
// ══════════════════════════════════════════════════════════
function showToast(msg, type='info') {
  const t = document.getElementById('toast');
  t.textContent = msg; t.className = `toast show ${type}`;
  setTimeout(() => t.className = 'toast', 3000);
}

// START
init();

async function loadSmartRouterScores() {
  try {
    const r = await fetch(`${API}/api/smart_router/scores`, {credentials:'include'});
    const data = await r.json();
    const container = document.getElementById('ai-scores-container');
    if (!container) return;
    if (Object.keys(data).length === 0) {
        container.innerHTML = '<div class="empty">Aucun score disponible</div>';
        return;
    }
    
    let html = '<table class="data-table"><thead><tr><th>Tâche</th><th>OpenAI</th><th>Anthropic</th><th>DeepSeek</th><th>Gagnant</th></tr></thead><tbody>';
    
    for (const [task, scores] of Object.entries(data)) {
        const o = scores.openai || 0;
        const a = scores.anthropic || 0;
        const d = scores.deepseek || 0;
        
        let best = 'OpenAI';
        let maxScore = o;
        if (a > maxScore) { best = 'Anthropic'; maxScore = a; }
        if (d > maxScore) { best = 'DeepSeek'; maxScore = d; }
        
        let color = best === 'OpenAI' ? '#22c55e' : (best === 'Anthropic' ? '#3b82f6' : '#a855f7');
        
        html += `<tr>
            <td style="font-weight:600; text-transform: capitalize;">${task.replace('email_', '')}</td>
            <td style="font-family:monospace; color:${best==='OpenAI'?color:''} ">${parseFloat(o).toFixed(3)}</td>
            <td style="font-family:monospace; color:${best==='Anthropic'?color:''} ">${parseFloat(a).toFixed(3)}</td>
            <td style="font-family:monospace; color:${best==='DeepSeek'?color:''} ">${parseFloat(d).toFixed(3)}</td>
            <td><span class="route-tag AUTO" style="background-color:${color}20; color:${color}">${best}</span></td>
        </tr>`;
    }
    html += '</tbody></table>';
    container.innerHTML = html;
  } catch(e) {
    console.error(e);
  }
}
