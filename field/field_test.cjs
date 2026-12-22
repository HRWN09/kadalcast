// Field-readiness test for the KadalCast Lite web app.
// Emulates a low-end Android phone (360x640, CPU throttled 6x) on 2G / slow 3G / 4G links, then checks
// repeat visits, full offline (server killed), "lie-fi" (connected but data never arrives), stale data,
// Kannada rendering and a browser with JavaScript disabled.
// Usage: node field/field_test.cjs <site_dir> <out_json> <screens_dir>
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const fs = require('fs');
const path = require('path');

const [siteDir, outJson, screens] = process.argv.slice(2);
const PORT = 8765;
const BASE = `http://127.0.0.1:${PORT}/`;
const LITE = BASE + 'lite/';
const PHONE = {
  viewport: { width: 360, height: 640 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true,
  userAgent: 'Mozilla/5.0 (Linux; Android 8.1.0; Redmi 6A) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/90.0 Mobile Safari/537.36',
};
// throughput in bytes/s (kbps * 1000 / 8), latency in ms (round-trip)
const NETWORKS = {
  '2G (EDGE) 250 kbps, 800 ms RTT': { latency: 800, downloadThroughput: 31250, uploadThroughput: 6250 },
  'Slow 3G 400 kbps, 400 ms RTT': { latency: 400, downloadThroughput: 50000, uploadThroughput: 50000 },
  '4G 9 Mbps, 60 ms RTT': { latency: 60, downloadThroughput: 1125000, uploadThroughput: 375000 },
};

function startServer() {
  const p = spawn('python3', [path.join(__dirname, 'serve.py'), siteDir, String(PORT)], { stdio: ['ignore', 'pipe', 'inherit'] });
  return new Promise((res) => p.stdout.once('data', () => res(p)));
}
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function instrument(page, net, cpu) {
  const cdp = await page.context().newCDPSession(page);
  await cdp.send('Network.enable');
  if (net) await cdp.send('Network.emulateNetworkConditions', { offline: false, ...net });
  if (cpu) await cdp.send('Emulation.setCPUThrottlingRate', { rate: cpu });
  const stats = { bytes: 0, requests: 0 };
  cdp.on('Network.loadingFinished', (e) => { stats.bytes += e.encodedDataLength; stats.requests += 1; });
  return { cdp, stats };
}

async function timeToApp(page, url) {
  const t0 = Date.now();
  await page.goto(url, { waitUntil: 'commit', timeout: 120000 });
  await page.waitForSelector('table.pre, #site', { timeout: 120000 });
  const tFirst = Date.now() - t0;
  await page.waitForSelector('#site', { timeout: 120000 });
  const tApp = Date.now() - t0;
  const fcp = await page.evaluate(() => { const e = performance.getEntriesByName('first-contentful-paint')[0]; return e ? Math.round(e.startTime) : null; });
  return { first_content_ms: tFirst, app_ready_ms: tApp, fcp_ms: fcp };
}

(async () => {
  fs.mkdirSync(screens, { recursive: true });
  let server = await startServer();
  const browser = await chromium.launch({ args: ['--enable-unsafe-swiftshader', '--use-angle=swiftshader', '--ignore-gpu-blocklist'] });
  const results = { profiles: {}, checks: {} };

  // 1) Cold + warm visits per network profile (low-end CPU)
  for (const [name, net] of Object.entries(NETWORKS)) {
    const ctx = await browser.newContext(PHONE);
    const page = await ctx.newPage();
    const { stats } = await instrument(page, net, name.startsWith('4G') ? 1 : 6);
    const cold = await timeToApp(page, LITE);
    const coldBytes = stats.bytes; const coldReq = stats.requests;
    await page.waitForFunction(() => navigator.serviceWorker && navigator.serviceWorker.controller, null, { timeout: 120000 }).catch(() => {});
    await sleep(1500);
    stats.bytes = 0; stats.requests = 0;
    const warm = await timeToApp(page, LITE);
    const mem = await page.evaluate(() => (performance.memory ? Math.round(performance.memory.usedJSHeapSize / 1e5) / 10 : null));
    results.profiles[name] = {
      cpu_slowdown: name.startsWith('4G') ? 1 : 6,
      cold_first_content_ms: cold.first_content_ms, cold_app_ready_ms: cold.app_ready_ms, cold_fcp_ms: cold.fcp_ms,
      cold_bytes: coldBytes, cold_requests: coldReq,
      repeat_app_ready_ms: warm.app_ready_ms, repeat_bytes_over_network: stats.bytes, js_heap_mb: mem,
    };
    if (name.startsWith('2G')) await page.screenshot({ path: path.join(screens, 'lite_en_2g.png'), fullPage: true });
    await ctx.close();
  }

  // 2) Offline, lie-fi, stale, Kannada (one phone context that has visited once)
  const ctx = await browser.newContext(PHONE);
  const page = await ctx.newPage();
  const { cdp } = await instrument(page, NETWORKS['Slow 3G 400 kbps, 400 ms RTT'], 6);
  await timeToApp(page, LITE);
  await page.waitForFunction(() => navigator.serviceWorker && navigator.serviceWorker.controller, null, { timeout: 120000 }).catch(() => {});
  await sleep(2000);
  await page.reload(); await page.waitForSelector('#site'); await sleep(1500);  // warms the data cache through the SW

  // Lie-fi: server is up but data.json hangs for 60 s
  await fetch(BASE + '__delay?ms=60000');
  let t0 = Date.now();
  await page.reload({ waitUntil: 'commit' });
  await page.waitForSelector('#site', { timeout: 60000 });
  const liefiFirst = Date.now() - t0;
  await page.waitForFunction(() => !document.querySelector('.banner') || document.querySelector('#site'), null, { timeout: 20000 });
  results.checks.lie_fi = { app_usable_ms: liefiFirst, note: 'data.json held for 60 s by the server; app paints from saved copy, SW falls back after 4 s' };
  await fetch(BASE + '__delay?ms=0');

  // Full offline: kill the server entirely AND take the device offline, then reload
  server.kill('SIGKILL'); await ctx.setOffline(true);
  await cdp.send('Network.emulateNetworkConditions', { offline: true, latency: 0, downloadThroughput: -1, uploadThroughput: -1 });
  await sleep(500);
  t0 = Date.now();
  let offlineOk = false; let offlineBanner = false; let offlineMs = null;
  try {
    await page.reload({ waitUntil: 'commit', timeout: 30000 });
    await page.waitForSelector('#site', { timeout: 30000 });
    offlineMs = Date.now() - t0; offlineOk = true;
    await sleep(1500);
    offlineBanner = await page.$('.banner') !== null;
  } catch (e) { offlineOk = false; }
  const siteCount = await page.$$eval('#site option', (o) => o.length).catch(() => 0);
  const dlText = await page.textContent('#dl').catch(() => null);
  results.checks.offline_reload = { works: offlineOk, app_ready_ms: offlineMs, offline_banner_shown: offlineBanner,
    download_time_shown: dlText, sites_available: siteCount };
  await page.screenshot({ path: path.join(screens, 'lite_offline.png'), fullPage: false });

  // Kannada, still offline
  await page.click('#lang'); await sleep(300);
  const knText = await page.textContent('#app');
  results.checks.kannada = { switched: /[\u0C80-\u0CFF]/.test(knText), works_offline: offlineOk };
  await page.screenshot({ path: path.join(screens, 'lite_kn_offline.png'), fullPage: true });
  await ctx.close();

  // Stale data: serve a copy of the site whose forecast is 6 days old
  server = await startServer();
  const ctx2 = await browser.newContext(PHONE);
  const page2 = await ctx2.newPage();
  await page2.route('**/data.json*', async (route) => {
    const body = JSON.parse(fs.readFileSync(path.join(siteDir, 'lite', 'data.json'), 'utf8'));
    const d = new Date(); d.setUTCDate(d.getUTCDate() - 6); body.issued = d.toISOString().slice(0, 10);
    await route.fulfill({ contentType: 'application/json', body: JSON.stringify(body) });
  });
  await page2.goto(LITE); await page2.waitForSelector('#site');
  results.checks.stale_banner = { shown: (await page2.$('.banner.stale')) !== null, text: await page2.textContent('.banner.stale').catch(() => null) };
  await ctx2.close();

  // JavaScript disabled (e.g. proxy browsers / feature phones): the main address must route to Lite (noscript
  // refresh) and its pre-rendered table must still show the forecast
  const ctx3 = await browser.newContext({ ...PHONE, javaScriptEnabled: false });
  const page3 = await ctx3.newPage();
  await page3.goto(BASE);
  await page3.waitForURL(/\/lite\//, { timeout: 15000 }).catch(() => {});
  results.checks.gate_no_js = { landed_on: new URL(page3.url()).pathname };
  const rows = await page3.$$eval('table.pre tr', (r) => r.length);
  results.checks.no_javascript = { forecast_table_rows: rows - 1, has_malpe: (await page3.textContent('table.pre')).includes('Malpe') };
  await page3.screenshot({ path: path.join(screens, 'lite_nojs.png'), fullPage: true });
  await ctx3.close();

  // Gate: low-end devices, slow or data-saving connections are routed to Lite before the 3D site loads
  const gate = {};
  for (const [name, init] of [
    ['low_memory_2gb', () => Object.defineProperty(navigator, 'deviceMemory', { get: () => 2 })],
    ['data_saver', () => Object.defineProperty(navigator, 'connection', { get: () => ({ saveData: true, effectiveType: '4g' }) })],
    ['slow_3g_network', () => Object.defineProperty(navigator, 'connection', { get: () => ({ saveData: false, effectiveType: '3g' }) })],
  ]) {
    const c = await browser.newContext(PHONE);
    await c.addInitScript(init);
    const pg = await c.newPage();
    let heavy = 0;
    pg.on('request', (r) => { if (/engine-|boot-|relief\.png/.test(r.url())) heavy++; });
    const t = Date.now();
    await pg.goto(BASE);
    await pg.waitForSelector('#site', { timeout: 30000 });
    gate[name] = { landed_on: new URL(pg.url()).pathname, ms: Date.now() - t, heavy_bundles_requested: heavy };
    await c.close();
  }
  results.checks.gate = gate;

  // Capable desktop on 4G: the WebGL showcase loads and draws
  const ctx4 = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page4 = await ctx4.newPage();
  const { stats: s4 } = await instrument(page4, NETWORKS['4G 9 Mbps, 60 ms RTT'], 1);
  const errs = [];
  page4.on('pageerror', (e) => errs.push(e.message));
  const t4 = Date.now();
  await page4.goto(BASE + '?full=1');
  await page4.waitForSelector('.hcard', { timeout: 60000 });
  const tText = Date.now() - t4;
  await page4.waitForSelector('.stage.live canvas.sea', { timeout: 60000 });
  await page4.waitForTimeout(6000);
  // look at the screen itself: how much of the 3D stage is lit by the warm sea?
  const png = (await page4.screenshot({ type: 'png' })).toString('base64');
  const drawn = await page4.evaluate(async (b64) => {
    const im = new Image(); im.src = 'data:image/png;base64,' + b64; await im.decode();
    const g = document.createElement('canvas'); g.width = 96; g.height = 60;
    const x = g.getContext('2d'); x.drawImage(im, 0, 0, 96, 60);
    const d = x.getImageData(0, 0, 96, 60).data; let lit = 0;
    for (let i = 0; i < d.length; i += 4) if (d[i] > 120 && d[i] > d[i + 2] * 1.5) lit++;
    return lit / (96 * 60);
  }, png);
  results.checks.showcase_desktop_4g = { text_ready_ms: tText, bytes: s4.bytes, requests: s4.requests,
    canvas_lit_fraction: Math.round(drawn * 1000) / 1000, page_errors: errs.length,
    horizontal_overflow: await page4.evaluate(() => document.documentElement.scrollWidth > window.innerWidth) };
  await ctx4.close();

  await browser.close();
  server.kill('SIGKILL');
  fs.writeFileSync(outJson, JSON.stringify(results, null, 1));
  console.log(JSON.stringify(results, null, 1));
})().catch((e) => { console.error(e); process.exit(1); });
