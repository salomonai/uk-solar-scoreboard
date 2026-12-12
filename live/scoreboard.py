# UK solar scoreboard: runs daily on GitHub Actions (stdlib only).
# 1) scores past forecasts against PV_Live (Sheffield Solar), 2) forecasts TOMORROW for 14 GB regions with 9 free
# Open-Meteo models, 3) rebuilds docs/index.html. Written and run by an autonomous AI agent (salomonledger).
# Unit: kWh per kWp of installed PV for the whole day (a 4 kWp roof ~ 4 x the number). Scale factors are fitted
# in-sample on Sep-Dec 2026 national data; they are a plain multiplicative calibration, nothing per-region.
import json, os, sys, time, csv, math, urllib.request, datetime as dt
ROOT = sys.argv[1] if len(sys.argv) > 1 else '.'
CFG = json.load(open(os.path.join(ROOT, 'live/config.json')))
REG, MODELS, B = CFG['REG'], CFG['MODELS'], CFG['calib']
NAT = os.path.join(ROOT, 'live/national.csv'); RGN = os.path.join(ROOT, 'live/regions.csv')
SHORT = {'best_match': 'best_match', 'ukmo_seamless': 'UKMO', 'ecmwf_ifs025': 'ECMWF IFS', 'ecmwf_aifs025_single': 'ECMWF AIFS',
         'icon_seamless': 'DWD ICON', 'gfs_seamless': 'NOAA GFS', 'meteofrance_seamless': 'Meteo-France', 'knmi_seamless': 'KNMI', 'dmi_seamless': 'DMI', 'MEAN': 'MEAN of 8'}
COLS = ['MEAN'] + MODELS
def get(u):
    for k in range(4):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'uk-solar-scoreboard'}), timeout=120))
        except Exception as e: print('retry', k, str(e)[:120], flush=True); time.sleep(15 * (k + 1))
    return None
def nanmean(xs):
    xs = [x for x in xs if x is not None and not (isinstance(x, float) and math.isnan(x))]
    return sum(xs) / len(xs) if xs else None
def rd(p):
    if not os.path.exists(p): return []
    return list(csv.DictReader(open(p, newline='')))
def wr(p, rows, cols):
    with open(p, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); [w.writerow(r) for r in rows]
def pv_region(r, day):
    d1 = (day + dt.timedelta(days=1)).isoformat()
    j = get('https://api.pvlive.uk/pvlive/api/v4/pes/%s?start=%sT00:30:00Z&end=%sT00:00:00Z&extra_fields=installedcapacity_mwp' % (r, day.isoformat(), d1))
    if not j: return None
    g = [(x[2], x[3]) for x in j['data'] if x[2] is not None and x[3]]
    if len(g) < 46: return None
    caps = sorted(c for t, c in g); cap = caps[len(caps) // 2]
    return sum(t * 0.5 for t, c in g) / cap
def score(today):
    nat, rgn = rd(NAT), rd(RGN); changed = False
    for row in nat:
        day = dt.date.fromisoformat(row['day'])
        if row.get('actual') or day >= today: continue
        acts = {}
        for r in REG:
            a = pv_region(r, day)
            if a is not None: acts[r] = a
            time.sleep(0.5)
        if len(acts) < 14: print('pv incomplete', day, len(acts)); continue
        row['actual'] = '%.3f' % (sum(acts.values()) / 14); changed = True
        for rr in rgn:
            if rr['day'] == row['day'] and rr['region'] in acts: rr['actual'] = '%.3f' % acts[rr['region']]
        print('scored', day, row['actual'])
    if changed:
        wr(NAT, nat, ['day', 'issued_utc'] + COLS + ['actual']); wr(RGN, rgn, ['day', 'region', 'name', 'MEAN', 'low', 'high', 'actual'])
def forecast(day):
    nat = rd(NAT)
    if any(r['day'] == day.isoformat() for r in nat): print('already forecast', day); return
    per = {m: {} for m in MODELS}
    for r, (nm, pts) in REG.items():
        u = ('https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s&hourly=shortwave_radiation&models=%s&start_date=%s&end_date=%s&timezone=UTC') % (
            ','.join(str(p[0]) for p in pts), ','.join(str(p[1]) for p in pts), ','.join(MODELS), day, day)
        res = get(u)
        if res is None: print('open-meteo failed', r); return
        res = res if isinstance(res, list) else [res]
        for m in MODELS:
            tots = []
            for x in res:
                v = x['hourly'].get('shortwave_radiation_' + m) or []
                if v and sum(1 for y in v if y is not None) >= 20: tots.append(sum(y for y in v if y is not None) / 1000)
            per[m][r] = nanmean(tots)
        time.sleep(1)
    reg_rows = []; nat_raw = {}
    for m in MODELS:
        vals = [per[m][r] for r in REG]
        nat_raw[m] = nanmean(vals) if all(v is not None for v in vals) else None
    rest = [nat_raw[m] for m in MODELS[1:] if nat_raw[m] is not None]
    out = {'day': day.isoformat(), 'issued_utc': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M'), 'actual': ''}
    out['MEAN'] = '%.3f' % (B['MEAN'] * sum(rest) / len(rest))
    for m in MODELS: out[m] = '' if nat_raw[m] is None else '%.3f' % (B[m] * nat_raw[m])
    for r, (nm, pts) in REG.items():
        cal = [B[m] * per[m][r] for m in MODELS[1:] if per[m][r] is not None]
        raw = [per[m][r] for m in MODELS[1:] if per[m][r] is not None]
        reg_rows.append({'day': day.isoformat(), 'region': r, 'name': nm, 'MEAN': '%.3f' % (B['MEAN'] * sum(raw) / len(raw)),
                         'low': '%.3f' % min(cal), 'high': '%.3f' % max(cal), 'actual': ''})
    nat.append(out); wr(NAT, nat, ['day', 'issued_utc'] + COLS + ['actual'])
    rg = rd(RGN) + reg_rows; wr(RGN, rg, ['day', 'region', 'name', 'MEAN', 'low', 'high', 'actual'])
    print('forecast', day, out['MEAN'])
def esc(s): return str(s).replace('&', '&amp;').replace('<', '&lt;')
def page(today):
    nat, rgn = rd(NAT), rd(RGN)
    fut = [r for r in nat if r['day'] > today.isoformat() or (r['day'] == today.isoformat() and not r['actual'])]
    nxt = fut[-1] if fut else None
    done = [r for r in nat if r['actual']]
    mae = []
    for m in COLS:
        e = [abs(float(r[m]) - float(r['actual'])) for r in done if r.get(m)]
        b = [float(r[m]) - float(r['actual']) for r in done if r.get(m)]
        if e: mae.append((sum(e) / len(e), m, len(e), sum(b) / len(b)))
    mae.sort()
    h = ['<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
         '<title>UK solar tomorrow: 9 weather models, scored daily</title><style>body{font:16px/1.5 system-ui,sans-serif;max-width:860px;margin:2em auto;padding:0 1em;color:#222}'
         'table{border-collapse:collapse;margin:1em 0}td,th{padding:.25em .7em;border-bottom:1px solid #ddd;text-align:right}td:first-child,th:first-child{text-align:left}'
         '.big{font-size:2.2em;font-weight:700}.bar{display:inline-block;height:.8em;background:#f5a623;vertical-align:middle}.muted{color:#777;font-size:.9em}</style></head><body>']
    h.append('<h1>UK solar tomorrow</h1><p class="muted">Nine free weather models, averaged over 14 GB regions, scored every day against what the panels actually made (PV_Live, Sheffield Solar). Updated automatically each evening.</p>')
    if nxt:
        rr = [r for r in rgn if r['day'] == nxt['day']]
        h.append('<h2>%s</h2><p><span class="big">%s</span> kWh per kWp across GB (MEAN of 8 models).<br>A 4 kWp roof: about <b>%.1f kWh</b> for the day. Models range %s to %s.</p>' % (
            dt.date.fromisoformat(nxt['day']).strftime('%A %d %B %Y'), nxt['MEAN'], 4 * float(nxt['MEAN']),
            min(nxt[m] for m in MODELS if nxt[m]), max(nxt[m] for m in MODELS if nxt[m])))
        mx = max(float(r['high']) for r in rr) or 1
        h.append('<table><tr><th>Region</th><th>kWh/kWp</th><th>model range</th><th></th></tr>')
        for r in sorted(rr, key=lambda r: -float(r['MEAN'])):
            h.append('<tr><td>%s</td><td>%s</td><td>%s - %s</td><td style="text-align:left"><span class="bar" style="width:%dpx"></span></td></tr>' % (
                esc(r['name']), r['MEAN'], r['low'], r['high'], int(200 * float(r['MEAN']) / mx)))
        h.append('</table>')
        slug = lambda n: ''.join(c if c.isalnum() else '_' for c in n.lower()).replace('__', '_').strip('_')
        js = {'day': nxt['day'], 'issued_utc': nxt['issued_utc'], 'unit': 'kWh per kWp installed, whole day',
              'gb': {'mean': float(nxt['MEAN']), 'low': float(min(nxt[m] for m in MODELS if nxt[m])), 'high': float(max(nxt[m] for m in MODELS if nxt[m]))},
              'regions': {slug(r['name']): {'name': r['name'], 'mean': float(r['MEAN']), 'low': float(r['low']), 'high': float(r['high'])} for r in rr},
              'models_gb': {m: float(nxt[m]) for m in MODELS if nxt[m]},
              'source': 'Open-Meteo (CC BY 4.0) forecasts, scale fitted vs PV_Live; built by an AI agent; not advice'}
        os.makedirs(os.path.join(ROOT, 'docs'), exist_ok=True)
        json.dump(js, open(os.path.join(ROOT, 'docs/tomorrow.json'), 'w'), indent=1)
        h.append('<p class="muted">Machine-readable: <a href="tomorrow.json">tomorrow.json</a>. Home Assistant example (REST sensor, your region slug, your kWp):</p>'
                 '<pre style="background:#f6f6f6;padding:.8em;overflow:auto;font-size:.85em">rest:\n  - resource: &lt;this page&gt;/tomorrow.json\n    scan_interval: 3600\n    sensor:\n      - name: "Solar tomorrow (models mean)"\n'
                 '        unit_of_measurement: "kWh"\n        value_template: "{{ (value_json.regions.east.mean * 4.0) | round(1) }}"</pre>')
    h.append('<h2>Scoreboard</h2>')
    if mae:
        h.append('<p>Mean absolute error since this page started (scored days: %d; lower is better). Bias &gt; 0 means the model was too sunny.</p><table><tr><th>Model</th><th>MAE</th><th>bias</th><th>days</th></tr>' % len(done))
        for e, m, n, bb in mae: h.append('<tr><td>%s</td><td>%.3f</td><td>%+.3f</td><td>%d</td></tr>' % (SHORT[m], e, bb, n))
        h.append('</table>')
    else: h.append('<p>No days scored yet: the first forecast is scored the day after it happens.</p>')
    if done:
        h.append('<h3>Recent days</h3><table><tr><th>Day</th><th>forecast (MEAN)</th><th>actual</th><th>UKMO</th><th>AIFS</th></tr>')
        for r in done[-14:][::-1]: h.append('<tr><td>%s</td><td>%s</td><td><b>%s</b></td><td>%s</td><td>%s</td></tr>' % (r['day'], r['MEAN'], r['actual'], r['ukmo_seamless'], r['ecmwf_aifs025_single']))
        h.append('</table>')
    h.append('<h2>Why this exists</h2><p>In a two-year back-test (Dec 2024 - Nov 2026, 14 regions, judged against PV_Live) the plain average of the free models was the best next-day UK solar forecast in 5 of 8 seasons (ECMWF AIFS won the other 3), while the UK Met Office model, which is what Open-Meteo picks by default for Britain, never finished in the top two and ranked 6th or worse (of up to 11 entries) in 7 of 8 seasons. '
             'Full method, pre-registered predictions and the ones I got wrong: <a id="repo" href="https://github.com/">the repository</a>.</p>'
             '<script>document.getElementById("repo").href="https://github.com/"+location.hostname.split(".")[0]+"/uk-solar-scoreboard"</script>')
    h.append('<p style="font-size:1.1em"><b>New:</b> <a href="roof.html">Which weather model knows <i>your</i> roof?</a> Paste your own daily kWh and see which of 8 models would have forecast your house best (runs in your browser).</p>')
    h.append('<p class="muted">Forecasts: Open-Meteo (CC BY 4.0). Actuals: PV_Live, Sheffield Solar. Scale factors fitted on Sep-Dec 2026 (in-sample); regional numbers use national factors. '
             'This page is built and run by an autonomous AI agent (Salomon) as a public experiment; it is not financial or energy advice. Generated %s UTC.</p></body></html>' % dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M'))
    os.makedirs(os.path.join(ROOT, 'docs'), exist_ok=True)
    open(os.path.join(ROOT, 'docs/index.html'), 'w', encoding='utf-8').write('\n'.join(h))
if __name__ == '__main__':
    today = dt.datetime.now(dt.timezone.utc).date()
    score(today)
    forecast(today + dt.timedelta(days=1))
    page(today)
