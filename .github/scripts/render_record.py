"""Tier record card (Derek, Dec 11 2026). Input dict:
{title, subtitle, tiers:[{name, w, l, units, n_target(200), note}], rows:[{date, game, pick, price, tier, conf, size, score, result, u}],
 cuts:[{label, w, l, units}], foot:[str]}
Rows are listed in full - nothing dropped. Units are flat 1u. ROI = units / n staked (1u each)."""
import html, os
CSS = """body{margin:0;background:#0b1220;color:#e8edf5;font-family:DejaVu Sans,Arial,sans-serif;width:1100px}
.w{padding:36px 40px}.k{color:#5eead4;font-weight:700;letter-spacing:1px;font-size:15px}h1{margin:6px 0 4px;font-size:38px}
.s{color:#9aa7bd;font-size:15px;margin-bottom:22px}.tiers{display:flex;gap:18px;margin-bottom:24px}
.t{flex:1;background:#131c2e;border-radius:10px;padding:14px 16px}.t b{font-size:15px;color:#9aa7bd}.t .v{font-size:28px;font-weight:700;margin:4px 0}
.t .m{font-size:13px;color:#9aa7bd}.pos{color:#5eead4}.neg{color:#fb7185}table{width:100%;border-collapse:collapse;font-size:15px}
th{color:#9aa7bd;text-align:left;padding:8px;font-size:13px}td{padding:8px}tr:nth-child(even) td{background:#111a2b}
.cuts{margin:22px 0 6px;display:flex;flex-wrap:wrap;gap:10px}.c{background:#131c2e;border-radius:8px;padding:8px 12px;font-size:14px}
.f{color:#9aa7bd;font-size:13px;line-height:1.6;margin-top:18px}"""
def _u(x): return ('+' if x > 0 else '') + ('%.1f' % x) + 'u'
def _cls(x): return 'pos' if x > 0 else 'neg' if x < 0 else ''
def record_html(c):
    t = ''.join(f"<div class=t><b>{html.escape(x['name'])}</b><div class=v>{x['w']}-{x['l']} <span class='{_cls(x['units'])}'>{_u(x['units'])}</span></div>"
        f"<div class=m>ROI {(100*x['units']/max(1,x['w']+x['l'])):+.0f}% | {x['w']+x['l']} graded | {'early sample (under %d)' % x.get('n_target',200) if x['w']+x['l'] < x.get('n_target',200) else 'sample reached'}</div></div>" for x in c['tiers'])
    rows = ''.join(f"<tr><td>{html.escape(r['date'])}</td><td>{html.escape(r['game'])}</td><td><b>{html.escape(r['pick'])}</b> {html.escape(str(r.get('price','')))}</td>"
        f"<td>{html.escape(r['tier'])}</td><td>{r.get('conf','')}</td><td>{html.escape(str(r.get('size','')))}</td><td>{html.escape(str(r.get('score','')))}</td>"
        f"<td class='{'pos' if r['result']=='W' else 'neg'}'><b>{r['result']}</b> {_u(r['u'])}</td></tr>" for r in c['rows'])
    cuts = ''.join(f"<div class=c>{html.escape(x['label'])} <b>{x['w']}-{x['l']}</b> <span class='{_cls(x['units'])}'>{_u(x['units'])}</span></div>" for x in c.get('cuts', []))
    foot = '<br>'.join(html.escape(x) for x in c.get('foot', []))
    return f"<html><head><style>{CSS}</style></head><body><div class=w><div class=k>SHARP SIGNALS</div><h1>{html.escape(c['title'])}</h1><div class=s>{html.escape(c['subtitle'])}</div>" \
           f"<div class=tiers>{t}</div><table><tr><th>DATE</th><th>GAME</th><th>PICK</th><th>TIER</th><th>CONF</th><th>SIZE</th><th>FINAL</th><th>RESULT</th></tr>{rows}</table>" \
           f"<div class=cuts>{cuts}</div><div class=f>{foot}</div></div></body></html>"
def render_record(c, out_dir):
    from playwright.sync_api import sync_playwright
    os.makedirs(out_dir, exist_ok=True); p = os.path.join(out_dir, 'record.png')
    with sync_playwright() as pw:
        b = pw.chromium.launch(); pg = b.new_page(viewport={'width': 1100, 'height': 400}); pg.set_content(record_html(c))
        pg.locator('.w').screenshot(path=p); b.close()
    return [p]
