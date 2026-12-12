// roofmatch_core.js - "Which weather model knows your roof?" core maths.
// Works in the browser (window.RoofMatch) and in Node (globalThis.RoofMatch).
// All computation is local; only Open-Meteo is called, with lat/lon rounded to 2 dp.
(function (G) {
  const MODELS = [
    ['ukmo_seamless', 'UK Met Office (UKMO) ~ Open-Meteo default in GB'],
    ['ecmwf_ifs025', 'ECMWF IFS'],
    ['ecmwf_aifs025_single', 'ECMWF AIFS (AI model)'],
    ['icon_seamless', 'DWD ICON'],
    ['gfs_seamless', 'NOAA GFS'],
    ['meteofrance_seamless', 'Meteo-France'],
    ['knmi_seamless', 'KNMI (Netherlands)'],
    ['dmi_seamless', 'DMI (Denmark)'],
  ];

  // Parse pasted generation data: one day per line, a date and a number (kWh).
  // Accepts 2026-12-01, 01/12/2026 (UK order), 1.12.2026; separators comma/tab/semicolon/space.
  function parseDaily(text) {
    const out = {}; let bad = 0;
    for (const raw of String(text).split(/\r?\n/)) {
      const line = raw.trim(); if (!line) continue;
      let m = line.match(/(\d{4})[-\/.](\d{1,2})[-\/.](\d{1,2})/), y, mo, d, rest;
      if (m) { [y, mo, d] = [m[1], m[2], m[3]]; }
      else { m = line.match(/(\d{1,2})[-\/.](\d{1,2})[-\/.](\d{4})/); if (m) { [d, mo, y] = [m[1], m[2], m[3]]; } }
      if (!m) { bad++; continue; }
      rest = line.slice(0, m.index) + ' ' + line.slice(m.index + m[0].length);
      const nums = rest.replace(/,(\d{1,2})(?!\d)/g, '.$1').match(/-?\d+(?:\.\d+)?/g);
      if (!nums) { bad++; continue; }
      const v = parseFloat(nums[nums.length - 1]);
      if (!(v >= 0) || v > 1000) { bad++; continue; }
      const key = `${y}-${String(mo).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
      if (+mo < 1 || +mo > 12 || +d < 1 || +d > 31) { bad++; continue; }
      out[key] = v;
    }
    return { days: out, bad };
  }

  function prevRunsUrl(lat, lon, tilt, azimuth, start, end) {
    return 'https://previous-runs-api.open-meteo.com/v1/forecast?latitude=' + (+lat).toFixed(2) +
      '&longitude=' + (+lon).toFixed(2) + '&hourly=global_tilted_irradiance_previous_day1' +
      '&tilt=' + tilt + '&azimuth=' + azimuth + '&models=' + MODELS.map(m => m[0]).join(',') +
      '&start_date=' + start + '&end_date=' + end + '&timezone=Europe%2FLondon';
  }
  function tomorrowUrl(lat, lon, tilt, azimuth) {
    return 'https://api.open-meteo.com/v1/forecast?latitude=' + (+lat).toFixed(2) + '&longitude=' + (+lon).toFixed(2) +
      '&hourly=global_tilted_irradiance&tilt=' + tilt + '&azimuth=' + azimuth +
      '&models=' + MODELS.map(m => m[0]).join(',') + '&forecast_days=3&timezone=Europe%2FLondon';
  }

  // hourly Open-Meteo JSON -> {model: {day: kWh/m2}} (only complete 24-hour days)
  function dailySums(json, varPrefix) {
    const t = json.hourly.time, res = {};
    for (const [m] of MODELS) {
      const a = json.hourly[varPrefix + '_' + m]; if (!a) continue;
      const acc = {}, cnt = {};
      for (let i = 0; i < t.length; i++) {
        const d = t[i].slice(0, 10);
        cnt[d] = (cnt[d] || 0) + 1;
        if (a[i] === null || a[i] === undefined) { acc[d] = NaN; continue; }
        acc[d] = (acc[d] === undefined ? 0 : acc[d]) + a[i] / 1000;
      }
      res[m] = {};
      for (const d in acc) if (cnt[d] >= 23 && isFinite(acc[d])) res[m][d] = acc[d];
    }
    return res;
  }

  function addMean(sums) {
    const mean = {}, keys = Object.keys(sums);
    const days = new Set(); keys.forEach(k => Object.keys(sums[k]).forEach(d => days.add(d)));
    for (const d of days) {
      const v = keys.map(k => sums[k][d]).filter(x => x !== undefined && isFinite(x));
      if (v.length >= Math.max(3, keys.length - 2)) mean[d] = v.reduce((a, b) => a + b, 0) / v.length;
    }
    sums.MEAN = mean; return sums;
  }

  // Leave-one-out scaled errors: for day i, scale = sum(pv)/sum(f) over the OTHER days.
  function looErrors(pv, f, days) {
    const P = days.reduce((s, d) => s + pv[d], 0), F = days.reduce((s, d) => s + f[d], 0);
    return days.map(d => { const s = (P - pv[d]) / (F - f[d]); return s * f[d] - pv[d]; });
  }

  // seeded RNG so results are reproducible
  function rng(seed) { let x = seed >>> 0 || 1; return () => ((x = (x * 1664525 + 1013904223) >>> 0) / 4294967296); }

  function evaluate(pvDays, sums, opts) {
    opts = opts || {};
    const names = Object.keys(sums);
    // common days: user has data and EVERY model (incl MEAN) has a forecast -> fair comparison
    let days = Object.keys(pvDays).filter(d => names.every(n => sums[n][d] !== undefined)).sort();
    if (days.length < 10) return { error: 'Only ' + days.length + ' days overlap with forecasts; need at least 10.', days };
    const meanPv = days.reduce((s, d) => s + pvDays[d], 0) / days.length;
    const errs = {}, rows = [];
    for (const n of names) {
      const e = looErrors(pvDays, sums[n], days); errs[n] = e;
      const mae = e.reduce((s, x) => s + Math.abs(x), 0) / e.length;
      const scale = days.reduce((s, d) => s + pvDays[d], 0) / days.reduce((s, d) => s + sums[n][d], 0);
      rows.push({ model: n, mae, maePct: 100 * mae / meanPv, scale });
    }
    rows.sort((a, b) => a.mae - b.mae);
    // bootstrap: how often does each model come first when we resample days?
    const B = opts.boot || 1000, r = rng(12345), wins = {}; names.forEach(n => wins[n] = 0);
    const N = days.length;
    for (let b = 0; b < B; b++) {
      const idx = Array.from({ length: N }, () => Math.floor(r() * N));
      let best = null, bv = Infinity;
      for (const n of names) { let s = 0; for (const i of idx) s += Math.abs(errs[n][i]); if (s < bv) { bv = s; best = n; } }
      wins[best]++;
    }
    rows.forEach(rw => rw.winShare = wins[rw.model] / B);
    return { days, n: N, meanPv, rows, errs };
  }

  function forecastTomorrow(sumsT, rows, dayKey) {
    const out = {};
    for (const rw of rows) { const f = sumsT[rw.model] && sumsT[rw.model][dayKey]; if (f !== undefined) out[rw.model] = rw.scale * f; }
    return out;
  }

  G.RoofMatch = { MODELS, parseDaily, prevRunsUrl, tomorrowUrl, dailySums, addMean, looErrors, evaluate, forecastTomorrow };
})(typeof window !== 'undefined' ? window : globalThis);
