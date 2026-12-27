"""Interactive results dashboard for the analysis notebook.

Usage:
    from utils.results_view import show_results
    show_results(results)
"""

import json
import uuid

from IPython.display import HTML, display
from utils.progress_ui import _FONTS


COLUMNS = [
    "participant_id",
    "survey_text",
    "topic",
    "subtopic",
    "quote",
]


def show_results(results, height=560):
    """Explore topics, subtopics, quotes, and original reviews."""

    # Maintain compatibility with original Sensemaking outputs
    if "subtopic" not in results.columns and "opinion" in results.columns:
        results = results.rename(columns={"opinion": "subtopic"})

    missing = [c for c in COLUMNS if c not in results.columns]

    if missing:
        raise ValueError(
            f"results is missing these columns: {', '.join(missing)}"
        )

    rows = (
        results[COLUMNS]
        .astype(object)
        .where(results[COLUMNS].notna(), "")
        .astype(str)
        .values.tolist()
    )

    display(HTML(_page(rows, height)))


def _page(rows, height):
    key = "rv_" + uuid.uuid4().hex[:10]

    fonts = {
        k: _FONTS[k]
        for k in ("sans400", "sans500")
    }

    data = json.dumps({
        "key": key,
        "rows": rows,
        "fonts": fonts
    }).replace("<", "\\u003c")

    css = _CSS.replace("HEIGHT", f"{int(height)}px")

    return (
        f'<div id="{key}"></div>'
        f'<script>(() => {{ const D = {data}; '
        f'const CSS = {json.dumps(css)};\n'
        f'{_JS}\n}})();</script>'
    )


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
.ov{grid-template:auto minmax(0,1fr)/minmax(0,1.08fr) minmax(0,1fr);gap:20px 48px;padding:32px 40px 20px}
.ov h2{grid-column:1/-1;margin:0;font-weight:500;font-size:20px;line-height:28px}
.rank,.lead{min-width:0;overflow:auto}
.cap{margin:0;font-size:14px;line-height:20px;color:var(--mut)}.rank .cap{margin-bottom:8px}
.rank button{display:grid;grid-template-columns:36px minmax(0,1fr);gap:18px;width:100%;padding:6px 0;font-size:17px;line-height:24px;color:var(--dim);transition:color .3s}
.rank b{text-align:right}.rank button:hover{color:#c9cec9}.rank button.on{color:var(--ink)}.rank button.on b{color:var(--accent)}
.lead{display:grid;align-content:start}.lead>div{grid-area:1/1}
.lead blockquote{margin:0;font-size:25px;line-height:35px;letter-spacing:-.008em;text-indent:-.42em;padding-left:.42em;text-wrap:pretty}
.lead .cap{padding-left:10px;margin-bottom:13px}.lead .cap+p{margin-top:-9px}.lead blockquote+.cap{margin-top:28px}
.lead p:not(.cap){margin:0 0 24px;padding-left:10px;font-size:15px;line-height:23px;color:var(--ink);text-wrap:pretty}
.lead button{margin-left:10px;color:var(--accent)}
.back{color:var(--mut);white-space:nowrap;transition:color .2s}.back:hover{color:var(--ink)}
.ov.narrow{grid-template:none/1fr;overflow:auto;gap:20px;padding:24px 20px}
.ov.narrow .lead,.ov.narrow .rank{overflow:visible}
button,input{font:inherit;color:inherit;word-spacing:inherit}
button{background:none;border:0;padding:0;text-align:left;cursor:pointer}
:focus-visible{outline:1px solid var(--accent);outline-offset:1px;border-radius:4px}
.top{grid-column:1/-1;display:flex;gap:20px;align-items:center;padding:16px 20px 8px}
.title{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
.clear{margin-left:auto;color:var(--accent);opacity:0;visibility:hidden;transform:translateX(6px);transition:opacity .25s,transform .35s var(--ease),visibility .25s;white-space:nowrap}
.clear.on{opacity:1;visibility:visible;transform:none}
input{width:230px;height:34px;padding:0 11px;background:#0e110f;border:1px solid var(--line);border-radius:6px;transition:border-color .25s,width .45s var(--ease)}
input:focus{outline:0;border-color:rgba(61,220,151,.55);width:280px}
input::placeholder{color:var(--dim)}
.side{position:relative;overflow:auto;padding:8px 0}
.pill{position:absolute;left:8px;right:8px;top:0;border-radius:6px;background:rgba(61,220,151,.085);pointer-events:none}
.t{position:relative}
.t>button{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 14px;width:100%;padding:9px 20px 10px;color:var(--mut);transition:color .25s}
.t>button:hover,.t.on>button{color:var(--ink)}
.t.on>button b{color:var(--accent)}
b{font-weight:500;font-variant-numeric:tabular-nums;transition:color .25s}
.sub{display:grid;grid-template-rows:0fr;transition:grid-template-rows .45s var(--ease)}
.t.on.more .sub{grid-template-rows:1fr}
.ask{display:grid;grid-template-rows:0fr;transition:grid-template-rows .4s var(--ease)}
.t.on .ask.has{grid-template-rows:1fr}
.ask button{overflow:hidden;min-height:0;padding:0 20px;font-size:13px;line-height:28px;color:var(--accent);visibility:hidden;transition:visibility .3s}
.t.on .ask button{visibility:visible}
.sub>div{overflow:hidden;visibility:hidden;transition:visibility .45s}
.t.on.more .sub>div{visibility:visible}
.sub button{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:14px;width:100%;padding:6px 20px 6px 32px;font-size:13px;line-height:18px;color:var(--dim);opacity:0;transform:translateY(-6px);transition:color .2s,opacity .35s,transform .45s var(--ease)}
.t.on.more .sub button{opacity:1;transform:none;transition-delay:0s,calc(var(--i)*28ms),calc(var(--i)*28ms)}
.sub button:hover{color:var(--ink)}
.sub button[aria-pressed=true]{color:var(--accent)}
.sub>div::after{content:"";display:block;height:8px}
.main{position:relative;overflow:auto;will-change:scroll-position}
.r{position:relative;display:grid;grid-template-columns:minmax(0,3fr) minmax(0,2fr);gap:32px;padding:13px 24px;border-bottom:1px solid var(--line);cursor:pointer;overflow:hidden;contain:content}
.r::before{content:"";position:absolute;inset:0;background:radial-gradient(260px circle at var(--x,50%) var(--y,50%),rgba(61,220,151,.075),transparent);opacity:0;transition:opacity .35s;pointer-events:none}
.r:hover::before,.r.open::before{opacity:1}
.moving .r{pointer-events:none}.moving .r::before{opacity:0}
.r>*{position:relative;min-width:0;overflow-wrap:anywhere}
.q{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.o{color:var(--mut)}
.o small{display:block;font-size:12.5px;color:var(--dim);margin-bottom:2px}
.full{color:var(--mut);white-space:pre-wrap;max-width:75ch}
mark{color:var(--ink);background:linear-gradient(90deg,#1c9c6c,var(--accent)) 0 100%/0 1.5px no-repeat;padding-bottom:2px;transition:background-size .8s var(--ease) .12s}
.lit mark{background-size:100% 1.5px}
em{font-style:normal;color:var(--accent)}
.heads{position:sticky;top:0;z-index:2;display:grid;grid-template-columns:minmax(0,3fr) minmax(0,2fr);gap:32px;padding:10px 24px 9px;background:var(--bg);font-size:13px;line-height:17px;color:var(--dim)}
.narrow .heads{grid-template-columns:1fr}
.narrow .heads span+span{display:none}
.none{padding:32px 24px;color:var(--mut)}
.rv.narrow{grid-template:auto 190px minmax(0,1fr)/minmax(0,1fr)}
.narrow .top{flex-wrap:wrap}
.narrow input,.narrow input:focus{flex:1;width:auto}
.narrow .r{grid-template-columns:1fr;gap:6px}
@media (prefers-reduced-motion:reduce){
  *,*::before{transition:none!important}
}
"""


_JS = r"""
const host = document.getElementById(D.key);
const root = host.attachShadow({ mode: 'open' });

const el = (tag, cls, text) => {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text !== undefined) n.textContent = text;
  return n;
};

// Load embedded fonts
[['400', 'sans400'], ['500', 'sans500']].forEach(([weight, k]) => {
  if ([...document.fonts].some(
    f => f.family.replace(/"/g, '') === 'CPD Sans' && f.weight === weight
  )) return;

  new FontFace(
    'CPD Sans',
    Uint8Array.from(atob(D.fonts[k]), c => c.charCodeAt(0)).buffer,
    { weight }
  ).load().then(f => document.fonts.add(f)).catch(() => {});
});

const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
const EASE = 'cubic-bezier(.22,1,.36,1)';
const STEP = 60;

const move = (n, frames, o) => (
  calm ? null : n.animate(frames, {
    duration: 420,
    easing: EASE,
    fill: 'backwards',
    ...o
  })
);

// Prepare review data
const ROWS = D.rows.map(([id, review, topic, subtopic, quote]) => ({
  id,
  review,
  topic: topic || 'No topic',
  subtopic: subtopic || 'No subtopic',
  quote,
  hay: (review + ' ' + topic + ' ' + subtopic).toLowerCase()
}));

const CATCH = /^(Other|No topic|No subtopic)$/;

const NAMES = [...new Set(ROWS.map(r => r.topic))]
  .filter(t => !CATCH.test(t));

const HEAD = NAMES.length > 1 && NAMES.every(
  t => t.split(' ').length > 1 &&
       t.split(' ')[0] === NAMES[0].split(' ')[0]
) ? NAMES[0].split(' ')[0].length + 1 : 0;

const label = t => (
  HEAD && !CATCH.test(t) ? t.slice(HEAD) : t
);

const S = {
  topic: '',
  subtopic: '',
  text: '',
  more: false
};

const fmt = n => Math.round(n).toLocaleString('en-US');

// Count unique reviews
const people = rows => new Set(rows.map(r => r.id)).size;

// Group topics and subtopics by unique review count
const groups = (rows, k) => {
  const m = new Map();

  rows.forEach(r => {
    if (!m.has(r[k])) m.set(r[k], new Set());
    m.get(r[k]).add(r.id);
  });

  const last = n => CATCH.test(n);

  return [...m]
    .map(([n, s]) => [n, s.size])
    .sort((a, b) =>
      last(a[0]) - last(b[0]) ||
      b[1] - a[1] ||
      a[0].localeCompare(b[0])
    );
};

// Animate numerical changes
const count = (n, to) => {
  if (n._to === to) return;

  const from = n._now ?? 0;
  const t0 = performance.now();
  const id = (n._id = (n._id || 0) + 1);

  n._to = to;

  const tick = t => {
    if (n._id !== id) return;

    const p = calm
      ? 1
      : Math.min(1, Math.max(0, t - t0) / 480);

    n._now = from + (to - from) * (1 - (1 - p) ** 4);
    n.textContent = fmt(n._now);

    if (p < 1) requestAnimationFrame(tick);
  };

  tick(t0);
};

root.append(el('style', '', CSS));

// Dashboard structure
const app = el('div', 'rv');
const top = el('div', 'top');
const title = el('div', 'title');
const name = el('strong');
const info = el('span');
const nR = el('i');
const nQ = el('i');
const clear = el('button', 'clear', 'Clear filters');
const find = el('input');
const side = el('div', 'side');
const pill = el('div', 'pill');
const main = el('div', 'main');

find.type = 'search';
find.placeholder = 'Search reviews';
find.setAttribute('aria-label', 'Search reviews');
title.setAttribute('aria-live', 'polite');

info.append(nR, ' reviews, ', nQ, ' quotes');
title.append(name, info);
top.append(title, clear, find);
side.append(pill);
app.append(top, side, main);

const shell = el('div', 'shell');
const ov = el('div', 'ov');
const back = el('button', 'back', 'Overview');

top.prepend(back);
shell.append(ov, app);
root.append(shell);

back.onclick = () => {
  shell.classList.remove('deep');
};

// Topic and subtopic navigation
const items = new Map();

const topicItem = t => {
  let it = items.get(t);

  if (it) return it;

  const box = el('div', 't');
  const b = el('button');
  const n = el('b');
  const sub = el('div', 'sub');
  const list = el('div');
  const ask = el('div', 'ask');
  const say = el('button');

  b.append(el('span', '', t ? label(t) : 'All topics'), n);
  sub.append(list);
  ask.append(say);
  box.append(b, ask, sub);

  say.onclick = () => {
    S.more = !S.more;

    if (!S.more && S.subtopic) {
      S.subtopic = '';
      go();
    } else {
      drawSide(S.hit);
    }
  };

  b.onclick = () => {
    S.topic = S.topic === t ? '' : t;
    S.subtopic = '';
    S.more = false;
    go();
  };

  it = {
    box,
    b,
    n,
    list,
    ask,
    say,
    ops: new Map()
  };

  items.set(t, it);

  return it;
};

// Animated selection indicator
let chase = 0;

const followPill = () => {
  const until = performance.now() + 700;
  const id = ++chase;

  const tick = t => {
    if (id !== chase) return;

    const b = items.get(S.topic).b;

    const y = b.offsetTop + b.parentNode.offsetTop -
      (b.offsetParent === b.parentNode
        ? 0
        : b.parentNode.offsetTop);

    const k = calm || pill._y === undefined ? 1 : 0.2;

    pill._y = (pill._y ?? y) + (y - (pill._y ?? y)) * k;

    pill._h = (pill._h ?? b.offsetHeight) +
      (b.offsetHeight - (pill._h ?? b.offsetHeight)) * k;

    pill.style.transform = `translateY(${pill._y}px)`;
    pill.style.height = pill._h + 'px';

    if (t < until || Math.abs(y - pill._y) > 0.3) {
      requestAnimationFrame(tick);
    }
  };

  requestAnimationFrame(tick);
};

// Render the sidebar
const drawSide = hit => {
  const list = [
    ['', people(hit)],
    ...groups(hit, 'topic')
  ];

  const was = new Map();

  for (const t of items.keys()) {
    if (!list.some(x => x[0] === t)) {
      list.push([t, 0]);
    }
  }

  items.forEach((it, t) => {
    was.set(t, it.box.offsetTop);
  });

  list.forEach(([t, n], i) => {
    const it = topicItem(t);
    const on = t === S.topic;

    if (side.children[i + 1] !== it.box) {
      side.insertBefore(
        it.box,
        side.children[i + 1] || null
      );
    }

    it.box.classList.toggle('on', on);
    it.box.classList.toggle('more', on && !!S.more);
    it.b.setAttribute('aria-pressed', on);
    it.box.style.opacity = n ? 1 : 0.4;

    count(it.n, n);

    if (!t) return;

    it.b.setAttribute('aria-expanded', on);

    if (!on) return;

    const ops = groups(
      hit.filter(r => r.topic === t),
      'subtopic'
    );

    for (const o of it.ops.keys()) {
      if (!ops.some(x => x[0] === o)) {
        ops.push([o, 0]);
      }
    }

    const k = ops.filter(o => o[1]).length;

    it.ask.classList.toggle('has', k > 0);
    it.say.setAttribute('aria-expanded', !!S.more);

    it.say.textContent = S.more
      ? 'Hide subtopics'
      : 'Show subtopics';

    ops.forEach(([o, n], j) => {
      let x = it.ops.get(o);

      if (!x) {
        x = {
          b: el('button'),
          n: el('b')
        };

        x.b.append(el('span', '', o), x.n);

        x.b.onclick = () => {
          S.subtopic = S.subtopic === o ? '' : o;
          go();
        };

        it.ops.set(o, x);
      }

      x.b.style.setProperty('--i', Math.min(j, 10));
      x.b.setAttribute('aria-pressed', S.subtopic === o);

      x.b.style.display = n || S.subtopic === o
        ? ''
        : 'none';

      count(x.n, n);

      if (it.list.children[j] !== x.b) {
        it.list.insertBefore(
          x.b,
          it.list.children[j] || null
        );
      }
    });
  });

  items.forEach((it, t) => {
    const d = (was.get(t) ?? it.box.offsetTop) -
      it.box.offsetTop;

    if (Math.abs(d) > 1) {
      move(
        it.box,
        [
          { transform: `translateY(${d}px)` },
          { transform: 'none' }
        ],
        { duration: 520 }
      );
    }
  });

  followPill();
};

// Highlight search matches
const paint = (n, text) => {
  const q = S.text;
  const low = text.toLowerCase();

  let i = 0;
  let j;

  if (q && low.length === text.length) {
    while ((j = low.indexOf(q, i)) >= 0) {
      n.append(
        text.slice(i, j),
        el('em', '', text.slice(j, j + q.length))
      );

      i = j + q.length;
    }
  }

  n.append(text.slice(i));

  return n;
};

// Locate supporting quotes within original customer reviews
const spots = (text, quote) => {
  const loose = p => p
    .replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
    .replace(/['\u2018\u2019]/g, "['\u2018\u2019]")
    .replace(/["\u201c\u201d]/g, '["\u201c\u201d]')
    .replace(/\s+/g, '\\s+');

  const out = [];

  let from = 0;

  const pieces = quote
    .split(/\.{3,}|\u2026|\[[^\]]*\]/)
    .map(x => x.trim())
    .filter(x => x.length > 2);

  for (const p of pieces) {
    const find = at => {
      const x = new RegExp(loose(p), 'ig');
      x.lastIndex = at;
      return x.exec(text);
    };

    const m = find(from);

    if (m) {
      out.push([m.index, m.index + m[0].length]);
      from = m.index + m[0].length;
      continue;
    }

    out.edited = true;

    const w = p.split(/\s+/);

    for (let i = 0; i + 4 <= w.length;) {
      let hit = null;
      let k = 4;

      const run = n => {
        const x = new RegExp(
          loose(w.slice(i, i + n).join(' ')),
          'ig'
        );

        x.lastIndex = from;
        return x.exec(text);
      };

      for (
        let n;
        i + k <= w.length && (n = run(k));
        k++
      ) {
        hit = n;
      }

      if (!hit) {
        i++;
        continue;
      }

      out.push([
        hit.index,
        hit.index + hit[0].length
      ]);

      from = hit.index + hit[0].length;
      i += k - 1;
    }
  }

  return out;
};

// Render individual review rows
const row = r => {
  const x = el('div', 'r');
  const a = el('div');
  const o = el('div', 'o');

  const q = paint(
    el('div', 'q'),
    r.quote || r.review
  );

  let run = null;

  a.append(q);

  if (!S.topic) {
    o.append(el('small', '', label(r.topic)));
  }

  o.append(r.subtopic);

  x.append(a, o);
  x.tabIndex = 0;

  x.setAttribute('role', 'button');
  x.setAttribute('aria-expanded', 'false');

  const flip = () => {
    const h0 = x.offsetHeight;
    const on = !x.classList.contains('open');

    if (run) run.cancel();

    x.classList.toggle('open', on);
    x.setAttribute('aria-expanded', on);

    if (on) {
      const p = el('div', 'full');
      const at = r.quote ? spots(r.review, r.quote) : [];

      let i = 0;

      at.forEach(([x0, x1]) => {
        paint(p, r.review.slice(i, x0));

        p.append(
          paint(el('mark'), r.review.slice(x0, x1))
        );

        i = x1;
      });

      paint(p, r.review.slice(i));

      if (at.edited) {
        p.title = 'Gemini shortened or reworded this quote. This is the original review.';
      }

      a.replaceChildren(p);

      move(
        p,
        [{ opacity: 0.25 }, { opacity: 1 }],
        { duration: 380 }
      );

      requestAnimationFrame(() =>
        requestAnimationFrame(() =>
          p.classList.add('lit')
        )
      );
    } else {
      a.replaceChildren(q);
    }

    run = move(
      x,
      [
        { height: h0 + 'px' },
        { height: x.offsetHeight + 'px' }
      ],
      { duration: 460 }
    );
  };

  x.onclick = () => {
    const selected = root.getSelection
      ? root.getSelection()
      : getSelection();

    if (!String(selected)) flip();
  };

  x.onkeydown = e => {
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      flip();
    }
  };

  x.onpointermove = e => {
    const b = x.getBoundingClientRect();

    x.style.setProperty('--x', e.clientX - b.left + 'px');
    x.style.setProperty('--y', e.clientY - b.top + 'px');
  };

  return x;
};

// Progressive rendering
let rows = [];
let shown = 0;
let turn = 0;

const more = () => {
  const next = rows
    .slice(shown, shown + STEP)
    .map(row);

  shown += next.length;

  main.append(...next);

  return next;
};

const swap = () => {
  main.scrollTop = 0;
  shown = 0;

  main.replaceChildren();

  if (!rows.length) {
    const n = el(
      'div',
      'none',
      'No reviews match these filters. Clear a filter or search for another word.'
    );

    main.append(n);

    move(n, [{ opacity: 0 }, { opacity: 1 }]);

    return;
  }

  const h = el('div', 'heads');

  h.append(
    el('span', '', 'Customer quote'),
    el(
      'span',
      '',
      S.topic ? 'Subtopic' : 'Topic and subtopic'
    )
  );

  h.lastChild.title = 'Written by Gemini from the customer quotes';

  main.append(h);

  more().slice(0, 14).forEach((n, i) => {
    move(
      n,
      [
        { opacity: 0, transform: 'translateY(12px)' },
        { opacity: 1, transform: 'none' }
      ],
      { delay: i * 24, duration: 480 }
    );
  });
};

// Apply filters
const go = () => {
  const hit = ROWS.filter(
    r => !S.text || r.hay.includes(S.text)
  );

  const id = ++turn;

  S.hit = hit;

  rows = hit.filter(r =>
    (!S.topic || r.topic === S.topic) &&
    (!S.subtopic || r.subtopic === S.subtopic)
  );

  const t = S.subtopic || label(S.topic) || 'All topics';

  if (name.textContent !== t) {
    name.textContent = name.title = t;

    move(name, [
      { opacity: 0, transform: 'translateY(6px)' },
      { opacity: 1, transform: 'none' }
    ]);
  }

  count(nR, people(rows));
  count(nQ, rows.length);

  clear.classList.toggle(
    'on',
    !!(S.topic || S.subtopic || S.text)
  );

  drawSide(hit);

  const out = main.children.length && move(
    main,
    [{ opacity: 1 }, { opacity: 0 }],
    { duration: 110, easing: 'ease-out' }
  );

  if (out) {
    out.onfinish = () => {
      if (id === turn) swap();
    };
  } else {
    swap();
  }
};

// Search and clear filters
let wait = 0;

find.oninput = () => {
  clearTimeout(wait);

  wait = setTimeout(() => {
    S.text = find.value.trim().toLowerCase();
    go();
  }, 140);
};

clear.onclick = () => {
  S.more = false;
  S.topic = '';
  S.subtopic = '';
  S.text = '';
  find.value = '';

  go();

  find.focus({ preventScroll: true });
};

// Keep scrolling inside the dashboard in VS Code
[side, main].forEach(n => {
  let held = 0;

  n.addEventListener('wheel', e => {
    if (
      e.ctrlKey ||
      Math.abs(e.deltaX) > Math.abs(e.deltaY)
    ) return;

    const can = e.deltaY < 0
      ? n.scrollTop > 0
      : n.scrollTop + n.clientHeight < n.scrollHeight - 1;

    if (can) held = e.timeStamp;

    if (can || e.timeStamp - held < 180) {
      e.stopPropagation();

      if (!can) {
        held = e.timeStamp;
        e.preventDefault();
      }
    }
  }, { passive: false });
});

let quiet = 0;

main.addEventListener('scroll', () => {
  main.classList.add('moving');

  clearTimeout(quiet);

  quiet = setTimeout(() => {
    main.classList.remove('moving');
  }, 120);
}, { passive: true });

main.onscroll = () => {
  if (
    shown < rows.length &&
    main.scrollTop + main.clientHeight > main.scrollHeight - 500
  ) {
    more();
  }
};

// Overview dashboard
const all = people(ROWS);

const tops = groups(ROWS, 'topic')
  .filter(t => !CATCH.test(t[0]));

const pct = n => (n / all) * 100;

if (tops.length) {
  const lead = el('div', 'lead');
  const rank = el('div', 'rank');

  const head = el(
    'p',
    'cap',
    'Share of reviews that mention each topic'
  );

  head.title = 'A review can mention several topics, so the shares can add up to more than 100%.';

  lead.setAttribute('aria-live', 'polite');

  rank.append(head);

  ov.append(
    el('h2', '', `Topics in ${fmt(all)} customer reviews`),
    rank,
    lead
  );

  let now = -1;
  let card = null;

  // Select a representative customer quote
  const example = (t, o) => {
    const c = ROWS.filter(
      r => r.topic === t && r.quote
    );

    const n = r =>
      (r.subtopic === o ? 0 : 100) +
      (r.review.includes(r.quote) ? 0 : 40) +
      Math.abs(r.quote.length - 110) / 4 +
      (/^[A-Z]/.test(r.quote) ? 0 : 15);

    return c.sort((a, b) => n(a) - n(b))[0];
  };

  const show = i => {
    if (i === now) return;

    now = i;

    const [t] = tops[i];

    const op = groups(
      ROWS.filter(r => r.topic === t),
      'subtopic'
    )[0];

    const ex = example(t, op[0]);
    const old = card;
    const parts = [];

    card = el('div');

    if (ex) {
      const quote = ex.quote.length > 200
        ? ex.quote.slice(0, 200).replace(/\s+\S*$/, '') + '\u2026'
        : ex.quote;

      parts.push(
        el('p', 'cap', 'Customer quote'),
        el('blockquote', '', `\u201c${quote}\u201d`)
      );
    }

    if (!CATCH.test(op[0])) {
      parts.push(
        el('p', 'cap', 'Most common subtopic in this topic'),
        el('p', '', op[0])
      );
    }

    const open = el('button', '', 'Read reviews');

    open.onclick = () => dive(t);

    parts.push(open);

    card.append(...parts);
    lead.append(card);

    lines.forEach((b, k) => {
      b.classList.toggle('on', k === i);
      b.setAttribute('aria-pressed', k === i);
    });

    if (old) {
      const out = move(
        old,
        [
          { opacity: 1, transform: 'none' },
          { opacity: 0, transform: 'translateY(-6px)' }
        ],
        {
          duration: 170,
          easing: 'ease-in',
          fill: 'both'
        }
      );

      old.inert = true;

      if (out) {
        out.onfinish = () => old.remove();
      } else {
        old.remove();
      }
    }

    parts.forEach((x, k) => {
      move(
        x,
        [
          { opacity: 0, transform: 'translateY(12px)' },
          { opacity: 1, transform: 'none' }
        ],
        {
          delay: (old ? 130 : 0) + k * 40,
          duration: 560
        }
      );
    });
  };

  const dive = t => {
    S.topic = t;
    S.subtopic = '';
    S.more = false;
    S.text = '';
    find.value = '';

    go();

    shell.classList.add('deep');

    followPill();
  };

  const lines = tops.map(([t, n], i) => {
    const b = el('button');
    const v = el('b');
    const num = el('span');

    v.append(num, '%');

    b.append(
      v,
      el('span', '', label(t))
    );

    count(num, pct(n));

    b.onclick = () => show(i);

    return b;
  });

  rank.append(...lines);

  show(0);

} else {
  shell.classList.add('deep');
}

// Responsive layout
[ov, ...ov.children].forEach(n => {
  n.addEventListener('wheel', e => {
    const can = e.deltaY < 0
      ? n.scrollTop > 0
      : n.scrollTop + n.clientHeight < n.scrollHeight - 1;

    if (can) e.stopPropagation();
  }, { passive: true });
});

new ResizeObserver(() => {
  ov.classList.toggle('narrow', ov.clientWidth < 720);
  app.classList.toggle('narrow', app.clientWidth < 720);

  if (items.size) followPill();
}).observe(host);

go();
"""