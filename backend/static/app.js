/* Painel do monitor de nível - JavaScript puro, sem bibliotecas externas.
 * Faz polling de /api/status e /api/readings a cada 2 s. */
(function () {
  'use strict';
  const $ = (id) => document.getElementById(id);
  const POLL_MS = 2000;
  const STATE_PT = { NORMAL: 'NORMAL', ATTENTION: 'ATENÇÃO', ALERT: 'ALERTA', FAULT: 'FALHA' };
  let thresholds = { attention_cm: 8, alert_cm: 12 };
  let staleAfter = 15;
  let selectedDevice = null;
  let activeTrial = null;
  let readings = [];

  const fmt = (v, d = 1) => (v === null || v === undefined || Number.isNaN(v)) ? '--' : Number(v).toFixed(d);
  const fmtTime = (iso) => iso ? iso.replace('T', ' ').replace(/\+00:00$/, ' UTC') : '--';

  async function getJSON(url, opts) {
    const r = await fetch(url, opts);
    if (!r.ok) { const t = await r.text(); throw new Error(r.status + ' ' + t); }
    return r.json();
  }

  function setBadge(source, stale) {
    const b = $('mode-badge');
    b.className = 'badge';
    if (!source) { b.classList.add('badge-none'); b.textContent = 'SEM DADOS'; return; }
    if (source === 'simulated') { b.classList.add('badge-sim'); b.textContent = 'MODO SIMULADO'; }
    else { b.classList.add('badge-real'); b.textContent = 'MODO REAL (ESP32)'; }
    if (stale) b.textContent += ' · SEM ATUALIZAÇÃO';
  }

  function renderDevice(dev) {
    const last = dev ? dev.last : null;
    setBadge(last ? last.source : null, dev ? dev.stale : false);
    const cards = document.querySelectorAll('.card');
    cards.forEach(c => c.classList.toggle('stale', !!(dev && dev.stale)));
    if (!last) return;
    const sd = $('state-device'); sd.textContent = STATE_PT[last.device_state] || last.device_state; sd.className = 'value state ' + last.device_state;
    const ss = $('state-server'); ss.textContent = STATE_PT[last.server_state] || last.server_state; ss.className = 'value state ' + last.server_state;
    $('level').textContent = last.quality === 'ok' ? fmt(last.level_cm) : 'FALHA';
    $('distance').textContent = last.distance_mm === null ? '--' : last.distance_mm;
    $('ref-distance').textContent = last.ref_distance_mm ? 'referência (sensor→fundo): ' + last.ref_distance_mm + ' mm' : '';
    $('rate').textContent = fmt(last.rate_cm_min, 2);
    $('rate-server').textContent = 'servidor: ' + fmt(last.server_rate_cm_min, 2) + ' cm/min (pelo horário de recebimento)';
    $('last-time').textContent = fmtTime(last.received_at);
    $('age').textContent = 'há ' + fmt(dev.age_s, 0) + ' s' + (dev.stale ? ' — SEM ATUALIZAÇÃO (limite ' + staleAfter + ' s)' : '') +
      ' · seq ' + last.seq + ' · boot ' + last.boot_session + ' · uptime ' + Math.round(last.uptime_ms / 1000) + ' s';
    $('quality').textContent = last.quality;
    $('frames').textContent = (last.frames_ok !== null ? 'quadros ok/ruins: ' + last.frames_ok + '/' + last.frames_bad : '') +
      (last.rssi !== null && last.rssi !== undefined ? ' · RSSI ' + last.rssi + ' dBm' : '') +
      (last.firmware ? ' · fw ' + last.firmware : '');
    $('thresholds').textContent = 'dispositivo: atenção ' + fmt(last.attention_cm) + ' / alerta ' + fmt(last.alert_cm) +
      ' cm · servidor: ' + fmt(thresholds.attention_cm) + ' / ' + fmt(thresholds.alert_cm) + ' cm';
    const p = dev.prediction;
    if (!p || !p.available) { $('ml').textContent = 'modelo indisponível (painel funciona sem ele)'; $('ml-info').textContent = 'treine com ml/train.py para habilitar'; }
    else if (p.probability === null) { $('ml').textContent = p.label.replace(/_/g, ' '); $('ml-info').textContent = p.info ? (p.info.name + ' · ' + p.info.data_kind) : ''; }
    else {
      $('ml').textContent = (p.label === 'atingira_alerta' ? 'ATINGIRÁ alerta em ' : 'não deve atingir alerta em ') + p.horizon_s + ' s (p=' + fmt(p.probability, 2) + ')';
      $('ml-info').textContent = (p.info ? p.info.name + ' · ' + p.info.data_kind + ' · ' : '') + 'experimental';
    }
    activeTrial = dev.trial && !dev.trial.ended_at ? dev.trial : null;
    renderTrial();
  }

  function renderTrial() {
    const box = $('trial-current');
    if (activeTrial) {
      box.textContent = 'Ensaio ativo: ' + activeTrial.name + ' [' + activeTrial.id + '] · cenário: ' + (activeTrial.scenario || '-') +
        ' · origem: ' + (activeTrial.source === 'simulated' ? 'SIMULADO' : 'REAL') + ' · início ' + fmtTime(activeTrial.started_at) + ' · ' + activeTrial.readings + ' leituras';
      $('trial-end').disabled = false; $('export-trial').disabled = false;
    } else {
      box.textContent = 'nenhum ensaio ativo para este dispositivo';
      $('trial-end').disabled = true; $('export-trial').disabled = true;
    }
  }

  function renderReadingsTable() {
    const tb = $('readings-table').querySelector('tbody');
    tb.innerHTML = '';
    readings.slice(-25).reverse().forEach(r => {
      const tr = document.createElement('tr');
      if (r.source === 'simulated') tr.classList.add('sim');
      if (r.quality !== 'ok') tr.classList.add('fault');
      tr.innerHTML = '<td>' + fmtTime(r.received_at) + '</td><td>' + r.seq + '</td><td>' + (r.distance_mm ?? '--') + '</td><td>' +
        (r.quality === 'ok' ? fmt(r.level_cm) : 'FALHA') + '</td><td>' + fmt(r.rate_cm_min, 2) + '</td><td>' + r.quality + '</td><td>' +
        STATE_PT[r.device_state] + '</td><td>' + STATE_PT[r.server_state] + '</td><td>' + (r.source === 'simulated' ? 'SIM' : 'REAL') + '</td>';
      tb.appendChild(tr);
    });
  }

  // ------------------------------------------------------------ gráfico
  function drawChart() {
    const canvas = $('chart');
    const dpr = window.devicePixelRatio || 1;
    const W = canvas.clientWidth, H = canvas.clientHeight;
    canvas.width = W * dpr; canvas.height = H * dpr;
    const ctx = canvas.getContext('2d'); ctx.scale(dpr, dpr);
    ctx.clearRect(0, 0, W, H);
    const pad = { l: 48, r: 16, t: 12, b: 28 };
    const pts = readings.filter(r => r.quality === 'ok' && r.level_cm !== null);
    const faults = readings.filter(r => r.quality !== 'ok');
    if (readings.length === 0) { ctx.fillStyle = '#6b7280'; ctx.font = '14px system-ui'; ctx.fillText('sem leituras', pad.l, H / 2); return; }
    const t0 = readings[0].received_epoch, t1 = readings[readings.length - 1].received_epoch;
    const tspan = Math.max(t1 - t0, 10);
    let ymax = Math.max(thresholds.alert_cm * 1.25, ...pts.map(p => p.level_cm)); let ymin = Math.min(0, ...pts.map(p => p.level_cm));
    ymax = Math.ceil(ymax + 1); ymin = Math.floor(ymin - 1);
    const x = (t) => pad.l + (t - t0) / tspan * (W - pad.l - pad.r);
    const y = (v) => pad.t + (ymax - v) / (ymax - ymin) * (H - pad.t - pad.b);
    // grade e eixo y
    ctx.strokeStyle = '#e2e6ea'; ctx.fillStyle = '#6b7280'; ctx.font = '11px system-ui'; ctx.lineWidth = 1;
    const step = (ymax - ymin) > 30 ? 10 : (ymax - ymin) > 12 ? 5 : 2;
    for (let v = ymin; v <= ymax; v += step) { ctx.beginPath(); ctx.moveTo(pad.l, y(v)); ctx.lineTo(W - pad.r, y(v)); ctx.stroke(); ctx.fillText(v + ' cm', 4, y(v) + 4); }
    // eixo x (horários)
    const nTicks = 5;
    for (let i = 0; i <= nTicks; i++) {
      const t = t0 + tspan * i / nTicks; const d = new Date(t * 1000);
      ctx.fillText(d.toLocaleTimeString('pt-BR'), x(t) - 24, H - 8);
    }
    // limiares
    const dash = (v, color) => { ctx.save(); ctx.setLineDash([6, 4]); ctx.strokeStyle = color; ctx.beginPath(); ctx.moveTo(pad.l, y(v)); ctx.lineTo(W - pad.r, y(v)); ctx.stroke(); ctx.restore(); };
    dash(thresholds.attention_cm, '#d9a400'); dash(thresholds.alert_cm, '#d2342c');
    // falhas: marcas verticais cinza
    ctx.strokeStyle = '#9ca3af';
    faults.forEach(f => { ctx.beginPath(); ctx.moveTo(x(f.received_epoch), pad.t); ctx.lineTo(x(f.received_epoch), H - pad.b); ctx.stroke(); });
    // linha do nível, quebrando em lacunas (> 3x intervalo típico) ou falhas
    ctx.strokeStyle = pts.length && pts[pts.length - 1].source === 'simulated' ? '#7c3aed' : '#2563eb'; ctx.lineWidth = 2; ctx.beginPath();
    let prev = null;
    pts.forEach(p => {
      if (prev && (p.received_epoch - prev.received_epoch > 20 || p.boot_session !== prev.boot_session)) ctx.moveTo(x(p.received_epoch), y(p.level_cm));
      else if (!prev) ctx.moveTo(x(p.received_epoch), y(p.level_cm));
      else ctx.lineTo(x(p.received_epoch), y(p.level_cm));
      prev = p;
    });
    ctx.stroke();
    // pontos coloridos pelo estado do servidor
    const col = { NORMAL: '#1e9e4a', ATTENTION: '#d9a400', ALERT: '#d2342c', FAULT: '#6b7280' };
    pts.forEach(p => { ctx.fillStyle = col[p.server_state] || '#2563eb'; ctx.beginPath(); ctx.arc(x(p.received_epoch), y(p.level_cm), 3, 0, Math.PI * 2); ctx.fill(); });
  }

  // ------------------------------------------------------------ polling
  async function refresh() {
    try {
      const st = await getJSON('/api/status');
      thresholds = st.thresholds; staleAfter = st.stale_after_s;
      $('server-info').textContent = 'servidor: ' + fmtTime(st.server_time) + ' · ' + st.devices.length + ' dispositivo(s)';
      const sel = $('device-select');
      const ids = st.devices.map(d => d.device_id);
      if (sel.options.length !== ids.length || [...sel.options].some((o, i) => o.value !== ids[i])) {
        sel.innerHTML = ''; ids.forEach(id => { const o = document.createElement('option'); o.value = id; o.textContent = id; sel.appendChild(o); });
        if (selectedDevice && ids.includes(selectedDevice)) sel.value = selectedDevice;
      }
      if (!selectedDevice || !ids.includes(selectedDevice)) selectedDevice = ids[0] || null;
      if (selectedDevice) sel.value = selectedDevice;
      const dev = st.devices.find(d => d.device_id === selectedDevice) || null;
      renderDevice(dev);
      if (selectedDevice) {
        const rd = await getJSON('/api/readings?device_id=' + encodeURIComponent(selectedDevice) + '&limit=300');
        readings = rd.readings;
      } else readings = [];
      renderReadingsTable(); drawChart();
    } catch (e) {
      $('server-info').textContent = 'erro ao consultar o backend: ' + e.message;
    }
  }

  async function loadTrials() {
    try {
      const t = await getJSON('/api/trials');
      const tb = $('trials-table').querySelector('tbody'); tb.innerHTML = '';
      t.trials.slice(0, 10).forEach(tr => {
        const row = document.createElement('tr');
        row.innerHTML = '<td>' + tr.id + '</td><td>' + tr.name + '</td><td>' + (tr.scenario || '-') + '</td><td>' + (tr.source === 'simulated' ? 'SIM' : 'REAL') +
          '</td><td>' + fmtTime(tr.started_at) + '</td><td>' + (tr.ended_at ? fmtTime(tr.ended_at) : '<b>ativo</b>') + '</td><td>' + tr.readings +
          '</td><td><a href="/api/export.csv?trial_id=' + tr.id + '">CSV</a></td>';
        tb.appendChild(row);
      });
    } catch (e) { /* já reportado em refresh */ }
  }

  $('device-select').addEventListener('change', (e) => { selectedDevice = e.target.value; refresh(); });
  $('trial-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    try {
      await getJSON('/api/trials', { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: $('trial-name').value, scenario: $('trial-scenario').value, source: $('trial-source').value }) });
      $('trial-name').value = ''; await loadTrials(); await refresh();
    } catch (err) { alert('erro ao criar ensaio: ' + err.message); }
  });
  $('trial-end').addEventListener('click', async () => {
    if (!activeTrial) return;
    try { await getJSON('/api/trials/' + activeTrial.id + '/end', { method: 'POST' }); await loadTrials(); await refresh(); }
    catch (err) { alert('erro ao encerrar: ' + err.message); }
  });
  $('export-all').addEventListener('click', () => { window.location = '/api/export.csv'; });
  $('export-device').addEventListener('click', () => { if (selectedDevice) window.location = '/api/export.csv?device_id=' + encodeURIComponent(selectedDevice); });
  $('export-trial').addEventListener('click', () => { if (activeTrial) window.location = '/api/export.csv?trial_id=' + activeTrial.id; });
  window.addEventListener('resize', drawChart);

  refresh(); loadTrials();
  setInterval(refresh, POLL_MS); setInterval(loadTrials, POLL_MS * 5);
})();
