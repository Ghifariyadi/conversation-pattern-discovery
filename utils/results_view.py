"""Filterable results table for the analysis notebook.

    from utils.results_view import show_results
    show_results(results)

Everything runs inside the cell output. No widgets, no server, no network.
"""

import json
import uuid

from IPython.display import HTML, display

from utils.progress_ui import _FONTS

COLUMNS = ["participant_id", "survey_text", "topic", "opinion", "quote"]


def show_results(results, height=560):
    """Display categorized results. Select a topic to read a review about it, then open its subtopics and their reviews."""
    missing = [c for c in COLUMNS if c not in results.columns]
    if missing:
        raise ValueError(f"results is missing these columns: {', '.join(missing)}")
    columns = COLUMNS + (["sentiment"] if "sentiment" in results.columns else [])  # adds the All / Negative / Positive switch
    rows = results[columns].astype(object).where(results[columns].notna(), "").astype(str).values.tolist()
    display(HTML(_page(rows, height)))


def _page(rows, height):
    key = "rv_" + uuid.uuid4().hex[:10]
    fonts = {k: _FONTS[k] for k in ("sans400", "sans500")}
    data = json.dumps({"key": key, "rows": rows, "fonts": fonts}).replace("<", "\\u003c")
    css = _CSS.replace("HEIGHT", f"{int(height)}px")
    return f'<div id="{key}"></div><script>(() => {{ const D = {data}; const CSS = {json.dumps(css)};\n{_JS}\n}})();</script>'


_CSS = """
:host{display:block}
*{box-sizing:border-box}
.shell{--bg:#070908;--ink:#f1f3ef;--mut:#a1a7a2;--dim:#858c86;--line:rgba(241,243,239,.08);--accent:#3ddc97;--ease:cubic-bezier(.22,1,.36,1);
  position:relative;height:HEIGHT;border-radius:8px;overflow:hidden;
  background:var(--bg);color:var(--ink);font:400 14px/20px "CPD Sans",-apple-system,"Segoe UI",sans-serif;word-spacing:.05em;text-align:left;
  -webkit-font-smoothing:antialiased;color-scheme:dark}
.rv,.ov{position:absolute;inset:0;display:grid;transition:opacity .35s,transform .55s var(--ease),visibility .35s}
.rv{grid-template:auto minmax(0,1fr)/300px minmax(0,1fr)}
.shell:not(.deep) .rv{opacity:0;visibility:hidden;transform:translateX(28px)}
.shell.deep .ov{opacity:0;visibility:hidden;transform:translateX(-28px)}
.ov{grid-template:auto minmax(0,1fr)/minmax(0,1.24fr) minmax(0,1fr);gap:20px 36px;padding:32px 40px 20px}
.ov h2{margin:0;font-weight:500;font-size:22px;line-height:30px}
.rank,.lead{min-width:0;overflow:auto}
/* Column headings stay small and quiet; the rows are larger and brighter */
.cap,.s.hd{box-shadow:0 -3px 0 var(--bg)}
.cap{margin:0;padding:0 12px 8px;font-weight:400;font-size:12.5px;line-height:18px;color:var(--dim);border-bottom:1px solid rgba(241,243,239,.13);background:var(--bg);position:sticky;top:0;z-index:1}
.rank .cap,.rank button{display:grid;grid-template-columns:minmax(0,1fr) 84px;gap:14px;width:100%}.rank .cap{grid-template-columns:minmax(0,1fr) auto;margin-bottom:6px}.rank .cap span+span,.rank b{text-align:right}
.rank button{padding:8px 12px;border-radius:8px;font-size:16.5px;line-height:24px;color:#cdd2ce;transition:background .25s,color .25s}
.rank b{font-weight:400;color:var(--mut)}.rank button:hover{background:rgba(241,243,239,.04)}
.rank button.on{background:rgba(241,243,239,.085);color:#fff}.rank button.on b{font-weight:500;color:var(--accent)}
/* The selected topic gets its own surface */
.lead{display:grid;align-content:start;padding:24px 26px;border-radius:14px;background:#101512}.lead>div{grid-area:1/1}
.lead h3{margin:0;font-weight:500;font-size:20px;line-height:27px;text-wrap:balance}.lead .of{margin:4px 0 20px;font-size:14.5px;line-height:21px;color:var(--mut)}
.lead .full{font-size:16.5px;line-height:27px;max-width:none}
.acts{display:flex;flex-wrap:wrap;align-items:center;gap:10px 18px;margin-top:22px}.acts button{color:var(--mut);transition:color .2s,background .2s}.acts button:hover{color:#fff}
.acts .go{height:34px;padding:0 15px;border-radius:17px;background:var(--ink);color:#0a0d0b;font-weight:500}.acts .go:hover{background:#fff;color:#0a0d0b}
.seg{position:relative;display:inline-flex;height:34px;padding:3px;border-radius:17px;background:rgba(241,243,239,.07);white-space:nowrap}
.seg button{position:relative;z-index:1;padding:0 13px;border-radius:14px;font-size:14px;line-height:28px;color:var(--mut);transition:color .25s}.seg button:hover,.seg button[aria-pressed=true]{color:#fff}
.seg em{margin-left:6px;color:var(--dim);font-variant-numeric:tabular-nums}.seg s{position:absolute;left:0;top:3px;height:28px;border-radius:14px;background:rgba(241,243,239,.14);transition:transform .45s var(--ease),width .45s var(--ease)}
.head{grid-column:1/-1;display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:10px 20px;min-height:34px}
.back{display:inline-flex;align-items:center;gap:8px;height:34px;padding:0 14px 0 10px;border-radius:17px;background:rgba(241,243,239,.07);font-size:14px;line-height:20px;color:var(--ink);white-space:nowrap;transition:background .2s}
.back:hover{background:rgba(241,243,239,.15)}.back svg{fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round;transition:transform .35s var(--ease)}.back:hover svg{transform:translateX(-3px)}
.side .cap{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:14px;margin:0 8px 6px;z-index:2}
.ov.narrow{grid-template:none/1fr;grid-auto-rows:max-content;overflow:auto}.ov.narrow{gap:20px;padding:24px 20px}.ov.narrow .lead,.ov.narrow .rank{overflow:visible}
button,input{font:inherit;color:inherit;word-spacing:inherit}
button{background:none;border:0;padding:0;text-align:left;cursor:pointer}
:focus-visible{outline:1px solid var(--accent);outline-offset:-1px;border-radius:4px}
.top{grid-column:1/-1;display:flex;gap:20px;align-items:center;padding:16px 20px 14px 8px}
.title{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
.clear{margin-left:auto;color:var(--accent);opacity:0;visibility:hidden;transform:translateX(6px);transition:opacity .25s,transform .35s var(--ease),visibility .25s;white-space:nowrap}
.clear.on{opacity:1;visibility:visible;transform:none}
input{flex:0 1 auto;min-width:90px;width:230px;height:34px;padding:0 11px;background:#0e110f;border:1px solid var(--line);border-radius:6px;transition:border-color .25s,width .45s var(--ease)}
input:focus{outline:0;border-color:rgba(61,220,151,.55);width:280px}input::placeholder{color:var(--dim)}
.side{position:relative;overflow:auto;padding:0 0 8px}
.pill{position:absolute;left:8px;right:8px;top:0;border-radius:8px;background:rgba(241,243,239,.085);pointer-events:none}
.t{position:relative}
.t>button{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 14px;width:100%;padding:9px 20px 10px;color:#cdd2ce;transition:color .25s}
.t>button:hover,.t.on>button{color:var(--ink)}
.t.on>button b{font-weight:500;color:var(--accent)}
b{font-weight:400;font-variant-numeric:tabular-nums;transition:color .25s}
/* Subtopics: the finding in full, number of reviews, share of the topic */
.s{display:grid;grid-template-columns:minmax(0,1fr) 62px 90px;gap:18px;width:calc(100% - 24px);margin:0 12px;padding:10px 12px;border-radius:8px;font-size:16px;line-height:23px;color:var(--ink);text-wrap:pretty;transition:background .2s}
.s b,.s.hd span+span{text-align:right}.s b{font-weight:400;color:var(--mut)}.s b:last-child{font-weight:500;color:var(--accent)}.s:not(.hd):hover{background:rgba(241,243,239,.06)}
.s.hd{position:sticky;top:0;z-index:1;margin-bottom:6px;padding:0 12px 8px;border-radius:0;font-weight:400;font-size:12.5px;line-height:18px;color:var(--dim);border-bottom:1px solid rgba(241,243,239,.13);background:var(--bg)}
.all{padding:12px 24px;font-size:14px;color:var(--accent)}.all:hover{color:var(--ink)}
.bar{position:sticky;top:0;z-index:2;padding:0 12px 6px;background:var(--bg);box-shadow:0 -3px 0 var(--bg)}.bar::after{content:"";position:absolute;left:0;right:0;top:100%;height:18px;background:linear-gradient(var(--bg),transparent);pointer-events:none}.crumb{padding:10px 24px 20px}.crumb p{margin:5px 0 0;font-size:14.5px;line-height:21px;color:var(--mut)}.crumb h2{margin:0;max-width:62ch;font-weight:500;font-size:19px;line-height:27px;text-wrap:pretty}
.main{position:relative;overflow:auto;will-change:scroll-position}
/* Every review is its own card, in two columns when there is room */
.cols{display:flex;align-items:flex-start;gap:12px;padding:0 12px 16px}.cols>div{flex:1 1 0;min-width:0;display:grid;gap:12px}
.r{position:relative;padding:18px 20px 19px;border-radius:14px;background:#101512;font-size:15px;line-height:24px;overflow:hidden;overflow-wrap:anywhere;contain:content;transition:background .2s}
.r mark{background-image:linear-gradient(rgba(61,220,151,.15),rgba(61,220,151,.15))}.r.cut{cursor:pointer}.r.cut:hover{background:#151b17}.moving .r{pointer-events:none}
.r small{display:block;margin-bottom:9px;font-size:12.5px;line-height:18px;color:var(--dim)}
.r i{display:block;margin-top:11px;font-style:normal;font-size:13.5px;line-height:20px;color:var(--mut);transition:color .2s}.r.cut:hover i{color:#fff}
.full{color:var(--mut);white-space:pre-wrap;max-width:75ch}
mark{color:var(--ink);background:linear-gradient(rgba(61,220,151,.2),rgba(61,220,151,.2)) 0 0/0 100% no-repeat;padding:2px 3px;margin:0 -3px;border-radius:3px;-webkit-box-decoration-break:clone;box-decoration-break:clone;transition:background-size .8s var(--ease) .12s}
.lit mark{background-size:100% 100%}
em{font-style:normal;color:var(--accent)}

.none{padding:32px 24px;color:var(--mut)}
.narrow{grid-template:auto 190px minmax(0,1fr)/minmax(0,1fr)}
.narrow .top{flex-wrap:wrap}.narrow input,.narrow input:focus{flex:1;width:auto}

@media (prefers-reduced-motion:reduce){*,*::before{transition:none!important}}
"""

_JS = r"""
const host = document.getElementById(D.key), root = host.attachShadow({ mode: 'open' });
const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text !== undefined) n.textContent = text; return n; };
[['400', 'sans400'], ['500', 'sans500']].forEach(([weight, k]) => {
  if ([...document.fonts].some(f => f.family.replace(/"/g, '') === 'CPD Sans' && f.weight === weight)) return;
  new FontFace('CPD Sans', Uint8Array.from(atob(D.fonts[k]), c => c.charCodeAt(0)).buffer, { weight }).load().then(f => document.fonts.add(f)).catch(() => {});
});
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches, EASE = 'cubic-bezier(.22,1,.36,1)', STEP = 60;
const move = (n, frames, o) => (calm ? null : n.animate(frames, { duration: 420, easing: EASE, fill: 'backwards', ...o }));
const ROWS = D.rows.map(([id, review, topic, opinion, quote, mood = '']) => ({ id, review, mood: mood.trim(), topic: topic || 'No topic', opinion: opinion || 'No opinion', quote, hay: (review + ' ' + topic + ' ' + opinion).toLowerCase() }));
// "Uber Pricing", "Uber Billing", ...: a first word shared by every topic says nothing. Hide it, on screen only.
const CATCH = /^(Other|No topic|No opinion)$/, NAMES = [...new Set(ROWS.map(r => r.topic))].filter(t => !CATCH.test(t)), HEAD = NAMES.length > 1 && NAMES.every(t => t.split(' ').length > 1 && t.split(' ')[0] === NAMES[0].split(' ')[0]) ? NAMES[0].split(' ')[0].length + 1 : 0;
const label = t => (HEAD && !CATCH.test(t) ? t.slice(HEAD) : t);
const S = { topic: '', opinion: '', text: '', mood: '' }, fmt = n => Math.round(n).toLocaleString('en-US');
const seen = () => (S.mood ? ROWS.filter(r => r.mood === S.mood) : ROWS), kind = () => (S.mood ? S.mood.toLowerCase() + ' ' : '');
const people = rows => new Set(rows.map(r => r.id)).size;
// Largest first by unique reviews. The catch-all group always goes last.
const groups = (rows, k) => {
  const m = new Map(); rows.forEach(r => (m.get(r[k]) || m.set(r[k], new Set()).get(r[k])).add(r.id));
  const last = n => CATCH.test(n);
  return [...m].map(([n, s]) => [n, s.size]).sort((a, b) => last(a[0]) - last(b[0]) || b[1] - a[1] || a[0].localeCompare(b[0]));
};
// Numbers travel to their new value instead of jumping. A newer value takes over mid-way.
const count = (n, to) => {
  if (n._to === to) return;
  const from = n._now ?? 0, t0 = performance.now(), id = (n._id = (n._id || 0) + 1); n._to = to;
  const tick = t => { if (n._id !== id) return; const p = calm ? 1 : Math.min(1, Math.max(0, t - t0) / 480); n._now = from + (to - from) * (1 - (1 - p) ** 4); n.textContent = fmt(n._now); if (p < 1) requestAnimationFrame(tick); };
  tick(t0);
};
root.append(el('style', '', CSS));
const backTo = text => { const b = el('button', 'back'); b.innerHTML = '<svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true"><path d="M9 2 4 7l5 5"/></svg>'; b.append(text); return b; };
const app = el('div', 'rv'), top = el('div', 'top'), title = el('div', 'title'), name = el('strong'), info = el('span'), nR = el('i'), nQ = el('i'), clear = el('button', 'clear', 'Clear filters'), find = el('input'), side = el('div', 'side'), pill = el('div', 'pill'), main = el('div', 'main');
find.type = 'search'; find.placeholder = 'Search reviews'; find.setAttribute('aria-label', 'Search reviews'); title.setAttribute('aria-live', 'polite');
info.append(nR, ' reviews, ', nQ, ' quotes'); title.append(name, info); top.append(title, clear, find); const sideHead = el('p', 'cap'); sideHead.append(el('span', '', 'Topic'), el('span', '', 'Reviews')); side.append(pill, sideHead); app.append(top, side, main);
const shell = el('div', 'shell'), ov = el('div', 'ov'), back = backTo('Back to overview'); top.prepend(back); shell.append(ov, app); root.append(shell);
const MOODS = ['Negative', 'Positive'].filter(m => ROWS.some(r => r.mood === m)), segs = [];
const syncSegs = () => segs.forEach(f => f());
const segment = () => {
  const box = el('div', 'seg'), thumb = el('s'), all = ['', ...MOODS].map(m => { const b = el('button', '', m || 'All'); b.append(el('em', '', fmt(people(m ? ROWS.filter(r => r.mood === m) : ROWS)))); b.onclick = () => setMood(m); return [m, b]; });
  box.setAttribute('role', 'group'); box.setAttribute('aria-label', 'Sentiment'); box.title = 'Neutral and mixed reviews are only counted in All.'; box.append(thumb, ...all.map(x => x[1]));
  segs.push(() => all.forEach(([m, b]) => { const on = m === S.mood; b.setAttribute('aria-pressed', on); if (on && b.offsetWidth) { thumb.style.width = b.offsetWidth + 'px'; thumb.style.transform = `translateX(${b.offsetLeft}px)`; } })); return box;
};
let redraw = () => {};
const setMood = m => {
  if (m === S.mood) return; S.mood = m;
  if (S.opinion && !seen().some(r => r.topic === S.topic && r.opinion === S.opinion)) S.opinion = '';
  syncSegs(); redraw(); go();
};
if (MOODS.length) back.after(segment());
back.onclick = () => { shell.classList.remove('deep'); };

// Topics stay in the page and are updated in place, so they can slide, grow and open.
const items = new Map();
const topicItem = t => {
  let it = items.get(t); if (it) return it;
  const box = el('div', 't'), b = el('button'), n = el('b');
  b.append(el('span', '', t ? label(t) : 'All topics'), n); box.append(b);
  b.onclick = () => { S.topic = t; S.opinion = ''; S.whole = false; go(); };
  items.set(t, (it = { box, b, n })); return it;
};
let chase = 0;
const followPill = () => {
  const until = performance.now() + 700, id = ++chase;
  const tick = t => {
    if (id !== chase) return; const b = items.get(S.topic).b, y = b.offsetTop + b.parentNode.offsetTop - (b.offsetParent === b.parentNode ? 0 : b.parentNode.offsetTop), k = calm || pill._y === undefined ? 1 : 0.2;
    pill._y = (pill._y ?? y) + (y - (pill._y ?? y)) * k; pill._h = (pill._h ?? b.offsetHeight) + (b.offsetHeight - (pill._h ?? b.offsetHeight)) * k;
    pill.style.transform = `translateY(${pill._y}px)`; pill.style.height = pill._h + 'px'; if (t < until || Math.abs(y - pill._y) > 0.3) requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
};
const drawSide = hit => {
  const list = [['', people(hit)], ...groups(hit, 'topic')], was = new Map();
  for (const t of items.keys()) if (!list.some(x => x[0] === t)) list.push([t, 0]);
  items.forEach((it, t) => was.set(t, it.box.offsetTop));
  list.forEach(([t, n], i) => {
    const it = topicItem(t), on = t === S.topic; if (side.children[i + 2] !== it.box) side.insertBefore(it.box, side.children[i + 2] || null);
    it.box.classList.toggle('on', on); it.b.setAttribute('aria-pressed', on); it.box.style.opacity = n ? 1 : 0.4; count(it.n, n);
  });
  items.forEach((it, t) => { const d = (was.get(t) ?? it.box.offsetTop) - it.box.offsetTop; if (Math.abs(d) > 1) move(it.box, [{ transform: `translateY(${d}px)` }, { transform: 'none' }], { duration: 520 }); });
  followPill();
};
const paint = (n, text) => {
  const q = S.text, low = text.toLowerCase(); let i = 0, j;
  if (q && low.length === text.length) while ((j = low.indexOf(q, i)) >= 0) { n.append(text.slice(i, j), el('em', '', text.slice(j, j + q.length))); i = j + q.length; }
  n.append(text.slice(i)); return n;
};
// Sensemaking may shorten a quote with "..." or [words]. Find each remaining piece in the
// original, in order, ignoring case, spacing and quote style. Returns [start, end] pairs.
const spots = (text, quote) => {
  const loose = p => p.replace(/[.*+?^${}()|[\]\\]/g, '\\$&').replace(/['\u2018\u2019]/g, "['\u2018\u2019]").replace(/["\u201c\u201d]/g, '["\u201c\u201d]').replace(/\s+/g, '\\s+');
  const out = []; let from = 0;
  for (const p of quote.split(/\.{3,}|\u2026|\[[^\]]*\]/).map(x => x.trim()).filter(x => x.length > 2)) {
    const find = at => { const x = new RegExp(loose(p), 'ig'); x.lastIndex = at; return x.exec(text); }, m = find(from);
    if (m) { out.push([m.index, m.index + m[0].length]); from = m.index + m[0].length; continue; }
    // The wording was edited: mark the runs of four or more words that did survive.
    out.edited = true; const w = p.split(/\s+/);
    for (let i = 0; i + 4 <= w.length;) {
      let hit = null, k = 4; const run = n => { const x = new RegExp(loose(w.slice(i, i + n).join(' ')), 'ig'); x.lastIndex = from; return x.exec(text); };
      for (let n; i + k <= w.length && (n = run(k)); k++) hit = n;
      if (!hit) { i++; continue; }
      out.push([hit.index, hit.index + hit[0].length]); from = hit.index + hit[0].length; i += k - 1;
    }
  }
  return out;
};
// Pieces with nothing but spaces or punctuation between them read as one highlight.
const joined = r => {
  const all = r.quote ? spots(r.review, r.quote) : [], out = []; out.edited = all.edited;
  all.forEach(([a, z]) => { const last = out[out.length - 1]; if (last && !/[a-z0-9]/i.test(r.review.slice(last[1], a))) last[1] = z; else out.push([a, z]); });
  return out;
};
// The original review with the part Gemini quoted highlighted. `near` keeps only the text around it.
const story = (r, near = 0) => {
  const p = el('div', 'full'), at = joined(r), len = r.review.length; let i = 0, end = len;
  if (near && len > near) {
    const a = at.length ? at[0][0] : 0, z = at.length ? at[at.length - 1][1] : 0;
    if (a > 110) { const m = r.review.slice(0, a - 40).search(/[.!?]\s+[^.!?]*$/); i = m >= 0 && a - m < 220 ? m + 1 : r.review.indexOf(' ', a - 90); while (/\s/.test(r.review[i])) i++; }
    end = Math.max(z, Math.min(len, i + near)); if (end < len) end = Math.max(z, r.review.lastIndexOf(' ', end)); p.cut = i > 0 || end < len;
  }
  p.append('\u201c' + (i > 0 ? '\u2026' : ''));
  at.forEach(([x0, x1]) => { paint(p, r.review.slice(i, x0)); p.append(paint(el('mark'), r.review.slice(x0, x1))); i = x1; }); paint(p, r.review.slice(i, end)); p.append((end < len ? '\u2026' : '') + '\u201d');
  if (at.edited) p.title = 'Gemini shortened or reworded this quote. This is the original review.';
  requestAnimationFrame(() => requestAnimationFrame(() => p.classList.add('lit'))); return p;
};
const row = r => {
  const x = el('div', 'r'), box = el('div'), more = el('i', '', 'Show full review'); let p = story(r, 250), full = false, run = null;
  if (S.text && p.cut && !p.textContent.toLowerCase().includes(S.text) && r.review.toLowerCase().includes(S.text)) p = story(r); // keep the searched word in view
  const tags = [S.topic ? '' : label(r.topic), S.opinion ? '' : r.opinion].filter(Boolean); tags.forEach(k => x.append(el('small', '', k)));
  box.append(p); x.append(box); x._size = p.textContent.length + 90 + tags.length * 60; if (!p.cut) return x;
  x.append(more); x.classList.add('cut'); x.tabIndex = 0; x.setAttribute('role', 'button'); x.setAttribute('aria-expanded', 'false');
  const flip = () => {
    const h0 = x.offsetHeight; full = !full; if (run) run.cancel(); p = story(r, full ? 0 : 250); box.replaceChildren(p); more.textContent = full ? 'Show less' : 'Show full review'; x.setAttribute('aria-expanded', full);
    move(p, [{ opacity: 0.25 }, { opacity: 1 }], { duration: 380 }); run = move(x, [{ height: h0 + 'px' }, { height: x.offsetHeight + 'px' }], { duration: 460 });
  };
  x.onclick = () => { if (!String(root.getSelection ? root.getSelection() : getSelection())) flip(); };
  x.onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); flip(); } };
  return x;
};
// Cards go to the shorter column, so the two stay level and the order still reads top to bottom.
let cols = [];
const wide = () => (main.clientWidth > 600 ? 2 : 1), lay = () => { const w = el('div', 'cols'); cols = Array.from({ length: wide() }, () => { const n = el('div'); n._size = 0; w.append(n); return n; }); main.append(w); };
let rows = [], shown = 0, turn = 0;
const more = () => { const next = rows.slice(shown, shown + STEP).map(row); shown += next.length; next.forEach(n => { const c = cols.reduce((a, b) => (b._size < a._size ? b : a)); c._size += n._size; c.append(n); }); return next; };
// One subtopic: what customers say, the number of reviews, and its share of the topic.
const subRow = ([o, n], total, open) => { const b = el('button', 's'); b.append(el('span', '', o), el('b', '', fmt(n)), el('b', '', `${fmt(n / total * 100)}%`)); b.onclick = () => open(o); return b; };
const enter = (n, i) => move(n, [{ opacity: 0, transform: 'translateY(12px)' }, { opacity: 1, transform: 'none' }], { delay: Math.min(i, 14) * 24, duration: 480 });
const subs = (list, open) => { const h = el('div', 's hd'), total = people(list); h.append(el('span', '', 'Subtopic'), el('span', '', 'Reviews'), el('span', '', '% of topic')); h.title = 'A review can appear in several subtopics, so the shares can add up to more than 100%.'; return [h, ...groups(list, 'opinion').map(g => subRow(g, total, open)), Object.assign(el('button', 'all', 'Read all reviews in this topic'), { onclick: () => open('') })]; };
const read = o => { S.opinion = o; S.whole = !o; go(); };
let listing = false;
const swap = () => {
  main.scrollTop = 0; shown = 0; main.replaceChildren(); listing = !!(S.topic && !S.opinion && !S.whole && !S.text && rows.length);
  if (!rows.length) { const n = el('div', 'none', 'No reviews match these filters. Clear a filter or search for another word.'); main.append(n); move(n, [{ opacity: 0 }, { opacity: 1 }]); return; }
  if (listing) { const list = subs(rows, read); main.append(...list); list.forEach(enter); return; }
  const n = people(rows), many = `${fmt(n)} ${kind()}customer review${n === 1 ? '' : 's'}`, c = el('div', 'crumb');
  if (S.topic && !S.text) {
    const bar = el('div', 'bar'), up = backTo('Back to subtopics'); up.onclick = () => { S.opinion = ''; S.whole = false; go(); }; bar.append(up); main.append(bar);
    c.append(el('h2', '', S.opinion || label(S.topic)), el('p', '', S.opinion ? `${many}, ${fmt(n / people(seen().filter(r => r.topic === S.topic)) * 100)}% of ${label(S.topic)}` : many));
  } else c.append(el('h2', '', S.text ? `${many} with \u201c${S.text}\u201d` : many));
  main.append(c); enter(c, 0); lay();
  more().slice(0, 14).forEach(enter);
};
const go = () => {
  const hit = seen().filter(r => !S.text || r.hay.includes(S.text)), id = ++turn; S.hit = hit;
  rows = hit.filter(r => (!S.topic || r.topic === S.topic) && (!S.opinion || r.opinion === S.opinion));
  const t = S.opinion || label(S.topic) || 'All topics'; if (name.textContent !== t) { name.textContent = name.title = t; move(name, [{ opacity: 0, transform: 'translateY(6px)' }, { opacity: 1, transform: 'none' }]); }
  count(nR, people(rows)); count(nQ, rows.length); clear.classList.toggle('on', !!(S.topic || S.opinion || S.text)); drawSide(hit);
  const out = main.children.length && move(main, [{ opacity: 1 }, { opacity: 0 }], { duration: 110, easing: 'ease-out' });
  if (out) out.onfinish = () => { if (id === turn) swap(); }; else swap();
};
let wait = 0;
find.oninput = () => { clearTimeout(wait); wait = setTimeout(() => { S.text = find.value.trim().toLowerCase(); go(); }, 140); };
clear.onclick = () => { S.whole = false; S.topic = S.opinion = S.text = find.value = ''; go(); find.focus({ preventScroll: true }); };
// VS Code forwards wheel events to the notebook because it cannot see scroll areas inside
// this component. Keep the wheel here while a list can still move, and briefly after it
// reaches its end, so the page does not lurch.
[side, main].forEach(n => {
  let held = 0;
  n.addEventListener('wheel', e => {
    if (e.ctrlKey || Math.abs(e.deltaX) > Math.abs(e.deltaY)) return;
    const can = e.deltaY < 0 ? n.scrollTop > 0 : n.scrollTop + n.clientHeight < n.scrollHeight - 1;
    if (can) held = e.timeStamp;
    if (can || e.timeStamp - held < 180) { e.stopPropagation(); if (!can) { held = e.timeStamp; e.preventDefault(); } }
  }, { passive: false });
});
let quiet = 0;
main.addEventListener('scroll', () => { main.classList.add('moving'); clearTimeout(quiet); quiet = setTimeout(() => main.classList.remove('moving'), 120); }, { passive: true });
main.onscroll = () => { if (!listing && shown < rows.length && main.scrollTop + main.clientHeight > main.scrollHeight - 500) more(); };
// Overview: every topic, largest first. Select one to read a review about it.
let all = 0, tops = []; const pct = n => (n / all) * 100, tally = () => { all = people(seen()); tops = groups(seen(), 'topic').filter(t => !CATCH.test(t[0])); };
tally();
if (tops.length) {
  const lead = el('div', 'lead'), rank = el('div', 'rank'), head = el('p', 'cap'); head.append(el('span', '', 'Topic'), el('span', '', '% of reviews')); head.title = 'A review can mention several topics, so the shares add up to more than 100%.';
  lead.setAttribute('aria-live', 'polite'); rank.append(head); const hd = el('div', 'head'), h2 = el('h2'); hd.append(h2); if (MOODS.length) hd.append(segment()); ov.append(hd, rank, lead); let now = '', card = null;
  // A review from the topic's largest subtopic whose quote is exact and sits in enough context.
  const example = t => {
    const list = seen().filter(r => r.topic === t && r.quote); if (!list.length) return; const o = groups(list, 'opinion')[0][0];
    const cost = r => { const at = spots(r.review, r.quote), q = at.reduce((n, x) => n + x[1] - x[0], 0); return (r.opinion === o ? 0 : 60) + (at.length ? 0 : 500) + (at.edited ? 80 : 0) + (at.length > 2 ? 40 : 0) + Math.abs(q - 130) / 3 + Math.abs(r.review.length - 330) / 8 + (q / r.review.length > 0.8 ? 40 : 0); };
    return list.sort((a, b) => cost(a) - cost(b))[0];
  };
  const show = t => {
    if (S.mood + t === now) return; now = S.mood + t; const n = tops.find(x => x[0] === t)[1], old = card, r = example(t), parts = [el('h3', '', label(t)), el('p', 'of', `${fmt(n)} of ${fmt(all)} ${kind()}reviews mention${n === 1 ? 's' : ''} this.${r ? (n === 1 ? ' Here it is.' : ' Here is one.') : ''}`)], acts = el('div', 'acts'), next = el('button', 'go', 'See subtopics'); acts.append(next);
    if (r) {
      const box = el('div'); let p = story(r, 430); box.append(p); parts.push(box);
      if (p.cut) { const more = el('button', '', 'Show full review'); let full = false; more.onclick = () => { full = !full; p = story(r, full ? 0 : 430); box.replaceChildren(p); more.textContent = full ? 'Show less' : 'Show full review'; move(p, [{ opacity: 0.25 }, { opacity: 1 }], { duration: 380 }); }; acts.append(more); }
    }
    next.onclick = () => dive(t); parts.push(acts);
    card = el('div'); card.append(...parts); lead.append(card); lead.scrollTop = 0;
    lines.forEach((x, k) => { x.b.classList.toggle('on', k === t); x.b.setAttribute('aria-pressed', k === t); }); picked = t;
    if (old) { const out = move(old, [{ opacity: 1, transform: 'none' }, { opacity: 0, transform: 'translateY(-6px)' }], { duration: 170, easing: 'ease-in', fill: 'both' }); old.inert = true; if (out) out.onfinish = () => old.remove(); else old.remove(); }
    parts.forEach((x, k) => move(x, [{ opacity: 0, transform: 'translateY(12px)' }, { opacity: 1, transform: 'none' }], { delay: (old ? 130 : 0) + Math.min(k, 10) * 32, duration: 520 }));
  };
  const dive = t => { S.topic = t; S.opinion = ''; S.whole = false; S.text = find.value = ''; go(); shell.classList.add('deep'); followPill(); syncSegs(); };
  // Rows stay in the page: they slide to their new place while their numbers travel.
  const lines = new Map(); let picked = '';
  redraw = () => {
    tally(); h2.textContent = { '': 'What customers talk about', Negative: 'What customers complain about', Positive: 'What customers like' }[S.mood]; head.lastChild.textContent = `% of ${kind()}reviews`;
    const was = new Map(); lines.forEach((x, t) => x.b.isConnected && was.set(t, x.b.offsetTop));
    lines.forEach((x, t) => { if (!tops.some(y => y[0] === t)) x.b.remove(); });
    tops.forEach(([t, n]) => {
      let x = lines.get(t); if (!x) { x = { b: el('button'), num: el('span') }; const v = el('b'); v.append(x.num, '%'); x.b.append(el('span', '', label(t)), v); x.b.onclick = () => show(t); lines.set(t, x); }
      rank.append(x.b); count(x.num, pct(n));
    });
    lines.forEach((x, t) => { if (!x.b.isConnected || !was.size) return; const d = was.has(t) ? was.get(t) - x.b.offsetTop : 0; if (!was.has(t)) move(x.b, [{ opacity: 0 }, { opacity: 1 }], { duration: 420 }); else if (Math.abs(d) > 1) move(x.b, [{ transform: `translateY(${d}px)` }, { transform: 'none' }], { duration: 560 }); });
    show(tops.some(x => x[0] === picked) && S.mood !== undefined && picked ? picked : tops[0][0]);
  };
  redraw();
} else shell.classList.add('deep');
[ov, ...ov.querySelectorAll('.lead,.rank')].forEach(n => n.addEventListener('wheel', e => { if (e.deltaY < 0 ? n.scrollTop > 0 : n.scrollTop + n.clientHeight < n.scrollHeight - 1) e.stopPropagation(); }, { passive: true }));
new ResizeObserver(e => { ov.classList.toggle('narrow', e[0].contentRect.width < 720); app.classList.toggle('narrow', e[0].contentRect.width < 720); if (cols.length && !listing && main.clientWidth && cols.length !== wide()) swap(); if (items.size) followPill(); syncSegs(); }).observe(host);
go();
"""