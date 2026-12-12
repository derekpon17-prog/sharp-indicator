/* Sharp Flow morning board (council option B, Derek Dec 12 2026): ONE text message a day with everything standing.
   PLAYS (bet these), LEANS (quiet, no alert), and the Sharp Flow site locks. Posted once per CT day, first run at or after BOARD_HOUR (default 10am CT).
   Reads OUT/tierlog.json (today's logged PLAY/LEAN that have not started) and OUT/latest.json (site locks). Writes CARD_DIR/<day>-<hhmm>-sharpflow-board.json
   as {parts:[...]} for the outbox poster. State: OUT/board.json {date}. Env for tests: FAKE_NOW, OUT_DIR, CARD_DIR, BOARD_HOUR. */
const fs = require('fs');
const OUT = process.env.OUT_DIR || 'sf_branch';
const CARD_DIR = process.env.CARD_DIR || 'cards';
const now = process.env.FAKE_NOW ? new Date(process.env.FAKE_NOW) : new Date();
const BOARD_HOUR = +(process.env.BOARD_HOUR || 10);
const readJson = (f, d) => { try { return JSON.parse(fs.readFileSync(f, 'utf8')); } catch { return d; } };
const ctDay = d => new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Chicago' }).format(d);
const ctHour = d => +new Intl.DateTimeFormat('en-GB', { timeZone: 'America/Chicago', hour: '2-digit', hour12: false }).format(d);
const ctTime = d => d.toLocaleString('en-US', { timeZone: 'America/Chicago', hour: 'numeric', minute: '2-digit' }).replace(' ', '').toLowerCase();
const today = ctDay(now);
const done = (m, wrote) => { console.log(m); if (process.env.GITHUB_OUTPUT) fs.appendFileSync(process.env.GITHUB_OUTPUT, `board_wrote=${wrote ? 1 : 0}\n`); };

const st = readJson(OUT + '/board.json', {});
if (st.date === today) { done('board already posted today', 0); process.exit(0); }
if (ctHour(now) < BOARD_HOUR) { done('before board hour', 0); process.exit(0); }
const latest = readJson(OUT + '/latest.json', null);
if (!latest) { done('no snapshot', 0); process.exit(0); }

const log = readJson(OUT + '/tierlog.json', []).filter(e => e.date === today && (!e.start || new Date(e.start) > now));
const flipped = e => e.flipped ? ' (flipped to ' + e.flip_to + ')' : '';
const short = g => String(g || '').split(' at ').map(t => t.trim().split(' ').pop()).join(' at ');
const line = e => '- ' + ctTime(new Date(e.start || now)) + ' CT ' + e.sport + ' - ' + e.pick + ' ' + e.price + ' (' + short(e.game) + ')' + (e.conf != null ? ' - ' + e.conf + '/9' : '') + (e.vs ? ' - ' + (+e.vs).toFixed(1) + 'x usual' : '') + flipped(e);
const byStart = (a, b) => new Date(a.start || 0) - new Date(b.start || 0);
const plays = log.filter(e => e.tier === 'PLAY').sort(byStart), leans = log.filter(e => e.tier === 'LEAN').sort(byStart);

// kickoffEt is "Sat, Dec 12, 5:30 PM" US Eastern. Show it in CT (one hour earlier).
const etToCt = s => { const m = String(s || '').match(/(\d{1,2}):(\d{2}) (AM|PM)/); if (!m) return ''; let h = +m[1] % 12 + (m[3] === 'PM' ? 12 : 0); h = (h + 23) % 24; return ((h % 12) || 12) + ':' + m[2] + (h >= 12 ? 'pm' : 'am'); };
const tmin = k => { const m = String(k || '').match(/(\d{1,2}):(\d{2}) (AM|PM)/); return m ? ((+m[1] % 12) + (m[3] === 'PM' ? 12 : 0)) * 60 + +m[2] : 0; };
const locks = (latest.plays || []).filter(p => p.status === 'locked').sort((a, b) => tmin(a.kickoffEt) - tmin(b.kickoffEt)).map(p => '- ' + etToCt(p.kickoffEt) + ' CT ' + p.sport + ' - ' + p.pick + (p.market === 'ML' ? ' ML' : '') + ' ' + p.odds + ' (' + short(p.matchup) + ') - ' + p.units + 'u' + (p.alignment === 'with' ? ' - wallet money behind it' : p.alignment === 'against' ? ' - wallet money AGAINST' : ''));

const dayLabel = new Intl.DateTimeFormat('en-US', { timeZone: 'America/Chicago', weekday: 'short', month: 'short', day: 'numeric' }).format(now);
const parts = [];
let msg = 'Sharp Signals **Sharp Flow board - ' + dayLabel + '** (as of ' + ctTime(new Date(latest.scannedAt || now)) + ' CT)\n';
msg += '\n**PLAYS - bet these**\n' + (plays.length ? plays.map(line).join('\n') : '- none yet. A new PLAY posts its own alert.');
if (leans.length) msg += '\n\n**LEANS - no alert, your call**\n' + leans.map(line).join('\n');
if (locks.length) msg += '\n\n**SHARP FLOW SITE LOCKS (staked picks, separate from wallet money)**\n' + locks.join('\n');
msg += '\n\nFlat 1u at posted price. Wallet money, not a pick. Leans, not guarantees.';
// Discord caps a message at 2000 characters
while (msg.length > 1950) { const i = msg.lastIndexOf('\n- '); if (i < 0) break; msg = msg.slice(0, i); }
parts.push(msg);

fs.mkdirSync(CARD_DIR, { recursive: true });
const hhmm = new Intl.DateTimeFormat('en-GB', { timeZone: 'America/Chicago', hour: '2-digit', minute: '2-digit', hour12: false }).format(now).replace(':', '');
const f = `${CARD_DIR}/${today}-${hhmm}-sharpflow-board.json`;
fs.writeFileSync(f, JSON.stringify({ parts }, null, 1));
fs.writeFileSync(OUT + '/board.json', JSON.stringify({ date: today, at: now.toISOString(), plays: plays.length, leans: leans.length, locks: locks.length }));
done('wrote ' + f + ' - ' + plays.length + ' plays, ' + leans.length + ' leans, ' + locks.length + ' locks', 1);
