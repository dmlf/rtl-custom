/* Interface ajoutée au firmware : chargée par le menu, enrichit la page affichée dans le cadre principal.
   Lit seulement les pages d'origine ; ne poste rien d'autre que « Save » sur clic. */
(function () {
'use strict';
var top_ = parent, S = localStorage, timer, gen = 0;
function $(d, s) { return Array.prototype.slice.call(d.querySelectorAll(s)); }
function txt(e) { return e ? e.textContent.replace(/\s+/g, ' ').trim() : ''; }
function el(d, tag, cls, text, dad) { var e = d.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; if (dad) dad.appendChild(e); return e; }
function name(n) { return S['port' + n] || ''; }
function watts(s) { var m = /^(\d+)\.\s*(\d+)$/.exec(s); return m ? +m[1] + m[2] / 100 : null; }   /* « 12. 5 » d'origine = 12,05 */
function speed(s) { var m = /^(\d+(?:\.\d+)?)(G)?\s*(Full|Half)$/.exec((s || '').trim()); if (!m) return s; var n = +m[1] * (m[2] ? 1000 : 1); return (n >= 1000 ? n / 1000 + ' Gb/s' : n + ' Mb/s') + (m[3] === 'Half' ? ' Half' : ''); }
function big(n) { return n >= 1e6 ? (n / 1e6).toFixed(1) + 'M' : n >= 1e3 ? (n / 1e3).toFixed(1) + 'k' : '' + n; }
function spark(c) { var h = c.hist, n = h.length; if (n < 2) { c.spark.innerHTML = ''; return; } var mx = Math.max.apply(null, h) || 1, W = 180, H = 22; c.spark.innerHTML = '<svg viewBox="0 0 ' + W + ' ' + H + '" preserveAspectRatio="none"><polyline points="' + h.map(function (v, i) { return (i / (n - 1) * W).toFixed(1) + ',' + (H - 1 - v / mx * (H - 2)).toFixed(1); }).join(' ') + '"/></svg>'; }
function get(u) {
  return fetch(u, { credentials: 'same-origin' }).then(function (r) { return r.text(); }).then(function (t) {
    if (/id="?inpwd/.test(t)) throw 'login';
    return new DOMParser().parseFromString(t, 'text/html');
  });
}
/* lignes « Port N » d'une page : {1:[cellules], ...} (dernier tableau) */
function rows(d) {
  var o = {};
  $(d, 'tr').forEach(function (r) { var c = [].map.call(r.cells, txt), m = /^Port (\d+)$/.exec(c[0] || ''); if (m && c.length > 2) o[m[1]] = c; });
  return o;
}

/* ---- rappel « non sauvegardé » ---- */
var bar = el(document, 'div', 'unsaved', null, document.body), msg = el(document, 'span', '', '', bar), btn = el(document, 'button', '', 'Save', bar);
function dirty(v) { if (v) S.dirty = 1; else delete S.dirty; show(); }
function show(t) { msg.textContent = t || 'Unsaved changes'; btn.style.display = t ? 'none' : ''; bar.style.display = t || S.dirty ? 'flex' : 'none'; }
btn.onclick = function () {
  show('Saving…');
  fetch('/save.cgi', { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body: 'cmd=save' })
    .then(function (r) { return r.text().then(function (t) { if (!/Success/.test(t)) throw 0; delete S.dirty; show('Saved'); setTimeout(show, 2500); }); })
    .catch(function () { show('Save failed'); setTimeout(show, 4000); });
};
function posted(f) {
  if ((f.method || '').toLowerCase() !== 'post') return;
  var u = f.getAttribute('action') || '';
  if (/save\.cgi|re(boot|set)\.cgi|ftdft/.test(u) && !/timed/.test(u)) return dirty(0);
  if (!/log(in|out)|fwug|config_back|pse_port|page=stats|page=fwd_tbl/.test(u)) dirty(1);
}
window.addEventListener('storage', function () { show(); });

/* ---- tableau de bord, sous « System Info » ---- */
function dash(w, d) {
  var me = ++gen, box = el(d, 'fieldset', 'dash'), cards = {}, last = {}, turn = 0, fs = d.querySelector('fieldset');
  el(d, 'legend', '', 'Ports', box);
  var pw = el(d, 'div', 'pw', null, box), pt = el(d, 'span', '', '', pw), pb = el(d, 'b', '', null, el(d, 'div', 'gauge', null, pw)), grid = el(d, 'div', 'cards', null, box);
  pw.style.display = 'none';
  el(d, 'p', 'hint', 'Click a port to name it. Names are kept in this browser only.', box);
  fs.parentNode.insertBefore(box, fs);
  function card(n) {
    if (cards[n]) return cards[n];
    var c = cards[n] = { box: el(d, 'div', 'card', null, grid) };
    var h = el(d, 'div', 'ch', null, c.box); el(d, 'i', '', null, h); c.num = el(d, 'span', 'num', '', h); c.name = el(d, 'span', 'nm', '', h);
    c.label = function () { c.num.textContent = name(n) ? n : ''; c.name.textContent = name(n) || 'Port ' + n; }; c.label();
    c.link = el(d, 'div', 'ln', '…', c.box); c.info = el(d, 'div', 'in', '', c.box); c.rate = el(d, 'div', 'in', '', c.box);
    c.spark = el(d, 'div', 'spark', null, c.box); c.tot = el(d, 'div', 'in tot', '', c.box); c.err = el(d, 'div', 'er', '', c.box); c.hist = [];
    c.box.title = 'Rename port ' + n;
    c.box.onclick = function () {
      var v = w.prompt('Name of port ' + n + ' (kept in this browser only)', name(n));
      if (v === null) return;
      v = v.trim().slice(0, 20); if (v) S['port' + n] = v; else delete S['port' + n];
      c.label(); panel();
    };
    return c;
  }
  function alive() { return me === gen && w.document === d; }
  function rate(v, ms) { v = v * 1000 / ms; return v < 10 ? v.toFixed(1) : Math.round(v).toLocaleString('en'); }
  function stats(o) {
    var now = Date.now();
    Object.keys(o).forEach(function (n) {
      var r = o[n], c = card(n), up = !/down/i.test(r[2]), v = [3, 4, 5, 6].map(function (i) { return +r[i] || 0; }), p = last[n];
      c.box.classList.toggle('up', up); c.up = up; if (!up) c.link.textContent = /disable/i.test(r[1]) ? 'Disabled' : 'No link'; else if (!c.speed) c.link.textContent = 'Link up';
      c.tot.textContent = (v[0] + v[2]) ? 'Σ ↓ ' + big(v[2]) + '  ↑ ' + big(v[0]) + ' pkt' : '';
      if (p) { var a = v[0] - p.v[0], b = v[2] - p.v[2], dt = now - p.t; if (a >= 0 && b >= 0 && dt > 0) { c.rate.textContent = up ? '↓ ' + rate(b, dt) + '  ↑ ' + rate(a, dt) + ' pkt/s' : ''; if (up) { c.hist.push((a + b) * 1000 / dt); if (c.hist.length > 40) c.hist.shift(); } spark(c); } }
      var e = v[1] + v[3]; c.err.textContent = e ? e.toLocaleString('en') + ' errors' : '';
      last[n] = { v: v, t: now };
    });
  }
  function info(c) { c.info.textContent = [c.vlan && 'VLAN ' + c.vlan, c.poe].filter(Boolean).join(' · '); }
  function poe(x) {
    var i = $(x, 'input[name^=pse_con_pwr]').map(function (e) { return e.getAttribute('value'); }), o = rows(x), t = watts(i[0] || '');
    if (t !== null) { pw.style.display = ''; pt.textContent = 'PoE ' + t.toFixed(2) + ' W · ' + (+i[1] || 0) + '% of budget'; pb.style.width = Math.min(100, +i[1] || 0) + '%'; pb.className = i[1] > 85 ? 'hot' : ''; }
    Object.keys(o).forEach(function (n) { var c = card(n), p = watts(o[n][6] || ''); c.poe = p === null ? '' : 'PoE ' + p.toFixed(2) + ' W'; info(c); });
  }
  /* une requête à la fois : le serveur du switch est tout petit */
  function loop() {
    if (!alive()) return;
    if (document.hidden) { timer = setTimeout(loop, 2000); return; }
    var k = turn++ % 3;
    get('/port.cgi?page=stats').then(function (x) {
      if (!alive()) return; stats(rows(x));
      if (k === 0) return get('/port.cgi').then(function (y) { var o = rows(y); Object.keys(o).forEach(function (n) { var c = card(n), s = o[n][3] || ''; c.speed = /down/i.test(s) ? '' : s; if (c.up && c.speed) c.link.textContent = speed(c.speed); }); });
      if (k === 1) return get('/pse_port.cgi').then(poe);
      if (turn < 4) return get('/vlan.cgi?page=port_based').then(function (y) { var o = rows(y); Object.keys(o).forEach(function (n) { var c = card(n); c.vlan = o[n][1]; info(c); }); });
    }).then(function () { timer = setTimeout(loop, turn < 3 ? 300 : 5000); }, function (e) { if (e !== 'login') timer = setTimeout(loop, 15000); });
  }
  clearTimeout(timer); loop();
}

/* ---- cadres et thème ---- */
function frame(n) { return top_.document.querySelector('frame[name="' + n + '"]'); }
function frdoc(n) { var f = frame(n); return f && f.contentDocument; }
function applyTheme() { var t = S.theme || ''; [top_.document, frdoc('panel-frame'), frdoc('menu-frame'), frdoc('main-frame'), document].forEach(function (d) { try { if (d) d.documentElement.dataset.ui = t; } catch (e) { } }); }
function panel() {
  try {
    var d = frame('panel-frame').contentDocument;
    $(d, '.pp td').forEach(function (t) { var m = /^\d+$/.exec(txt(t)); if (m) t.title = name(m[0]) || 'Port ' + m[0]; });
    $(d, '.pp table').forEach(function (t) { if (t.rows.length < 2) return; [].forEach.call(t.rows[1].cells, function (c, i) { var h = t.rows[0].cells[i]; if (h) c.title = h.title; }); });
    var tp = d.querySelector('.top');
    if (tp && !d.getElementById('thm')) {
      var b = el(d, 'button', 'thm', '', tp); b.id = 'thm';
      var ico = function () { var t = S.theme || ''; b.textContent = t === 'dark' ? '☾' : t === 'light' ? '☀' : 'A'; b.title = 'Theme: ' + (t || 'auto'); };
      b.onclick = function () { S.theme = { '': 'light', light: 'dark', dark: '' }[S.theme || '']; applyTheme(); ico(); };
      ico();
    }
    applyTheme();
  } catch (e) { }
}
function main() {
  try {
    var w = frame('main-frame').contentWindow, d = w.document, p = w.location.pathname + w.location.search;
    if (d.uiDone || !d.body) return; d.uiDone = 1; gen++; clearTimeout(timer);
    /* élément actif du menu */
    var on = null;
    $(document, '.leaf1').forEach(function (a) { var m = new URL(a.href).pathname + new URL(a.href).search === p; a.classList.toggle('on', m); if (m) on = a; });
    for (var u = on; u && u !== document.body; u = u.parentNode) if (u.tagName === 'UL') u.style.display = 'block';
    /* modifications envoyées */
    d.addEventListener('submit', function (e) { if (!e.defaultPrevented) posted(e.target); });
    var P = w.HTMLFormElement.prototype, sub = P.submit; P.submit = function () { posted(this); return sub.call(this); };
    /* noms des ports dans les tableaux et les listes */
    $(d, 'td,option').forEach(function (e) { var m = !e.children.length && /^Port (\d+)$/.exec(txt(e)); if (m && name(m[1])) e.textContent = 'Port ' + m[1] + ' · ' + name(m[1]); });
    /* PoE : puissance mal formatée d'origine, confirmation avant coupure */
    if (/pse_port/.test(p)) {
      $(d, 'td').forEach(function (e) { if (/^\d+\. \d$/.test(e.textContent)) e.textContent = watts(e.textContent).toFixed(2); });
      $(d, 'input[name=pse_con_pwr]').forEach(function (e) { var v = watts(e.value); if (v !== null) e.value = v.toFixed(2); });
      var cut = w.pse_port_submit; if (cut) w.pse_port_submit = function (n) { if (w.confirm('Power-cycle the device on port ' + (n + 1) + (name(n + 1) ? ' (' + name(n + 1) + ')' : '') + '?')) cut(n); };
    }
    if (/\/reboot\.cgi/.test(p)) $(d, 'form').forEach(function (f) { f.addEventListener('submit', function (e) { if (S.dirty && !w.confirm('Unsaved changes will be lost. Reboot anyway?')) { e.preventDefault(); e.stopImmediatePropagation(); } }); });
    $(d, 'td').forEach(function (e) { if (!e.children.length) { var s = speed(txt(e)); if (s !== txt(e)) e.textContent = s; } });
    if (/\/info\.cgi$/.test(p)) dash(w, d);
    if (/port\.cgi\?page=stats/.test(p)) statsPage(w, d);
    applyTheme();
  } catch (e) { }
}
function statsPage(w, d) {
  var me = ++gen, busy = false, fs = d.querySelector('fieldset'); if (!fs) return;
  var row = el(d, 'div', 'arow'), lab = el(d, 'label', '', null, row), chk = el(d, 'input', null, null, lab);
  chk.type = 'checkbox'; chk.checked = !!S.autostats; el(d, 'span', '', ' Auto-refresh (4s)', lab);
  fs.insertBefore(row, fs.querySelector('form') || fs.firstChild);
  function alive() { return me === gen && w.document === d; }
  function wait(ms) { busy = false; clearTimeout(timer); if (alive()) timer = setTimeout(tick, ms); }
  function tick() {
    if (busy || !alive() || !chk.checked) return;
    if (document.hidden) return wait(2000);
    busy = true;
    get('/port.cgi?page=stats').then(function (x) {
      if (!alive()) return; var o = rows(x);
      $(d, 'tr').forEach(function (tr) { var m = /^Port (\d+)/.exec(txt(tr.cells[0])), s = m && o[m[1]]; if (s) for (var i = 1; i < tr.cells.length && i < s.length; i++) tr.cells[i].textContent = s[i]; });
    }).then(function () { wait(4000); }, function () { wait(15000); });
  }
  chk.onchange = function () { if (chk.checked) { S.autostats = 1; tick(); } else delete S.autostats; };
  if (chk.checked) tick();
}
show();
frame('main-frame').addEventListener('load', main); frame('panel-frame').addEventListener('load', panel);
main(); panel(); applyTheme();
})();
