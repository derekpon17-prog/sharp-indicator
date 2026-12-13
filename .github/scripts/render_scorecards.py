"""Render Sharp Signals scorecards (design B) to PNG with headless Chromium.

A scorecard is a dict:
{
  "sport": "NBA", "start": "6:35pm CT", "date": "Wed Oct 21", "matchup": "Hornets @ Nets",
  "bet": "Hornets -1.5", "price": "-109",
  "pinnacle": {"tier": "STRONG", "line1": "...", "line2": "..."} or null,
  "vegas": {"strength": 94, "line1": "...", "bets": 22, "money": 25} or null,
  "record_label": "PINNACLE STRONG + VEGAS 70+ RECORD", "record": "12-8 · +3.1u · 14%",
  "checked": "Checked 6:08pm CT"
}
Agreement count = Pinnacle present (STRONG/MAX) + Vegas strength >= 70. Novig was removed on Dec 8 2026.
"""
import html, os

GOLD, BLUE, GREEN, GREY = "#F2C14E", "#5AA9FF", "#3DDC97", "#9AA4B2"

def e(x):
    return html.escape(str(x if x is not None else ""))

def agreement(c):
    p = bool(c.get("pinnacle"))
    v = bool(c.get("vegas")) and (c["vegas"].get("strength") or 0) >= 70
    return p, v

def panel(label, color, big, big_color, body):
    return f'''<div class="panel"><div class="pl"><div class="lab" style="color:{color}">{e(label)}</div>
<div class="big" style="color:{big_color}">{e(big)}</div></div><div class="pb">{body}</div></div>'''

def card_html(c):
    p, v = agreement(c)
    count = p + v
    seg = lambda on, col: f'<div class="seg" style="background:{col if on else "#1B212B"};{"" if on else "border:1px solid #263041;"}"></div>'
    panels = []
    if c.get("pinnacle"):
        pc = c["pinnacle"]
        panels.append(panel("PINNACLE", GOLD, pc.get("tier", "STRONG"), "#E8ECF2",
                            f'<div>{e(pc.get("line1"))}</div><div class="muted">{e(pc.get("line2"))}</div>'))
    else:
        panels.append(panel("PINNACLE", GOLD, "NO LEAN", GREY, '<div class="muted">No Strong or Max lean on this side</div>'))
    if c.get("vegas"):
        vc = c["vegas"]
        bars = ""
        for name, val in (("Bets", vc.get("bets")), ("Money", vc.get("money"))):
            if val is None:
                continue
            w = max(0, min(100, float(val)))
            bars += f'<div>{name}</div><div class="track"><div class="fill" style="width:{w}%"></div></div><div class="pct">{int(round(w))}%</div>'
        strong = (vc.get("strength") or 0) >= 70
        panels.append(panel("VEGAS", BLUE, f'{vc.get("strength")}/100', "#E8ECF2" if strong else GREY,
                            f'<div>{e(vc.get("line1"))}</div>' + (f'<div class="bars">{bars}</div>' if bars else "")))
    else:
        panels.append(panel("VEGAS", BLUE, "NO SIGNAL", GREY, '<div class="muted">No Vegas signal on this side</div>'))
    top = "TOP PLAY" if count >= 2 else "SIGNAL"
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&family=JetBrains+Mono:wght@500;700&display=swap" rel="stylesheet">
<style>
body{{margin:0;background:#0B0E13}}
#card{{width:800px;box-sizing:border-box;background:#0B0E13;font-family:Inter,system-ui,sans-serif;color:#E8ECF2;padding:48px;display:flex;flex-direction:column;gap:28px}}
.row{{display:flex;justify-content:space-between;align-items:center}}
.brand{{font-size:13px;font-weight:700;letter-spacing:3px;color:{GOLD}}}
.meta{{font-size:13px;color:{GREY}}}
.match{{font-size:18px;color:{GREY};font-weight:500}}
.bet{{display:flex;align-items:baseline;gap:20px;flex-wrap:wrap}}
.betname{{font-size:72px;font-weight:900;letter-spacing:-2px;line-height:1.02}}
.price{{font-family:'JetBrains Mono',monospace;font-size:34px;font-weight:700;color:#C9D1DC}}
.agree{{display:flex;justify-content:space-between;font-size:13px;color:{GREY};font-weight:600;letter-spacing:1px}}
.segs{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}}
.seg{{height:14px;border-radius:7px;box-sizing:border-box}}
.panels{{display:flex;flex-direction:column;gap:14px}}
.panel{{display:grid;grid-template-columns:150px minmax(0,1fr);gap:20px;background:#131820;border:1px solid #222936;border-radius:14px;padding:20px 22px}}
.pl{{display:flex;flex-direction:column;gap:6px}}
.lab{{font-size:12px;font-weight:700;letter-spacing:2px}}
.big{{font-size:26px;font-weight:800}}
.pb{{display:flex;flex-direction:column;gap:8px;font-size:16px;line-height:1.45}}
.muted{{color:{GREY}}}
.bars{{display:grid;grid-template-columns:70px minmax(0,1fr) 44px;align-items:center;gap:10px;font-size:13px;color:{GREY}}}
.track{{height:8px;border-radius:4px;background:#1B212B}}
.fill{{height:8px;border-radius:4px;background:{BLUE}}}
.pct{{text-align:right;color:#E8ECF2}}
.foot{{display:flex;justify-content:space-between;align-items:center;border-top:1px solid #222936;padding-top:16px}}
.rl{{font-size:12px;color:#7D8796}}
.rec{{font-family:'JetBrains Mono',monospace;font-size:18px;font-weight:700}}
.chk{{font-size:12px;color:#7D8796;text-align:right}}
</style></head><body><div id="card">
<div class="row"><div class="brand">SHARP SIGNALS · {top}</div><div class="meta">{e(c.get("sport"))} · {e(c.get("date"))} · {e(c.get("start"))}</div></div>
<div style="display:flex;flex-direction:column;gap:10px"><div class="match">{e(c.get("matchup"))}</div>
<div class="bet"><div class="betname">{e(c.get("bet"))}</div><div class="price">{e(c.get("price"))}</div></div></div>
<div style="display:flex;flex-direction:column;gap:10px"><div class="agree"><div>SIGNAL AGREEMENT</div><div style="color:#E8ECF2">{count} OF 2</div></div>
<div class="segs">{seg(p, GOLD)}{seg(v, BLUE)}</div></div>
<div class="panels">{"".join(panels)}</div>
<div class="foot"><div style="display:flex;flex-direction:column;gap:4px"><div class="rl">{e(c.get("record_label") or "SIGNAL RECORD")}</div>
<div class="rec">{e(c.get("record") or "tracking started Oct 21")}</div></div>
<div class="chk">{e(c.get("checked"))}<br>Lean, not a guarantee</div></div>
</div></body></html>'''

def render(cards, out_dir):
    """Render each scorecard to out_dir/card_<i>.png; returns the file paths."""
    from playwright.sync_api import sync_playwright
    os.makedirs(out_dir, exist_ok=True)
    paths = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 800, "height": 1200}, device_scale_factor=1.5)
        for i, c in enumerate(cards):
            page.set_content(card_html(c), wait_until="networkidle")
            path = os.path.join(out_dir, f"card_{i + 1}.png")
            page.locator("#card").screenshot(path=path)
            paths.append(path)
        browser.close()
    return paths


RED = "#FF6B6B"

def summary_html(c):
    """Summary card: {"title","subtitle","sections":[{"heading","rows":[{"label","w","l","p","units"}]}],"footer"}.
    Each row: label, W-L(-P), win-rate bar with a 52.4% breakeven tick, and units (green/red)."""
    secs = ""
    for sec in c.get("sections", []):
        rows = ""
        for r in sec.get("rows", []):
            w, l, pu = int(r.get("w", 0)), int(r.get("l", 0)), int(r.get("p", 0))
            n = w + l
            rate = (100.0 * w / n) if n else 0.0
            u = r.get("units")
            col = GREY if u is None else (GREEN if u > 0 else (RED if u < 0 else GREY))
            utxt = "n/a" if u is None else f"{float(u):+.2f}u"
            rec = f"{w}-{l}" + (f"-{pu}" if pu else "")
            thin = n < 8
            bar = (f'<div class="bt"><div class="bf" style="width:{rate:.0f}%;background:{BLUE if not thin else "#3B4A63"}"></div><div class="tick"></div></div>'
                   if n else '<div class="bt"></div>')
            rows += (f'<div class="r"><div class="rl2">{e(r.get("label"))}</div><div class="rr">{rec}</div>{bar}'
                     f'<div class="rp">{rate:.0f}%</div><div class="ru" style="color:{col}">{utxt}</div></div>')
        secs += f'<div class="sec"><div class="sh">{e(sec.get("heading"))}</div>{rows}</div>'
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&family=JetBrains+Mono:wght@500;700&display=swap" rel="stylesheet">
<style>
body{{margin:0;background:#0B0E13}}
#card{{width:800px;box-sizing:border-box;background:#0B0E13;font-family:Inter,system-ui,sans-serif;color:#E8ECF2;padding:44px;display:flex;flex-direction:column;gap:24px}}
.brand{{font-size:13px;font-weight:700;letter-spacing:3px;color:{GOLD}}}
.ttl{{font-size:44px;font-weight:900;letter-spacing:-1px;line-height:1.05}}
.sub{{font-size:16px;color:{GREY}}}
.sec{{display:flex;flex-direction:column;gap:9px;background:#131820;border:1px solid #222936;border-radius:14px;padding:18px 22px}}
.sh{{font-size:12px;font-weight:700;letter-spacing:2px;color:{GREY};margin-bottom:4px}}
.r{{display:grid;grid-template-columns:200px 78px minmax(0,1fr) 44px 86px;align-items:center;gap:12px;font-size:15px}}
.rl2{{font-weight:600}}
.rr{{font-family:'JetBrains Mono',monospace;color:#C9D1DC;font-size:14px}}
.bt{{position:relative;height:10px;border-radius:5px;background:#1B212B}}
.bf{{height:10px;border-radius:5px}}
.tick{{position:absolute;left:52.4%;top:-3px;width:2px;height:16px;background:{GOLD}}}
.rp{{text-align:right;font-family:'JetBrains Mono',monospace;font-size:13px;color:#C9D1DC}}
.ru{{text-align:right;font-family:'JetBrains Mono',monospace;font-weight:700;font-size:15px}}
.foot{{display:flex;justify-content:space-between;font-size:12px;color:#7D8796;border-top:1px solid #222936;padding-top:14px}}
</style></head><body><div id="card">
<div><div class="brand">{e(c.get("brand") or "SHARP SIGNALS")}</div></div>
<div style="display:flex;flex-direction:column;gap:8px"><div class="ttl">{e(c.get("title"))}</div><div class="sub">{e(c.get("subtitle"))}</div></div>
{secs}
<div class="foot"><div>Gold tick = 52.4% breakeven at -110 · dim bars = under 8 graded</div><div>{e(c.get("footer") or "Leans, not guarantees")}</div></div>
</div></body></html>'''

def render_summaries(cards, out_dir):
    from playwright.sync_api import sync_playwright
    os.makedirs(out_dir, exist_ok=True)
    paths = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 800, "height": 1400}, device_scale_factor=1.5)
        for i, c in enumerate(cards):
            page.set_content(summary_html(c), wait_until="networkidle")
            path = os.path.join(out_dir, f"summary_{i + 1}.png")
            page.locator("#card").screenshot(path=path)
            paths.append(path)
        browser.close()
    return paths


ORANGE = "#FF9F43"

def board_html(c):
    """NFL Props Tier A board (design A, Oct 22). Card dict:
    {"brand","title","subtitle","sections":[{"heading","picks":[{"player","market","side":"U"|"O","line":43.5,
      "book":"FD","price":-113,"model":61,"pin":"LEAN+STRONG agrees"|"against LEAN"|null,"pf":"U65"|null,
      "note":"Q ankle, void if out"|null}]}],"footer"}
    Break-even is computed from the price here, so it cannot be mis-stated."""
    def be(p):
        p = float(p)
        return 100 * abs(p) / (abs(p) + 100) if p < 0 else 10000 / (p + 100)
    def chip(t, col):
        return f'<span class="chip" style="color:{col};border-color:{col}55;background:{col}14">{e(t)}</span>'
    secs = ""
    for sec in c.get("sections", []):
        rows = ""
        for i, p in enumerate(sec.get("picks", []), 1):
            if p.get("chips") is not None:
                cols = {"green": GREEN, "red": RED, "blue": BLUE, "grey": GREY, "orange": ORANGE, "gold": GOLD}
                cs = "".join(chip(ch.get("t"), cols.get(ch.get("c"), GREY)) for ch in p.get("chips", []))
                n = int(p.get("sources") or 0)
                sc = p.get("score")
                segs = "".join(f'<div class="sg" style="background:{GREEN if k < n else "#1B212B"}"></div>' for k in range(3))
                pr = p.get("price")
                ptxt = "" if pr in (None, "") else f'{float(pr):+.0f}'
                if sc is not None:
                    # Sharp Score mode: big number is the 0-100 score, price moves to the small label, bar = score
                    scn = max(0, min(100, float(sc)))
                    scol = GOLD if scn >= 70 else GREEN if scn >= 50 else GREY
                    segs = "".join(f'<div class="sg" style="background:{scol if scn >= t else "#1B212B"}"></div>' for t in (30, 50, 70))
                    n_txt = f'SHARP SCORE {scn:.0f}'
                    big = f'<span class="mp" style="color:{scol}">{scn:.0f}</span>'
                    bk = f'{e(p.get("book") or "")} {ptxt}'.strip()
                elif p.get("polyHot") is not None:
                    # Polymarket sharp-wallet report (Nov 20 2026): big number = their average Polymarket price as
                    # American odds; bars = HOT wallets (green) then COLD wallets (red) on this side, up to 3.
                    hn, cn = int(p.get("polyHot") or 0), int(p.get("polyCold") or 0)
                    cols_ = [GREEN] * min(hn, 3) + [RED] * min(cn, max(0, 3 - min(hn, 3)))
                    segs = "".join(f'<div class="sg" style="background:{cols_[k] if k < len(cols_) else "#1B212B"}"></div>' for k in range(3))
                    n_txt = f'{hn} HOT / {cn} COLD - Poly avg price'
                    big = f'<span class="mp" style="color:{GREEN if hn else RED}">{ptxt or "-"}</span>'
                    bk = ""
                elif p.get("usual") is not None:
                    # Sharp Flow mode: big number is the biggest bet vs that wallet's usual size (2.3x = 2.3 times normal)
                    u = float(p["usual"])
                    ucol = GOLD if u >= 2 else GREEN if u >= 1.5 else GREY
                    segs = "".join(f'<div class="sg" style="background:{ucol if u >= t else "#1B212B"}"></div>' for t in (1.0, 1.5, 2.0))
                    n_txt = "vs their usual bet"
                    big = f'<span class="mp" style="color:{ucol}">{u:.1f}x</span>'
                    bk = ptxt
                else:
                    n_txt = f'{n} of 3 sources'
                    big = f'<span class="mp">{ptxt}</span>'
                    bk = e(p.get("book") or "")
                sub = p.get("sub") or ""
                rows += (f'<div class="pr"><div class="pn">{i}</div>'
                         f'<div><div class="pt">{e(p.get("bet"))} <span class="pp">{e(sub)}</span></div>'
                         f'<div class="cs">{cs}</div></div>'
                         f'<div><div class="pm"><span class="bk">{bk}</span>{big}</div>'
                         f'<div class="sgs">{segs}</div>'
                         f'<div class="ed">{n_txt}</div></div></div>')
                continue
            price = float(p.get("price"))
            m = float(p.get("model") or 0)
            b = be(price)
            side = {"U": "U", "O": "O"}.get(str(p.get("side", "")).upper()[:1], "")
            pin = p.get("pin")
            if pin:
                pc = chip("PIN " + str(pin), RED if "against" in str(pin).lower() else GREEN)
            else:
                pc = chip("PIN not posted", GREY)
            pf = chip("PF " + str(p["pf"]), BLUE) if p.get("pf") else ""
            note = chip(p["note"], ORANGE) if p.get("note") else ""
            edge = m - b
            ptxt = f'{price:+.0f}'
            rows += (f'<div class="pr"><div class="pn">{i}</div>'
                     f'<div><div class="pt">{e(p.get("player"))} <span class="pp">{side}{e(p.get("line"))} {e(p.get("market"))}</span></div>'
                     f'<div class="cs">{pc}{pf}{note}</div></div>'
                     f'<div><div class="pm"><span class="bk">{e(p.get("book"))} {ptxt}</span><span class="mp">{m:.0f}%</span></div>'
                     f'<div class="bt"><div class="bf" style="width:{min(m,100):.0f}%;background:{GREEN}"></div><div class="tick" style="left:{b:.1f}%"></div></div>'
                     f'<div class="ed">edge {edge:+.0f} pts</div></div></div>')
        secs += f'<div class="sec"><div class="sh">{e(sec.get("heading"))}</div>{rows}</div>'
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&family=JetBrains+Mono:wght@500;700&display=swap" rel="stylesheet">
<style>
body{{margin:0;background:#0B0E13}}
#card{{width:800px;box-sizing:border-box;background:#0B0E13;font-family:Inter,system-ui,sans-serif;color:#E8ECF2;padding:40px;display:flex;flex-direction:column;gap:20px}}
.brand{{font-size:13px;font-weight:700;letter-spacing:3px;color:{GOLD}}}
.ttl{{font-size:40px;font-weight:900;letter-spacing:-1px;line-height:1.05}}
.sub{{font-size:15px;color:{GREY};margin-top:6px}}
.sec{{background:#131820;border:1px solid #222936;border-radius:14px;padding:16px 20px;display:flex;flex-direction:column;gap:2px}}
.sh{{font-size:12px;font-weight:700;letter-spacing:2px;color:{GREY};margin-bottom:8px}}
.pr{{display:grid;grid-template-columns:22px minmax(0,1fr) 150px;gap:12px;align-items:center;padding:9px 0;border-top:1px solid #1E2531}}
.pn{{font-family:'JetBrains Mono',monospace;color:#5F6B7C;font-size:13px}}
.pt{{font-weight:800;font-size:16px}} .pp{{font-weight:600;color:{GREY}}}
.cs{{margin-top:5px}}
.chip{{display:inline-block;font-size:11px;font-weight:700;letter-spacing:.3px;border:1px solid;border-radius:6px;padding:2px 7px;margin-right:5px;white-space:nowrap}}
.pm{{display:flex;justify-content:space-between;align-items:baseline}}
.bk{{font-family:'JetBrains Mono',monospace;font-size:12px;color:{GREY}}}
.mp{{font-family:'JetBrains Mono',monospace;font-weight:700;font-size:20px;color:{GREEN}}}
.bt{{position:relative;height:10px;border-radius:5px;background:#1B212B;margin-top:6px}}
.bf{{height:10px;border-radius:5px}}
.tick{{position:absolute;top:-3px;width:2px;height:16px;background:{GOLD}}}
.ed{{font-family:'JetBrains Mono',monospace;font-size:11px;color:{GREY};margin-top:4px;text-align:right}}
.sgs{{display:flex;gap:4px;margin-top:6px}} .sg{{flex:1;height:10px;border-radius:5px}}
.foot{{display:flex;justify-content:space-between;font-size:12px;color:#7D8796;border-top:1px solid #222936;padding-top:12px}}
</style></head><body><div id="card">
<div><div class="brand">{e(c.get("brand") or "NFL PROPS MODEL")}</div></div>
<div><div class="ttl">{e(c.get("title") or "Tier A picks")}</div><div class="sub">{e(c.get("subtitle"))}</div></div>
{secs}
<div class="foot"><div>{e(c.get("legend") or "Gold tick = break-even at the book price · model % is our win probability")}</div><div>{e(c.get("footer") or "Leans, not guarantees")}</div></div>
</div></body></html>'''

def sharpflow_html(c):
    """Sharp Flow matchup board (design E, Nov 18 - Derek asked to copy his light-theme reference card almost exactly:
    cream card, orange tag line above a huge play headline, grey price pill, green "For it" rows, red "Against it"
    rows with a team label, one "where the sharp money went" bar, a confidence bar, and a dark callout footer line).
    Card dict: {"brand","title","subtitle","sections":[{"heading","picks":[
      "eyebrow" (e.g. "NBA - WED NOV 18"), "time" (e.g. "10:10 PM CT", optional pill),
      "tag":{"t","icon"} (orange label above the headline, e.g. "EDGE - HORNETS"),
      "bet" (huge headline - the play), "price" (grey pill, optional),
      "for":{"team","rows":[{"wallet","market","record","roi","dollars","note","status":{"t","c"}}]},
      "against":{"team","rows":[...]} (same row shape; every row always shows team/record/roi/dollars/status - never implied),
      "moneyBar":[{"team","pct","dollars","c":"grey"|"red"|"green"|...}],
      "confidence": 0-9 (optional gauge), "callout":{"plain","highlight"} (optional dark footer line),
      "footerLabel" (optional small centered caption)
    ]}]}],"legend","footer"}. Falls back to board_html for any pick with no "for" key, so older cards still render."""
    VCOL = {"gold": "#D9770A", "orange": "#D9770A", "blue": "#3B6FD9", "grey": "#8A8F9E", "green": "#1E8E5A", "red": "#D23C3C"}
    NAVY = "#1B2238"

    def row(r, fg):
        roi = r.get("roi")
        roitxt = (f'{roi:+.0f}%' if isinstance(roi, (int, float)) else (roi or ""))
        d = r.get("dollars")
        dtxt = (f'${d / 1000:.1f}K' if isinstance(d, (int, float)) and d >= 1000
                else (f'${d:.0f}' if isinstance(d, (int, float)) else ""))
        st = r.get("status") or {}
        stcol = VCOL.get(st.get("c"), "#6B7280")
        note = " · ".join(x for x in [dtxt, r.get("note")] if x)
        # Source pill (Derek, Nov 20 2026): Polymarket wallet rows sit in the same For it / Against it boxes as
        # Sharp Flow rows, so each one carries a POLYMARKET pill to say where it came from.
        srcpill = ('<span class="src">' + e(r.get("src")) + '</span>') if r.get("src") else ''
        return (
            '<div class="row2">'
            + '<div class="rtop">' + srcpill + '<span class="rteam">' + e(r.get("team")) + '</span>'
            + '<span class="rwal">' + e(r.get("wallet")) + '</span>'
            + (('<span class="same' + (' sameopp' if (r.get("same") or {}).get("opp") else '') + '">\U0001F501 ' + ('SAME WALLET - BOTH SIDES' if (r.get("same") or {}).get("opp") else 'SAME WALLET') + '</span>') if r.get("same") else '')
            + '<span class="rmk">' + e(r.get("market")) + '</span>'
            + '<span class="rrecw"><span class="rrec">' + e(r.get("record")) + '</span>'
            # Label under the record (Derek, Nov 20 2026): which sport, bet type and window the record is for.
            + ('<span class="rrecl">' + e(r.get("recLabel") or ((r.get("market") or "") + " record")) + '</span>' if r.get("record") else '')
            + '</span></div>'
            + ('<div class="rn">' + e(note) + '</div>' if note else '')
            + (('<div class="samedet' + (' sameopp' if (r.get("same") or {}).get("opp") else '') + '">Also on: ' + e((r.get("same") or {}).get("detail")) + '</div>') if r.get("same") else '')
            # Labeled record lines (Derek, Dec 4 2026): sport record and press record, each with its own label.
            + "".join(
                '<div class="rl"><span class="rll">' + e(x.get("label")) + '</span><span class="rlv">' + e(x.get("value")) + '</span>'
                + (('<span class="rlt rlt-' + e((x.get("tag") or {}).get("c") or "grey") + '">' + e((x.get("tag") or {}).get("t")) + '</span>') if x.get("tag") else '')
                + '</div>' for x in (r.get("recs") or []))
            + '<div class="rbot"><span class="rroi" style="color:' + fg + '">' + e(roitxt) + '</span>'
            + ('<span class="rstatus" style="color:' + stcol + '">' + e(st.get("t")) + '</span>' if st.get("t") else '')
            + '</div></div>'
        )

    def bar(segs, empty_txt):
        segs = [s for s in (segs or []) if s]
        if not segs:
            return '<div class="barempty">' + e(empty_txt) + '</div>'
        total = sum(max(0, s.get("pct") or 0) for s in segs) or 1
        parts = ""
        for s in segs:
            w = max(0, s.get("pct") or 0) / total * 100
            col = VCOL.get(s.get("c"), "#8A8F9E")
            d = s.get("dollars")
            dtxt = (f' · ${d / 1000:.0f}K' if isinstance(d, (int, float)) and d >= 1000
                    else (f' · ${d:.0f}' if isinstance(d, (int, float)) else ""))
            if w < 1:
                continue
            txtcol = "#fff" if w >= 30 else NAVY
            label = e(s.get("team")) + " " + f'{s.get("pct") or 0:.0f}%' + (dtxt if w >= 30 else "")
            parts += (f'<div class="seg" style="width:{w:.2f}%;background:{col};color:{txtcol}">' + label + '</div>')
        return '<div class="bar">' + parts + '</div>'

    secs = ""
    for sec in c.get("sections", []):
        cards_html = ""
        for p in sec.get("picks", []):
            if "for" not in p:
                return board_html(c)  # mixed/old-shape card - use the chip renderer for the whole thing
            forblk, agblk = p.get("for") or {}, p.get("against") or {}
            # Sharp Flow rows keep their top-3 cap; Polymarket rows (src set) are added after them, up to 2,
            # so a big Sharp Flow board can never push a Poly match off the card.
            pick_rows = lambda rs: [r for r in rs if not r.get("src")][:3] + [r for r in rs if r.get("src")][:2]
            forrows = "".join(row(r, "#1E8E5A") for r in pick_rows(forblk.get("rows") or []))
            agrows = "".join(row(r, "#D23C3C") for r in pick_rows(agblk.get("rows") or []))
            forsec = (
                '<div class="grp forgrp"><div class="gh" style="color:#1E8E5A">For it ✅'
                + ('<span class="gteam">' + e(forblk.get("team")) + '</span>' if forblk.get("team") else '') + '</div>' + forrows + '</div>'
            ) if forrows else ""
            agsec = (
                '<div class="grp aggrp"><div class="gh" style="color:#D23C3C">Against it \U0001F6A9'
                + ('<span class="gteam">' + e(agblk.get("team")) + '</span>' if agblk.get("team") else '') + '</div>' + agrows + '</div>'
            ) if agrows else ""
            price = p.get("price")
            pricechip = ('<span class="price">' + e(price) + '</span>') if price else ""
            timepill = ('<span class="time">' + e(p.get("time")) + '</span>') if p.get("time") else ""
            tag = p.get("tag") or {}
            # Source tags next to the verdict (Derek, Nov 20 2026): SHARP FLOW, plus POLYMARKET only when a classified
            # Polymarket wallet is on one of this game's sides. Older cards without "sources" show SHARP FLOW.
            srcs = p.get("sources") or ["SHARP FLOW"]
            srctags = "".join('<span class="srctag' + (' poly' if s_ == "POLYMARKET" else '') + '">' + e(s_) + '</span>' for s_ in srcs)
            tagrow = (
                '<div class="tag">' + (e(tag.get("icon")) + ' ' if tag.get("icon") else '⚠️ ') + e(tag.get("t")) + srctags + '</div>'
            ) if tag.get("t") else ""
            # SharpFlow's own record for this sport + bet type (Derek, Dec 4 2026): always visible, right under the verdict.
            sr = p.get("siteRec") or {}
            srrow = ""
            if sr.get("label"):
                srrow = (
                    '<div class="siterec sr-' + e(sr.get("c") or "grey") + '"><span class="srl">SHARPFLOW RECORD</span>'
                    '<span class="srb">' + e(sr.get("label")) + '</span>'
                    + ('<span class="srt">' + e(sr.get("tier")) + '</span>' if sr.get("tier") else '')
                    + ('<span class="srv">' + e(sr.get("record")) + ' &middot; ' + e(sr.get("units")) + '</span>' if sr.get("record") else '<span class="srv">no record yet</span>')
                    + '</div>'
                )
            conf = p.get("confidence")
            confrow = ""
            if conf is not None:
                pct = max(0, min(9, float(conf))) / 9 * 100
                confrow = (
                    '<div class="confrow"><div class="confl">CONFIDENCE</div>'
                    '<div class="conftrack"><div class="conffill" style="width:' + f'{pct:.0f}' + '%"></div></div>'
                    '<div class="confn">' + f'{conf:g}' + '/9</div></div>'
                )
            callout = p.get("callout")
            calloutrow = (
                '<div class="callout">' + e(callout.get("plain")) + '<span class="hi">' + e(callout.get("highlight")) + '</span></div>'
            ) if callout else ""
            footlabel = ('<div class="footlabel">' + e(p.get("footerLabel")) + '</div>') if p.get("footerLabel") else ""
            cards_html += (
                '<div class="gm"><div class="ghead"><div class="eyebrow">' + e(p.get("eyebrow")) + '</div>' + timepill + '</div>'
                + tagrow + srrow
                + '<div class="gt">' + e(p.get("bet")) + '</div>' + pricechip
                + forsec + agsec
                + '<div class="bl">Where the sharp money went</div>' + bar(p.get("moneyBar"), "no counted money either side")
                + confrow + calloutrow + footlabel
                + '</div>'
            )
        secs += '<div class="sec"><div class="sh">' + e(sec.get("heading")) + '</div>' + cards_html + '</div>'
    head = (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&display=swap" rel="stylesheet">'
        '<style>'
        'body{margin:0;background:#15110A}'
        '#card{width:800px;box-sizing:border-box;background:radial-gradient(1000px 500px at 50% -10%,#241C10,#15110A 65%);'
        'font-family:Inter,system-ui,sans-serif;padding:36px;display:flex;flex-direction:column;gap:18px}'
        '.sec{display:flex;flex-direction:column;gap:18px}'
        '.sh{font-size:11px;font-weight:700;letter-spacing:2px;color:#9A9480;padding:0 6px}'
        '.gm{background:#FBF7EE;border-radius:26px;padding:34px 32px;display:flex;flex-direction:column;gap:16px;'
        'box-shadow:0 10px 40px rgba(0,0,0,.35);color:' + NAVY + '}'
        '.ghead{display:flex;justify-content:space-between;align-items:flex-start}'
        '.eyebrow{font-size:13px;font-weight:700;letter-spacing:2px;color:#6B7280}'
        '.time{background:' + NAVY + ';color:#fff;font-size:13px;font-weight:700;border-radius:999px;padding:7px 14px;white-space:nowrap}'
        '.tag{color:#D9770A;font-size:16px;font-weight:800;letter-spacing:.5px;display:flex;align-items:center;flex-wrap:wrap;gap:8px}'
        '.srctag{font-size:11px;font-weight:800;letter-spacing:.8px;color:#fff;background:' + NAVY + ';border-radius:6px;padding:3px 8px}'
        '.srctag.poly{background:#2E5BFF}'
        '.src{font-size:10px;font-weight:800;letter-spacing:.8px;color:#fff;background:#2E5BFF;border-radius:5px;padding:2px 6px}'
        '.gt{font-weight:900;font-size:40px;line-height:1.05;letter-spacing:-.5px;margin-top:-4px}'
        '.price{display:inline-block;background:#ECE8DD;color:#4B5366;font-weight:700;font-size:15px;'
        'border-radius:10px;padding:6px 14px;width:fit-content}'
        '.grp{display:flex;flex-direction:column;gap:8px}'
        '.gh{font-size:17px;font-weight:800;display:flex;align-items:baseline;gap:8px}'
        '.gteam{font-size:12px;font-weight:800;letter-spacing:.5px;color:#6B7280;background:#ECE8DD;border-radius:999px;'
        'padding:2px 10px}'
        '.forgrp .row2{background:#E7F4EC}'
        '.aggrp .row2{background:#FDECEC}'
        '.row2{border-radius:12px;padding:12px 16px;display:flex;flex-direction:column;gap:4px}'
        '.rtop{display:flex;align-items:baseline;gap:8px;flex-wrap:wrap}'
        '.rteam{font-weight:900;font-size:13px;letter-spacing:.4px}'
        '.rwal{font-family:ui-monospace,monospace;font-size:13px;font-weight:700;color:#4B5366}'
        '.rmk{font-size:13px;color:#6B7280}'
        '.rrecw{margin-left:auto;display:flex;flex-direction:column;align-items:flex-end;line-height:1.1}'
        '.rrec{font-weight:900;font-size:18px}'
        '.rrecl{font-size:10px;font-weight:800;letter-spacing:.5px;color:#8A8F9E;text-transform:uppercase;margin-top:2px;white-space:nowrap}'
        '.rn{font-size:13px;color:#6B7280}'
        '.rbot{display:flex;align-items:baseline;gap:10px}'
        '.rroi{font-weight:900;font-size:17px}'
        '.rstatus{font-size:12px;font-weight:800;letter-spacing:.4px}'
        '.bl{font-size:16px;font-weight:800;margin-top:2px}'
        '.bar{display:flex;height:48px;border-radius:10px;overflow:hidden}'
        '.seg{display:flex;align-items:center;justify-content:center;font-size:14px;font-weight:800;white-space:nowrap;overflow:hidden}'
        '.barempty{height:40px;border-radius:10px;background:#ECE8DD;display:flex;align-items:center;justify-content:center;'
        'font-size:13px;color:#6B7280}'
        '.same{font-size:10px;font-weight:900;letter-spacing:.6px;border-radius:5px;padding:3px 8px;background:#1B2238;color:#fff;white-space:nowrap}'
        '.same.sameopp{background:#D9770A}'
        '.samedet{font-size:12px;font-weight:800;color:#1B2238;margin-top:4px}.samedet.sameopp{color:#B45309}'
        '.rl{display:flex;align-items:center;flex-wrap:wrap;gap:8px;margin-top:5px}'
        '.rll{font-size:10px;font-weight:800;letter-spacing:.8px;color:#6B7280}'
        '.rlv{font-size:14px;font-weight:800;color:#1B2238}'
        '.rlt{font-size:10px;font-weight:800;letter-spacing:.6px;border-radius:5px;padding:2px 7px}'
        '.rlt-orange{background:#D9770A;color:#fff}.rlt-grey{background:#E7E3D8;color:#6B7280}'
        '.siterec{display:flex;align-items:center;flex-wrap:wrap;gap:10px;border-radius:12px;padding:10px 14px;font-weight:800}'
        '.siterec .srl{font-size:11px;letter-spacing:1.2px;opacity:.75}'
        '.siterec .srb{font-size:15px;letter-spacing:.4px}'
        '.siterec .srt{font-size:16px;font-weight:900;border-radius:6px;padding:1px 9px;background:rgba(255,255,255,.9)}'
        '.siterec .srv{font-size:15px;margin-left:auto}'
        '.sr-red{background:#FBE3E1;color:#B3261E}.sr-red .srt{color:#B3261E}'
        '.sr-green{background:#DDF3E6;color:#15703F}.sr-green .srt{color:#15703F}'
        '.sr-grey{background:#ECE8DD;color:#5B5646}.sr-grey .srt{color:#5B5646}'
        '.confrow{display:flex;align-items:center;gap:14px;margin-top:4px}'
        '.confl{font-size:12px;font-weight:800;letter-spacing:1px;color:#6B7280;white-space:nowrap}'
        '.conftrack{flex:1;height:10px;border-radius:5px;background:#E7E3D8}'
        '.conffill{height:10px;border-radius:5px;background:linear-gradient(90deg,#B98A3C,#E0932C)}'
        '.confn{font-weight:900;font-size:22px;white-space:nowrap}'
        '.callout{background:' + NAVY + ';color:#fff;font-weight:700;font-size:16px;border-radius:14px;padding:16px 18px}'
        '.callout .hi{color:#E0A64E}'
        '.footlabel{text-align:center;font-size:11px;font-weight:700;letter-spacing:2px;color:#A9A08C;margin-top:2px}'
        '.foot{display:flex;justify-content:space-between;font-size:11px;color:#9A9480;padding:0 6px}'
        '</style></head><body><div id="card">'
        + secs +
        '<div class="foot"><div>' + e(c.get("legend") or "") + '</div><div>'
        + e(c.get("footer") or "Wallet money, not a pick. Leans, not guarantees") + '</div></div>'
        '</div></body></html>'
    )
    return head


def sharpflow2_html(c):
    """Sharp Flow play card, v2 (Dec 13 2026): dark navy card, team header, big hero stat, record rows, money bar,
    confidence bar and a compact sharps list. Same card dict as sharpflow_html; only fields we really have are drawn,
    anything missing is skipped (no placeholders). Falls back to the v1 renderer for old-shape picks."""
    import re
    GOLD, GREEN, RED, BG, TILE, MUT, LINE = "#F2B53A", "#2FBF71", "#E5534B", "#0E1226", "#181D38", "#8B92B0", "#232A4D"

    def dtxt(d):
        if isinstance(d, (int, float)):
            return f"${d / 1000:.1f}K" if d >= 1000 else f"${d:.0f}"
        return ""

    def short(label):
        t = (label or "").replace(" - ALL BETS", "").replace("ALL BETS", "").replace("WHEN PRESSING (1.5x+ usual) IN", "PRESSING IN").strip(" -")
        return t[:34]

    cards_html = ""
    for sec in c.get("sections", []):
        for p in sec.get("picks", []):
            if "for" not in p:
                return sharpflow_html(c)
            forblk, agblk = p.get("for") or {}, p.get("against") or {}
            frows, arows = list(forblk.get("rows") or []), list(agblk.get("rows") or [])
            top = frows[0] if frows else {}
            eyebrow = p.get("eyebrow") or ""
            away, _, home = eyebrow.partition(" at ")
            bet = p.get("bet") or ""
            tier, _, headline = bet.partition(" - ")
            if not headline:
                tier, headline = "", bet
            sport_line = (sec.get("heading") or "").split(" - ")[0].upper() + (" - " + (sec.get("date") or "") if sec.get("date") else "")
            timepill = p.get("time") or ""
            tag = p.get("tag") or {}
            srcs = p.get("sources") or ["SHARP FLOW"]
            # hero: the top sharp's size vs usual, else the top ticket in dollars
            note = " ".join(str(x) for x in [top.get("note")] if x)
            m = re.search(r"(\d+(?:\.\d+)?)x usual", note)
            if m:
                hero, hero_cap = m.group(1) + "x", "the top sharp's bet vs his usual size"
            elif isinstance(top.get("dollars"), (int, float)):
                hero, hero_cap = dtxt(top["dollars"]), "top sharp ticket on this side"
            else:
                hero, hero_cap = "", ""
            l10 = re.search(r"L10 (\d+-\d+)", note)
            tiles = []
            if isinstance(top.get("dollars"), (int, float)):
                tiles.append((dtxt(top["dollars"]), "TOP SHARP TICKET"))
            if top.get("record"):
                tiles.append((top["record"], short(top.get("recLabel") or "MARKET RECORD").upper()))
            if l10:
                tiles.append((l10.group(1), "LAST 10"))
            tiles = tiles[:3]
            tiles_html = "".join(f'<div class="t"><div class="tv">{e(v)}</div><div class="tl">{e(l)}</div></div>' for v, l in tiles)
            recs_html = ""
            for r_ in (top.get("recs") or [])[:4]:
                tg = (r_.get("tag") or {}).get("t")
                recs_html += ('<div class="rr"><span class="rl">' + e(short(r_.get("label")))
                              + (('<br><span class="rtag">' + e(tg) + '</span>') if tg else '') + '</span><span class="rv">' + e(r_.get("value")) + '</span></div>')
            # money bar
            segs = [s_ for s_ in (p.get("moneyBar") or []) if s_ and (s_.get("pct") or 0) >= 1]
            bar_html = ""
            if segs:
                tot = sum(s_.get("pct") or 0 for s_ in segs) or 1
                for s_ in segs:
                    w = (s_.get("pct") or 0) / tot * 100
                    col = {"green": GREEN, "red": RED, "gold": GOLD, "orange": GOLD}.get(s_.get("c"), "#59607F")
                    lab = e(s_.get("team")) + f' {s_.get("pct") or 0:.0f}%' + ((" - " + dtxt(s_.get("dollars"))) if w >= 28 and s_.get("dollars") else "")
                    bar_html += f'<div class="seg" style="width:{w:.1f}%;background:{col}">{lab}</div>'
                bar_html = '<div class="sh">WHERE THE SHARP MONEY WENT</div><div class="bar">' + bar_html + '</div>'
            # callout / against
            co = p.get("callout") or {}
            co_txt = ((co.get("plain") or "") + (co.get("highlight") or "")).strip()
            # confidence
            conf = p.get("confidence")
            conf_html = ""
            if conf is not None:
                pct = max(0, min(9, float(conf))) / 9 * 100
                conf_html = ('<div class="cf"><span class="cfl">CONFIDENCE</span><span class="cfn">' + f'{conf:g}' + '/9</span></div>'
                             '<div class="cft"><div class="cff" style="width:' + f'{pct:.0f}' + '%"></div></div>')
            # sharps list: for rows then against rows
            def srow(r_, good):
                col = GREEN if good else RED
                rec = r_.get("record") or ""
                sub = " - ".join(x for x in [dtxt(r_.get("dollars")), (r_.get("note") or "").split(", L10")[0]] if x)
                mk_ = r_.get("market") or ""
                lab = (r_.get("team") or "") + ((" " + mk_) if mk_ and mk_.upper() != (r_.get("team") or "").upper() else "")
                return ('<div class="sr"><div class="av" style="background:' + (GOLD if good else "#3A2030") + ';color:' + ("#2B1D00" if good else "#FFB4AE") + '">' + ("F" if good else "A") + '</div>'
                        '<div class="sm"><div class="sn">' + e(lab.strip()) + '</div><div class="ss">' + e(sub) + '</div></div>'
                        '<div class="sp" style="background:' + col + '">' + e(rec) + '</div></div>')
            sharps_rows = "".join(srow(r_, True) for r_ in frows[:3]) + "".join(srow(r_, False) for r_ in arows[:3])
            sharps_html = ('<div class="sh">THE SHARPS</div>' + sharps_rows) if sharps_rows else ""
            against_line = ""
            if arows:
                against_line = '<div class="ag">Against it: ' + e(", ".join(f"{(r_.get('team') or '')} {dtxt(r_.get('dollars'))}".strip() for r_ in arows[:3])) + '</div>'
            sr = p.get("siteRec") or {}
            siterec = ""
            if sr.get("label") and sr.get("record"):
                siterec = ('<div class="rec"><span>SHARPFLOW RECORD  -  ' + e(sr.get("label")) + '</span><b>' + e(sr.get("record")) + ' - ' + e(sr.get("units")) + '</b></div>')
            foot = p.get("footerLabel") or ""
            if foot.strip().upper() == "SHARP FLOW READ":
                foot = ""
            cards_html += (
                '<div class="gm">'
                '<div class="top"><span>' + e(sport_line) + '</span>' + (('<span class="pill">' + e(timepill) + '</span>') if timepill else '') + '</div>'
                '<div class="teams"><div class="tm">' + e((away or eyebrow).upper()) + '</div>' + (('<div class="at">AT</div><div class="tm">' + e(home.upper()) + '</div>') if home else '') + '</div>'
                + (('<div class="tg">' + e(tag.get("t")) + '</div>') if tag.get("t") else '')
                + '<div class="hl">' + e(headline) + '</div>'
                + ('<div class="tr"><span class="tier">' + e(tier) + '</span>' + (('<span class="px">' + e(p.get("price")) + '</span>') if p.get("price") and str(p.get("price")) not in headline else '')
                   + "".join('<span class="src">' + e(x) + '</span>' for x in srcs) + '</div>' if (tier or p.get("price")) else '')
                + (('<div class="hero">' + e(hero) + '</div><div class="hcap">' + e(hero_cap) + '</div>') if hero else '')
                + (('<div class="tiles">' + tiles_html + '</div>') if tiles_html else '')
                + (('<div class="recs">' + recs_html + '</div>') if recs_html else '')
                + bar_html
                + (('<div class="co">' + e(co_txt) + '</div>') if co_txt else '')
                + against_line + conf_html + sharps_html + siterec
                + (('<div class="fl">' + e(foot) + '</div>') if foot else '')
                + '</div>'
            )
    css = (
        '*{box-sizing:border-box}body{margin:0;background:#0A0D1C;font-family:-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}'
        '#card{width:560px;padding:14px;background:#0A0D1C}'
        '.gm{background:' + BG + ';color:#F1F3FB;border-radius:18px;padding:22px 22px 18px;margin-bottom:14px}'
        '.top{display:flex;justify-content:space-between;align-items:center;font-size:13px;letter-spacing:1.4px;color:' + MUT + '}'
        '.pill{border:1px solid #2A3157;border-radius:999px;padding:5px 14px;color:#F1F3FB;font-weight:700}'
        '.teams{display:flex;align-items:center;gap:12px;margin:20px 0 14px}'
        '.tm{flex:1;height:76px;border-radius:12px;background:#17204A;display:flex;align-items:center;justify-content:center;font-size:24px;font-weight:800;letter-spacing:1px;text-align:center;padding:0 8px}'
        '.at{font-size:14px;color:' + MUT + ';font-weight:700}'
        '.tg{text-align:center;color:' + GOLD + ';font-weight:800;font-size:17px;letter-spacing:.5px}'
        '.hl{text-align:center;font-size:34px;font-weight:800;line-height:1.1;margin:6px 0 10px}'
        '.tr{display:flex;justify-content:center;gap:8px;flex-wrap:wrap;margin-bottom:10px}'
        '.tier{border:1.5px solid ' + GOLD + ';color:' + GOLD + ';border-radius:999px;padding:5px 16px;font-size:13px;font-weight:800;letter-spacing:1.6px}'
        '.px{background:#232A4D;border-radius:999px;padding:6px 14px;font-size:14px;font-weight:700}'
        '.src{background:#1C2246;color:' + MUT + ';border-radius:999px;padding:6px 12px;font-size:11px;font-weight:700;letter-spacing:1.2px}'
        '.hero{text-align:center;font-size:92px;font-weight:800;line-height:1;margin-top:14px;letter-spacing:-2px}'
        '.hcap{text-align:center;color:' + MUT + ';font-size:15px;margin:8px 0 16px}'
        '.tiles{display:flex;gap:10px;margin-bottom:14px}'
        '.t{flex:1;background:' + TILE + ';border-radius:12px;padding:12px 6px;text-align:center}'
        '.tv{font-size:24px;font-weight:800}.tl{font-size:11px;letter-spacing:1.1px;color:' + MUT + ';margin-top:3px}'
        '.recs{background:' + TILE + ';border-radius:12px;padding:6px 14px;margin-bottom:14px}'
        '.rr{display:flex;align-items:center;gap:8px;padding:8px 0;border-bottom:1px solid ' + LINE + ';font-size:14px}.rr:last-child{border-bottom:0}'
        '.rl{color:' + MUT + ';font-size:12px;letter-spacing:.6px;flex:0 0 38%}.rv{font-weight:800;text-align:right}'
        '.rtag{display:inline-block;margin-top:5px;background:#3A2A0C;color:' + GOLD + ';border-radius:6px;padding:2px 8px;font-size:11px;font-weight:800;letter-spacing:.8px}'
        '.sh{font-size:12px;letter-spacing:1.6px;color:' + MUT + ';text-align:center;margin:16px 0 10px;font-weight:700}'
        '.bar{display:flex;border-radius:8px;overflow:hidden;height:34px}'
        '.seg{display:flex;align-items:center;justify-content:center;font-size:13px;font-weight:800;color:#07210F;white-space:nowrap;overflow:hidden}'
        '.co{text-align:center;color:' + MUT + ';font-size:14px;margin:10px 0 4px}'
        '.ag{text-align:center;color:' + RED + ';font-size:14px;font-weight:700;margin:10px 0 4px}'
        '.cf{display:flex;justify-content:space-between;align-items:baseline;margin-top:16px;font-size:12px;letter-spacing:1.6px;color:' + MUT + ';font-weight:700}'
        '.cfn{font-size:20px;color:#F1F3FB;letter-spacing:0}'
        '.cft{height:10px;border-radius:5px;background:#232A4D;margin:6px 0 4px}.cff{height:10px;border-radius:5px;background:' + GOLD + '}'
        '.sr{display:flex;align-items:center;gap:12px;padding:10px 0;border-top:1px solid ' + LINE + '}'
        '.av{width:32px;height:32px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:14px}'
        '.sm{flex:1;min-width:0}.sn{font-size:16px;font-weight:700}.ss{font-size:13px;color:' + MUT + ';margin-top:2px}'
        '.sp{color:#06210F;border-radius:9px;padding:7px 14px;font-size:15px;font-weight:800;white-space:nowrap}'
        '.rec{display:flex;justify-content:space-between;gap:10px;align-items:center;border-top:1px solid ' + LINE + ';margin-top:8px;padding-top:12px;font-size:11px;letter-spacing:1px;color:' + MUT + '}'
        '.rec b{font-size:14px;color:#F1F3FB;letter-spacing:0;white-space:nowrap}'
        '.fl{text-align:center;color:#6C7394;font-size:12px;margin-top:14px;font-weight:600}'
        '.ft{text-align:center;color:#6C7394;font-size:11px;padding:2px 10px}'
    )
    return ('<!doctype html><html><head><meta charset="utf-8"><style>' + css + '</style></head><body><div id="card">'
            + cards_html + '<div class="ft">' + e(c.get("footer") or "Wallet money, not a pick. Not betting advice.") + '</div></div></body></html>')


def render_boards(cards, out_dir):
    from playwright.sync_api import sync_playwright
    os.makedirs(out_dir, exist_ok=True)
    paths = []
    # v2 cards: one image per play so each reads on a phone (a 5-play board would be a 6000px tall picture)
    split = []
    for c in cards:
        if c.get("design") == "sharpflow2" and all("for" in p for sec in c.get("sections", []) for p in sec.get("picks", [])):
            for sec in c.get("sections", []):
                for p in sec.get("picks", []):
                    split.append({**c, "sections": [{**sec, "picks": [p]}]})
        else:
            split.append(c)
    cards = split
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 800, "height": 1400}, device_scale_factor=1.5)
        for i, c in enumerate(cards):
            page.set_content((sharpflow2_html(c) if c.get("design") == "sharpflow2" else sharpflow_html(c) if c.get("design") == "sharpflow" else board_html(c)), wait_until="networkidle")
            path = os.path.join(out_dir, f"board_{i + 1}.png")
            page.locator("#card").screenshot(path=path)
            paths.append(path)
        browser.close()
    return paths
