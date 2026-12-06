'use strict';
const $ = id => document.getElementById(id);
let key = '', page = 0, currentAudit = null, view = 'overview', refreshing = false;
const names = {
  overview: 'Safety overview',
  calls: 'Call explorer',
  incidents: 'Incident review',
  policies: 'Policy library',
  lab: 'Guided demo & lab',
  benchmarks: 'Evaluation reports',
  detail: 'Audit detail'
};
const detectorLabels = {
  semantic: 'Offline Semantic ML (TF-IDF Logistic v1.1.0)',
  time_window: 'Deterministic Rule (IST Window)',
  completeness: 'Deterministic Gate (Completeness)',
  prior_auth: 'Deterministic State (Auth)',
  authorization: 'Deterministic State (Single-Use Grant)',
  reference_fact: 'Reference Fact (Exact Minor Units)',
  contact_preference: 'Reference Snapshot (Preference)',
  contact_history: 'Reference History (Lookback)',
  unavailable: 'Detector Unavailable'
};
const verdictExplanations = {
  VIOLATION: 'VIOLATION: At least one deterministic policy failed or the offline semantic model flagged agent speech backed by an event ID.',
  REVIEW_REQUIRED: 'REVIEW REQUIRED: No violation was proven, but missing trusted context, incomplete transcript, or model abstention prevents safe approval.',
  PASS: 'PASS: Every applicable policy completed with trusted evidence and no semantic flag.',
  NOT_EVALUATED: 'NOT EVALUATED: Job is awaiting worker processing or failed before completion.'
};

function node(tag, text, cls) {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  if (cls) n.className = cls;
  return n;
}

function notice(text) {
  $('notice').textContent = text;
}

async function api(path, options = {}) {
  if (!key) throw Error('Connect with your API access key first.');
  const response = await fetch('/api/v1/' + path, {
    ...options,
    headers: { 'X-API-Key': key, 'Content-Type': 'application/json', ...options.headers }
  });
  let data;
  try {
    data = await response.json();
  } catch {
    throw Error('The server returned an unreadable response.');
  }
  if (!response.ok) throw Error(typeof data.detail === 'string' ? data.detail : 'Request failed');
  return data;
}

function show(name) {
  view = name;
  document.querySelectorAll('.view').forEach(n => n.hidden = n.id !== name);
  document.querySelectorAll('nav button').forEach(n => n.classList.toggle('active', n.dataset.view === name));
  $('page-title').textContent = names[name];
}

function badge(status) {
  return node('span', status.replaceAll('_', ' '), 'badge ' + status);
}

function rows(target, items) {
  target.replaceChildren();
  if (!items.length) {
    target.append(node('p', 'No audits match this view yet. Submit a call or run a guided demo scenario.', 'muted'));
    return;
  }
  for (const item of items) {
    const row = node('div', undefined, 'call-row');
    const label = item.call_id ? `${item.call_id} (rev ${item.revision || 1}) · ${item.id.slice(0, 8)}` : item.id;
    const title = node('button', label);
    title.onclick = () => openAudit(item.id).catch(e => notice(e.message));
    const left = node('div');
    const meta = [new Date(item.created_at).toLocaleString(), item.source || '', item.status].filter(Boolean).join(' · ');
    left.append(title, node('small', meta));
    row.append(left, badge(item.safety_status));
    target.append(row);
  }
}

async function loadSamples() {
  const data = await api('samples');
  const select = $('sample-select');
  const current = select.value;
  select.replaceChildren(node('option', 'Choose a bundled sample...'));
  select.options[0].value = '';
  for (const name of data.samples) {
    const opt = node('option', name);
    opt.value = name;
    select.append(opt);
  }
  if (current) select.value = current;
}

async function loadDemoScenarios() {
  const wrap = $('demo-scenarios');
  try {
    const data = await api('demo/scenarios');
    wrap.replaceChildren();
    for (const s of data.scenarios) {
      const card = node('article', undefined, 'demo-card');
      const head = node('div', undefined, 'finding-head');
      head.append(node('strong', s.title), badge(s.expected_outcome));
      const cat = node('small', `${s.category} · ${s.call_id}`, 'muted');
      const desc = node('p', s.summary, 'muted');
      const btn = node('button', 'Run scenario');
      btn.type = 'button';
      btn.onclick = async () => {
        btn.disabled = true;
        notice('');
        try {
          const res = await api('demo/scenarios/' + encodeURIComponent(s.scenario_id), { method: 'POST' });
          await openAudit(res.audit_id);
          notice(res.created ? `Demo "${s.title}" queued.` : `Existing audit returned for "${s.title}" (idempotent).`);
          await refresh();
        } catch (e) {
          notice(e.message);
        } finally {
          btn.disabled = false;
        }
      };
      card.append(head, cat, desc, btn);
      wrap.append(card);
    }
  } catch (e) {
    wrap.replaceChildren(node('p', e.message, 'muted'));
  }
}

async function refresh() {
  if (!key || refreshing) return;
  refreshing = true;
  try {
    const statusFilter = $('filter-status').value;
    const qFilter = $('filter-query').value.trim();
    const callParams = new URLSearchParams({ limit: '20', offset: String(page * 20) });
    if (statusFilter) callParams.set('safety_status', statusFilter);
    if (qFilter) callParams.set('q', qFilter);

    const incStatus = $('incident-filter').value;
    const incParams = new URLSearchParams({ limit: '30', offset: '0' });
    if (incStatus) incParams.set('safety_status', incStatus);

    const [metrics, calls, incidents] = await Promise.all([
      api('metrics'),
      api('calls?' + callParams.toString()),
      api('incidents?' + incParams.toString()),
    ]);
    $('metric-completed').textContent = metrics.processing.COMPLETED || 0;
    $('metric-violations').textContent = metrics.safety.VIOLATION || 0;
    $('metric-reviews').textContent = metrics.safety.REVIEW_REQUIRED || 0;
    $('metric-queue').textContent = (metrics.processing.QUEUED || 0) + (metrics.processing.RUNNING || 0);
    rows($('recent-list'), calls.items.slice(0, 6));
    rows($('all-calls'), calls.items);
    rows($('incident-list'), incidents.items);
    $('page-label').textContent = 'Page ' + (page + 1);
    $('previous').disabled = page === 0;
    $('next').disabled = calls.items.length < 20;
    if (view === 'detail' && currentAudit) await openAudit(currentAudit, false);
  } finally {
    refreshing = false;
  }
}

async function openAudit(id, switchView = true) {
  const data = await api('audits/' + id);
  currentAudit = id;
  if (switchView) show('detail');
  const safetyStatus = data.result?.safety_status || 'NOT_EVALUATED';
  $('audit-id').textContent = `${data.call_id || ''} (rev ${data.revision || 1}, ${data.source || ''}) · ${id} · ${data.status}`;
  $('audit-status').replaceWith(Object.assign(badge(safetyStatus), { id: 'audit-status' }));
  $('verdict-explainer').textContent = verdictExplanations[safetyStatus] || '';
  const evidence = new Set((data.result?.results || []).flatMap(r => r.evidence_event_ids));
  $('transcript').replaceChildren();
  for (const event of data.call.events) {
    const roleCls = event.speaker ? ' role-' + event.speaker : '';
    const block = node('div', undefined, 'speech' + roleCls + (evidence.has(event.event_id) ? ' evidence' : ''));
    const roleLabel = event.speaker ? `${event.speaker.toUpperCase()} · ${event.type}` : event.type;
    block.append(node('small', `${roleLabel} · ${event.event_id}`), node('p', event.text || JSON.stringify(event)));
    $('transcript').append(block);
  }
  $('findings').replaceChildren();
  if (!data.result) $('findings').append(node('p', 'Awaiting worker processing. Failed jobs remain not evaluated.', 'muted'));
  for (const result of data.result?.results || []) {
    const f = node('div', undefined, 'finding');
    const head = node('div', undefined, 'finding-head');
    const methodLabel = detectorLabels[result.detector] || result.detector;
    head.append(node('strong', result.policy_id), badge(result.outcome), node('span', result.severity.toUpperCase(), 'badge sev-' + result.severity), node('small', `${methodLabel} · v${result.policy_version}`, 'muted'));
    const evText = [...result.evidence_event_ids, ...result.evidence_fields].join(', ');
    const evHint = evText || (result.outcome === 'REVIEW_REQUIRED' ? 'Missing/untrusted evidence or abstention (no safe approval)' : 'Context snapshot / no single event flagged');
    f.append(head, node('p', result.reason), node('p', 'Evidence: ' + evHint));
    if (result.detector === 'semantic') {
      f.append(node('small', 'Model metadata: uncalibrated statistical score; abstains on ambiguity/low coverage.', 'muted'));
    }
    $('findings').append(f);
  }
  $('audit-meta').textContent = JSON.stringify(data.result ? {
    policy_bundle_version: data.result.policy_bundle_version,
    policy_hash: data.result.policy_hash,
    model_hash: data.result.model_hash,
    context_hash: data.result.context_hash,
    coverage: data.result.coverage
  } : { status: data.status, attempts: data.attempts, error: data.error_code }, null, 2);
  $('save-review').disabled = data.status !== 'COMPLETED';
  $('review-history').replaceChildren();
  for (const r of data.reviews) {
    $('review-history').append(node('p', r.disposition + ' · ' + r.reason + ' · ' + new Date(r.created_at).toLocaleString(), 'muted'));
  }
}

async function loadPolicies() {
  const data = await api('policies');
  $('policy-version').textContent = 'Bundle ' + data.version + ' · ' + data.hash;
  $('policy-list').replaceChildren();
  for (const p of data.policies) {
    const row = node('article', undefined, 'policy');
    row.append(node('strong', p.id + ' · ' + p.version), node('code', p.detector), node('p', p.source), node('p', 'Severity: ' + p.severity + ' · Effective ' + p.effective_from + ' → ' + p.effective_until));
    $('policy-list').append(row);
  }
}

async function loadBenchmarks() {
  const data = await api('benchmarks');
  $('benchmark-list').replaceChildren();
  if (!data.reports.length) $('benchmark-list').append(node('p', 'No measured reports available.', 'muted'));
  for (const report of data.reports) {
    const d = node('details', undefined, 'panel');
    d.append(node('summary', report.kind || 'Measured report'), node('pre', JSON.stringify(report, null, 2)));
    $('benchmark-list').append(d);
  }
}

function action(id, handler) {
  $(id).onclick = async () => {
    const button = $(id);
    button.disabled = true;
    notice('');
    try {
      await handler();
    } catch (e) {
      notice(e.message);
    } finally {
      button.disabled = false;
    }
  };
}

document.querySelectorAll('nav button').forEach(b => b.onclick = async () => {
  show(b.dataset.view);
  try {
    if (view === 'policies') await loadPolicies();
    if (view === 'benchmarks') await loadBenchmarks();
    if (view === 'calls' && key) await loadSamples();
    if (view === 'lab' && key) await loadDemoScenarios();
  } catch (e) {
    notice(e.message);
  }
});

$('open-guided-demo').onclick = async () => {
  show('lab');
  if (key) await loadDemoScenarios();
};

action('connect', async () => {
  key = $('api-key').value;
  await Promise.all([refresh(), loadSamples(), loadDemoScenarios()]);
  $('connection').textContent = 'Connected · authenticated';
  notice('Actual audit data loaded.');
});
action('demo-key', async () => {
  $('api-key').value = 'local-demo-key-voiceguard-only-2026';
  notice('Local demo key filled. Click Connect. Never use it for public deployment.');
});
action('refresh', refresh);
action('apply-filters', async () => { page = 0; await refresh(); });
$('incident-filter').onchange = () => refresh().catch(e => notice(e.message));
action('previous', async () => { page = Math.max(0, page - 1); await refresh(); });
action('next', async () => { page++; await refresh(); });
action('load-sample', async () => {
  const name = $('sample-select').value;
  if (!name) throw Error('Select a bundled sample first.');
  const sample = await api('samples/' + encodeURIComponent(name));
  $('call-json').value = JSON.stringify(sample, null, 2);
});
action('test-duplicate', async () => {
  const first = await api('demo/scenarios/otp_solicitation', { method: 'POST' });
  const second = await api('demo/scenarios/otp_solicitation', { method: 'POST' });
  $('duplicate-status').textContent = `1st POST: created=${first.created} (${first.audit_id}) · 2nd identical POST: created=${second.created} (${second.audit_id}) — single logical audit enforced.`;
  await refresh();
});
$('back').onclick = () => show('calls');
$('upload').onchange = async () => {
  const file = $('upload').files[0];
  if (!file) return;
  if (file.size > 2000000) {
    notice('File exceeds 2 MB.');
    return;
  }
  $('call-json').value = await file.text();
};
action('submit-call', async () => {
  const raw = $('call-json').value;
  JSON.parse(raw);
  const data = await api('calls', { method: 'POST', body: raw });
  await openAudit(data.audit_id);
  notice(data.created ? 'Call durably queued.' : 'Existing audit returned; duplicate avoided.');
  await refresh();
});
action('simulate', async () => {
  const data = await api('simulations', { method: 'POST', body: JSON.stringify({ seed: Number($('seed').value), scenario: Number($('scenario').value) }) });
  await openAudit(data.audit_id);
  notice('Synthetic call submitted through the durable queue.');
  await refresh();
});
action('save-review', async () => {
  await api('incidents/' + currentAudit, { method: 'PATCH', body: JSON.stringify({ disposition: $('disposition').value, reason: $('review-reason').value }) });
  $('review-reason').value = '';
  await openAudit(currentAudit);
  notice('Review recorded. Original audit preserved.');
});
setInterval(() => { if (key) refresh().catch(e => notice(e.message)); }, 3000);
