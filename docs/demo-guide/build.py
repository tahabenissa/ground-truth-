"""Builds the presenter guide for the live attack demo: guide.html, then live-demo-presenter-guide.pdf (headless Edge).

    python docs/demo-guide/build.py

The screenshots in img/ and the element positions in boxes.json come from capture.mjs, which played the real demo
on an isolated Compose project (ports 8096/8097) on 5 Dec 2026. Timings quoted in the guide come from events.json.
"""
from __future__ import annotations

import html
import json
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
BOXES = json.loads((HERE / "boxes.json").read_text(encoding="utf-8"))
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
PDF = HERE.parent / "live-demo-presenter-guide.pdf"

DASH = (1920, 1080)
ATT = (1440, 900)


def fig(name: str, marks: list[tuple[str, str]] | None = None, caption: str = "", full: bool = False, kind: str = "dash", side: bool = False) -> str:
    """A screenshot with numbered magenta marks on the elements the guide talks about."""
    marks = marks or []
    if kind == "dash":
        w, h = DASH
    elif full:
        page = BOXES[name]["page"]
        w, h = page["w"], page["h"]
    else:
        w, h = ATT
    items = BOXES.get(name, {}).get("items", {})
    overlay, legend = [], []
    for i, (key, text) in enumerate(marks, 1):
        legend.append(f"<li><b>{i}</b>{text}</li>")
        box = items.get(key)
        if not box:
            continue
        left, top = 100 * box["x"] / w, 100 * box["y"] / h
        width, height = 100 * box["w"] / w, 100 * box["h"] / h
        overlay.append(f'<span class="hl" style="left:{left:.2f}%;top:{top:.2f}%;width:{width:.2f}%;height:{height:.2f}%"></span>'
                       f'<span class="num" style="left:{left:.2f}%;top:{top:.2f}%">{i}</span>')
    cap = f"<figcaption>{caption}</figcaption>" if caption else ""
    leg = f'<ol class="marks">{"".join(legend)}</ol>' if legend else ""
    return (f'<figure{" class=side" if side else ""}><div class="shot"><img src="img/{name}.jpg" alt="">{"".join(overlay)}</div>{cap}{leg}</figure>')


def say(text: str) -> str:
    return f'<div class="say"><span>Say</span><p>{text}</p></div>'


def do(*steps: str) -> str:
    return '<div class="do"><span>Do</span><ol>' + "".join(f"<li>{s}</li>" for s in steps) + "</ol></div>"


def watch(text: str) -> str:
    return f'<div class="watch"><span>Watch for</span><p>{text}</p></div>'


def then(*steps: str) -> str:
    return '<div class="then"><span>Then</span><ol>' + "".join(f"<li>{s}</li>" for s in steps) + "</ol></div>"


def note(text: str) -> str:
    return f'<p class="note">{text}</p>'


B = lambda s: f"<b class='btn'>{s}</b>"          # an attacker-page button
K = lambda s: f"<code>{html.escape(s)}</code>"

CSS = """
@page { size: A4; margin: 13mm 13mm 14mm; }
* { box-sizing: border-box; }
body { margin: 0; color: #13242e; font: 10.4pt/1.45 "Segoe UI", Arial, sans-serif; }
h1 { font-size: 26pt; line-height: 1.05; margin: 0 0 6pt; letter-spacing: -.01em; }
h2 { font-size: 16pt; margin: 0 0 6pt; padding-top: 2pt; break-after: avoid; }
h2 small { display: block; color: #56656e; font-size: 10pt; font-weight: 600; margin-top: 2pt; }
h3 { font-size: 11.5pt; margin: 12pt 0 4pt; break-after: avoid; }
p { margin: 0 0 6pt; }
.page { break-before: page; }
.cover { background: #13242e; color: #fff; margin: -13mm -13mm 0; padding: 20mm 15mm 12mm; }
.cover h1 { color: #fff; }
.cover p { color: #c9d6dc; font-size: 11.5pt; max-width: 150mm; }
.cover .tag { display: inline-block; background: #d6127e; color: #fff; font-weight: 700; font-size: 9pt; padding: 2pt 8pt; border-radius: 3pt; margin-bottom: 10pt; letter-spacing: .04em; }
.flow { display: grid; grid-template-columns: repeat(6, 1fr); gap: 5pt; margin: 12pt 0 4pt; }
.flow div { border: 1.2pt solid #e2dcc8; border-radius: 6pt; padding: 6pt; font-size: 8.6pt; line-height: 1.3; }
.flow b { display: block; font-size: 9.6pt; margin-bottom: 2pt; }
.flow .p2 { border-color: #0f6e8c; } .flow .p1 { border-color: #c77700; } .flow .p3 { border-color: #d6127e; }
table { width: 100%; border-collapse: collapse; font-size: 8.8pt; margin: 4pt 0 8pt; break-inside: auto; }
th { background: #13242e; color: #fff; text-align: left; padding: 4pt 5pt; font-weight: 600; }
td { border-bottom: .6pt solid #e2dcc8; padding: 4pt 5pt; vertical-align: top; }
tr { break-inside: avoid; }
td:first-child { font-weight: 700; }
.run td:first-child { white-space: nowrap; }
figure.side { display: grid; grid-template-columns: 62% 1fr; gap: 9pt; align-items: start; }
figure.side figcaption { margin-top: 0; font-size: 9pt; }
.btn { display: inline-block; background: #7f1d17; color: #fff; border-radius: 3pt; padding: 0 5pt; font-size: 8.8pt; font-weight: 700; white-space: nowrap; }
code { background: #f2f0e6; border-radius: 2pt; padding: 0 3pt; font: 8.8pt Consolas, monospace; }
figure { margin: 6pt 0 8pt; break-inside: avoid; }
.shot { position: relative; border: .8pt solid #cfc8b2; border-radius: 4pt; overflow: hidden; line-height: 0; }
.shot img { width: 100%; display: block; }
.hl { position: absolute; border: 2pt solid #d6127e; border-radius: 4pt; box-shadow: 0 0 0 1.5pt rgba(255,255,255,.8); }
.num { position: absolute; transform: translate(-45%, -45%); width: 15pt; height: 15pt; border-radius: 50%; background: #d6127e; color: #fff; font: 700 8.6pt/15pt "Segoe UI", Arial; text-align: center; box-shadow: 0 0 0 1.5pt #fff; }
figcaption { font-size: 8.6pt; color: #56656e; margin-top: 3pt; }
ol.marks { list-style: none; margin: 5pt 0 0; padding: 0; columns: 2; column-gap: 12pt; font-size: 8.8pt; }
ol.marks li { break-inside: avoid; margin-bottom: 3pt; display: flex; gap: 5pt; }
ol.marks b { flex: none; width: 13pt; height: 13pt; border-radius: 50%; background: #d6127e; color: #fff; font-size: 7.6pt; line-height: 13pt; text-align: center; }
.do, .watch, .say, .then { display: grid; grid-template-columns: 22mm 1fr; gap: 6pt; margin: 6pt 0; break-inside: avoid; }
.do > span, .watch > span, .say > span, .then > span { font-weight: 800; font-size: 8.6pt; text-transform: uppercase; letter-spacing: .05em; padding-top: 2pt; }
.do > span { color: #7f1d17; } .watch > span { color: #0f6e8c; } .say > span { color: #d6127e; } .then > span { color: #1f8a4c; }
.do ol, .then ol { margin: 0; padding-left: 14pt; } .do li, .then li { margin-bottom: 2pt; }
.say p { margin: 0; padding: 6pt 9pt; background: #fdeaf3; border-left: 3pt solid #d6127e; border-radius: 3pt; font-size: 10.4pt; }
.watch p { margin: 0; padding: 4pt 8pt; background: #e8f4f8; border-radius: 3pt; }
.note { font-size: 8.8pt; color: #56656e; border-left: 2pt solid #e2dcc8; padding-left: 7pt; }
.two { display: grid; grid-template-columns: 1fr 1fr; gap: 9pt; }
.badge { display: inline-block; border-radius: 3pt; padding: 0 5pt; font-weight: 700; font-size: 8.6pt; color: #fff; }
.g { background: #1f8a4c; } .a { background: #c77700; } .m { background: #d6127e; } .gr { background: #9aa5ad; }
.time { float: right; font-size: 9pt; color: #56656e; font-weight: 600; }
.check li { margin-bottom: 3pt; }
"""


def build() -> str:
    parts: list[str] = []
    add = parts.append

    # ---------------------------------------------------------------- cover + run sheet
    add(f"""
<section class="cover">
  <span class="tag">LIVE ATTACK DEMO · PRESENTER GUIDE</span>
  <h1>SensorGuard live demo:<br>what to click, when to pause, what to say</h1>
  <p>You play the attacker on one screen and explain the defence on the other. Three attacks, one from each place an
  attacker can sit: on the network, inside a sensor, inside our server. Each time you launch, wait for the dashboard
  to react, pause the days, explain, then stop and move on. About 6 minutes.</p>
  <div class="flow">
    <div><b>0 · Set up</b>Reset, pause, check all green</div>
    <div><b>1 · Two screens</b>Attacker console, then the dashboard</div>
    <div class="p2"><b>2 · Network</b>Rocky Ford: change a packet</div>
    <div class="p1"><b>3 · Sensor</b>Clay: signed +12 % step</div>
    <div class="p3"><b>4 · Server</b>Ashland: rewrite stored data</div>
    <div><b>5 · Close</b>Reset, everything green</div>
  </div>
</section>
<h2 style="margin-top:12pt">Run sheet <small>Keep this page next to your laptop. Every time below was measured on the real system at 1 simulated day per second.</small></h2>
<table class="run">
<tr><th>#</th><th>You do (attacker console)</th><th>Wait for (dashboard)</th><th>Then pause and explain</th><th>Then</th></tr>
<tr><td>0</td><td>{B('Reset demo')}, wait about 6 s, then {B('Pause days')}</td><td>5 green stations, banner “Paused by the presenter”, no incidents</td><td>–</td><td>Start the talk</td></tr>
<tr><td>1</td><td>Show the attacker console (days paused)</td><td>–</td><td>What it is, sensor picker, three attack families, Pause / Stop / Reset</td><td>Switch to the dashboard</td></tr>
<tr><td>2</td><td>Show the dashboard (days paused)</td><td>–</td><td>Map, colours, signed links, counters, ledger, inspector, timeline</td><td>{B('Resume days')}</td></tr>
<tr><td>3</td><td>Choose <b>Rocky Ford</b> → “Change a value on the link” → LAUNCH</td><td><b>Packets rejected</b> rises within 1-2 s, Rocky Ford's link turns magenta</td><td>{B('Pause days')} after about 3 s. Signature failed, nothing stored, station stays green</td><td>{B('Stop attack')}, {B('Resume days')}</td></tr>
<tr><td>4</td><td>Choose <b>Clay</b> → “Hack the sensor: step +12 %” → LAUNCH</td><td>Clay <span class="badge a">amber</span> after 1 s, <span class="badge m">magenta</span> after about 3 s</td><td>{B('Pause days')} <b>as soon as Clay is magenta</b>. Signature valid, but disagrees with NASA POWER, trust falls, quarantined</td><td>Optional: show Curves. {B('Stop attack')}, {B('Resume days')}</td></tr>
<tr><td>5</td><td>Choose <b>Ashland Bottoms</b> → “Break into the server” → LAUNCH</td><td>Red <b>LEDGER BROKEN</b> bar within 3 s</td><td>{B('Pause days')}. The ledger names the exact record that was changed</td><td>{B('Stop attack')}</td></tr>
<tr><td>6</td><td><i>Optional:</i> switch Rock Springs off, then on</td><td>Gray in under 1 s, green again in about 1 s</td><td>A signed goodbye is not an attack</td><td>–</td></tr>
<tr><td>7</td><td>{B('Reset demo')}</td><td>All green again in about 6 s</td><td>Closing sentence</td><td>Questions</td></tr>
</table>
{note("Rule of thumb: <b>launch while the days run, pause to talk, stop before the next attack.</b> If you are not sure what happened, read the incident timeline at the bottom of the dashboard out loud: it says it in plain words.")}
""")

    # ---------------------------------------------------------------- setup
    add(f"""
<section class="page">
<h2>0 · Before you go on stage <small>10 minutes before. Nothing here is shown to the jury.</small></h2>
<h3>Start the system</h3>
<p>Docker Desktop must be running. From the repository folder:</p>
<p>{K('docker compose up -d')} &nbsp;then&nbsp; {K('docker compose --profile sensors up -d')}</p>
{note("Only if the code changed since the last build: first run " + K('docker compose --profile sensors build') + ". The full start-up guide is in the README, “Quick start”.")}
<h3>Place the two screens</h3>
<div class="two">
<div><p><b>Projector (the jury sees it): the dashboard</b>, <a>http://localhost:8090</a>. Full screen with <b>F11</b>. It is made for 1920 × 1080. On a smaller projector, use <b>Ctrl −</b> until the whole map and both side panels are visible.</p></div>
<div><p><b>Your laptop screen: the attacker console</b>, <a>http://localhost:8092</a>. Log in with the user name <b>attacker</b> and the password in {K('live/keys/control/attacker.password')}. If you want the jury to see you click, show this window on the projector during step 1 only.</p></div>
</div>
<h3>Get to the starting point</h3>
{do(f"On the attacker console press {B('Reset demo')} and wait about 6 seconds.",
    f"Press {B('Pause days')} right after (it becomes {B('Resume days')}).",
    "On the dashboard, keep <b>Follow alerts</b> ticked (top of the right panel). The inspector then jumps to the attacked station by itself. If it does not, click the station on the map.")}
<h3>Check before you start</h3>
<ul class="check">
<li>The dashboard shows <b>5 online of 5</b>, all stations <span class="badge g">green</span>, <b>0 packets rejected</b>, the day <b>2024-06-15</b>.</li>
<li>The left banner says <b>“Paused by the presenter”</b> and the ledger line is green: <b>“Ledger intact”</b>.</li>
<li>The incident timeline says <b>“No incidents recorded”</b>. The top-right badge says <b>Live</b>.</li>
<li>Backup ready: the recorded demo video, in case anything breaks (see the last page).</li>
</ul>
{fig('02-dashboard-overview', caption='What the projector shows at the start: five green stations, days paused by the presenter, no incident.')}
</section>
""")

    # ---------------------------------------------------------------- interface 1
    add(f"""
<section class="page">
<h2>1 · Introduce the attacker console <span class="time">about 45 s</span><small>The days are paused. Point at each part as you name it.</small></h2>
{fig('01-attacker-overview', [
    ('day', 'The simulated day, and whether the days are paused'),
    ('running', 'Which attack is running right now (none yet)'),
    ('pause', 'Pause / Resume the days: you use it after every attack'),
    ('stop', 'Stop attack: ends the running attack'),
    ('reset', 'Reset demo: back to 15 June, all clean (about 6 s)'),
    ('sensors', 'Step 1: choose the sensor to attack'),
    ('power', 'Switch a sensor off or on (optional extra)'),
    ('p2', 'Network attacks: “I am in the middle”'),
    ('p1', 'Sensor attacks: “I hacked the sensor”, false values with a valid signature'),
    ('p3', 'Server attack: “I broke into the server”'),
], full=True, kind='att', caption='The attacker console. Each attack card says what it does and what SensorGuard should do. The LAUNCH button names the chosen sensor.')}
{say("This is the attacker's console. It is private: it runs only on my laptop, the jury network cannot reach it. Here I am the attacker. "
     "First I choose a sensor, then an attack. The attacks are grouped by where the attacker sits: <b>on the network</b> between a sensor and our base station, <b>inside the sensor itself</b>, or <b>inside our server</b>. "
     "With these buttons I can pause the simulated days to explain, stop an attack, and reset everything.")}
</section>
""")

    # ---------------------------------------------------------------- interface 2
    add(f"""
<section class="page">
<h2>2 · Introduce the dashboard <span class="time">about 60 s</span><small>This is the defender's view, on the projector. Still paused.</small></h2>
{fig('02-dashboard-overview', [
    ('map', 'The field map: five real Kansas Mesonet stations, in their real places'),
    ('base', 'Our base station. Each dashed line is a signed link to it'),
    ('legend', 'Colours: green trusted, amber suspicious, magenta quarantined, gray offline'),
    ('title', 'Online stations, readings accepted, packets rejected, the simulated day'),
    ('ledger', 'The ledger: a hash chain over everything stored, checked every 3 s'),
    ('banner', 'Why nothing moves right now: paused by the presenter'),
    ('list', 'Every station: trust, last reading, what its neighbours say'),
    ('inspector', 'The inspector for one station: status, trust gauge, why this decision'),
    ('advice', 'The irrigation advice the farmer gets, from trusted data only'),
    ('strip', 'Incident timeline: everything that happens, in plain words'),
    ('jump', 'Links to the details below the map: checks, traffic, advisory, curves'),
], caption='The dashboard at the start. Point at the map first, then go round the panels: left, right, bottom.')}
{say("This is what the defender sees: our base station's field map. These are five real weather stations of the Kansas Mesonet around Manhattan, Kansas. "
     "Each one sends one signed reading per simulated day, and a heartbeat every second. Each dashed line is a signed link to our base station. "
     "The colour is the trust we give each station: green trusted, amber suspicious, magenta quarantined, gray offline. "
     "On the left: how many readings we accepted and rejected, and the ledger, a hash chain over everything we store. "
     "On the right, the inspector for one station: its trust score, and a checklist of <b>why</b> we use, reduce or block its data, and the irrigation advice the farmer gets. "
     "At the bottom, every incident as it happens. Right now everything is green, and the days are paused.")}
</section>
""")

    # ---------------------------------------------------------------- resume
    add(f"""
<section class="page">
<h2>Start the clock <span class="time">about 10 s</span></h2>
{do(f"On the attacker console press {B('Resume days')}.")}
{watch("The day starts moving (one simulated day per second), readings accepted goes up, the chip in the inspector says “Scored 2024-06-…”, and the paused banner disappears.")}
{say("I start the clock: one simulated day per second, from 15 June 2024. These are real Kansas readings, replayed. Every reading is signed by its own sensor before it leaves.")}
{fig('03-dashboard-running', [('title', 'The day moves and the readings are counted'), ('chip', '“Scored …”: a new day was just checked')], caption='Five seconds after Resume: days moving, every station green.')}
{note("Wait 3 to 5 seconds before the first attack so the jury sees the normal state working.")}
</section>
""")

    # ---------------------------------------------------------------- P2
    add(f"""
<section class="page">
<h2>3 · Attack 1: man in the middle on the network <span class="time">about 60 s</span><small>Station: Rocky Ford · Attack: “Change a value on the link” · Who: an attacker on the road between the sensor and the base (P2)</small></h2>
{do("On the attacker console click the sensor <b>Rocky Ford</b>.",
    "On the card “Change a value on the link” click <b>LAUNCH ON ROCKY FORD</b>.",
    f"Wait about 3 seconds (until <b>packets rejected</b> shows 3 or 4), then press {B('Pause days')}.")}
{say("I am now a man in the middle on the network. I change the temperature by 12 % inside Rocky Ford's packets, on their way to our base station.")}
{fig('04-attacker-p2-running', [('running', '“Running: Change a value on the link on Rocky Ford”'), ('pause', 'Pause days right after the first rejections')], kind='att', caption='The console confirms the attack is running.')}
</section>
<section class="page">
<h3>Explain, while paused</h3>
{fig('05-dashboard-p2', [
    ('rejected', 'Packets rejected goes up (here 4)'),
    ('rocky', "Rocky Ford's link to the base turns magenta and moves"),
    ('list', 'The station list: “Link under attack: changed packet rejected, signature failed”'),
    ('story', 'The inspector says it in one sentence'),
    ('why', 'Integrity failed: “Packet rejected”'),
    ('strip', 'Timeline: BLOCKED, a changed packet was rejected'),
], caption='Paused about 3 s after launch. Rocky Ford is still green: nothing false was stored.')}
{say("Look: Rocky Ford's link turned magenta and the rejected counter went up. Every packet is signed by the sensor with its own private key, an Ed25519 signature. "
     "I changed one value, so the signature no longer matches: the base station <b>rejects the packet and stores nothing</b>. "
     "That is why Rocky Ford stays green: what we stored is still true. In the timeline: blocked, a changed packet was rejected. "
     "So against an attacker on the network, the signature alone is enough.")}
{note("A “MISSING · Records went missing on the way” entry can follow. It is the hash chain noticing the readings that were rejected and never arrived. Say so if someone points at it.")}
{then(f"Press {B('Stop attack')}, then {B('Resume days')}. Wait 3 to 4 seconds.")}
{fig('06-traffic-p2', side=True, caption='Optional, if a judge asks for detail: click “Traffic” in the top bar. The red bars are the rejected packets, the table shows each verdict (“Rejected: signature failed”). Click “Map” to come back.')}
</section>
""")

    # ---------------------------------------------------------------- P1
    add(f"""
<section class="page">
<h2>4 · Attack 2: a hacked sensor signs false values <span class="time">about 90 s</span><small>Station: Clay · Attack: “Hack the sensor: step +12 %” · Who: the attacker controls the sensor or stole its key (P1)</small></h2>
{do("Click the sensor <b>Clay</b>.",
    "On the card “Hack the sensor: step +12 %” click <b>LAUNCH ON CLAY</b>.",
    f"Watch the map. <b>As soon as Clay turns magenta (about 3 seconds), press {B('Pause days')}.</b>")}
{say("Now the hard case. I hacked the Clay sensor itself, or I stole its key. Every false reading is signed correctly, so the signature cannot help any more. I add 12 % of the temperature range to everything it reports.")}
{watch("Clay turns <span class='badge a'>amber</span> (suspicious) after about 1 second, then <span class='badge m'>magenta</span> (quarantined) after about 3 seconds. In our run: launched on 29 June, suspicious on 30 June, quarantined on 2 July. It is fast, so keep your finger near Pause.")}
{fig('07-dashboard-p1-suspicious', [('clay', 'Clay turns amber: suspicious'), ('badge', 'Badge SUSPICIOUS'), ('gauge', 'Trust is falling')], caption='One second after launch: Clay is already suspicious. Do not pause yet.')}
</section>
<section class="page">
<h3>Explain, while paused</h3>
{fig('09-dashboard-p1-quarantined', [
    ('clay', 'Clay is magenta: quarantined'),
    ('story', '“The signature is valid, but the values look wrong”'),
    ('gauge', 'Trust 0.24: below the quarantine limit (the magenta mark, 0.33)'),
    ('why', 'Why: integrity OK, a detector fired, attack probability 89 %, trust too low; neighbours doubt it too'),
    ('verdict', 'The decision: “Block the data”'),
    ('advice', 'Irrigation advice computed without Clay’s false values: “Verify first”'),
    ('strip', 'Timeline: SUSPICIOUS, then QUARANTINED, with the reason'),
], caption='Paused on 2 July, 3 days after launch. Only Clay changed colour.')}
{say("Clay is quarantined. Look at the checklist: <b>integrity is green</b>, the packets are authentic. But the values disagree with an independent witness: "
     "<b>NASA POWER</b>, satellite and model-based weather data for the same place and the same day, which no attacker on the ground can touch. "
     "Our detectors measure that gap; here one fired well above its limit. They are combined into an attack probability, 89 % today, which pulls the trust score down fast. "
     "Under 0.33 the station is quarantined: its data is <b>blocked from every decision</b>. "
     "The neighbouring stations also doubt Clay's temperature, but they are a separate alert and never change trust. "
     "And the farmer's irrigation advice is computed with the witness instead of Clay's false values, and it says: verify first.")}
{note("Which detector fires and the exact numbers change a little from run to run. Read the red lines of the checklist as they are; the story stays the same.")}
</section>
<section class="page">
<h3>Optional: show the proof in the curves <span class="time">+30 s</span></h3>
{do("On the dashboard click <b>Curves</b> in the top bar (the days are still paused).")}
{fig('11-curves-p1', caption='Left: Clay reports (blue) jumping away from what its neighbours (orange) and NASA POWER (green) expect. Right: its trust falling through the suspicious and quarantine limits, with a red triangle for each detector alarm.')}
{say("Here is the proof: the blue line is what Clay reports. It jumps away from what its neighbours and NASA POWER expect. On the right, the trust falls through both limits within three days.")}
{fig('10-checks-p1', caption='Also below the map (“Checks”): the three steps for Clay. 1 Integrity: valid. 2 Plausibility: each detector against its limit. 3 Decision: probability, trust, response.')}
{then("Click <b>Map</b> in the top bar to come back.", f"Press {B('Stop attack')}, then {B('Resume days')}.")}
{say("Trust falls fast but recovers slowly. So even when I stop, Clay stays quarantined for a while: an attacker cannot stop for one day and be trusted again.")}
</section>
""")

    # ---------------------------------------------------------------- P3
    add(f"""
<section class="page">
<h2>5 · Attack 3: an intruder rewrites our stored data <span class="time">about 45 s</span><small>Station: Ashland Bottoms · Attack: “Break into the server” · Who: someone inside our base station's database (P3)</small></h2>
{do("Click the sensor <b>Ashland Bottoms</b>.",
    "On the card “Break into the server” click <b>LAUNCH ON ASHLAND BOTTOMS</b>.",
    f"Wait for the red <b>LEDGER BROKEN</b> bar on the left of the dashboard (within 3 seconds), then press {B('Pause days')}.")}
{say("Last, I break into our own server and rewrite one temperature of Ashland Bottoms that we already saved in the database.")}
{fig('15-dashboard-p3', [
    ('ledger', 'LEDGER BROKEN at entry #109 (Ashland, 7 July): stored data was changed'),
    ('strip', 'Timeline: TAMPERING, reading changed at entry 109'),
    ('ashland', 'Ashland Bottoms stays green: the sensor itself is honest'),
    ('clay', 'Clay is still quarantined: trust recovers slowly after attack 2'),
], caption='Paused 1.5 s after the ledger check failed. In our run it named entry 109, Ashland Bottoms, 7 July.')}
{say("Within three seconds the ledger check failed, and it names the exact record: entry 109, Ashland Bottoms, 7 July. "
     "Every stored reading is chained to the one before it by a hash, so changing one value breaks the chain from that point. "
     "Ashland stays green, because the sensor is honest: it is our stored copy that was changed, and the ledger tells us exactly which record can no longer be trusted.")}
{then(f"Press {B('Stop attack')}.")}
{note("The red ledger bar stays until Reset. That is on purpose: a broken ledger must not disappear by itself.")}
</section>
""")

    # ---------------------------------------------------------------- optional + close
    add(f"""
<section class="page">
<h2>6 · Optional: switch a sensor off <span class="time">about 20 s</span><small>Only if you have time, or if a judge asks “what if a sensor simply fails?”</small></h2>
{do(f"Press {B('Resume days')}.", "Under “Switch a sensor on or off”, click <b>Rock Springs: ON, switch off</b>. Then click it again to switch it back on.")}
{fig('15b-dashboard-sensor-off', [('title', '4 online of 5'), ('list', 'Rock Springs: OFFLINE, “Stopped 1 s ago”')], caption='Rock Springs turned gray in under a second. It came back green about a second after being switched on.')}
{say("Not every silence is an attack. When a sensor is switched off it sends a signed goodbye, so it turns gray at once and nothing is flagged. "
     "A sensor that is cut off by an attacker just goes silent, and turns gray after three seconds without a heartbeat.")}

</section><section class="page"><h2>7 · Close <span class="time">about 20 s</span></h2>
{do(f"Press {B('Reset demo')}. Wait about 6 seconds.")}
{fig('16-dashboard-after-reset', caption='After Reset: back to 15 June, every station green, ledger intact, no incident. The run starts again by itself.')}
{say("One click resets the run, and everything is green again. To sum up: an attacker on the <b>network</b> is stopped by the signatures, "
     "a <b>hacked sensor</b> is caught by the independent witness and the trust score, and an intruder on the <b>server</b> is caught by the ledger.")}
</section>
""")

    # ---------------------------------------------------------------- questions + trouble
    add(f"""
<section class="page">
<h2>Likely questions <small>Short, honest answers.</small></h2>
<table>
<tr><th style="width:36%">Question</th><th>Answer</th></tr>
<tr><td>Why did Rocky Ford stay green in attack 1?</td><td>The changed packets were rejected before storage. What we stored is still true, so there is nothing to distrust.</td></tr>
<tr><td>Rocky Ford's trust is lower than the others, and a detector is near its limit. Is that the attack?</td><td>No. Rocky Ford starts the run lower (0.74, before any attack) and sits close to its limit in early summer. The rejected packets never reach the detectors.</td></tr>
<tr><td>Why is Clay still red after you stopped?</td><td>By design trust falls fast and recovers slowly, so an attacker cannot pause for a day and be trusted again.</td></tr>
<tr><td>Why is Ashland green after attack 3?</td><td>The sensor did nothing wrong; our stored copy was changed. The ledger names the exact record that was changed, so we know what to repair.</td></tr>
<tr><td>What about a slower attacker?</td><td>“Slow drift to 15 %” on Manhattan was caught on day 11 to 18 in our rehearsals (5 of 5). A replayed week on Clay: day 1 to 4 (5 of 5).</td></tr>
<tr><td>Is this rehearsed?</td><td>Yes, these are prepared scenarios with chosen sensors and a summer window. Every preset was caught 5 of 5 in rehearsal. The honest overall numbers come from our full evaluation (756 attacked runs on three real stations).</td></tr>
<tr><td>Does SensorGuard always give the right farm decision?</td><td>No. Clay is a clear case: 11 to 14 wrong farm days without the defence, 0 to 1 with it. For a step on Manhattan: 20 to 26 without, 9 to 10 with. Better, not perfect.</td></tr>
<tr><td>What do the neighbours do?</td><td>A separate alert. They never change trust: in our tests, letting them change trust flagged more clean days, so we kept them out.</td></tr>
</table>

</section><section class="page"><h2>If something goes wrong on stage</h2>
<table>
<tr><th style="width:36%">You see</th><th>Do</th></tr>
<tr><td>Banner “Simulation finished”</td><td>The run reached 31 December. Press {B('Reset demo')}.</td></tr>
<tr><td>Banner “Waiting for sensors”</td><td>No sensor is online. Run {K('docker compose --profile sensors up -d')}.</td></tr>
<tr><td>Dashboard badge “Reconnecting…”</td><td>Press <b>F5</b> on the dashboard. Nothing is lost.</td></tr>
<tr><td>A red message on the attacker console after LAUNCH</td><td>Read it. Usually an attack is still running: press {B('Stop attack')}, then launch again.</td></tr>
<tr><td>The inspector shows the wrong station</td><td>Click the attacked station on the map.</td></tr>
<tr><td>You paused too late and Clay is far past red</td><td>No problem: explain anyway. The checklist and the curves still show everything.</td></tr>
<tr><td>Anything else breaks</td><td>Say one sentence (“the live system is not responding, here is the same demo recorded”) and play the backup video: {K('SensorGuard-live-demo.mp4')} (wordcue, films/sensorguard-p2-demo/build).</td></tr>
</table>
{note("Screenshots: a real run of the system on 5 December 2026, on a separate test copy (not the demo you present). Times: measured in that run at 1 simulated day per second. Your run can differ by a second or two.")}
</section>
""")
    body = "\n".join(parts)
    return f"<!doctype html><html lang='en'><head><meta charset='utf-8'><title>SensorGuard live demo: presenter guide</title><style>{CSS}</style></head><body>{body}</body></html>"


def main() -> None:
    out = HERE / "guide.html"
    out.write_text(build(), encoding="utf-8")
    subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={PDF}", out.as_uri()],
                   check=True, capture_output=True, timeout=180)
    print(f"{PDF} ({PDF.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
