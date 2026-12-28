/* Document map: one continuous zoom canvas. WHAT (documents) -> WHERE (places) -> WHEN (timeline).
   Positions are fixed rectangles in world units (world = stage size at zoom 1), so nothing moves or rewraps while zooming. */
(() => {
const D = JSON.parse(document.getElementById('data').textContent), $ = s => document.querySelector(s);
const stage = $('#stage'), cv = $('#cv'), cx = cv.getContext('2d'), cardsEl = $('#cards');
const store = { get(k) { try { return localStorage.getItem('docmap.' + k); } catch { return null; } }, set(k, v) { try { localStorage.setItem('docmap.' + k, v); } catch {} } };
let L = store.get('lang') || D.lang || ((navigator.language || '').startsWith('ru') ? 'ru' : 'en'); // content language; the interface stays English
const T = o => o ? (o[L] || o.en || o.ru || '') : '';
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const doc = {}, place = {}, clus = {}, grp = {}, pgrp = {};
D.clusters.forEach(c => { clus[c.id] = c; c.docs = []; c.groups.forEach(g => { grp[g.id] = g; g.c = c; g.docs = []; }); });
D.docs.forEach(d => { doc[d.id] = d; d.grp = grp[d.g]; d.c = d.grp.c; d.grp.docs.push(d); d.c.docs.push(d); });
D.pgroups.forEach(g => { pgrp[g.id] = g; g.places = []; });
D.places.forEach(p => { place[p.id] = p; p.grp = pgrp[p.g]; p.grp.places.push(p); p.docs = D.docs.filter(d => d.pl.includes(p.id)); });
D.docs.forEach(d => d.hay = [d.n.ru, d.n.en, d.w.ru, d.w.en, T(d.grp.n), T(d.c.n), ...d.pl.map(p => place[p].n.ru + ' ' + place[p].n.en)].join(' ').toLowerCase());

let W = 0, H = 0, S = 1, dpr = 1, cam = { x: 0, y: 0, z: 1 }, V = {}, sel = null, hov = null, dirty = true, anim = null, own = !!D.own && store.get('own') !== '0';
const F = { country: '', access: '', q: '', year: null, legend: '' };
const ZMAX = 90, Y0 = 1500, Y1 = 2026;
const css = () => { const s = getComputedStyle(document.documentElement); for (const k of ['bg', 'paper', 'panel', 'ink', 'mute', 'line', 'hair', 'act', 'life', 'count', 'move', 'war', 'state', 'work', 'memory', 'place', 'ok', 'mid', 'wait', 'miss', 'na']) V[k] = s.getPropertyValue('--' + k).trim(); };
const ACC = { free: 'ok', paid: 'mid', ask: 'wait', kin: 'state', portal: 'memory', closed: 'miss', home: 'work' };
const OWN = { found: 'ok', nothing: 'mid', wait: 'wait', todo: 'miss', na: 'na' };
const OWNL = { found: 'Found', nothing: 'Searched, nothing yet', wait: 'Waiting for a reply', todo: 'Not tried yet', na: 'Not for this family or closed' };
const mark = d => own ? V[OWN[d.own ? d.own.s : 'na']] : V[ACC[d.acc]];

/* ---------- layout ---------- */
// Ordered treemap: try every split of the row into consecutive runs, both directions, keep the best shapes.
function pack(items, r, want) {
  const n = items.length, tot = items.reduce((a, i) => a + i.w, 0); let best = null;
  for (let dir = 0; dir < 2; dir++) for (let m = 0; m < 1 << (n - 1); m++) {
    const runs = [[]]; items.forEach((it, i) => { runs[runs.length - 1].push(it); if (i < n - 1 && m >> i & 1) runs.push([]); });
    let cost = 0, off = 0; const out = [];
    for (const run of runs) {
      const rw = run.reduce((a, i) => a + i.w, 0), th = rw / tot * (dir ? r.w : r.h); let o2 = 0;
      for (const it of run) { const len = it.w / rw * (dir ? r.h : r.w); const q = dir ? { x: r.x + off, y: r.y + o2, w: th, h: len } : { x: r.x + o2, y: r.y + off, w: len, h: th };
        out.push(q); cost += it.w * Math.abs(Math.log(q.w / q.h / want)) ** 1.6; o2 += len; }
      off += th;
    }
    if (!best || cost < best.cost) best = { cost, out };
  }
  return best.out;
}
function grid(list, r, lo, hi, gap) {
  const n = list.length; let b = null;
  for (let c = 1; c <= n; c++) { const rows = Math.ceil(n / c), cw = r.w / c, ch = r.h / rows; let w = cw - gap, h = ch - gap; if (w <= 0 || h <= 0) continue;
    if (w / h > hi) w = h * hi; if (w / h < lo) h = w / lo; if (!b || w * h > b.a) b = { a: w * h, c, w, h, cw: Math.min(cw, w * 1.18 + gap), ch: Math.min(ch, h * 1.18 + gap) }; }
  list.forEach((d, i) => { d.r = { x: r.x + (i % b.c) * b.cw, y: r.y + Math.floor(i / b.c) * b.ch, w: b.w, h: b.h }; });
}
const inset = (r, t, s) => ({ x: r.x + s, y: r.y + t, w: r.w - 2 * s, h: r.h - t - s });
let band = {}, axis = [], rowH = 1;
const yx = y => { y = Math.max(Y0, Math.min(Y1, y)); const i = Math.floor(y) - Y0, a = axis[i], b = axis[Math.min(i + 1, axis.length - 1)]; return band.when.x + (a + (b - a) * (y - Math.floor(y))) * band.when.w; };
const xy = x => { const f = (x - band.when.x) / band.when.w; let lo = 0, hi = axis.length - 1; while (lo < hi) { const m = lo + hi + 1 >> 1; if (axis[m] <= f) lo = m; else hi = m - 1; } return Y0 + lo; };
function layout() {
  const b = stage.getBoundingClientRect(), keep = W ? { x: (cam.x + W / 2 / cam.z) / W, y: (cam.y + H / 2 / cam.z) / H } : null;
  W = b.width; H = b.height; if (!W || !H) return; S = Math.max(.72, Math.min(1.7, Math.sqrt(W * H) / 800)); dpr = Math.min(2, devicePixelRatio || 1);
  cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
  const P = 7 * S, cap = 15 * S, a = H * .53, c = H * .74;
  band = { what: { x: P, y: P * .4, w: W - 2 * P, h: a - P * .4 }, where: { x: P, y: a + 3 * S, w: W - 2 * P, h: c - a - 3 * S }, when: { x: P, y: c + 3 * S, w: W - 2 * P, h: H - c - 3 * S - P * .5 } };
  let body = inset(band.what, cap, 0);
  pack(D.clusters.map(k => ({ w: k.docs.length + 3 })), body, 1.35).forEach((r, i) => {
    const k = D.clusters[i]; k.r = inset(r, 2 * S, 2 * S); const g = inset(k.r, 17 * S, 3 * S);
    pack(k.groups.map(q => ({ w: q.docs.length + .7 })), g, 1.5).forEach((q, j) => { const G = k.groups[j]; G.r = inset(q, 1 * S, 1.5 * S); grid(G.docs, inset(G.r, 12 * S, 1.5 * S), 1.28, 1.62, 2.4 * S); });
  });
  body = inset(band.where, cap, 0);
  pack(D.pgroups.map(k => ({ w: k.places.length + 1 })), body, 1.7).forEach((r, i) => { const g = D.pgroups[i]; g.r = inset(r, 1.5 * S, 1.5 * S); grid(g.places, inset(g.r, 13 * S, 2 * S), 1.28, 1.75, 2.2 * S); });
  // Time axis: a year is as wide as the number of document types alive in it.
  const w = []; for (let y = Y0; y <= Y1; y++) w.push(5 + D.docs.reduce((s, d) => s + (d.a <= y && d.b >= y ? 1 : 0) + (Math.abs(d.a - y) < 3 ? 1.2 : 0), 0));
  const tot = w.reduce((s, v) => s + v, 0); let acc = 0; axis = w.map(v => { const o = acc / tot; acc += v; return o; }); axis.push(1);
  const top = band.when.y + cap + 13 * S, hh = band.when.y + band.when.h - top, gap = 1.6 * S; rowH = (hh - gap * (D.clusters.length - 1)) / D.docs.length; let y = top;
  D.clusters.forEach(k => { k.t = { x: band.when.x, y, w: band.when.w, h: rowH * k.docs.length }; [...k.docs].sort((p, q) => p.a - q.a || p.b - q.b).forEach(d => { const x = yx(d.a), x2 = yx(d.b + 1); d.tr = { x, y, w: Math.max(x2 - x, 1.2), h: rowH }; y += rowH; }); y += gap; });
  D.docs.concat(D.places).forEach(d => { d.lines = null; });
  for (const el of Object.values(cards)) el.remove(); cards = {};
  if (keep) { cam.x = keep.x * W - W / 2 / cam.z; cam.y = keep.y * H - H / 2 / cam.z; } clamp(); dirty = true;
}

/* ---------- camera ---------- */
function clamp() { cam.z = Math.max(1, Math.min(ZMAX, cam.z)); const vw = W / cam.z, vh = H / cam.z; cam.x = Math.max(0, Math.min(W - vw, cam.x)); cam.y = Math.max(0, Math.min(H - vh, cam.y)); }
const X = x => (x - cam.x) * cam.z, Y = y => (y - cam.y) * cam.z;
function zoomAt(sx, sy, f) { anim = null; const wx = cam.x + sx / cam.z, wy = cam.y + sy / cam.z; cam.z = Math.max(1, Math.min(ZMAX, cam.z * f)); cam.x = wx - sx / cam.z; cam.y = wy - sy / cam.z; clamp(); dirty = true; }
function fly(r, pad = .06) {
  const z = Math.max(1, Math.min(ZMAX, Math.min(W * (1 - 2 * pad) / r.w, H * (1 - 2 * pad) / r.h))), to = { z, x: r.x + r.w / 2 - W / 2 / z, y: r.y + r.h / 2 - H / 2 / z };
  const old = { ...cam }; cam = { ...to }; clamp(); const end = { ...cam }; cam = old;
  if (matchMedia('(prefers-reduced-motion:reduce)').matches) { cam = end; dirty = true; return; }
  anim = { t: performance.now(), d: 620, a: old, b: end };
}
function step(now) {
  if (!anim) return; const k = Math.min(1, (now - anim.t) / anim.d), e = k < .5 ? 4 * k * k * k : 1 - (-2 * k + 2) ** 3 / 2, { a, b } = anim;
  // Zoom is interpolated geometrically; the centre follows the visible width so the flight looks even.
  const z = a.z * (b.z / a.z) ** e, m = Math.abs(b.z - a.z) < 1e-6 ? e : (1 / z - 1 / a.z) / (1 / b.z - 1 / a.z);
  const ax = a.x + W / 2 / a.z, ay = a.y + H / 2 / a.z, bx = b.x + W / 2 / b.z, by = b.y + H / 2 / b.z;
  cam.z = z; cam.x = ax + (bx - ax) * m - W / 2 / z; cam.y = ay + (by - ay) * m - H / 2 / z; if (k === 1) { cam = { ...b }; anim = null; } dirty = true;
}

/* ---------- filters ---------- */
function ok(d) {
  if (F.country && !d.cc.includes(F.country)) return false; if (F.access && d.acc !== F.access) return false; if (F.q && !F.q.split(/\s+/).every(w => d.hay.includes(w))) return false;
  if (F.year && !(d.a <= F.year && d.b >= F.year)) return false; if (F.legend && (own ? (d.own || {}).s : d.acc) !== F.legend) return false; return true;
}
let lit = new Set(), litP = new Set(), any = false;
function refilter() { any = !!(F.country || F.access || F.q || F.year || F.legend); lit = new Set(D.docs.filter(ok)); litP = new Set(); lit.forEach(d => d.pl.forEach(p => litP.add(place[p]))); dirty = true; foot(); }

/* ---------- drawing ---------- */
const SERIF = '"PT Serif",Georgia,serif', SANS = '-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif';
const vis = r => { const x = X(r.x), y = Y(r.y), w = r.w * cam.z, h = r.h * cam.z; return x < W && y < H && x + w > 0 && y + h > 0 ? { x, y, w, h } : null; };
const rr = (x, y, w, h, r) => { cx.beginPath(); cx.roundRect(x, y, w, h, Math.min(r, w / 2, h / 2)); };
const alpha = (c, a) => { cx.globalAlpha = a; cx.fillStyle = c; };
function fit(s, w) { if (cx.measureText(s).width <= w) return s; let lo = 0, hi = s.length; while (lo < hi) { const m = lo + hi + 1 >> 1; if (cx.measureText(s.slice(0, m) + '…').width <= w) lo = m; else hi = m - 1; } return lo > 2 ? s.slice(0, lo).trimEnd() + '…' : ''; }
function wrap(s, w, max) { const out = []; let l = ''; for (const t of s.split(' ')) { const n = l ? l + ' ' + t : t; if (cx.measureText(n).width <= w || !l) l = n; else { out.push(l); l = t; } } out.push(l); if (out.length > max) { out.length = max; out[max - 1] = fit(out[max - 1] + ' …', w) || out[max - 1]; } return out.map(q => cx.measureText(q).width > w ? fit(q, w) || q : q); }
// A heading keeps a readable size: it grows with the zoom up to a limit and stays inside the visible part of its box.
function heading(text, r, hdr, size, max, color, weight, extra) {
  const v = vis(r); if (!v) return; const f = Math.min(size * cam.z, max); if (f < 7.4) return; const h = hdr * cam.z, x = Math.max(v.x + 3 * S, 8), room = Math.min(v.x + v.w, W) - x - 4; if (room < 24) return;
  const y = v.y + Math.min(h, Math.max(f * 1.25, h * .86)); if (v.y + h < 0) return; cx.font = `${weight} ${f}px ${SERIF}`; cx.fillStyle = color; cx.textBaseline = 'alphabetic';
  const t = fit(text, room); cx.fillText(t, x, y - f * .12);
  if (extra != null && t === text) { const w = cx.measureText(t).width; cx.font = `${Math.max(8, f * .72)}px ${SANS}`; const e = ' ' + extra; if (w + cx.measureText(e).width < room) { cx.fillStyle = V.mute; cx.fillText(e, x + w, y - f * .12); } }
}
function sheet(v, d, col) { // drawn page for a document without a sample picture
  cx.fillStyle = V.panel; cx.fillRect(v.x, v.y, v.w, v.h); const n = 5, m = v.w * .16; cx.globalAlpha *= .5; cx.fillStyle = col; const lh = v.h / (n + 3);
  cx.fillRect(v.x + m, v.y + lh * 1.3, v.w * .36, Math.max(.8, lh * .34)); cx.fillStyle = V.mute; for (let i = 1; i < n; i++) cx.fillRect(v.x + m, v.y + lh * (1.6 + i), (v.w - 2 * m) * (i % 2 ? 1 : .74), Math.max(.6, lh * .15)); cx.globalAlpha *= 2;
}
function pic(d, x, y, w, h) { const i = d.img; if (!i || !i.complete || !i.naturalWidth) return false; const s = Math.max(w / i.naturalWidth, h / i.naturalHeight), sw = w / s, sh = h / s; cx.drawImage(i, (i.naturalWidth - sw) / 2, (i.naturalHeight - sh) * .2, sw, sh, x, y, w, h); return true; }
function tileText(o, v, design, size, top, max, color) { // text laid out once in tile units, then scaled
  const k = v.w / design, f = size * k; if (f < 6.6) return; if (!o.lines || o.linesL !== L) { cx.font = `600 ${size}px ${SANS}`; o.lines = wrap(T(o.n), design - 14, max); o.linesL = L; }
  cx.font = `600 ${f}px ${SANS}`; cx.fillStyle = color; cx.textBaseline = 'top'; o.lines.forEach((l, i) => cx.fillText(l, v.x + 7 * k, v.y + top * v.h + (i * size * 1.16) * k));
}
function drawDoc(d, on) {
  const v = vis(d.r); if (!v) return; const col = V[d.c.id], a = on ? 1 : .13; cx.globalAlpha = a; const rad = Math.min(8, v.w * .05);
  cx.save(); rr(v.x, v.y, v.w, v.h, rad); cx.fillStyle = V.paper; cx.fill(); cx.clip(); const ph = v.h * (v.w > 62 ? .62 : 1);
  if (!pic(d, v.x, v.y, v.w, ph)) sheet({ x: v.x, y: v.y, w: v.w, h: ph }, d, col); cx.globalAlpha = a;
  if (v.w > 62) { cx.fillStyle = V.paper; cx.fillRect(v.x, v.y + ph, v.w, v.h - ph); tileText(d, v, 150, 13.2, .655, 3, V.ink); }
  cx.fillStyle = col; cx.fillRect(v.x, v.y + ph - Math.max(1.4, v.h * .025), v.w, Math.max(1.4, v.h * .025)); cx.restore();
  cx.globalAlpha = a; rr(v.x, v.y, v.w, v.h, rad); const hot = (d === sel || d === hov) && v.w < 320; cx.lineWidth = hot ? 2.6 : 1; cx.strokeStyle = hot ? V.ink : V.line; cx.stroke();
  const q = Math.max(2.6, Math.min(9, v.w * .075)); cx.beginPath(); cx.arc(v.x + v.w - q * 1.5, v.y + q * 1.5, q, 0, 7); cx.fillStyle = mark(d); cx.fill(); cx.lineWidth = Math.max(1, q * .3); cx.strokeStyle = V.paper; cx.stroke(); cx.globalAlpha = 1;
}
function drawPlace(p, on) {
  const v = vis(p.r); if (!v) return; cx.globalAlpha = on ? 1 : .15; rr(v.x, v.y, v.w, v.h, Math.min(8, v.w * .06)); cx.fillStyle = V.paper; cx.fill(); const hot = (p === sel || p === hov) && v.w < 320; cx.lineWidth = hot ? 2.6 : 1; cx.strokeStyle = hot ? V.ink : V.line; cx.stroke();
  // stripes: which clusters this place serves
  const n = p.docs.length; let x = v.x + v.w * .06; const w = v.w * .88, y = v.y + v.h * .8, h = Math.max(1.6, v.h * .1); D.clusters.forEach(k => { const c = p.docs.filter(d => d.c === k).length; if (c) { cx.fillStyle = V[k.id]; cx.fillRect(x, y, w * c / n, h); x += w * c / n; } });
  if (v.w > 66) { const k = v.w / 120; tileText(p, v, 120, 12.6, .1, 4, V.ink); cx.font = `${9.5 * k}px ${SANS}`; cx.fillStyle = V.mute; cx.textBaseline = 'alphabetic'; if (k * 9.5 > 6.5) cx.fillText(n + ' types', v.x + 7 * k, v.y + v.h * .76); }
  else { const f = Math.min(v.h * .46, v.w * .42); cx.font = `600 ${f}px ${SERIF}`; cx.fillStyle = V.ink; cx.textAlign = 'center'; cx.textBaseline = 'middle'; cx.fillText(n, v.x + v.w / 2, v.y + v.h * .42); cx.textAlign = 'left'; }
  cx.globalAlpha = 1;
}
function drawTime() {
  const v = vis(band.when); if (!v) return; const z = cam.z, top = Y(band.when.y + 15 * S), ax = Math.max(top, 0), axh = Math.min(18, 13 * S * Math.max(1, Math.min(z, 1.35)));
  D.clusters.forEach(k => { const q = vis(k.t); if (!q) return; cx.globalAlpha = .07; cx.fillStyle = V[k.id]; cx.fillRect(q.x, q.y, q.w, q.h); cx.globalAlpha = 1; });
  // year lines
  const steps = [100, 50, 25, 10, 5, 1]; let last = -99; const ticks = [];
  for (let c = 0; c < steps.length; c++) for (let y = Y0; y <= Y1; y += steps[c]) { if (ticks.some(t => t.y === y)) continue; const x = X(yx(y)); if (x < -40 || x > W + 40) continue; const nb = Math.min(Math.abs(X(yx(y + steps[c])) - x) || 99, Math.abs(x - X(yx(y - steps[c]))) || 99); if (nb > 33 && ticks.every(t => Math.abs(t.x - x) > 33)) ticks.push({ y, x }); }
  cx.strokeStyle = V.line; cx.lineWidth = 1; const bot = Math.min(H, Y(band.when.y + band.when.h)); ticks.forEach(t => { cx.globalAlpha = .55; cx.beginPath(); cx.moveTo(t.x, ax + axh); cx.lineTo(t.x, bot); cx.stroke(); }); cx.globalAlpha = 1;
  const h = rowH * z;
  D.docs.forEach(d => {
    const q = vis(d.tr); if (!q) return; const on = lit.has(d) && (!focus || focus.has(d)); cx.globalAlpha = on ? (h < 3 ? .8 : .88) : .1; cx.fillStyle = V[d.c.id]; const g = h > 4 ? h * .14 : h * .12;
    const x1 = Math.max(q.x, -4), x2 = Math.min(q.x + q.w, W + 4); if (h > 6) { rr(x1, q.y + g, x2 - x1, h - 2 * g, 4); cx.fill(); } else cx.fillRect(x1, q.y + g, x2 - x1, Math.max(.7, h - 2 * g));
    if (d === sel || d === hov) { cx.globalAlpha = 1; cx.lineWidth = 2; cx.strokeStyle = V.ink; cx.strokeRect(x1, q.y - 1, x2 - x1, Math.max(3, h) + 1); }
    if (h > 11) { const f = Math.min(15, h * .58), x = Math.max(q.x + 6, 6), s = T(d.n) + '  ' + d.a + (d.a === d.b ? '' : '-' + (d.b >= 2026 ? '' : d.b)); cx.font = `600 ${f}px ${SANS}`; cx.textBaseline = 'middle'; const room = x2 - x - 6, w = cx.measureText(s).width;
      cx.globalAlpha = on ? 1 : .25; if (w <= room) { cx.fillStyle = V.paper; cx.fillText(s, x, q.y + h / 2 + .5); } else if (q.x + q.w < W) { cx.fillStyle = V.ink; if (X(d.tr.x) + q.w + w + 10 < W) cx.fillText(s, q.x + q.w + 5, q.y + h / 2 + .5); else if (q.x - w - 6 > 0) cx.fillText(s, q.x - w - 5, q.y + h / 2 + .5); } }
    cx.globalAlpha = 1;
  });
  D.clusters.forEach(k => { const q = vis(k.t); if (!q || q.h < 11 || h > 11) return; const f = Math.min(14, q.h * .62); cx.font = `600 ${f}px ${SERIF}`; cx.textBaseline = 'middle'; const s = T(k.n), x = Math.max(q.x, 0) + 5, y = q.y + q.h / 2; cx.lineWidth = 3.5; cx.strokeStyle = V.bg; cx.lineJoin = 'round'; cx.strokeText(s, x, y); cx.fillStyle = V[k.id]; cx.fillText(s, x, y); });
  // events
  let used = -99; D.events.filter(e => { e.x = X(yx(e.y)); return e.x > -10 && e.x < W + 10; }).forEach(e => { cx.globalAlpha = z > 1.8 ? .7 : .22; cx.setLineDash([3, 3]); cx.strokeStyle = V.ink; cx.lineWidth = 1; cx.beginPath(); cx.moveTo(e.x, ax + axh); cx.lineTo(e.x, bot); cx.stroke(); cx.setLineDash([]); cx.globalAlpha = 1; });
  cx.fillStyle = V.bg; cx.globalAlpha = .93; cx.fillRect(Math.max(0, v.x), ax, Math.min(W, v.w), axh); cx.globalAlpha = 1; cx.font = `600 ${Math.max(9.5, axh * .66)}px ${SANS}`; cx.textBaseline = 'middle'; cx.fillStyle = V.ink; cx.textAlign = 'center'; ticks.forEach(t => cx.fillText(t.y, Math.max(14, Math.min(W - 14, t.x)), ax + axh / 2)); cx.textAlign = 'left';
  if (z > 1.8) { const f = 11; cx.font = `italic ${f}px ${SERIF}`; D.events.forEach(e => { if (e.x < 0 || e.x > W || e.x < used + 12) return; const s = e.y + ' ' + T(e); const w = cx.measureText(s).width; const x = Math.min(e.x + 4, W - w - 4); if (x < used) return; cx.fillStyle = V.bg; cx.globalAlpha = .85; cx.fillRect(x - 2, ax + axh + 1, w + 4, f + 4); cx.globalAlpha = 1; cx.fillStyle = V.ink; cx.fillText(s, x, ax + axh + 3 + f / 2); used = x + w + 8; }); }
  if (F.year) { const x = X(yx(F.year + .5)); cx.fillStyle = V.act; cx.fillRect(x - 1, ax, 2, bot - ax); cx.font = `700 11px ${SANS}`; const w = cx.measureText(F.year).width + 10; rr(Math.min(W - w, Math.max(0, x - w / 2)), ax, w, axh, 5); cx.fill(); cx.fillStyle = V.bg; cx.fillText(F.year, Math.min(W - w, Math.max(0, x - w / 2)) + 5, ax + axh / 2 + .5); }
}
function curve(x1, y1, x2, y2, col, w) { const m = (y1 + y2) / 2; cx.beginPath(); cx.moveTo(x1, y1); cx.bezierCurveTo(x1, m, x2, m, x2, y2); cx.lineWidth = w + 2.4; cx.strokeStyle = V.bg; cx.globalAlpha = .5; cx.stroke(); cx.lineWidth = w; cx.strokeStyle = col; cx.globalAlpha = .95; cx.stroke(); cx.globalAlpha = 1; }
let focus = null, focusP = null;
function links(o) {
  if (!o || o.r.w * cam.z > W * .5) return; const dn = r => [X(r.x + r.w / 2), Y(r.y + r.h)], up = r => [X(r.x + r.w / 2), Y(r.y)];
  if (o.c) { const [x, y] = dn(o.r); o.pl.forEach(p => { const [a, b] = up(place[p].r); curve(x, y, a, b, V[o.c.id], 1.8); }); curve(x, y, X(o.tr.x + o.tr.w / 2), Y(o.tr.y), V[o.c.id], 1.2); }
  else { const [a, b] = up(o.r); o.docs.forEach(d => { if (!lit.has(d)) return; const [x, y] = dn(d.r); curve(x, y, a, b, V[d.c.id], 1.1); }); }
}
function draw() {
  cx.setTransform(dpr, 0, 0, dpr, 0, 0); cx.globalAlpha = 1; cx.fillStyle = V.bg; cx.fillRect(0, 0, W, H); const o = hov || sel;
  focus = o ? new Set(o.c ? [o] : o.docs) : null; focusP = o ? new Set(o.c ? o.pl.map(p => place[p]) : [o]) : null; if (o && o.r.w * cam.z > W * .3) focus = focusP = null;
  D.clusters.forEach(k => { const v = vis(k.r); if (!v) return; rr(v.x, v.y, v.w, v.h, Math.min(16, 6 * S * Math.sqrt(cam.z))); alpha(V[k.id], .1); cx.fill(); cx.globalAlpha = .6; cx.strokeStyle = V[k.id]; cx.lineWidth = 1.2; cx.stroke(); cx.globalAlpha = 1;
    k.groups.forEach(g => { const q = vis(g.r); if (!q) return; rr(q.x, q.y, q.w, q.h, Math.min(12, 4 * S * Math.sqrt(cam.z))); alpha(V.panel, .62); cx.fill(); cx.globalAlpha = 1; }); });
  D.docs.forEach(d => drawDoc(d, lit.has(d) && (!focus || focus.has(d))));
  D.clusters.forEach(k => { heading(T(k.n), k.r, 17 * S, 13.2 * S, 30, V[k.id], 700, k.docs.length); k.groups.forEach(g => heading(T(g.n), g.r, 12 * S, 9.4 * S, 22, V.ink, 600)); });
  D.pgroups.forEach(g => { const v = vis(g.r); if (!v) return; rr(v.x, v.y, v.w, v.h, Math.min(14, 5 * S * Math.sqrt(cam.z))); alpha(V.place, .13); cx.fill(); cx.globalAlpha = 1; g.places.forEach(p => drawPlace(p, (!any || litP.has(p)) && (!focusP || focusP.has(p)))); heading(T(g.n), g.r, 13 * S, 9.8 * S, 24, V.ink, 600); });
  drawTime(); [['what', 'What was written down', D.docs.length + ' document types'], ['where', 'Where it is kept', D.places.length + ' kinds of places'], ['when', 'When it existed', 'a year is as wide as the number of types alive in it - click a year']].forEach(([k, a, b]) => { const r = { ...band[k], h: 15 * S }; heading(a, r, 15 * S, 11.6 * S, 20, V.ink, 700, ' ' + b); });
  links(o); syncCards();
}

/* ---------- cards ---------- */
let cards = {};
const yr = d => d.a === d.b ? d.a : d.a + ' - ' + (d.b >= 2026 ? 'today' : d.b);
function cardHtml(o) {
  if (!o.c) return `<div class="txt"><div class="up">${esc(T(o.grp.n))}</div><h2>${esc(T(o.n))}<span>${esc(L === 'ru' ? o.n.en : o.n.ru)}</span></h2><p>${esc(T(o.w))}</p><p class="tip"><b>How to ask:</b> ${esc(T(o.t))}</p>${o.links.length ? `<div class="links">${o.links.map(l => `<a href="${esc(l[1])}" target="_blank" rel="noopener">${esc(l[0])} ↗</a>`).join('')}</div>` : ''}<div class="lab">Documents kept here: ${o.docs.length}</div><div class="chips">${o.docs.map(d => `<button data-go="d:${d.id}"><i style="display:inline-block;width:6px;height:6px;border-radius:50%;background:var(--${d.c.id});margin-right:4px"></i>${esc(T(d.n))}</button>`).join('')}</div></div>`;
  const pic = o.im ? `<img alt="" src="${o.im.src}"><small>Sample: <a href="${esc(o.im.page)}" target="_blank" rel="noopener">${esc(o.im.by || 'Wikimedia Commons')}, ${esc(o.im.lic)}</a></small>` : `<div class="none"><i></i><i></i><i></i><i></i><i></i><i></i><i></i><span>No free sample yet</span></div>`;
  const s = o.own;
  return `<div class="pic">${pic}</div><div class="txt"><div class="up">${esc(T(o.c.n))} · ${esc(T(o.grp.n))}</div><h2>${esc(T(o.n))}<span>${esc(L === 'ru' ? o.n.en : o.n.ru)}</span></h2><div class="meta"><b>${yr(o)}</b><span class="tag a-${o.acc}">${esc(D.access[o.acc])}</span>${o.ph ? '<span class="tag">may carry a photo</span>' : ''}<span>${o.cc.map(c => D.countries[c]).join(', ')}</span></div><p>${esc(T(o.w))}</p><p class="tip"><b>Tip:</b> ${esc(T(o.t))}</p><div class="lab">Where it is kept</div><div class="chips">${o.pl.map(p => `<button data-go="p:${p}">${esc(T(place[p].n))}</button>`).join('')}</div>${own && s ? `<div class="our" style="--s:var(--${OWN[s.s]})"><b>${OWNL[s.s]}.</b> ${esc(T(s.t))}</div>` : ''}</div>`;
}
function syncCards() {
  const want = []; for (const o of D.docs.concat(D.places)) { const w = o.r.w * cam.z; if (w < 262) continue; const v = vis(o.r); if (v) want.push([o, v]); }
  want.sort((a, b) => Math.hypot(a[1].x + a[1].w / 2 - W / 2, a[1].y + a[1].h / 2 - H / 2) - Math.hypot(b[1].x + b[1].w / 2 - W / 2, b[1].y + b[1].h / 2 - H / 2)); want.length = Math.min(want.length, 12); const keep = {};
  for (const [o, v] of want) {
    const id = (o.c ? 'd:' : 'p:') + o.id; let el = cards[id]; const k = v.w / 640;
    if (!el) { el = document.createElement('article'); el.className = 'card' + (o.c ? '' : ' place'); el.style.setProperty('--c', `var(--${o.c ? o.c.id : 'place'})`); el.style.width = '640px'; el.style.height = 640 * o.r.h / o.r.w + 'px'; el.innerHTML = cardHtml(o); cardsEl.append(el); fitCard(el); cards[id] = el; }
    el.style.transform = `translate(${v.x}px,${v.y}px) scale(${k})`; el.style.opacity = Math.min(1, (v.w - 262) / 70) * (lit.has(o) || !o.c || !any ? 1 : .25); el.classList.toggle('live', v.w > 400); keep[id] = 1;
  }
  for (const id in cards) if (!keep[id]) { cards[id].remove(); delete cards[id]; }
}
function fitCard(el) { const t = el.querySelector('.txt'), over = () => t.scrollHeight > t.clientHeight + 1; if (over()) el.classList.add('tight'); if (over()) el.classList.add('tighter'); if (over() && el.classList.contains('place')) { const c = t.querySelector('.chips'), n = c.children.length; let more; while (over() && c.children.length > 4) { (more || c.lastElementChild).remove(); if (more) c.lastElementChild.remove(); more = document.createElement('span'); more.className = 'lab'; more.textContent = `+${n - c.children.length} more - zoom out to see them lit`; c.append(more); } } el.dataset.over = over() ? 1 : 0; }

/* ---------- interaction ---------- */
const at = (r, x, y) => r && x >= r.x && x <= r.x + r.w && y >= r.y && y <= r.y + r.h;
function pick(sx, sy) {
  const x = cam.x + sx / cam.z, y = cam.y + sy / cam.z; const d = D.docs.find(d => at(d.r, x, y)) || D.places.find(p => at(p.r, x, y)); if (d) return { o: d };
  if (at(band.when, x, y)) { const t = D.docs.find(d => at(d.tr, x, y)); const inAxis = y < D.clusters[0].t.y || sy < 19; return { year: xy(x), bar: inAxis ? null : t, axis: inAxis }; }
  for (const k of D.clusters) if (at(k.r, x, y)) { const g = k.groups.find(g => at(g.r, x, y)); return { box: g || k }; }
  const g = D.pgroups.find(g => at(g.r, x, y)); return g ? { box: g } : {};
}
function open(o) { sel = o; hov = null; fly(o.r, .05); foot(); }
function up() { if (sel && sel.r.w * cam.z > W * .5) { fly((sel.grp).r, .03); return; } const c = { x: cam.x + W / 2 / cam.z, y: cam.y + H / 2 / cam.z }; const k = D.clusters.find(k => at(k.r, c.x, c.y)); if (k && k.r.w * cam.z > W * 1.25 && k.r.h * cam.z > H * .5) fly(k.r, .02); else { if (cam.z < 1.02) { sel = null; F.year = null; refilter(); } fly({ x: 0, y: 0, w: W, h: H }, 0); } foot(); }
function click(sx, sy) {
  const p = pick(sx, sy); if (p.o) { if (sel === p.o && p.o.r.w * cam.z > W * .6) return; return open(p.o); }
  if (p.bar) { if (sel === p.bar) return open(p.bar); sel = p.bar; } else if (p.axis) { F.year = F.year === p.year ? null : p.year; refilter(); } else if (p.box) { fly(p.box.r, .02); sel = null; } else sel = null; dirty = true; foot();
}
const pts = new Map(); let down = null, pinch = null;
const pos = e => { const b = stage.getBoundingClientRect(); return { x: e.clientX - b.left, y: e.clientY - b.top }; };
stage.addEventListener('pointerdown', e => { if (e.target.closest('#next,#tools')) return; const p = pos(e); pts.set(e.pointerId, p); anim = null; if (pts.size === 1) down = { ...p, cx: cam.x, cy: cam.y, moved: false, ui: e.target.closest('a,button') }; else { const [a, b] = [...pts.values()]; pinch = { d: Math.hypot(a.x - b.x, a.y - b.y), x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 }; if (down) down.moved = true; } });
stage.addEventListener('pointermove', e => {
  const p = pos(e);
  if (!pts.has(e.pointerId)) { if (e.pointerType === 'mouse' && !e.target.closest('#next,#tools')) { const q = pick(p.x, p.y), h = q.o || q.bar || null; stage.classList.toggle('hit', !!(h || q.axis || q.box)); if (h !== hov) { hov = h; dirty = true; foot(); } } return; }
  pts.set(e.pointerId, p);
  if (pts.size >= 2 && pinch) { const [a, b] = [...pts.values()], d = Math.hypot(a.x - b.x, a.y - b.y), m = { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 }; cam.x -= (m.x - pinch.x) / cam.z; cam.y -= (m.y - pinch.y) / cam.z; zoomAt(m.x, m.y, d / pinch.d); pinch = { d, ...m }; return; }
  if (!down) return; if (!down.moved && Math.hypot(p.x - down.x, p.y - down.y) > 5) { down.moved = true; try { stage.setPointerCapture(e.pointerId); } catch {} stage.classList.add('drag'); }
  if (down.moved) { cam.x = down.cx - (p.x - down.x) / cam.z; cam.y = down.cy - (p.y - down.y) / cam.z; clamp(); dirty = true; }
});
const end = e => { if (!pts.has(e.pointerId)) return; pts.delete(e.pointerId); stage.classList.remove('drag'); if (pts.size === 1) { const p = [...pts.values()][0]; down = { ...p, cx: cam.x, cy: cam.y, moved: true }; pinch = null; return; } if (down && !down.moved && !down.ui && e.type === 'pointerup') click(down.x, down.y); if (!pts.size) { down = null; pinch = null; } };
stage.addEventListener('pointerup', end); stage.addEventListener('pointercancel', end); stage.addEventListener('pointerleave', () => { if (hov) { hov = null; dirty = true; foot(); } });
stage.addEventListener('wheel', e => { if (e.target.closest('#next')) return; e.preventDefault(); const p = pos(e), dy = e.deltaY * (e.deltaMode === 1 ? 16 : 1); zoomAt(p.x, p.y, Math.exp(-Math.max(-120, Math.min(120, dy)) * (e.ctrlKey ? .011 : .0024))); foot(); }, { passive: false });
for (const g of ['gesturestart', 'gesturechange', 'gestureend']) addEventListener(g, e => e.preventDefault(), { passive: false });
cardsEl.addEventListener('click', e => { const b = e.target.closest('[data-go]'); if (b && !(down && down.moved)) go(b.dataset.go); });
function go(s) { const [k, id] = s.split(':'), o = k === 'p' ? place[id] : doc[id]; if (o) open(o); }
addEventListener('keydown', e => { if (/INPUT|SELECT/.test(e.target.tagName)) { if (e.key === 'Escape') { e.target.blur(); } return; } const s = 60 / cam.z; if (e.key === 'Escape') up(); else if (e.key === '+' || e.key === '=') zoomAt(W / 2, H / 2, 1.4); else if (e.key === '-') zoomAt(W / 2, H / 2, 1 / 1.4); else if (e.key === '0') fly({ x: 0, y: 0, w: W, h: H }, 0); else if (e.key.startsWith('Arrow')) { cam.x += e.key === 'ArrowRight' ? s : e.key === 'ArrowLeft' ? -s : 0; cam.y += e.key === 'ArrowDown' ? s : e.key === 'ArrowUp' ? -s : 0; clamp(); dirty = true; } else return; e.preventDefault(); });

/* ---------- bars ---------- */
function foot() {
  const o = hov || sel, t = $('#trail'); if (o) t.textContent = o.c ? `${T(o.c.n)} › ${T(o.grp.n)} › ${T(o.n)}  (${yr(o)}, ${D.access[o.acc].toLowerCase()})` : `${T(o.grp.n)} › ${T(o.n)}: ${o.docs.length} document types`;
  else if (any) t.textContent = `${lit.size} of ${D.docs.length} types match` + (F.year ? `, in use in ${F.year} - click the year again to clear` : ''); else t.textContent = 'Zoom with the wheel or two fingers. Click a document to open it.';
}
function legend() {
  const src = own ? Object.keys(OWN).map(k => [k, OWNL[k], OWN[k]]) : Object.keys(ACC).map(k => [k, D.access[k], ACC[k]]);
  $('#legend').innerHTML = src.map(([k, n, c]) => { const m = D.docs.filter(d => own ? (d.own || { s: 'na' }).s === k : d.acc === k).length; return m ? `<button data-k="${k}" aria-pressed="${F.legend === k}"><i style="background:var(--${c})"></i>${esc(n)} ${m}</button>` : ''; }).join('');
}
$('#legend').addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; F.legend = F.legend === b.dataset.k ? '' : b.dataset.k; legend(); refilter(); });
const opt = (el, first, map, count) => { el.innerHTML = `<option value="">${first}</option>` + Object.entries(map).map(([k, n]) => `<option value="${k}">${esc(n)} (${count(k)})</option>`).join(''); };
opt($('#country'), 'All countries', D.countries, k => D.docs.filter(d => d.cc.includes(k)).length); opt($('#access'), 'Any access', D.access, k => D.docs.filter(d => d.acc === k).length);
for (const id of ['country', 'access']) $('#' + id).addEventListener('change', e => { F[id] = e.target.value; e.target.classList.toggle('on', !!F[id]); refilter(); });
$('#q').addEventListener('input', e => { F.q = e.target.value.trim().toLowerCase(); e.target.classList.toggle('on', !!F.q); refilter(); });
$('#q').addEventListener('keydown', e => { if (e.key === 'Enter' && lit.size) { const q = F.q, b = [...lit].sort((a, b) => (T(b.n).toLowerCase().includes(q) - T(a.n).toLowerCase().includes(q)))[0]; open(b); e.target.blur(); } });
const langB = $('#lang'); const setLang = () => { langB.textContent = L === 'ru' ? 'EN' : 'RU'; langB.title = 'Language of the content'; for (const el of Object.values(cards)) el.remove(); cards = {}; dirty = true; foot(); nextList(); };
langB.onclick = () => { L = L === 'ru' ? 'en' : 'ru'; store.set('lang', L); setLang(); };
const ownB = $('#own'); if (D.own) { ownB.hidden = false; const s = () => ownB.setAttribute('aria-pressed', own); s(); ownB.onclick = () => { own = !own; store.set('own', own ? 1 : 0); F.legend = ''; s(); legend(); refilter(); setLang(); }; }
const nx = $('#next'), nxB = $('#nextb'); function nextList() { if (!D.next) return; nx.innerHTML = `<button class="x" aria-label="Close">×</button><h2>Next to try</h2><p>Document types we have not used yet, most promising first.</p><ol>` + D.next.map(n => { const d = doc[n.d]; return `<li><button data-go="d:${n.d}">${d.im ? `<img alt="" src="${d.im.src}">` : '<s></s>'}<b>${esc(T(d.n))}</b><span>${esc(T(n.t))}</span></button></li>`; }).join('') + '</ol>'; }
if (D.next) { nxB.hidden = false; nxB.onclick = () => { nx.hidden = !nx.hidden; nxB.setAttribute('aria-pressed', !nx.hidden); }; nx.addEventListener('click', e => { if (e.target.closest('.x')) return nxB.onclick(); const b = e.target.closest('[data-go]'); if (b) { nxB.onclick(); go(b.dataset.go); } }); }
$('#zin').onclick = () => zoomAt(W / 2, H / 2, 1.6); $('#zout').onclick = () => zoomAt(W / 2, H / 2, 1 / 1.6); $('#zall').onclick = () => { sel = null; fly({ x: 0, y: 0, w: W, h: H }, 0); foot(); };
D.docs.forEach(d => { if (d.im) { d.img = new Image(); d.img.onload = () => { dirty = true; }; d.img.src = d.im.src; } });
matchMedia('(prefers-color-scheme:dark)').addEventListener('change', () => { css(); dirty = true; });
css(); new ResizeObserver(layout).observe(stage); layout(); legend(); setLang(); refilter();
const hash = () => { const m = location.hash.slice(1); if (/^[dp]:/.test(m)) go(m); }; addEventListener('hashchange', hash); hash();
(function loop(t) { step(t); if (dirty) { dirty = false; draw(); } requestAnimationFrame(loop); })(performance.now());
window.docmap = { go, up, get cam() { return cam; }, set cam(c) { cam = c; clamp(); dirty = true; }, D, doc, place, cardHtml, fitCard, size: () => ({ W, H }), get busy() { return !!anim; } };
})();
