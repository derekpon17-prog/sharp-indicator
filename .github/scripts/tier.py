"""Sharp Slate tiering. Fixed rules (Derek, Nov 13 2026). Input: ledger-style rows. Output: plays / leans / passes.
Rules are frozen until ~200 graded plays per tier. Never tune from one day."""
import re

PLAY_CAP, LEAN_CAP, PASS_CAP, PER_GAME_PLAYS = 5, 3, 5, 2
MIXED_MIN = 5000       # sharp wallet money on the OTHER team in the same game (any team market) turns a play into MIXED
VEGAS_BEST = 80        # Pinnacle STRONG/MAX + Vegas 80+ is always a best play ...
TON = 25000            # ... unless sharp wallets have this much (and 2x our own side) on the other side

def money(n):
    n = float(n or 0)
    return f"${n/1000:.1f}K".replace(".0K", "K") if n >= 1000 else f"${int(n)}"

def price_txt(p):
    return "" if p is None else f"{int(p):+d}"

def units(price, result):
    """Derek's staking: plus odds risk 1u (win = price/100). Minus odds risk |price|/100 to win 1u."""
    if result in ("P", "PUSH", None, ""):
        return 0.0
    p = float(price)
    if result == "W":
        return round(p / 100.0, 2) if p > 0 else 1.0
    return -1.0 if p > 0 else round(-abs(p) / 100.0, 2)

def merge(rows):
    """One record per game+market+side: pin fields from the pin row, SF fields from the SF row, Vegas from either."""
    by = {}
    for r in rows:
        k = (r.get("game"), r.get("market"), r.get("side"))
        m = by.setdefault(k, {})
        for f, v in r.items():
            if f == "buckets":
                m["buckets"] = sorted(set(m.get("buckets", [])) | set(v or []))
            elif v is not None and (f not in m or m[f] in (None, "")):
                m[f] = v
    return list(by.values())

def has_pin(r):
    return r.get("pin_tier") in ("Strong", "Max")

def sf_cold(r):
    """Derek, Nov 16: wallet money from a wallet with negative all-time ROI in THIS sport and market does not count."""
    roi = r.get("sf_mkt_roi")
    l30 = r.get("sf_mkt_l30_roi") if r.get("sf_mkt_l30_roi") is not None else r.get("sf_l30_roi")  # Nov 17 form gate; Nov 18: last 30 days in THIS market when logged, else sport-wide
    return (roi is not None and float(roi) <= 0) or (l30 is not None and float(l30) <= 0)

def mkt_bets(r):
    import re
    m = re.match(r"(\d+)-(\d+)", str(r.get("sf_mkt_rec") or ""))
    return int(m.group(1)) + int(m.group(2)) if m else 0

def proven(r):
    """Nov 17: a star or lean must rest on a proven record in this market (10+ bets, +15% ROI), not on a big bet vs usual size."""
    roi = r.get("sf_mkt_roi")
    return mkt_bets(r) >= 10 and roi is not None and float(roi) >= 15

def sf_in(r):
    return 0.0 if sf_cold(r) else float(r.get("sf_dollars") or 0)

def vegas_ok(r):
    return (r.get("vegas_strength") or 0) >= 70

def sf_base(r):
    """Nov 30: lean-side money = counted ML + spread on this team (sf_team, from flags.json leanCounted); the row's own dollars if not set."""
    return float(r.get("sf_team") or sf_in(r))

def team_opp(r, recs):
    """Nov 30: counted wallet money against this row: its sf_opp, or the counted rows on the other team (ML and spread) / other total side."""
    total = r.get("market") == "TOTAL"
    other = sum(sf_in(x) for x in recs if x.get("game") == r.get("game") and (x.get("market") == "TOTAL") == total and x.get("side") != r.get("side"))
    return max(float(r.get("sf_opp") or 0), other)

def sf_agrees(r):
    d, o = sf_in(r), float(r.get("sf_opp") or 0)
    floor = 1000 * (2.5 if r.get("sport") == "NHL" else 1) * (1.5 if r.get("market") == "SPREAD" else 1)  # Nov 17 segment floors
    return d >= floor and o < 0.5 * sf_base(r)

def conflict_row(r, recs):
    """The SharpFlow-side record that opposes this Pinnacle record, if any."""
    if "SF_VS_PIN" not in (r.get("buckets") or []):
        return None
    c = [x for x in recs if x.get("game") == r.get("game") and x.get("market") == r.get("market")
         and x.get("side") != r.get("side") and sf_in(x) > 0]
    return max(c, key=sf_in) if c else {}

def chips(r):
    out = []
    if has_pin(r):
        out.append((f"PIN {r['pin_tier'].upper()} {str(r.get('pin_status') or '').lower()}".strip(),
                    "g" if r.get("pin_status") == "Stable" else "a"))
    else:
        out.append(("PIN no lean", "n"))
    v = r.get("vegas_strength")
    out.append((f"VEGAS {int(v)}", "b") if v and v >= 70 else (f"VEGAS {int(v)} (under 70)", "n") if v else ("VEGAS none", "n"))
    d = sf_in(r)
    if sf_cold(r):
        why = (f"{r.get('sf_mkt_rec') or ''} here ({float(r['sf_mkt_roi']):+.0f}% ROI)" if (r.get("sf_mkt_roi") is not None and float(r["sf_mkt_roi"]) < 0) else f"cold last 30 days ({float(r['sf_l30_roi']):+.0f}% ROI)")
        out.append((f"COLD WALLET {why}, not counted".replace("  ", " "), "r"))
    if d >= 1000:
        o = float(r.get("sf_opp") or 0)
        out.append((f"WALLETS {money(d)} vs {money(o)}", "a" if o >= 0.5 * sf_base(r) else "g" if has_pin(r) else "b"))
        vs = float(r.get("sf_max_vs_usual") or 0)
        if vs > 1:
            out.append((f"{vs:.1f}x their usual" + (" - size-up is not extra strength" if vs >= 1.5 else ""), "a" if vs >= 1.5 else "n"))
        if r.get("sf_all_ratio") is not None:
            out.append((f"{float(r['sf_all_ratio']):.1f}x their all-sport usual", "n"))
        if r.get("sf_mkt_rec"):
            roi = r.get("sf_mkt_roi")
            out.append((f"here {r['sf_mkt_rec']}" + (f" ({float(roi):+.0f}% ROI)" if roi is not None else ""), "g" if (roi or 0) >= 15 else "n"))
        if (r.get("sf_wallets") or 0) >= 2:
            out.append((f"{int(r['sf_wallets'])} wallets (same-side, not independent)", "n"))
    else:
        out.append(("WALLETS none", "n"))
    # SharpFlow's own record for this sport + bet type (Derek, Dec 4 2026), set on the row by the daily summary task from the
    # pull's record.bySportMarket: {"label","tier","record","units","c"}. Always shown; display only, never a tier input.
    sr = r.get("sf_site_rec")
    if sr and sr.get("label"):
        txt = f"SHARPFLOW REC {sr['label']}" + (f" {sr['tier']}" if sr.get("tier") else "") + (f" {sr['record']} {sr['units']}" if sr.get("record") else " none yet")
        out.append((txt, {"red": "r", "green": "g"}.get(sr.get("c"), "n")))
    # Polymarket (Nov 18 addition, display only - real on-chain wallets, NOT the SharpFlow "wallet"
    # terminology corrected in RUNBOOK section 11). Never affects PLAY/LEAN/PASS.
    poly_d = float(r.get("poly_dollars") or 0)
    poly_agree = False
    if poly_d >= 1000:
        poly_o = float(r.get("poly_opp") or 0)
        poly_agree = poly_o < 0.5 * poly_d
        out.append((f"POLY {money(poly_d)} vs {money(poly_o)}", "a" if not poly_agree else "g" if has_pin(r) else "b"))
        if (r.get("poly_wallets") or 0) >= 2:
            out.append((f"{int(r['poly_wallets'])} Poly wallets", "n"))
    # Polymarket classified wallets (Derek, Nov 20 2026): set by the window tasks from sharpflow/poly_matches.json,
    # only when a classified wallet actually bought THIS side. poly_hot / poly_cold = [{name, usd, rec, roi, n,
    # scope, same_as_sf}]. Display only - never moves a row between tiers. A HOT wallet that is the same bettor as a
    # SharpFlow ticket (same_as_sf) is shown grey and never counted as a second source.
    for w in (r.get("poly_hot") or []):
        same = bool(w.get("same_as_sf"))
        rec = f' {w["rec"]}' if w.get("rec") else ""
        roi = f' ({float(w["roi"]):+.0f}% ROI' + (f', {w.get("scope")})' if w.get("scope") else ")") if w.get("roi") is not None else ""
        l10 = f' - {w["l10"]}' if w.get("l10") else ""   # recent form, e.g. "L10 NBA 4-6" (Nov 20)
        out.append((f'POLY HOT {w.get("name")} {money(float(w.get("usd") or 0))}{rec}{roi}{l10}' + (" - same wallet as SF, not a 2nd source" if same else ""), "n" if same else "g"))
        if not same:
            poly_agree = True
    for w in (r.get("poly_cold") or []):
        rec = f' {w["rec"]}' if w.get("rec") else ""
        roi = f' ({float(w["roi"]):+.0f}% ROI' + (f', {w.get("scope")})' if w.get("scope") else ")") if w.get("roi") is not None else ""
        l10 = f' - {w["l10"]}' if w.get("l10") else ""
        out.append((f'POLY COLD {w.get("name")} {money(float(w.get("usd") or 0))}{rec}{roi}{l10} - fade flag', "r"))
    # Sharp Flow site lock (Derek, Nov 21 2026, council COUNCIL_2026-11-21_site-locks): set by the window tasks from the
    # `plays` list in sharpflow/latest.json when the site has an open staked lock on this game. site_lock = free text such as
    # "Texas Tech ML 2u - wallet money behind it". Display only: never moves a row between tiers, never counted as a source.
    if r.get("site_lock"):
        out.append(("SITE LOCK " + str(r["site_lock"]), "n"))
    # Kalshi (shadow only per the Aug 28 2026 council ruling in odds.js - thin graded sample,
    # never blended into a real score. Always grey/informational, never a counted source below.)
    if r.get("kalshi_prob") is not None:
        kp = float(r["kalshi_prob"])
        kp = kp * 100 if kp <= 1 else kp
        steam = r.get("kalshi_steam") or {}
        txt = f"KALSHI {kp:.0f}%" + (f" + steam {steam.get('movePP', 0):+.0f}pp" if steam.get("movePP") else "")
        out.append((txt, "n"))
    # Overlap count (Nov 18, display only): how many of Pinnacle/Vegas/SharpFlow/Polymarket independently
    # agree on this side. Kalshi is shadow and never counted. Never moves a row between tiers - section 14's
    # classify() stays exactly as frozen.
    agree = int(has_pin(r) and r.get("pin_status") != "Flipped") + int(vegas_ok(r)) + int(sf_agrees(r)) + int(poly_agree)
    if agree >= 2:
        out.append((f"{agree}/4 sources agree", "g" if agree >= 3 else "n"))
    return out

def classify(rows, sf_current=True):
    recs = merge(rows)
    if not sf_current:
        for r in recs:
            for f in ("sf_dollars", "sf_team", "sf_opp", "sf_max_vs_usual", "sf_wallets"):
                r.pop(f, None)
            r["buckets"] = [b for b in r.get("buckets", []) if not b.startswith("SF_")]
    plays, passes, leans = [], [], []
    for r in recs:
        if has_pin(r):
            c = conflict_row(r, recs)
            vb = (r.get("vegas_strength") or 0) >= VEGAS_BEST
            if c is not None and vb:
                opp = sf_in(c) if c else float(r.get("sf_opp") or 0)
                if not (opp >= TON and opp >= 2 * max(sf_in(r), 1)):
                    c = None   # not a ton of money against it: stays a best play
                    r["vb_note"] = "Sharp wallets disagree a little, not enough to stop it"
            if c is not None:
                o = c or {}
                r["tier"] = "PASS"
                r["why"] = (f"Pinnacle says {r.get('bet')}, but sharp wallets have {money(o.get('sf_dollars') or r.get('sf_opp'))} "
                            f"on {o.get('bet') or 'the other side'}"
                            + (f" at {float(o['sf_max_vs_usual']):.1f}x their usual" if o.get("sf_max_vs_usual") else "") + ". Pass.")
                r["chips"] = chips(r)[:2] + [(f"WALLETS {money(o.get('sf_dollars') or r.get('sf_opp'))} on {o.get('bet') or 'other side'}", "r")]
                passes.append(r)
            elif r.get("pin_status") == "Stable" or vb:
                r["agree"] = int(vegas_ok(r)) + int(sf_agrees(r))
                r["vb"] = vb
                plays.append(r)
    plays.sort(key=lambda r: (0 if r.get("vb") else 1, 0 if r["pin_tier"] == "Max" else 1, -r["agree"], r.get("first_seen") or "99"))
    kept, per = [], {}
    for r in plays:
        if per.get(r["game"], 0) >= PER_GAME_PLAYS:
            continue
        per[r["game"]] = per.get(r["game"], 0) + 1
        kept.append(r)
    plays = [r for r in kept if r.get('vb')] + [r for r in kept if not r.get('vb')][:PLAY_CAP]
    for r in plays:
        r["tier"] = "PLAY"
        bits = [f"Pinnacle {r['pin_tier']}" + (" and steady" if r.get("pin_status") == "Stable" else ", moved since open")]
        if vegas_ok(r): bits.append(f"Vegas {int(r['vegas_strength'])} agrees")
        if sf_agrees(r): bits.append(f"sharp wallets {money(sf_in(r))} agree")
        against = team_opp(r, recs)
        tail_txt = (r["vb_note"] if r.get("vb_note") else "Wallet money not current" if not sf_current
                    else f"Sharp wallets have {money(against)} against" if against > 0 else "Nothing against it")
        r["why"] = ", ".join(bits) + ". " + tail_txt + "."
        if r.get("vb"): r["star"] = True
        if r.get("vb"): r["why"] = "Pinnacle and Vegas 80+ agree. " + r["why"]
        r["chips"] = chips(r)
    # one verdict per game: opposing wallet money in another market moves a play to MIXED (disagree section), no star
    final = []
    pass_by_game = {p["game"]: p for p in passes}
    for r in plays:
        opp = None
        if r.get("market") in ("ML", "SPREAD"):
            for x in recs:
                if (x.get("game") == r["game"] and not has_pin(x) and x.get("market") in ("ML", "SPREAD")
                        and x.get("side") != r.get("side") and x.get("side") not in ("Over", "Under")
                        and sf_in(x) >= MIXED_MIN and (opp is None or sf_in(x) > sf_in(opp))):
                    opp = x
        if opp is None:
            final.append(r); continue
        r["tier"] = "MIXED"; r["star"] = False; r["vb"] = False
        r["why"] = (f"Pinnacle" + (f" and Vegas {int(r['vegas_strength'])}" if vegas_ok(r) else "") + f" like {r.get('bet')}, "
                    f"but sharp wallets have {money(sf_in(opp))} on {opp.get('bet') or 'the other team'}"
                    + (f" at {float(opp['sf_max_vs_usual']):.1f}x their usual" if opp.get("sf_max_vs_usual") else "") + ". Mixed, no bet.")
        r["chips"] = chips(r)[:2] + [(f"WALLETS {money(sf_in(opp))} on {opp.get('bet') or 'other team'}", "r")]
        pass_by_game[r["game"]] = r      # replaces any separate PASS row for the same game
    plays = final
    passes = list(pass_by_game.values())
    seen = {r["game"] for r in plays} | {r["game"] for r in passes}
    tails = {}
    for r in recs:
        if has_pin(r) or "SF_VS_PIN" in (r.get("buckets") or []):
            continue
        d, o, vs = sf_in(r), float(r.get("sf_opp") or 0), float(r.get("sf_max_vs_usual") or 0)
        p = r.get("sf_first_price", r.get("price"))
        if d >= 5000 and o < 0.25 * sf_base(r) and proven(r) and p is not None and -190 <= p <= 300:
            if r["game"] not in tails or d > sf_in(tails[r["game"]]):
                tails[r["game"]] = r
    leans = sorted(tails.values(), key=sf_in, reverse=True)[:LEAN_CAP]
    for r in leans:
        r["tier"] = "LEAN"
        r["star"] = proven(r) and (r.get("sf_l30_roi") is None or float(r["sf_l30_roi"]) >= 10)
        r["why"] = ("Real money, little against it, proven wallet in this market, price still takeable."
                    if r["star"] else "Sharp money is real and mostly unopposed, wallet record here is decent but not top form. No star.")
        r["chips"] = chips(r)
    return {"plays": plays, "leans": leans, "passes": passes[:PASS_CAP], "all": recs}
