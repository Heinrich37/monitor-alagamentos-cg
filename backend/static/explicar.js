/* Painel explicativo - JavaScript puro, sem bibliotecas externas.
 * Mostra, passo a passo e com os números reais, como a leitura do sensor
 * vira o aviso para as pessoas. Atualiza a cada 2 s. */
(function () {
  'use strict';
  const $ = (id) => document.getElementById(id);
  const POLL_MS = 2000;
  const STATE_PT = { NORMAL: 'NORMAL', ATTENTION: 'ATENÇÃO', ALERT: 'ALERTA', FAULT: 'FALHA' };
  const QUALITY_PT = {
    ok: 'leitura boa',
    timeout: 'o eco não voltou: sensor sem energia, fio solto ou nada na frente',
    unstable: 'as 5 medidas deram valores muito diferentes (eco da parede, água agitada ou sensor balançando)',
    out_of_range: 'distância impossível para o recipiente (além do fundo ou perto demais do sensor)',
    no_frame: 'o sensor não enviou dados', bad_checksum: 'dados chegaram corrompidos',
    simulated_fault: 'falha simulada',
  };
  let thresholds = { attention_cm: 8, alert_cm: 12 };
  let model = null;
  let readings = [];
  let device = null;

  const num = (v, d = 1) => (v === null || v === undefined || Number.isNaN(Number(v))) ? '--' : Number(v).toFixed(d).replace('.', ',');
  const pct = (p) => (p === null || p === undefined) ? '--' : Math.round(p * 100) + '%';
  const secs = (s) => {
    if (s === null || s === undefined) return null;
    if (s < 60) return Math.max(5, Math.round(s)) + ' s';
    return Math.round(s / 60) + ' min';
  };
  const esc = (t) => String(t).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

  async function getJSON(url, opts) {
    const r = await fetch(url, opts);
    if (!r.ok) throw new Error(r.status + ' ' + (await r.text()));
    return r.json();
  }

  // ------------------------------------------------------------ aviso
  const STATE_WORD = { normal: 'Normal', atencao: 'Atenção', pre_alerta: 'Pré-alerta', alerta: 'Alerta',
    falha: 'Falha no sensor', sem_dados: 'Sem atualização' };

  function renderAdvice(adv) {
    document.body.dataset.level = adv ? adv.level : 'sem_dados';
    const word = !adv ? 'Aguardando leituras' : adv.level === 'sem_dados' ? adv.title : (STATE_WORD[adv.level] || adv.title);
    const title = $('advice-title');
    if (title.textContent !== word) {
      title.textContent = word;
      // a primeira palavra aparece direto; a animação só marca uma MUDANÇA de estado
      if (title.dataset.ready) { title.classList.remove('wipe'); void title.offsetWidth; title.classList.add('wipe'); }
      title.dataset.ready = '1';
    }
    $('advice-msg').textContent = adv ? adv.message : 'Ligue o ESP32 ou rode o simulador.';
    $('advice-action').textContent = adv ? adv.action : '';
    $('advice-basis').innerHTML = adv && adv.basis ? adv.basis.map(b => '<span>' + esc(b) + '</span>').join('') : '';
  }

  function setBadge(dev) {
    const b = $('mode-badge');
    b.className = 'plaque';
    if (!dev) { b.classList.add('plaque-none'); b.textContent = 'sem dados'; return; }
    if (dev.source === 'simulated') { b.classList.add('plaque-sim'); b.textContent = 'simulação'; }
    else { b.classList.add('plaque-real'); b.textContent = 'ao vivo · ESP32'; }
    if (dev.stale) { b.classList.add('stale'); b.textContent += ' · parado'; }
  }

  // ------------------------------------------------------------ a calçada
  // Escala da tela: 0 a 1,5 × alerta; a água ocupa no máximo 72 % da altura.
  const SEA_MAX = 90;   // % da altura do palco das ondas
  let rulerFor = null;
  const seaPct = (cm) => Math.max(0, Math.min(1, cm / (thresholds.alert_cm * 1.5))) * SEA_MAX;

  function buildRuler() {
    const key = thresholds.attention_cm + '/' + thresholds.alert_cm;
    if (rulerFor === key) return;
    rulerFor = key;
    const top = thresholds.alert_cm * 1.5;
    let html = '';
    for (let cm = 0; cm <= top + 0.01; cm += 2) {
      const major = cm % 4 === 0;
      html += '<i class="' + (major ? 'major' : '') + '" style="bottom:' + seaPct(cm) + '%">' + (major ? '<b>' + cm + '</b>' : '') + '</i>';
    }
    $('ruler').innerHTML = html;
    $('band-attn').style.setProperty('--b', seaPct(thresholds.attention_cm) + '%');
    $('band-alert').style.setProperty('--b', seaPct(thresholds.alert_cm) + '%');
    $('band-attn').querySelector('span').textContent = 'atenção ' + num(thresholds.attention_cm, 0) + ' cm';
    $('band-alert').querySelector('span').textContent = 'alerta ' + num(thresholds.alert_cm, 0) + ' cm';
  }

  function renderSea(dev) {
    buildRuler();
    const last = dev ? dev.last : null;
    const ok = last && last.quality === 'ok' && last.level_cm !== null && !dev.stale;
    // a água leva o tempo entre duas leituras para chegar ao nível novo: sobe sem degraus
    const valid = readings.filter(r => r.quality === 'ok');
    const dt = valid.length >= 2 ? valid[valid.length - 1].received_epoch - valid[valid.length - 2].received_epoch : 5;
    // só mexe no estilo quando o valor muda: reescrever o mesmo valor reiniciaria a transição
    const t = Math.max(1.5, Math.min(8, Math.round(dt))) + 's';
    const h = (ok ? seaPct(last.level_cm).toFixed(1) : '0') + '%';
    const stage = $('stage');
    stage.style.setProperty('--sb', ($('sensor').offsetTop + $('sensor').offsetHeight) + 'px');
    stage.style.setProperty('--b-alert', seaPct(thresholds.alert_cm) + '%');
    stage.style.setProperty('--rise', Math.max(60, stage.clientHeight * parseFloat(h) / 100) + 'px');
    if (stage.dataset.h !== h) {
      if (stage.dataset.t !== t) { stage.style.setProperty('--sea-t', t); stage.dataset.t = t; }
      stage.style.setProperty('--sea-h', h); stage.dataset.h = h;
    }
    // cota: distância que o sensor mediu até a água
    $('measure-label').innerHTML = ok ? last.distance_mm + ' mm<small>do sensor até a água</small>'
      : (last ? 'sem eco<small>o sensor não mediu a água</small>' : '--');
    $('surface-cm').textContent = ok ? num(last.level_cm) + ' cm' : '--';
    // contagem regressiva no pré-alerta
    const adv = dev && dev.advice ? dev.advice.level : null;
    const eta = last && last.eta_s !== null && last.eta_s !== undefined ? last.eta_s : (dev && dev.prediction ? dev.prediction.eta_s : null);
    countdownAt = (adv === 'pre_alerta' && eta !== null && eta !== undefined) ? last.received_epoch * 1000 + eta * 1000 : null;
    tickCountdown();
    if (ok) tweenLevel(last.level_cm); else { shownLevel = null; $('hero-level').textContent = 'sem medida'; }
    $('hero-level').classList.toggle('nolevel', !ok);
    $('hero-note').textContent = !last ? '' : dev.stale ? 'o ponto parou de enviar leituras'
      : ok ? 'medido há ' + Math.round(dev.age_s) + ' s' : 'sem medida confiável: o nível não é mostrado';
  }

  let countdownAt = null;
  function tickCountdown() {
    const box = $('countdown');
    if (!countdownAt) { box.hidden = true; return; }
    const left = Math.round((countdownAt - Date.now()) / 1000);
    box.hidden = false;
    $('countdown-s').textContent = left > 0 ? '~' + left + ' s' : 'agora';
  }
  setInterval(tickCountdown, 500);

  // ------------------------------------------------------------ fluxo
  function renderFlow(dev) {
    const last = dev ? dev.last : null;
    const p = dev ? dev.prediction : null;
    const ok = last && last.quality === 'ok';
    ['st-sensor', 'st-level', 'st-rule', 'st-trend', 'st-ia'].forEach(id => $(id).classList.toggle('bad', !!last && !ok));
    if (!last) return;

    // 1. sensor
    $('v-sensor').textContent = last.distance_mm !== null ? last.distance_mm + ' mm' : 'sem medida';
    const isHc = (last.firmware || '').startsWith('1.1') || (last.firmware || '').startsWith('1.2');
    $('e-sensor').textContent = (isHc ? 'HC-SR04: 5 medidas de ultrassom, usa a do meio (mediana). Ecos: ' +
      (last.frames_ok ?? '-') + ' de ' + ((last.frames_ok ?? 0) + (last.frames_bad ?? 0)) + '. ' : '') +
      (ok ? 'Qualidade: ' + QUALITY_PT.ok + '.' : 'Problema: ' + (QUALITY_PT[last.quality] || last.quality) + '.');

    // 2. nível
    if (ok) {
      $('v-level').textContent = num(last.level_cm) + ' cm';
      $('e-level').textContent = 'nível = (sensor→fundo − medida) ÷ 10 = (' + last.ref_distance_mm + ' − ' + last.distance_mm + ') ÷ 10';
    } else {
      $('v-level').textContent = 'FALHA';
      $('e-level').textContent = 'Sem medida confiável o sistema NÃO mostra nível zero: mostra FALHA.';
    }

    // 3. limites
    $('v-rule').textContent = STATE_PT[last.server_state] || last.server_state;
    $('v-rule').className = 'slab-v state ' + last.server_state;
    $('e-rule').textContent = 'Atenção a partir de ' + num(thresholds.attention_cm, 0) + ' cm, alerta a partir de ' +
      num(thresholds.alert_cm, 0) + ' cm. Regra fixa, igual a um alarme comum.';

    // 4. tendência
    const f = p && p.features;
    if (ok && f) {
      const rate = f.rate_window_cm_min;
      $('v-trend').textContent = (rate >= 0 ? '+' : '') + num(rate, 1) + ' cm/min';
      const eta = last.eta_s !== null && last.eta_s !== undefined ? last.eta_s : p.eta_s;
      if (last.level_cm >= thresholds.alert_cm) $('e-trend').textContent = 'Já está no alerta.';
      else if (eta !== null && eta !== undefined) $('e-trend').textContent = 'Faltam ' + num(f.margin_to_alert_cm) +
        ' cm. Neste ritmo, chega ao alerta em ' + secs(eta) + ' (faltam ÷ velocidade).';
      else $('e-trend').textContent = 'Faltam ' + num(f.margin_to_alert_cm) + ' cm. Não está subindo: sem estimativa de tempo.';
    } else {
      $('v-trend').textContent = '--';
      $('e-trend').textContent = ok ? 'Aguardando mais leituras.' : 'Sem tendência enquanto houver falha.';
    }

    // 5. IA
    const devProb = last.device_prob;
    const thr = p && p.threshold !== null ? p.threshold : (model ? model.threshold : 0.5);
    if (ok && (devProb !== null && devProb !== undefined || (p && p.probability !== null))) {
      const main = devProb !== null && devProb !== undefined ? devProb : p.probability;
      $('v-ia').textContent = pct(main) + ' de chance';
      $('e-ia').innerHTML = 'de chegar ao alerta nos próximos ' + (p ? p.horizon_s : 30) + ' s. ' +
        (devProb !== null && devProb !== undefined ? '<b>Calculado no próprio ESP32</b>' : 'Calculado no servidor') +
        (p && p.probability !== null && devProb !== null && devProb !== undefined ? ' (servidor: ' + pct(p.probability) + ')' : '') +
        '. Pré-alerta a partir de ' + pct(thr) + '.';
    } else if (ok && last.level_cm >= thresholds.alert_cm) {
      $('v-ia').textContent = '—'; $('e-ia').textContent = 'Já está no alerta: não há o que prever.';
    } else {
      $('v-ia').textContent = '--';
      $('e-ia').textContent = ok ? (model && model.available ? 'Aguardando mais leituras.' : 'Modelo não treinado (rode ml/train.py).')
        : 'Sem previsão durante falha: a falha nunca vira "risco baixo".';
    }

    // 6. aviso: LEDs como no ESP32
    const adv = dev.advice || {};
    const g = $('led-g'), y = $('led-y'), r = $('led-r');
    [g, y, r].forEach(l => { l.className = 'led ' + l.id.slice(-1); });
    if (adv.level === 'falha') { y.classList.add('on', 'blink'); r.classList.add('on', 'blink'); }
    else if (last.server_state === 'ALERT') r.classList.add('on');
    else {
      if (last.server_state === 'ATTENTION') y.classList.add('on'); else if (ok) g.classList.add('on');
      if (adv.level === 'pre_alerta') r.classList.add('on', 'fast');
    }
    const leds = { falha: 'vermelho e amarelo piscando = FALHA', alerta: 'vermelho aceso = ALERTA',
      pre_alerta: 'vermelho piscando rápido = PRÉ-ALERTA', atencao: 'amarelo aceso = ATENÇÃO', normal: 'verde aceso = NORMAL',
      sem_dados: 'sem atualização do ponto' };
    $('e-warn').textContent = 'Na placa: ' + (leds[adv.level] || '--') + '. Os LEDs funcionam mesmo sem internet.';
  }

  // ------------------------------------------------------- caminho
  let lastLevel = null;
  function markPath(dev) {
    const level = dev && dev.advice ? dev.advice.level : 'sem_dados';
    const who = { falha: 'st-sensor', normal: 'st-rule', atencao: 'st-rule', alerta: 'st-rule', pre_alerta: 'st-ia' }[level];
    ['st-sensor', 'st-level', 'st-rule', 'st-trend', 'st-ia', 'st-warn'].forEach(id => $(id).classList.toggle('decides', id === who));
    if (lastLevel !== null && level !== lastLevel) {
      const flow = $('flow');
      flow.classList.remove('run'); void flow.offsetWidth; flow.classList.add('run');
    }
    lastLevel = level;
  }

  // ------------------------------------------------------- sensor ao vivo
  function renderPings(dev) {
    const last = dev ? dev.last : null;
    const box = $('pings'), verdict = $('pings-verdict');
    if (!last) return;
    const age = Math.round(dev.age_s);
    $('conn').textContent = 'via ' + (last.via === 'usb' ? 'cabo USB' : 'Wi-Fi') + ' · fw ' + (last.firmware || '-') +
      ' · leitura nº ' + last.seq + ' · há ' + age + ' s' + (dev.stale ? ' (SEM ATUALIZAÇÃO)' : '');
    let pings = null;
    try { pings = last.pings ? JSON.parse(last.pings) : null; } catch (e) { pings = null; }
    if (!pings || !pings.length) {
      box.innerHTML = '<p class="meta">' + (last.source === 'simulated' ? 'O simulador não tem sensor de verdade, então não há medidas brutas para mostrar.' : 'Este firmware não envia as medidas brutas (precisa da versão 1.3.0).') + '</p>';
      verdict.textContent = ''; return;
    }
    const ref = last.ref_distance_mm || 0;
    const maxv = Math.max(ref * 1.15, ...pings, 100);
    const sorted = pings.filter(v => v > 0).slice().sort((a, b) => a - b);
    let medianIdx = -1;
    if (last.quality === 'ok' && last.distance_mm !== null) {
      let best = Infinity;
      pings.forEach((v, i) => { const d = Math.abs(v - last.distance_mm); if (v > 0 && d < best) { best = d; medianIdx = i; } });
    }
    box.innerHTML = pings.map((v, i) => {
      const miss = v === 0;
      const w = miss ? 0 : Math.min(100, v / maxv * 100);
      const refMark = ref ? '<div class="ref" style="left:' + Math.min(100, ref / maxv * 100) + '%" title="fundo do recipiente"></div>' : '';
      return '<div class="ping-row' + (miss ? ' miss' : '') + (i === medianIdx ? ' median' : '') + '"><div>medida ' + (i + 1) + '</div>' +
        '<div class="ping-bar"><div class="fill" style="width:' + w + '%"></div>' + refMark + '</div>' +
        '<div>' + (miss ? 'sem eco' : '<b>' + v + ' mm</b>') + (i === medianIdx ? ' · usada' : '') + '</div></div>';
    }).join('') + (ref ? '<div class="muted">linha vermelha = fundo do recipiente (' + ref + ' mm, REF_DISTANCE_MM)</div>' : '');
    const spread = sorted.length > 1 ? sorted[sorted.length - 1] - sorted[0] : 0;
    const msgs = {
      ok: 'Leitura boa: ' + sorted.length + ' de ' + pings.length + ' ecos, diferença de ' + spread + ' mm entre elas.',
      timeout: 'FALHA: só ' + sorted.length + ' de ' + pings.length + ' ecos voltaram (mínimo 3).',
      unstable: 'FALHA: as medidas variaram ' + spread + ' mm entre si (máximo 30 mm).',
      out_of_range: 'FALHA: o sensor mediu ' + (last.distance_mm ?? sorted[Math.floor(sorted.length / 2)] ?? '?') +
        ' mm, mais longe que o fundo (' + ref + ' mm). Prenda o sensor sobre o recipiente e ajuste REF_DISTANCE_MM.',
    };
    verdict.textContent = msgs[last.quality] || ('Qualidade: ' + last.quality);
    verdict.style.color = last.quality === 'ok' ? 'var(--green-text)' : 'var(--red)';
  }

  async function loadSerial() {
    try {
      const d = await getJSON('/api/devicelog?limit=80');
      const pre = $('serial');
      if (!d.lines.length) return;
      const atBottom = pre.scrollTop + pre.clientHeight >= pre.scrollHeight - 20;
      pre.textContent = d.lines.map(l => l.line).join('\n');
      if (atBottom) pre.scrollTop = pre.scrollHeight;
      const age = Math.round(Date.now() / 1000 - d.last_t);
      $('serial-age').textContent = age <= 10 ? 'ao vivo pelo cabo USB' : 'última mensagem há ' + age + ' s';
    } catch (e) { /* silencioso */ }
  }

  // ------------------------------------------------------------ por quê
  function renderWhy(p) {
    const box = $('why');
    if (!p || !p.contributions) { box.innerHTML = '<div class="muted">sem previsão agora (falha, já em alerta ou poucas leituras)</div>'; return; }
    const items = p.contributions.slice().sort((a, b) => Math.abs(b.contribution) - Math.abs(a.contribution));
    const maxAbs = Math.max(0.5, ...items.map(i => Math.abs(i.contribution)));
    box.innerHTML = items.map(i => {
      const w = Math.min(50, Math.abs(i.contribution) / maxAbs * 50);
      const pos = i.contribution >= 0;
      const style = pos ? 'left:50%;width:' + w + '%;background:var(--red)' : 'right:50%;width:' + w + '%;background:var(--green)';
      return '<div class="why-row"><div>' + esc(i.label) + ': <b>' + num(i.value, i.name === 'n_valid' ? 0 : 2) + '</b></div>' +
        '<div class="why-bar"><div class="mid"></div><div class="fill" style="' + style + '"></div></div>' +
        '<div class="' + (pos ? 'up' : 'down') + '">' + (pos ? '+' : '') + num(i.contribution, 2) + '</div></div>';
    }).join('');
  }

  function renderModel() {
    const card = $('model-card');
    if (!model || !model.available) { card.className = 'model-card warn'; card.textContent = 'A IA ainda não foi treinada.'; return; }
    const info = model.info || {};
    const valid = info.evaluation_valid;
    const real = (info.sources || []).includes('real') || /real/.test(info.data_kind || '');
    card.className = 'model-card' + (valid ? '' : ' warn');
    card.innerHTML = '<b>Situação do modelo:</b> ' + (valid
      ? 'treinado e avaliado com ' + (real ? 'ensaios reais da bancada' : 'os ensaios registrados') + '.'
      : 'versão de demonstração, treinada com ' + (real ? 'poucos ensaios' : 'dados simulados') +
        '. Os números de acerto só valem depois do treino com os ensaios reais da bancada.');
  }

  // ------------------------------------------------------------ gráfico
  function drawChart() {
    const canvas = $('chart');
    const dpr = window.devicePixelRatio || 1;
    const W = canvas.clientWidth, H = canvas.clientHeight;
    canvas.width = W * dpr; canvas.height = H * dpr;
    const ctx = canvas.getContext('2d'); ctx.scale(dpr, dpr);
    ctx.clearRect(0, 0, W, H);
    const pad = { l: 48, r: 16, t: 14, b: 28 };
    // só os últimos 10 minutos: leituras antigas do mesmo aparelho achatariam o gráfico
    const lastT = readings.length ? readings[readings.length - 1].received_epoch : 0;
    const rows = readings.filter(r => r.received_epoch >= lastT - 600).slice(-120);
    chartPts = [];
    if (!rows.length) { ctx.fillStyle = '#565249'; ctx.font = '14px "Segoe UI"'; ctx.fillText('sem leituras ainda', pad.l, H / 2); return; }
    const pts = rows.filter(r => r.quality === 'ok' && r.level_cm !== null);
    const t0 = rows[0].received_epoch, t1 = rows[rows.length - 1].received_epoch, span = Math.max(t1 - t0, 10);
    let ymax = Math.ceil(Math.max(thresholds.alert_cm * 1.25, ...pts.map(p => p.level_cm)) + 1);
    let ymin = Math.floor(Math.min(0, ...pts.map(p => p.level_cm)) - 1);
    const x = (t) => pad.l + (t - t0) / span * (W - pad.l - pad.r);
    const y = (v) => pad.t + (ymax - v) / (ymax - ymin) * (H - pad.t - pad.b);
    ctx.font = '12px Bahnschrift, "Segoe UI"'; ctx.fillStyle = '#565249'; ctx.strokeStyle = '#e2dccf'; ctx.lineWidth = 1;
    const step = (ymax - ymin) > 30 ? 10 : (ymax - ymin) > 12 ? 5 : 2;
    for (let v = ymin; v <= ymax; v += step) { ctx.beginPath(); ctx.moveTo(pad.l, y(v)); ctx.lineTo(W - pad.r, y(v)); ctx.stroke(); ctx.fillText(v + ' cm', 4, y(v) + 4); }
    for (let i = 0; i <= 4; i++) { const t = t0 + span * i / 4; ctx.fillText(new Date(t * 1000).toLocaleTimeString('pt-BR'), x(t) - 24, H - 8); }
    // faixas de pedra: atenção (ocre) e alerta (vermelha)
    const band = (v, color, label, ink) => { ctx.save(); ctx.fillStyle = color; ctx.fillRect(pad.l, y(v) - 2.5, W - pad.l - pad.r, 5);
      ctx.fillStyle = ink; ctx.fillText(label, pad.l + 6, y(v) + 16); ctx.restore(); };
    band(thresholds.attention_cm, '#c98f2e', 'atenção', '#85570f'); band(thresholds.alert_cm, '#b5402e', 'alerta', '#b5402e');
    // linha d'água contínua; leitura com falha INTERROMPE a linha (trecho pontilhado), nunca vira ponto
    ctx.strokeStyle = '#2f6f8f'; ctx.lineWidth = 3; ctx.lineJoin = 'round'; ctx.beginPath();
    let prev = null, broken = true;
    const gaps = [];
    rows.forEach(r => {
      const ok = r.quality === 'ok' && r.level_cm !== null;
      if (!ok) { if (prev && !broken) gaps.push([prev, null]); broken = true; return; }
      if (broken || !prev || r.received_epoch - prev.received_epoch > 20 || r.boot_session !== prev.boot_session) {
        if (prev && broken && gaps.length && gaps[gaps.length - 1][1] === null) gaps[gaps.length - 1][1] = r;
        ctx.moveTo(x(r.received_epoch), y(r.level_cm));
      } else ctx.lineTo(x(r.received_epoch), y(r.level_cm));
      prev = r; broken = false;
    });
    ctx.stroke();
    ctx.save(); ctx.setLineDash([2, 5]); ctx.strokeStyle = '#8d8677'; ctx.lineWidth = 2;
    gaps.forEach(([a, b]) => { ctx.beginPath(); ctx.moveTo(x(a.received_epoch), y(a.level_cm));
      ctx.lineTo(b ? x(b.received_epoch) : W - pad.r, b ? y(b.level_cm) : y(a.level_cm)); ctx.stroke(); });
    ctx.restore();
    const col = {};
    const thr = model && model.threshold !== undefined ? model.threshold : 0.5;
    pts.forEach(p => {
      const pre = p.prealert === 1 || (p.server_prob !== null && p.server_prob >= thr && p.server_state !== 'ALERT');
      ctx.fillStyle = col[p.server_state] || '#2f6f8f';
      ctx.beginPath(); ctx.arc(x(p.received_epoch), y(p.level_cm), 3, 0, Math.PI * 2); ctx.fill();
      chartPts.push({ x: x(p.received_epoch), y: y(p.level_cm), r: p });
      if (pre) { ctx.fillStyle = '#b5402e'; ctx.beginPath(); const px = x(p.received_epoch), py = y(p.level_cm) - 10;
        ctx.moveTo(px, py - 6); ctx.lineTo(px - 6, py + 4); ctx.lineTo(px + 6, py + 4); ctx.closePath(); ctx.fill(); }
    });
  }

  // ------------------------------------------------------- antecedência
  function trialName(t) {
    if (t.name && t.name !== 'null') return t.name;
    const hh = (t.started_at || '').slice(11, 16);
    return 'ensaio ' + (t.source === 'simulated' ? 'simulado' : 'real') + (hh ? ' das ' + hh + ' UTC' : '');
  }

  function leadMethod(label, m, reached, running) {
    let v = '—', cls = '';
    if (m) {
      if (!reached && running) { v = m.warned ? 'já avisou' : 'aguardando'; }
      else if (!reached) { v = m.false_alarm ? 'alarme falso' : 'sem alarme falso'; cls = m.false_alarm ? 'bad' : 'good'; }
      else if (m.lead_s > 0) { v = num(m.lead_s, 0) + ' s antes'; cls = 'good'; }
      else { v = 'só na hora'; }
    }
    return '<div class="lead-m ' + cls + '">' + label + '<strong>' + v + '</strong></div>';
  }

  async function loadLead() {
    try {
      const d = await getJSON('/api/leadtime/recent?limit=6');
      const list = $('lead-list');
      list.innerHTML = d.items.map(it => {
        const r = it.result, m = r.methods, running = !it.trial.ended_at;
        const reach = r.started_in_alert ? 'já começou no alerta' : r.reached_alert ? 'chegou ao alerta'
          : running ? 'em andamento' : 'não chegou ao alerta';
        return '<li class="lead"><div class="lead-top"><b>' + esc(trialName(it.trial)) + '</b>' +
          '<span class="lead-src">' + (it.trial.source === 'simulated' ? 'simulação' : 'real') + '</span>' +
          '<span class="lead-reach">' + reach + '</span></div><div class="lead-methods">' +
          leadMethod('IA no ESP32', m.ia_esp32, r.reached_alert, running) +
          leadMethod('IA no servidor', m.ia_servidor, r.reached_alert, running) +
          leadMethod('Tendência', m.tendencia, r.reached_alert, running) + '</div></li>';
      }).join('') || '<li class="meta">Nenhum ensaio ainda. Crie um ensaio no painel completo e encha o recipiente.</li>';
      const cur = device && device.trial ? d.items.find(i => i.trial.id === device.trial.id) : null;
      const box = $('lead-now');
      if (cur && cur.result.reached_alert && !cur.result.started_in_alert) {
        const mm = cur.result.methods.ia_esp32 || cur.result.methods.ia_servidor;
        box.textContent = mm && mm.lead_s > 0 ? 'Neste ensaio a IA avisou ' + num(mm.lead_s, 0) + ' s antes de a água chegar ao alerta.'
          : 'Neste ensaio a IA não avisou antes do alerta.';
      } else box.textContent = '';
    } catch (e) { /* silencioso: o resto do painel continua */ }
  }

  async function loadNotify() {
    try {
      const n = await getJSON('/api/notifications');
      const msgs = n.recent.filter(m => m.level !== 'teste' || m.result === 'enviado');
      $('notify-status').textContent = n.enabled ? 'Envio pelo Telegram ligado.' : 'Exemplo: envio pelo Telegram não configurado nesta demonstração.';
      $('notify-test').hidden = !n.enabled;
      $('phone-sub').textContent = n.enabled ? 'grupo de moradores · Telegram' : 'grupo de moradores · exemplo';
      const body = $('phone-body');
      if (msgs.length) {
        body.innerHTML = msgs.slice(0, 3).reverse().map(m =>
          '<div class="bubble">' + esc(m.text) + '<time>' + esc(m.time.slice(11, 16)) + '</time></div>').join('');
      }
      $('notify-list').innerHTML = n.recent.slice(0, 15).map(m =>
        '<li><span class="res ' + (m.result === 'enviado' ? 'ok' : 'no') + '">' + esc(m.time) + ' · ' + esc(m.result) + '</span>\n' + esc(m.text) + '</li>').join('') ||
        '<li class="muted">Nenhum aviso ainda.</li>';
    } catch (e) { /* idem */ }
  }

  // ------------------------------------------------------------ ciclo
  async function refresh() {
    try {
      const st = await getJSON('/api/status');
      thresholds = st.thresholds;
      if (st.site_name) $('site-name').textContent = 'Ponto: ' + st.site_name + ' · Campo Grande/MS · sem validação em campo';
      device = st.devices.find(d => d.source === 'real' && !d.stale) || st.devices.find(d => !d.stale) || st.devices[0] || null;
      setBadge(device);
      renderAdvice(device ? device.advice : null);
      renderFlow(device);
      renderSea(device);
      if (device && device.last && device.last.id !== lastReadingId) {
        if (lastReadingId !== null) firePings(device);
        lastReadingId = device.last.id;
      }
      markPath(device);
      renderWhy(device ? device.prediction : null);
      renderPings(device);
      if (device) {
        const rd = await getJSON('/api/readings?device_id=' + encodeURIComponent(device.device_id) + '&limit=120');
        readings = rd.readings;
      } else readings = [];
      drawChart();
    } catch (e) {
      renderAdvice({ level: 'sem_dados', title: 'Backend fora do ar', message: e.message, action: 'Inicie o backend (iniciar.bat).', basis: [] });
    }
  }

  async function loadModel() { try { model = await getJSON('/api/model'); renderModel(); updateTry(); } catch (e) { model = null; } }

  // ------------------------------------------------------- movimento
  const reduce = window.matchMedia('(prefers-reduced-motion: reduce)');
  let shownLevel = null, tweenRaf = 0, lastReadingId = null, chartPts = [];

  function tweenLevel(to) {
    const el = $('hero-level');
    el.classList.remove('nolevel');
    const from = shownLevel === null ? to : shownLevel;
    cancelAnimationFrame(tweenRaf);
    if (reduce.matches || Math.abs(to - from) < 0.05) { shownLevel = to; el.textContent = num(to); return; }
    const dur = 900, t0 = performance.now();
    const step = (t) => {
      const k = Math.min(1, (t - t0) / dur), e = 1 - Math.pow(1 - k, 3);
      shownLevel = from + (to - from) * e;
      el.textContent = num(shownLevel);
      if (k < 1) tweenRaf = requestAnimationFrame(step);
    };
    tweenRaf = requestAnimationFrame(step);
  }

  // Cada leitura: o HC-SR04 manda 5 pulsos. Com água, o pulso bate na superfície e volta (eco).
  // Em falha, o pulso desce e some sem voltar: é por isso que não há medida.
  function firePings(dev) {
    if (document.hidden) return;
    const stage = $('stage'), sensor = $('sensor');
    const last = dev.last;
    const ok = last.quality === 'ok' && last.level_cm !== null && !dev.stale;
    const H = stage.clientHeight;
    const startY = sensor.offsetTop + sensor.offsetHeight;
    const surfaceY = ok ? H * (1 - seaPct(last.level_cm) / 100) - 6 : H - 10;
    const dist = Math.max(20, surfaceY - startY);
    for (let i = 0; i < 5; i++) {
      const down = document.createElement('div');
      down.className = 'ping';
      stage.appendChild(down);
      const delay = i * 110;
      if (reduce.matches) {   // movimento reduzido: só um piscar no sensor, sem deslocamento
        down.animate([{ opacity: 0 }, { opacity: .8 }, { opacity: 0 }], { duration: 300, delay }).onfinish = () => down.remove();
        continue;
      }
      const dur = 260 + dist * 0.9;
      const a = down.animate([
        { transform: 'translateY(0) scaleX(.45)', opacity: .95 },
        { transform: 'translateY(' + dist + 'px) scaleX(1.25)', opacity: ok ? .9 : 0 }
      ], { duration: dur, delay, easing: 'cubic-bezier(.4,0,.9,.6)', fill: 'forwards' });
      a.onfinish = () => {
        down.remove();
        if (!ok) return;
        if (i === 0) {   // o primeiro pulso marca a água com uma ondulação
          const rpl = document.createElement('div');
          rpl.className = 'ripple';
          stage.appendChild(rpl);
          rpl.animate([{ transform: 'scale(.4)', opacity: .9 }, { transform: 'scale(4)', opacity: 0 }],
            { duration: 900, easing: 'cubic-bezier(.16,1,.3,1)' }).onfinish = () => rpl.remove();
        }
        const up = document.createElement('div');
        up.className = 'ping echo';
        stage.appendChild(up);
        up.animate([
          { transform: 'translateY(' + (dist - 6) + 'px) scaleX(1.25)', opacity: .85 },
          { transform: 'translateY(0) scaleX(.5)', opacity: 0 }
        ], { duration: dur * 0.9, easing: 'cubic-bezier(.1,.4,.6,1)', fill: 'forwards' }).onfinish = () => up.remove();
      };
    }
  }

  // régua interativa: passa o mouse no palco e vê a altura em cm
  $('stage').addEventListener('pointermove', (ev) => {
    const r = $('stage').getBoundingClientRect();
    const yy = ev.clientY - r.top;
    const frac = 1 - yy / r.height;
    const cm = frac * 100 / SEA_MAX * thresholds.alert_cm * 1.5;
    $('probe').style.top = yy + 'px';
    const zone = cm >= thresholds.alert_cm ? ' · zona de alerta' : cm >= thresholds.attention_cm ? ' · zona de atenção' : '';
    $('probe-label').textContent = cm < 0 ? 'fundo' : 'esta altura = ' + num(Math.max(0, cm)) + ' cm' + zone;
  });

  // ------------------------------------------------------- gráfico: dica
  const chartEl = $('chart'), tip = $('chart-tip'), dot = $('chart-dot');
  chartEl.addEventListener('pointermove', (ev) => {
    if (!chartPts.length) return;
    const r = chartEl.getBoundingClientRect();
    const mx = ev.clientX - r.left;
    let best = null, bd = Infinity;
    chartPts.forEach(p => { const d = Math.abs(p.x - mx); if (d < bd) { bd = d; best = p; } });
    if (!best || bd > 30) { tip.hidden = true; dot.hidden = true; return; }
    const rr = best.r;
    const when = new Date(rr.received_epoch * 1000).toLocaleTimeString('pt-BR');
    const chance = rr.device_prob !== null && rr.device_prob !== undefined ? rr.device_prob : rr.server_prob;
    tip.innerHTML = '<b>' + num(rr.level_cm) + ' cm</b> às ' + when + '<br>' + (STATE_PT[rr.server_state] || rr.server_state) +
      (chance !== null && chance !== undefined ? ' · IA: ' + pct(chance) + ' de chance de alerta' : '');
    tip.hidden = false; dot.hidden = false;
    dot.style.left = best.x + 'px'; dot.style.top = (best.y + chartEl.offsetTop) + 'px';
    const tw = tip.offsetWidth;
    tip.style.left = Math.min(Math.max(0, best.x - tw / 2), chartEl.clientWidth - tw) + 'px';
    tip.style.top = Math.max(0, best.y + chartEl.offsetTop - 62) + 'px';
  });
  chartEl.addEventListener('pointerleave', () => { tip.hidden = true; dot.hidden = true; });

  // ------------------------------------------------------- experimente a IA
  // Mesmas 9 informações e mesma conta da IA do ESP32, para uma subida constante:
  // leituras a cada 5 s, 6 leituras boas na janela de 30 s.
  function tryFeatures(level, rate) {
    return [level, thresholds.alert_cm - level, rate, rate, rate * 10 / 60, rate * 25 / 60, 1, 6, 5];
  }
  function updateTry() {
    const L = parseFloat($('try-level').value), R = parseFloat($('try-rate').value);
    $('try-level').max = String(thresholds.alert_cm * 1.5);
    $('try-level-out').textContent = num(L) + ' cm';
    $('try-rate-out').textContent = (R >= 0 ? '+' : '') + num(R) + ' cm/min';
    const thr = model && model.threshold !== undefined ? model.threshold : 0.5;
    $('try-thr').style.left = (thr * 100) + '%';
    let verdict, cls, why, prob = null;
    if (model && model.available && model.mean && model.coefficients) {
      const f = tryFeatures(L, R);
      let z = model.intercept;
      f.forEach((v, i) => { z += model.coefficients[i] * (v - model.mean[i]) / (model.scale[i] || 1); });
      prob = 1 / (1 + Math.exp(-z));
    }
    if (L >= thresholds.alert_cm) {
      verdict = 'Alerta'; cls = 'alerta'; why = 'A água já passou do limite de ' + num(thresholds.alert_cm, 0) + ' cm: a regra fixa avisa na hora. A IA não precisa prever.';
    } else if (prob !== null && prob >= thr) {
      verdict = 'Pré-alerta'; cls = 'pre_alerta';
      const eta = R > 0.1 ? (thresholds.alert_cm - L) / R * 60 : null;
      why = 'A IA avisa antes de chegar ao limite' + (eta !== null ? ': neste ritmo faltam cerca de ' + Math.round(eta) + ' s.' : '.');
    } else if (L >= thresholds.attention_cm) {
      verdict = 'Atenção'; cls = 'atencao'; why = 'Acima de ' + num(thresholds.attention_cm, 0) + ' cm, mas a IA não vê risco de alerta em 30 s.';
    } else {
      verdict = 'Normal'; cls = 'normal'; why = R <= 0 ? 'A água não está subindo.' : 'Subindo devagar demais para chegar ao alerta em 30 s.';
    }
    $('try-chance').textContent = prob === null ? '--' : pct(prob);
    const fill = $('try-fill');
    fill.style.width = (prob === null ? 0 : prob * 100) + '%';
    fill.style.backgroundColor = prob !== null && prob >= thr ? 'var(--red)' : prob !== null && prob > thr * 0.5 ? 'var(--ochre)' : 'var(--leaf)';
    const v = $('try-verdict');
    v.textContent = verdict; v.className = 'try-verdict v-' + cls;
    $('try-why').textContent = why;
  }
  $('try-level').addEventListener('input', updateTry);
  $('try-rate').addEventListener('input', updateTry);
  document.querySelectorAll('.try-presets button').forEach(b => b.addEventListener('click', () => {
    $('try-level').value = b.dataset.l; $('try-rate').value = b.dataset.r; updateTry();
  }));
  updateTry();

  $('notify-test').addEventListener('click', async () => {
    const r = await getJSON('/api/notifications/test', { method: 'POST' }).catch(e => ({ ok: false, error: e.message }));
    alert(r.ok ? 'Mensagem de teste enviada.' : 'Não enviou: ' + r.error);
    loadNotify();
  });
  window.addEventListener('resize', drawChart);
  loadModel(); refresh(); loadLead(); loadNotify(); loadSerial();
  setInterval(loadSerial, 1500);
  setInterval(refresh, POLL_MS); setInterval(loadLead, 6000); setInterval(loadNotify, 4000); setInterval(loadModel, 30000);
})();
