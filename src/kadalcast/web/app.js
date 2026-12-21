/* KadalCast Lite: offline-first marine-heatwave outlook for low-end phones.
   ES5 only (old Android WebViews, UC/Opera browsers), no dependencies, XHR instead of fetch. */
(function () {
  'use strict';
  var T = {
    en: {
      sub: 'Sea heatwave outlook for fishing harbours', site: 'Harbour / reef', now: 'Now',
      sst: 'Sea temperature', vsn: 'vs normal', thr: 'Heatwave line', level: 'Heatwave level now',
      weeks: 'Chance of heatwave conditions', week: 'Week', low: 'Low', med: 'Medium', high: 'High',
      share: 'Share forecast', copy: 'Copy text', copied: 'Copied',
      offline: 'Offline: showing the saved forecast.', stale: 'This forecast is {n} days old.',
      issued: 'Satellite data up to {d}', alertp: 'Chance of Alert level or higher (2 weeks)',
      details: 'Detailed maps (large download)', how: 'How to read this', day: 'Day', tap: 'Tap a bar to see the day',
      nodata: 'No forecast saved yet. Connect to the internet once to download it (about 20 KB).',
      levels: { none: 'Normal', watch: 'Watch', alert: 'Alert', warning: 'Warning' },
      help: 'A marine heatwave means the sea is warmer than in 9 of 10 years for this time of year. ' +
        'Watch: above that line. Alert: 0.5 °C above it. Warning: 1 °C above it. ' +
        'Percentages are the chance of heatwave conditions on that day, from a computer model tested on 2019–2026 data. ' +
        'During heatwaves, fishers often report sardine and mackerel moving to cooler water. ' +
        'This is not an official warning: always follow INCOIS and Fisheries Department advisories.',
      dl: 'Downloaded {d}', full: '3D site (large download)', lang: 'ಕನ್ನಡ'
    },
    kn: {
      sub: 'ಮೀನುಗಾರಿಕಾ ಬಂದರುಗಳಿಗೆ ಕಡಲ ಉಷ್ಣ ಅಲೆ ಮುನ್ಸೂಚನೆ', site: 'ಬಂದರು / ಹವಳ ದಿಬ್ಬ', now: 'ಈಗ',
      sst: 'ಸಮುದ್ರದ ತಾಪಮಾನ', vsn: 'ಸಾಮಾನ್ಯಕ್ಕಿಂತ', thr: 'ಉಷ್ಣ ಅಲೆ ಮಿತಿ', level: 'ಈಗಿನ ಉಷ್ಣ ಅಲೆ ಮಟ್ಟ',
      weeks: 'ಉಷ್ಣ ಅಲೆ ಪರಿಸ್ಥಿತಿಯ ಸಾಧ್ಯತೆ', week: 'ವಾರ', low: 'ಕಡಿಮೆ', med: 'ಮಧ್ಯಮ', high: 'ಹೆಚ್ಚು',
      share: 'ಮುನ್ಸೂಚನೆ ಹಂಚಿಕೊಳ್ಳಿ', copy: 'ಪಠ್ಯ ನಕಲಿಸಿ', copied: 'ನಕಲಿಸಲಾಗಿದೆ',
      offline: 'ಆಫ್‌ಲೈನ್: ಉಳಿಸಿದ ಮುನ್ಸೂಚನೆ ತೋರಿಸಲಾಗುತ್ತಿದೆ.', stale: 'ಈ ಮುನ್ಸೂಚನೆ {n} ದಿನ ಹಳೆಯದು.',
      issued: '{d} ವರೆಗಿನ ಉಪಗ್ರಹ ಮಾಹಿತಿ', alertp: 'ಎಚ್ಚರ ಮಟ್ಟ ಅಥವಾ ಹೆಚ್ಚಿನ ಸಾಧ್ಯತೆ (2 ವಾರ)',
      details: 'ವಿವರವಾದ ನಕ್ಷೆಗಳು (ದೊಡ್ಡ ಡೌನ್‌ಲೋಡ್)', how: 'ಇದನ್ನು ಹೇಗೆ ಓದುವುದು', day: 'ದಿನ',
      tap: 'ದಿನ ನೋಡಲು ಪಟ್ಟಿಯನ್ನು ಒತ್ತಿ',
      nodata: 'ಇನ್ನೂ ಮುನ್ಸೂಚನೆ ಉಳಿಸಿಲ್ಲ. ಒಮ್ಮೆ ಇಂಟರ್ನೆಟ್‌ಗೆ ಸಂಪರ್ಕಿಸಿ (ಸುಮಾರು 20 KB).',
      levels: { none: 'ಸಾಮಾನ್ಯ', watch: 'ನಿಗಾ', alert: 'ಎಚ್ಚರ', warning: 'ಎಚ್ಚರಿಕೆ' },
      help: 'ವರ್ಷದ ಈ ಸಮಯದಲ್ಲಿ 10 ರಲ್ಲಿ 9 ವರ್ಷಗಳಿಗಿಂತ ಸಮುದ್ರ ಹೆಚ್ಚು ಬಿಸಿಯಾಗಿದ್ದರೆ ಅದು ಕಡಲ ಉಷ್ಣ ಅಲೆ. ' +
        'ನಿಗಾ: ಆ ಮಿತಿಗಿಂತ ಹೆಚ್ಚು. ಎಚ್ಚರ: 0.5 °C ಹೆಚ್ಚು. ಎಚ್ಚರಿಕೆ: 1 °C ಹೆಚ್ಚು. ' +
        'ಶೇಕಡಾ ಸಂಖ್ಯೆ ಆ ದಿನ ಉಷ್ಣ ಅಲೆ ಪರಿಸ್ಥಿತಿಯ ಸಾಧ್ಯತೆ; 2019–2026 ಮಾಹಿತಿಯಲ್ಲಿ ಪರೀಕ್ಷಿಸಿದ ಕಂಪ್ಯೂಟರ್ ಮಾದರಿಯಿಂದ. ' +
        'ಉಷ್ಣ ಅಲೆಯ ಸಮಯದಲ್ಲಿ ಬೂತಾಯಿ, ಬಂಗುಡೆ ತಂಪಾದ ನೀರಿಗೆ ಹೋಗುತ್ತವೆ ಎಂದು ಮೀನುಗಾರರು ಹೇಳುತ್ತಾರೆ. ' +
        'ಇದು ಅಧಿಕೃತ ಎಚ್ಚರಿಕೆ ಅಲ್ಲ: INCOIS ಮತ್ತು ಮೀನುಗಾರಿಕೆ ಇಲಾಖೆಯ ಸೂಚನೆಗಳನ್ನು ಪಾಲಿಸಿ.',
      dl: 'ಡೌನ್‌ಲೋಡ್: {d}', full: '3D ಜಾಲತಾಣ (ದೊಡ್ಡ ಡೌನ್‌ಲೋಡ್)', lang: 'English'
    }
  };
  var ICON = { none: '●', watch: '▲', alert: '▲', warning: '⚠' };
  var state = { data: null, lang: 'en', site: 'malpe', offline: false, dl: null };
  var store = {
    get: function (k) { try { return window.localStorage.getItem(k); } catch (e) { return null; } },
    set: function (k, v) { try { window.localStorage.setItem(k, v); } catch (e) { /* quota / private mode */ } }
  };
  function $(id) { return document.getElementById(id); }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function fmt(s, k, v) { return s.replace('{' + k + '}', v); }
  function addDays(iso, n) { var d = new Date(iso + 'T00:00:00Z'); d.setUTCDate(d.getUTCDate() + n); return d; }
  function dstr(d) { var m = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']; return d.getUTCDate() + ' ' + m[d.getUTCMonth()]; }
  function ageDays(iso) { return Math.floor((Date.now() - new Date(iso + 'T00:00:00Z').getTime()) / 864e5); }
  function band(p, t) { return p >= 60 ? t.high : (p >= 30 ? t.med : t.low); }
  function siteById(id) { var s = state.data.sites; for (var i = 0; i < s.length; i++) { if (s[i].id === id) return s[i]; } return s[0]; }

  function render() {
    var d = state.data, t = T[state.lang];
    document.documentElement.lang = state.lang;
    $('lang').textContent = t.lang;
    $('sub').textContent = t.sub;
    if (!d) { $('app').innerHTML = '<p class="card">' + esc(t.nodata) + '</p>'; return; }
    var s = siteById(state.site), name = state.lang === 'kn' ? s.k : s.n;
    var age = ageDays(d.issued), html = '';
    if (state.offline) html += '<p class="banner">' + esc(t.offline) + '</p>';
    if (age > 3) html += '<p class="banner stale">' + esc(fmt(t.stale, 'n', age)) + '</p>';
    html += '<label class="lbl" for="site">' + esc(t.site) + '</label><select id="site">';
    var group = '';
    for (var i = 0; i < d.sites.length; i++) {
      var x = d.sites[i];
      if (x.st !== group) { html += (group ? '</optgroup>' : '') + '<optgroup label="' + esc(x.st) + '">'; group = x.st; }
      html += '<option value="' + x.id + '"' + (x.id === s.id ? ' selected' : '') + '>' + esc(state.lang === 'kn' ? x.k : x.n) + '</option>';
    }
    html += '</optgroup></select>';
    html += '<section class="card"><h2>' + esc(name) + ' · ' + esc(t.now) + '</h2>' +
      '<div class="lvl lvl-' + s.lvl + '"><span aria-hidden="true">' + ICON[s.lvl] + '</span> ' + esc(t.level) + ': <b>' + esc(t.levels[s.lvl]) + '</b></div>' +
      '<div class="row"><div><div class="k">' + esc(t.sst) + '</div><div class="v">' + s.sst.toFixed(1) + ' °C</div></div>' +
      '<div><div class="k">' + esc(t.vsn) + '</div><div class="v">' + (s.a >= 0 ? '+' : '') + s.a.toFixed(1) + ' °C</div></div>' +
      '<div><div class="k">' + esc(t.thr) + '</div><div class="v">' + s.thr.toFixed(1) + ' °C</div></div></div></section>';
    html += '<section class="card"><h2>' + esc(t.weeks) + '</h2><table class="wk">';
    for (var w = 0; w < 4; w++) {
      var sum = 0; for (var j = 7 * w; j < 7 * w + 7; j++) sum += s.p[j];
      var pw = Math.round(sum / 7);
      html += '<tr><th>' + esc(t.week) + ' ' + (w + 1) + '<small>' + dstr(addDays(d.issued, 7 * w + 1)) + '–' + dstr(addDays(d.issued, 7 * w + 7)) + '</small></th>' +
        '<td><div class="bar"><i style="width:' + pw + '%"></i></div></td><td class="pc">' + pw + '%<small>' + esc(band(pw, t)) + '</small></td></tr>';
    }
    var pa2 = 0; for (var q = 0; q < 14; q++) pa2 += s.pa[q];
    html += '</table><p class="k">' + esc(t.alertp) + ': <b>' + Math.round(pa2 / 14) + '%</b></p>' + chart(s, d, t) +
      '<p id="tip" class="k">' + esc(t.tap) + '</p></section>';
    var b = d.b[s.id][state.lang];
    html += '<section class="card"><p class="bul" id="bul">' + esc(b) + '</p>' +
      '<button id="share" type="button">' + esc(t.share) + '</button> <button id="copy" type="button" class="sec">' + esc(t.copy) + '</button></section>';
    html += '<details class="card"><summary>' + esc(t.how) + '</summary><p>' + esc(t.help) + '</p></details>';
    var dl = state.dl ? new Date(state.dl) : null;
    var dls = dl && !isNaN(dl) ? dstr(new Date(Date.UTC(dl.getFullYear(), dl.getMonth(), dl.getDate()))) + ' ' +
      ('0' + dl.getHours()).slice(-2) + ':' + ('0' + dl.getMinutes()).slice(-2) : '';
    html += '<p class="foot">' + esc(fmt(t.issued, 'd', d.issued)) + (dls ? ' · <span id="dl">' + esc(fmt(t.dl, 'd', dls)) + '</span>' : '') +
      ' · NOAA OISST v2.1 · <a href="../details.html">' + esc(t.details) + '</a> · <a id="full" href="../?full=1">' + esc(t.full) + '</a></p>';
    $('app').innerHTML = html;
    $('site').onchange = function () { state.site = this.value; store.set('kc-site', state.site); render(); };
    $('share').onclick = function () { share(b); };
    $('copy').onclick = function () { copy(b, this, t); };
    var bars = document.querySelectorAll('#c28 rect');
    for (var k = 0; k < bars.length; k++) {
      bars[k].onclick = bars[k].onmouseover = (function (idx) {
        return function () { $('tip').textContent = t.day + ' ' + (idx + 1) + ' (' + dstr(addDays(d.issued, idx + 1)) + '): ' + s.p[idx] + '%'; };
      })(k);
    }
  }

  function chart(s, d, t) {
    var W = 280, H = 64, bw = W / 28, out = '<svg id="c28" viewBox="0 0 ' + W + ' ' + (H + 12) + '" role="img" aria-label="' + esc(t.weeks) + '">';
    for (var i = 0; i < 28; i++) {
      var h = Math.max(1, s.p[i] / 100 * H);
      out += '<rect x="' + (i * bw + 1).toFixed(1) + '" y="' + (H - h).toFixed(1) + '" width="' + (bw - 2).toFixed(1) + '" height="' + h.toFixed(1) + '" rx="1.5"></rect>';
    }
    return out + '<text x="0" y="' + (H + 11) + '">' + esc(t.day) + ' 1</text><text x="' + W + '" y="' + (H + 11) + '" text-anchor="end">28</text></svg>';
  }

  function share(text) {
    if (navigator.share) { navigator.share({ title: 'KadalCast', text: text }).catch(function () {}); return; }
    window.location.href = 'https://wa.me/?text=' + encodeURIComponent(text);
  }
  function copy(text, btn, t) {
    function done() { btn.textContent = t.copied; }
    if (navigator.clipboard && navigator.clipboard.writeText) { navigator.clipboard.writeText(text).then(done, done); return; }
    var ta = document.createElement('textarea'); ta.value = text; document.body.appendChild(ta); ta.select();
    try { document.execCommand('copy'); } catch (e) { /* ignore */ } document.body.removeChild(ta); done();
  }

  function load() {
    var saved = store.get('kc-data');
    state.dl = store.get('kc-dl');
    if (saved) { try { state.data = JSON.parse(saved); render(); } catch (e) { state.data = null; } }
    var x = new XMLHttpRequest();
    x.open('GET', 'data.json?v=' + Math.floor(Date.now() / 36e5), true);  // hourly cache-buster for HTTP caches
    x.timeout = 20000;
    x.onload = function () {
      if (x.status === 200) {
        try {
          state.data = JSON.parse(x.responseText);
          // A copy served by the service worker keeps its original Date header: if it is old, we are offline.
          var dh = x.getResponseHeader('Date'), when = dh ? Date.parse(dh) : NaN;
          state.dl = isNaN(when) ? new Date().toISOString() : new Date(when).toISOString();
          var fromCache = !isNaN(when) && Date.now() - when > 30 * 60 * 1000;
          store.set('kc-data', x.responseText); store.set('kc-dl', state.dl);
          state.offline = fromCache || navigator.onLine === false; render(); return;
        } catch (e) { /* fall through */ }
      }
      fail();
    };
    x.onerror = x.ontimeout = fail;
    function fail() { state.offline = true; render(); }
    x.send();
  }

  var nav = (navigator.language || 'en').toLowerCase();
  state.lang = store.get('kc-lang') || (nav.indexOf('kn') === 0 ? 'kn' : 'en');
  var hs = /[#&]site=([a-z]+)/.exec(location.hash);
  state.site = (hs && hs[1]) || store.get('kc-site') || 'malpe';
  if (hs) store.set('kc-site', state.site);
  $('lang').onclick = function () { state.lang = state.lang === 'en' ? 'kn' : 'en'; store.set('kc-lang', state.lang); render(); };
  window.addEventListener('online', function () { state.offline = false; load(); });
  window.addEventListener('offline', function () { state.offline = true; render(); });
  load();
  if ('serviceWorker' in navigator) {
    window.addEventListener('load', function () { navigator.serviceWorker.register('../sw.js', { scope: '../' }).catch(function () {}); });
  }
})();
