"""Post each outbox/*.json card to Discord, then move it to sent/.

Two card formats:
  Text:   {"parts": ["<prefix> ...", "..."]}  - 1 to 6 plain-text messages.
  Embeds: {"route": "<prefix>", "content": "optional header line",
           "embeds": [ {Discord embed}, ... ]} - posted 10 embeds per message.
  Scorecards: same, plus "scorecards": [ {...}, ... ] (see render_scorecards.py) -
           each rendered to a PNG and posted as image attachments, 10 per message,
           before any embeds. A card may hold scorecards, embeds, or both.
The prefix picks the channel:
  "NFL Props"     -> secret DISCORD_NFLPROPS
  Summaries: "summaries": [ {...} ] - bar-chart summary images (see render_scorecards.summary_html),
           posted last, after any embeds.
  Sharp Slate: "slate": {title, stamp, sources, rows[], sf_current} and/or "returns": {date_label, day_label, rows[]} -
           rows are ledger-style; tier.py applies the fixed tier rules and render_slate.py draws the PNG.
  Boards: "boards": [ {...} ] - NFL Props Tier A board images (see render_scorecards.board_html),
           posted before any embeds (1-3 per card).
  "Sharp Signals" -> secret DISCORD_SIGNALS
  "Sharp Props"   -> secret DISCORD_PROPS
Exits 1 if any card fails (the file stays in outbox/ and GitHub marks the run failed)."""
import glob, json, os, shutil, sys, tempfile, time, uuid, urllib.request, urllib.error

ROUTES = {"NFL Props": "HOOK", "Sharp Signals": "HOOK_SIGNALS", "Sharp Props": "HOOK_PROPS"}

def post(hook, payload):
    payload = dict(payload, allowed_mentions={"parse": []})
    body = json.dumps(payload).encode()
    for attempt in range(3):
        req = urllib.request.Request(hook, data=body, method="POST",
                                     headers={"Content-Type": "application/json", "User-Agent": "discord-outbox"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.status
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 2:
                wait = float(json.loads(e.read() or b"{}").get("retry_after", 2))
                time.sleep(min(wait, 10))
                continue
            detail = e.read()[:300].decode("utf-8", "replace")
            raise RuntimeError(f"Discord returned {e.code}: {detail}")
    raise RuntimeError("Discord rate limit")

def post_files(hook, paths, content=None):
    boundary = "----outbox" + uuid.uuid4().hex
    payload = {"allowed_mentions": {"parse": []},
               "attachments": [{"id": i, "filename": os.path.basename(pth)} for i, pth in enumerate(paths)]}
    if content:
        payload["content"] = str(content)[:1990]
    chunks = [f"--{boundary}\r\nContent-Disposition: form-data; name=\"payload_json\"\r\nContent-Type: application/json\r\n\r\n".encode()
              + json.dumps(payload).encode() + b"\r\n"]
    for i, pth in enumerate(paths):
        chunks.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"files[{i}]\"; filename=\"{os.path.basename(pth)}\"\r\nContent-Type: image/png\r\n\r\n".encode()
                      + open(pth, "rb").read() + b"\r\n")
    chunks.append(f"--{boundary}--\r\n".encode())
    body = b"".join(chunks)
    for attempt in range(3):
        req = urllib.request.Request(hook, data=body, method="POST",
                                     headers={"Content-Type": f"multipart/form-data; boundary={boundary}", "User-Agent": "discord-outbox"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.status
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 2:
                wait = float(json.loads(e.read() or b"{}").get("retry_after", 2))
                time.sleep(min(wait, 10))
                continue
            raise RuntimeError(f"Discord returned {e.code}: {e.read()[:300].decode('utf-8', 'replace')}")
    raise RuntimeError("Discord rate limit")

def clean_embed(e):
    if not isinstance(e, dict):
        raise ValueError("each embed must be an object")
    e = dict(e)
    if "title" in e: e["title"] = str(e["title"])[:256]
    if "description" in e: e["description"] = str(e["description"])[:4096]
    fields = e.get("fields") or []
    if len(fields) > 25:
        raise ValueError("an embed can have at most 25 fields")
    e["fields"] = [{"name": str(f.get("name") or "-")[:256], "value": str(f.get("value") or "-")[:1024],
                    "inline": bool(f.get("inline", False))} for f in fields]
    if "footer" in e and isinstance(e["footer"], dict):
        e["footer"] = {"text": str(e["footer"].get("text", ""))[:2048]}
    return e

def embed_size(e):
    n = len(e.get("title", "")) + len(e.get("description", "")) + len((e.get("footer") or {}).get("text", ""))
    return n + sum(len(f["name"]) + len(f["value"]) for f in e["fields"])


def strip_poly(card):
    """Polymarket is OFF (Derek, Nov 24 2026: rely on Sharp Flow only). Remove every Polymarket trace from a card before it is
    rendered or posted: poly_* fields on slate rows, POLYMARKET rows/tags/legend text on Sharp Flow boards, and whole Polymarket
    wallet-report cards (returns None for those). Set env POLY_ON=1 to disable this filter."""
    if os.environ.get("POLY_ON") == "1" or not isinstance(card, dict):
        return card
    boards = card.get("boards") or []
    if any("POLYMARKET" in str(b.get("brand", "")).upper() for b in boards):
        return None   # Polymarket wallet-report and Poly late-money cards
    if "polymarket" in str(card.get("content", "")).lower():
        return None
    import re
    def scrub(t):
        """Drop Polymarket wording from free text: 'X or Polymarket money' -> 'X'; sentences that are only about Polymarket are removed."""
        t = re.sub(r"\s*(?:and|or|\+|,)\s*Polymarket(?: HOT/COLD)?(?: wallets?| money)?", "", str(t), flags=re.I)
        parts = re.split(r"(?<=[.;])\s+", t)
        return " ".join(x for x in parts if not re.search(r"polymarket|\bpoly\b", x, re.I)).strip()
    for key in ("slate", "returns"):
        blk = card.get(key)
        if isinstance(blk, dict):
            if isinstance(blk.get("sources"), str):
                blk["sources"] = " - ".join(x for x in blk["sources"].split(" - ") if "polymarket" not in x.lower() and not x.strip().lower().startswith("poly "))
            for fld in ("footer", "note"):
                if isinstance(blk.get(fld), str):
                    blk[fld] = scrub(blk[fld])
            for r in blk.get("rows") or []:
                for k in [k for k in r if k.startswith("poly") or k.startswith("kalshi")]:
                    r.pop(k, None)
                for fld in ("note", "notes"):
                    if isinstance(r.get(fld), str):
                        r[fld] = scrub(r[fld])
    def clean(t):
        t = str(t)
        t = t.replace("SHARP FLOW + POLYMARKET READ", "SHARP FLOW READ").replace("SHARP FLOW + POLYMARKET - ", "").replace("SHARP FLOW + POLYMARKET", "SHARP FLOW")
        return t
    for b in boards:
        if isinstance(b.get("legend"), str):
            b["legend"] = " | ".join(x for x in b["legend"].split(" | ") if "poly" not in x.lower())
        if isinstance(b.get("subtitle"), str):
            b["subtitle"] = clean(b["subtitle"])
        for sec in b.get("sections") or []:
            keep = []
            for pk in sec.get("picks") or []:
                if isinstance(pk.get("sources"), list):
                    pk["sources"] = [x for x in pk["sources"] if str(x).upper() != "POLYMARKET"] or ["SHARP FLOW"]
                for side in ("for", "against"):
                    v = pk.get(side)
                    if isinstance(v, dict) and isinstance(v.get("rows"), list):
                        v["rows"] = [x for x in v["rows"] if str(x.get("src", "")).upper() != "POLYMARKET"]
                        if not v["rows"]:
                            pk[side] = None
                if isinstance(pk.get("footerLabel"), str):
                    pk["footerLabel"] = clean(pk["footerLabel"])
                if pk.get("for") is None and pk.get("against") is None and pk.get("moneyBar") is None:
                    continue
                keep.append(pk)
            sec["picks"] = keep
        b["sections"] = [sec for sec in (b.get("sections") or []) if sec.get("picks")]
    return card

failed = 0
os.makedirs("sent", exist_ok=True)
for path in sorted(glob.glob("outbox/*.json")):
    name = os.path.basename(path)
    try:
        card = strip_poly(json.load(open(path)))
        if card is None:   # Polymarket-only card: do not post it
            shutil.move(path, os.path.join("sent", name.replace(".json", "-skipped-poly.json")))
            print(f"skipped (Polymarket off): {name}")
            continue
        embeds = card.get("embeds")
        parts = card.get("parts")
        scorecards = card.get("scorecards")
        summaries = card.get("summaries")
        boards = card.get("boards")
        # an empty list means "none" (cards with only boards or embeds often carry scorecards: [])
        scorecards = scorecards or None
        summaries = summaries or None
        boards = boards or None
        embeds = embeds or None
        slate = card.get("slate") or None      # Sharp Slate plays card: tiering + render in tier.py / render_slate.py
        record = card.get("record") or None  # Dec 11: tier record card (render_record.py)
        returns = card.get("returns") or None  # Sharp Slate returns card
        if boards is not None and (not isinstance(boards, list) or not 1 <= len(boards) <= 3):
            raise ValueError("boards must be a list of 1-3 board cards")
        if summaries is not None and (not isinstance(summaries, list) or not 1 <= len(summaries) <= 5):
            raise ValueError("summaries must be a list of 1-5 summary cards")
        if scorecards is not None and (not isinstance(scorecards, list) or not 1 <= len(scorecards) <= 20):
            raise ValueError("scorecards must be a list of 1-20 scorecards")
        if embeds is not None or scorecards is not None or summaries is not None or boards is not None or slate is not None or returns is not None or record is not None:
            if embeds is not None and (not isinstance(embeds, list) or not 1 <= len(embeds) <= 30):
                raise ValueError("embeds must be a list of 1-30 embeds")
            route = str(card.get("route", ""))
        else:
            if not isinstance(parts, list) or not 1 <= len(parts) <= 6 or not all(isinstance(p, str) and p.strip() for p in parts):
                raise ValueError("parts must be a list of 1-6 non-empty strings")
            route = parts[0].lstrip()
        prefix = next((k for k in ROUTES if route.startswith(k)), None)
        if not prefix:
            raise ValueError("card must route to one of: " + ", ".join(ROUTES))
        hook = os.environ.get(ROUTES[prefix], "").strip()
        if not hook:
            raise ValueError(f"no webhook secret set for {prefix} cards")
        first_content = card.get("content")
        if scorecards is not None:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            from render_scorecards import render
            pngs = render(scorecards, tempfile.mkdtemp(prefix="cards_"))
            for k in range(0, len(pngs), 10):
                post_files(hook, pngs[k:k + 10], first_content if k == 0 else None)
                time.sleep(1)
            first_content = None
            print(f"posted {name} scorecards ({len(pngs)} images)")
        if boards is not None:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            from render_scorecards import render_boards
            bpngs = render_boards(boards, tempfile.mkdtemp(prefix="boards_"))
            for pth in bpngs:
                post_files(hook, [pth], first_content)
                first_content = None
                time.sleep(1)
            print(f"posted {name} boards ({len(bpngs)} images)")
        if record is not None:
            from render_record import render_record
            for pth in render_record(record, tempfile.mkdtemp(prefix="record_")):
                post_files(hook, [pth], first_content)
                first_content = None
            print(f"posted {name} record")
        if slate is not None or returns is not None:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            from render_slate import render_slate, render_returns
            spngs = []
            if slate is not None:
                spngs += render_slate(slate, tempfile.mkdtemp(prefix="slate_"))
            if returns is not None:
                spngs += render_returns(returns, tempfile.mkdtemp(prefix="returns_"))
            for pth in spngs:
                post_files(hook, [pth], first_content)
                first_content = None
                time.sleep(1)
            print(f"posted {name} slate/returns ({len(spngs)} images)")
        if embeds is not None:
            embeds = [clean_embed(e) for e in embeds]
            batch, size, first = [], 0, first_content is not None
            def flush(batch, first):
                payload = {"embeds": batch}
                if first and first_content:
                    payload["content"] = str(first_content)[:1990]
                post(hook, payload)
                time.sleep(1)
            for e in embeds:
                s = embed_size(e)
                if batch and (len(batch) == 10 or size + s > 5800):
                    flush(batch, first); first = False; batch, size = [], 0
                batch.append(e); size += s
            if batch:
                flush(batch, first)
            print(f"posted {name} ({len(embeds)} embeds)")
        elif scorecards is None and summaries is None and boards is None and slate is None and returns is None:
            for p in parts:
                post(hook, {"content": p.strip()[:1990]})
                time.sleep(1)
            print(f"posted {name} ({len(parts)} parts)")
        if summaries is not None:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            from render_scorecards import render_summaries
            spngs = render_summaries(summaries, tempfile.mkdtemp(prefix="summ_"))
            for pth in spngs:
                post_files(hook, [pth], None)
                time.sleep(1)
            print(f"posted {name} summaries ({len(spngs)} images)")
        shutil.move(path, os.path.join("sent", name))
    except Exception as e:
        failed += 1
        print(f"FAILED {name}: {e}")
sys.exit(1 if failed else 0)
