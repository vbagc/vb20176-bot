// VB20176 Mini App — Measurement Form
// Runs inside Telegram WebApp. Submits readings back to bot via tg.sendData().

const tg = window.Telegram.WebApp;
tg.expand();
tg.MainButton.hide();  // we use our own submit button

// ── Supabase config (anon key — safe for frontend, RLS protects writes) ──
const SUPA_URL  = 'https://dofwsstivxzzyoijiitm.supabase.co';
const SUPA_ANON = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImRvZndzc3Rpdnh6enlvaWppaXRtIiwicm9sZSI6ImFub24iLCJpYXQiOjE3Nzk2NTQyMTQsImV4cCI6MjA5NTIzMDIxNH0.WHNYXW-xMA6MIZR0zjZzl5lPDzVyapd99dmTR1P98HU';

// ── Read URL params passed by bot ──────────────────────────
const urlParams  = new URLSearchParams(window.location.search);
const activityId = urlParams.get('activity_id');
const coachParam = urlParams.get('coaches');

if (!activityId || !coachParam) {
  document.getElementById('loading').textContent = 'Error: missing parameters.';
  throw new Error('Missing activity_id or coaches param');
}

const coaches = coachParam.split(',').filter(Boolean);

// ── State ──────────────────────────────────────────────────
let currentActivity = null;
let levelNames      = ['Reading 1'];   // for single-param activities
let paramsList      = null;            // for multi-param (E-27, M-107)

// ── Fetch activity from Supabase REST ─────────────────────
fetch(
  SUPA_URL + '/rest/v1/activities?activity_id=eq.' + encodeURIComponent(activityId) + '&select=*',
  { headers: { apikey: SUPA_ANON, Authorization: 'Bearer ' + SUPA_ANON } }
)
.then(function(r) {
  if (!r.ok) throw new Error('Supabase fetch failed: ' + r.status);
  return r.json();
})
.then(function(rows) {
  if (!rows || rows.length === 0) throw new Error('Activity not found: ' + activityId);
  currentActivity = rows[0];
  renderForm(currentActivity);
  document.getElementById('loading').style.display = 'none';
  document.getElementById('main-content').style.display = 'block';
})
.catch(function(err) {
  document.getElementById('loading').textContent = 'Error loading activity. Close and try again.';
  console.error(err);
});

// ── Render form based on activity type ────────────────────
function renderForm(act) {
  document.getElementById('form-title').textContent =
    act.form_title || act.activity_description || 'Measurement Form';

  var minV = act.min_value !== undefined && act.min_value !== null ? act.min_value : null;
  var maxV = act.max_value !== undefined && act.max_value !== null ? act.max_value : null;
  var unit = act.unit || '';

  var metaParts = [];
  if (unit) metaParts.push('Unit: ' + unit);
  if (minV !== null) metaParts.push('Min: ' + minV);
  if (maxV !== null) metaParts.push('Max: ' + maxV);
  document.getElementById('form-meta').textContent = metaParts.join('  |  ');

  // Multi-param check (E-27 Coolant: pH+TDS+Glycol, M-107 Brake: MR+BP+BC-AR)
  if (act.multi_param_spec) {
    try {
      paramsList = typeof act.multi_param_spec === 'string'
        ? JSON.parse(act.multi_param_spec)
        : act.multi_param_spec;
    } catch(e) { paramsList = null; }
  }

  if (paramsList && paramsList.length > 0) {
    document.getElementById('level-builder').style.display = 'none';
    renderMultiParamTable(paramsList);
  } else {
    renderLevelBuilder();
    renderSingleParamTable(act);
  }
}

// ── Level Builder (single-param activities) ────────────────
function renderLevelBuilder() {
  var div = document.getElementById('level-builder');
  div.innerHTML = '';

  var label = document.createElement('p');
  label.textContent = 'Readings / Components:';
  div.appendChild(label);

  levelNames.forEach(function(name, i) {
    var row = document.createElement('div');
    row.className = 'level-row';

    var inp = document.createElement('input');
    inp.type = 'text';
    inp.value = name;
    inp.oninput = (function(idx) {
      return function() {
        levelNames[idx] = this.value;
        renderSingleParamTable(currentActivity);
      };
    })(i);

    var rmBtn = document.createElement('button');
    rmBtn.className = 'btn-small';
    rmBtn.textContent = '−';
    rmBtn.onclick = (function(idx) {
      return function() {
        levelNames.splice(idx, 1);
        if (levelNames.length === 0) levelNames = ['Reading 1'];
        renderLevelBuilder();
        renderSingleParamTable(currentActivity);
      };
    })(i);

    row.appendChild(inp);
    if (levelNames.length > 1) row.appendChild(rmBtn);
    div.appendChild(row);
  });

  var addBtn = document.createElement('button');
  addBtn.id = 'add-level-btn';
  addBtn.textContent = '+ Add Reading';
  addBtn.onclick = function() {
    levelNames.push('Reading ' + (levelNames.length + 1));
    renderLevelBuilder();
    renderSingleParamTable(currentActivity);
  };
  div.appendChild(addBtn);
}

// ── Single-param table: rows=coaches, cols=levels ──────────
function renderSingleParamTable(act) {
  var minV = act.min_value !== undefined && act.min_value !== null ? act.min_value : null;
  var maxV = act.max_value !== undefined && act.max_value !== null ? act.max_value : null;
  var unit = act.unit || '';

  // Header
  var headHtml = '<tr><th>Coach</th>';
  levelNames.forEach(function(n) {
    headHtml += '<th>' + escHtml(n) + (unit ? '<br/><small>' + escHtml(unit) + '</small>' : '') + '</th>';
  });
  headHtml += '</tr>';
  document.getElementById('table-head').innerHTML = headHtml;

  // Body
  var bodyHtml = '';
  coaches.forEach(function(c) {
    bodyHtml += '<tr><td>' + escHtml(c) + '</td>';
    levelNames.forEach(function(n, i) {
      var id = 'inp_' + c + '_' + i;
      bodyHtml += '<td><input type="number" step="any" id="' + id + '"'
        + ' placeholder="' + escHtml(unit) + '"'
        + ' oninput="onInputChange(this,' + (minV !== null ? minV : 'null') + ',' + (maxV !== null ? maxV : 'null') + ')"'
        + ' /></td>';
    });
    bodyHtml += '</tr>';
  });
  document.getElementById('table-body').innerHTML = bodyHtml;
  updateSubmitButton();
}

// ── Multi-param table: rows=coaches, cols=params ───────────
function renderMultiParamTable(plist) {
  // Header
  var headHtml = '<tr><th>Coach</th>';
  plist.forEach(function(p) {
    headHtml += '<th>' + escHtml(p.param) + (p.unit ? '<br/><small>' + escHtml(p.unit) + '</small>' : '') + '</th>';
  });
  headHtml += '</tr>';
  document.getElementById('table-head').innerHTML = headHtml;

  // Body
  var bodyHtml = '';
  coaches.forEach(function(c) {
    bodyHtml += '<tr><td>' + escHtml(c) + '</td>';
    plist.forEach(function(p, i) {
      var id = 'inp_' + c + '_' + i;
      var mn = (p.min !== undefined && p.min !== null) ? p.min : null;
      var mx = (p.max !== undefined && p.max !== null) ? p.max : null;
      bodyHtml += '<td><input type="number" step="any" id="' + id + '"'
        + ' placeholder="' + escHtml(p.unit || '') + '"'
        + ' oninput="onInputChange(this,' + (mn !== null ? mn : 'null') + ',' + (mx !== null ? mx : 'null') + ')"'
        + ' /></td>';
    });
    bodyHtml += '</tr>';
  });
  document.getElementById('table-body').innerHTML = bodyHtml;
  updateSubmitButton();
}

// ── Range check + submit enable/disable ───────────────────
function onInputChange(el, min, max) {
  var v = parseFloat(el.value);
  el.classList.remove('out-of-range', 'in-range');
  if (!isNaN(v) && el.value !== '') {
    var bad = (min !== null && v < min) || (max !== null && v > max);
    el.classList.add(bad ? 'out-of-range' : 'in-range');
  }
  updateSubmitButton();
}

function updateSubmitButton() {
  var inputs = document.querySelectorAll('input[type=number]');
  var allFilled = Array.from(inputs).every(function(i) { return i.value !== ''; });
  document.getElementById('submit-btn').disabled = !allFilled;
}

// ── Submit — collect all values, send to bot ──────────────
document.getElementById('submit-btn').addEventListener('click', function() {
  var data = { activity_id: activityId, readings: {} };
  var hasOutOfRange = false;

  coaches.forEach(function(c) {
    data.readings[c] = {};

    if (paramsList && paramsList.length > 0) {
      // Multi-param: keys are param names (pH, TDS, Glycol, MR, BP, BC-AR)
      paramsList.forEach(function(p, i) {
        var el = document.getElementById('inp_' + c + '_' + i);
        var val = parseFloat(el.value);
        data.readings[c][p.param] = val;
        if (el.classList.contains('out-of-range')) hasOutOfRange = true;
      });
    } else {
      // Single-param: keys are level names (Reading 1, Strip 1, etc.)
      levelNames.forEach(function(n, i) {
        var el = document.getElementById('inp_' + c + '_' + i);
        var val = parseFloat(el.value);
        data.readings[c][n] = val;
        if (el.classList.contains('out-of-range')) hasOutOfRange = true;
      });
    }
  });

  // Warn if out-of-range but still allow submit
  if (hasOutOfRange) {
    var errEl = document.getElementById('error-msg');
    errEl.textContent = 'Warning: Some values are out of range. Supervisor will be alerted.';
    errEl.style.display = 'block';
  }

  // Send JSON to bot
  tg.sendData(JSON.stringify(data));
});

// ── Utility ───────────────────────────────────────────────
function escHtml(str) {
  if (!str) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}
