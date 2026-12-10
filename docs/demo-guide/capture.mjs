// Plays the live demo once on an isolated Compose project (ports 8096/8097) and takes the screenshots for the
// presenter guide, plus the position of every element the guide points at. The user's demo (8090/8092) is never touched.
import { createRequire } from 'node:module';
import { execFileSync } from 'node:child_process';
import { mkdirSync, writeFileSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
const { chromium } = createRequire('D:/study 2eme/repovedamine/wordcue/engine/package.json')('playwright-core');

const REPO = 'D:/tsyp';
const OUT = process.argv[2];
const DASH = 'http://127.0.0.1:8096';
const ATT = 'http://127.0.0.1:8097';
const ENV = { ...process.env, COMPOSE_PROJECT_NAME: 'sgshots', DASHBOARD_PORT: '8096', ATTACKER_PORT: '8097', DAYS_PER_SECOND: '1' };
const compose = (...a) => execFileSync('docker', ['compose', '-p', 'sgshots', '--profile', 'sensors', ...a], { cwd: REPO, stdio: 'pipe', env: ENV }).toString();
const AUTH = { username: 'attacker', password: readFileSync(join(REPO, 'live/keys/control/attacker.password'), 'utf8').trim() };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const W = 1920, H = 1080;
mkdirSync(join(OUT, 'shots'), { recursive: true });

const log = [];
let t0 = Date.now();
const mark = (name, extra = {}) => { const e = { name, t: +((Date.now() - t0) / 1000).toFixed(1), ...extra }; log.push(e); console.log(JSON.stringify(e)); };
const state = async () => (await fetch(`${DASH}/api/state`)).json();
async function until(test, ms = 60000) {
  const end = Date.now() + ms;
  while (Date.now() < end) { const s = await state().catch(() => null); if (s && test(s)) return s; await sleep(250); }
  throw new Error('timeout');
}

const boxes = {};
async function boxesOf(page, shot, sel) {
  boxes[shot] = await page.evaluate((sel) => {
    const out = {};
    for (const [k, q] of Object.entries(sel)) {
      let el = null;
      if (q.startsWith('text:')) {
        const [scope, word] = q.slice(5).split('|');
        el = [...document.querySelectorAll(scope)].find((n) => n.textContent.trim().startsWith(word));
      } else el = document.querySelector(q);
      if (!el) continue;
      const r = el.getBoundingClientRect();
      out[k] = { x: r.x + scrollX, y: r.y + scrollY, w: r.width, h: r.height };
    }
    return { page: { w: document.documentElement.scrollWidth, h: document.documentElement.scrollHeight, sx: scrollX, sy: scrollY }, items: out };
  }, sel);
}
const DASH_SEL = {
  map: '#map', title: '.title-card', ledger: '#ledger', banner: '#run-banner', list: '.list-card', legend: '.map-legend',
  inspector: '.inspector', badge: '#insp-badge', gauge: '.gauge-wrap', why: '#why-list', verdict: '#why-verdict',
  advice: '#farm-advice', story: '#det-story', strip: '.strip', rejected: '#rejected-count', chip: '#det-live', jump: '.jump',
  clay: 'text:#map text|Clay', rocky: 'text:#map text|Rocky Ford', ashland: 'text:#map text|Ashland', base: '#map .base-spot',
};
const ATT_SEL = {
  day: '#day', running: '#running', pause: '#pause', stop: '#stop', reset: '#reset', stagelink: '.stage-link',
  sensors: '#sensors', power: '#power', groups: '#groups',
  p2: 'text:article.card|Change a value', p1: 'text:article.card|Hack the sensor: step', p3: 'text:article.card|Break into',
};

async function shot(page, name, sel, opts = {}) {
  await sleep(opts.wait ?? 700);
  await page.screenshot({ path: join(OUT, 'shots', `${name}.png`), fullPage: !!opts.full, clip: opts.clip });
  if (sel) await boxesOf(page, name, sel);
  mark(`shot ${name}`);
}
async function sectionShot(page, name, selector) {
  const el = page.locator(selector).first();
  await el.scrollIntoViewIfNeeded();
  await sleep(900);
  await el.screenshot({ path: join(OUT, 'shots', `${name}.png`) });
  mark(`shot ${name}`);
}
const pick = (att, name) => att.locator('#sensors button.sensor', { hasText: name }).click();
const launch = (att, title) => att.locator('article.card', { hasText: title }).locator('button.launch').click();
async function pauseToggle(att) { await att.click('#pause'); await sleep(600); }
async function ensureSelected(dash, slug, name) {
  const cur = await dash.evaluate(() => window.SG && SG.selected);
  if (cur !== slug) { await dash.locator('#stations li', { hasText: name }).first().click(); await dash.check('#follow'); }
}

let browser;
try {
  try { compose('down', '-v'); } catch {}
  compose('up', '-d', 'base', 'link-proxy', 'attacker', 'intruder');
  await until((s) => s.clock, 60000);
  browser = await chromium.launch({ channel: 'msedge', headless: true });
  const attCtx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1.5, httpCredentials: AUTH });
  const dashCtx = await browser.newContext({ viewport: { width: W, height: H }, deviceScaleFactor: 1 });
  const att = await attCtx.newPage();
  const dash = await dashCtx.newPage();
  await att.goto(ATT); await dash.goto(DASH);
  await att.waitForSelector('#sensors button.sensor');
  t0 = Date.now();

  // 0. Before the talk: Reset, Pause, then the sensors come up one by one.
  await att.click('#reset'); await sleep(9000);
  if ((await att.textContent('#pause')).includes('Pause')) await pauseToggle(att);
  mark('reset + paused');
  for (const s of ['manhattan', 'rocky-ford', 'ashland', 'rock-springs', 'clay']) { compose('up', '-d', `sensor-${s}`); await sleep(1200); }
  await until((s) => s.stations.every((x) => x.online));
  mark('all online (paused)');
  await sleep(2500);
  await pick(att, 'Clay');
  await shot(att, '01-attacker-overview', ATT_SEL, { full: true });
  await shot(dash, '02-dashboard-overview', DASH_SEL, { wait: 1500 });

  // 1. Resume: the days move.
  await pauseToggle(att); mark('resumed');
  await sleep(5000);
  await shot(dash, '03-dashboard-running', DASH_SEL);

  // 2. P2 man in the middle on Rocky Ford.
  await pick(att, 'Rocky Ford');
  await launch(att, 'Change a value on the link'); mark('P2 launched');
  await until((s) => (s.records.rejected || 0) >= 2, 20000); mark('P2 first rejections');
  await sleep(2500);
  await pauseToggle(att); mark('paused after P2', { rejected: (await state()).records.rejected });
  await ensureSelected(dash, 'rocky-ford', 'Rocky Ford');
  await shot(att, '04-attacker-p2-running', ATT_SEL);
  await shot(dash, '05-dashboard-p2', DASH_SEL, { wait: 1500 });
  await sectionShot(dash, '06-traffic-p2', 'section:has(#traffic-title)');
  await dash.evaluate(() => scrollTo(0, 0));
  await att.click('#stop'); await sleep(500); await pauseToggle(att); mark('P2 stopped + resumed');
  await sleep(4000);

  // 3. P1 hacked sensor on Clay.
  await pick(att, 'Clay');
  const before = await state();
  await launch(att, 'Hack the sensor: step'); mark('P1 launched', { day: before.clock.day });
  let s = await until((x) => x.assessments.clay && x.assessments.clay.band !== 'trusted', 40000);
  mark('Clay suspicious', { day: s.assessments.clay.day, trust: s.assessments.clay.trust });
  await ensureSelected(dash, 'clay', 'Clay');
  await shot(dash, '07-dashboard-p1-suspicious', DASH_SEL, { wait: 300 });
  s = await until((x) => x.assessments.clay && x.assessments.clay.band === 'quarantined', 60000);
  mark('Clay quarantined', { day: s.assessments.clay.day, trust: s.assessments.clay.trust });
  await pauseToggle(att); mark('paused after P1');
  await ensureSelected(dash, 'clay', 'Clay');
  await shot(att, '08-attacker-p1-running', ATT_SEL);
  await shot(dash, '09-dashboard-p1-quarantined', DASH_SEL, { wait: 1800 });
  await sectionShot(dash, '10-checks-p1', 'section:has(#detector-title)');
  await sectionShot(dash, '11-curves-p1', 'section:has(#curves-title)');
  await sectionShot(dash, '12-water-p1', 'section:has(#farm-title)');
  await dash.evaluate(() => scrollTo(0, 0));
  await att.click('#stop'); await sleep(500); await pauseToggle(att); mark('P1 stopped + resumed');
  await sleep(6000);
  await shot(dash, '13-dashboard-p1-after-stop', DASH_SEL);

  // 4. P3 intruder on the server, Ashland Bottoms.
  await pick(att, 'Ashland');
  await launch(att, 'Break into the server'); mark('P3 launched');
  s = await until((x) => x.ledger && x.ledger.ok === false, 30000);
  mark('ledger broken', { ledger: s.ledger });
  await sleep(1500);
  await pauseToggle(att); mark('paused after P3');
  await ensureSelected(dash, 'ashland', 'Ashland');
  await shot(att, '14-attacker-p3-running', ATT_SEL);
  await shot(dash, '15-dashboard-p3', DASH_SEL, { wait: 1500 });
  await att.click('#stop'); await sleep(500); mark('P3 stopped');

  // Optional extra: switch a sensor off and on.
  await pauseToggle(att); mark('resumed after P3');
  await att.locator('#power button', { hasText: 'Rock Springs' }).click(); mark('Rock Springs switched off');
  await until((x) => !x.stations.find((y) => y.station === 'rock-springs').online, 15000);
  mark('Rock Springs gray');
  await sleep(1200);
  await shot(dash, '15b-dashboard-sensor-off', DASH_SEL);
  await shot(att, '15c-attacker-sensor-off', ATT_SEL);
  await att.locator('#power button', { hasText: 'Rock Springs' }).click();
  await until((x) => x.stations.find((y) => y.station === 'rock-springs').online, 15000);
  mark('Rock Springs back');

  // 5. Reset: clean again.
  const r0 = Date.now();
  await att.click('#reset');
  await until((x) => x.ledger && x.ledger.ok && x.records.rejected === 0 && x.stations.every((y) => y.online), 30000);
  mark('reset done', { seconds: +((Date.now() - r0) / 1000).toFixed(1) });
  await sleep(4000);
  await shot(dash, '16-dashboard-after-reset', DASH_SEL);
  await shot(att, '17-attacker-after-reset', ATT_SEL);
} finally {
  writeFileSync(join(OUT, 'boxes.json'), JSON.stringify(boxes, null, 1));
  writeFileSync(join(OUT, 'events.json'), JSON.stringify(log, null, 1));
  if (browser) await browser.close();
  try { compose('down', '-v'); } catch {}
}
