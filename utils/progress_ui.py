"""Live progress for the analysis notebook.

    from utils.progress_ui import ProgressUI
    with ProgressUI(total_reviews=100) as ui:
        ui.stage_started("topic_discovery", total=18)
        ui.progress(1)
        ...
        ui.complete()

Try it without an API key:

    from utils.progress_ui import simulate_progress
    simulate_progress()

Every update redraws one notebook output with plain HTML and CSS. There is no JavaScript to lose track of,
so the last state is always the one on screen, also after scrolling away or reopening the notebook.
Review text never leaves Python: only topic names and counts are shown.
"""

from __future__ import annotations

import html
import random
import threading
import time
from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Sequence

__all__ = ["ProgressUI", "Stage", "DEFAULT_STAGES", "simulate_progress"]


@dataclass(frozen=True)
class Stage:
    """One step of the pipeline: its key, its name in the list, and what is happening while it runs."""

    key: str
    label: str
    title: str


DEFAULT_STAGES = (
    Stage("topic_discovery", "Topics", "Finding the topics"),
    Stage("quote_extraction", "Quotes", "Pulling out the quotes"),
    Stage("opinion_discovery", "Subtopics", "Breaking topics into subtopics"),
)

NOTES = {
    "initializing": "Starting up",
    "loading": "Starting up",
    "checkpoint": "Picking up from the last saved result",
    "waiting": "Waiting for the model",
    "retrying": "Trying a request again",
    "rate_limited": "Waiting for the model",
    "consolidating": "Merging similar results",
}
FINAL = ("completed", "failed", "interrupted")
ROWS_SHOWN = 10


class ProgressUI:
    """The object the pipeline reports to. Safe to call from any thread.

    An error inside the ``with`` block shows as failed and the stop button as stopped. Both still raise.
    ``look`` and ``renderer`` belong to an earlier version and no longer change anything.
    """

    def __init__(self, stages: Sequence[Stage] = DEFAULT_STAGES, *, total_reviews: int | None = None,
                 theme: str = "auto", mask_reviews: bool = False, look: Any = None, renderer: Any = None) -> None:
        if theme not in ("auto", "light", "dark"):
            raise ValueError("theme must be 'auto', 'light' or 'dark'.")
        self.stages, self.theme, self.reviews = tuple(stages), theme, total_reviews or 0
        self._index = {s.key: i for i, s in enumerate(self.stages)}
        self._steps = [{"done": 0, "total": 0, "drawn": 0.0, "began": None, "ended": None, "finished": False} for _ in self.stages]
        self._now, self._status, self._message, self._resume = -1, "initializing", "", None
        self._topics: dict[str, set] = {}
        self._opinions: set = set()
        self._people: set = set()
        self._title, self._counts = "", None
        self._started, self._ended = time.time(), None
        self._lock, self._stop, self._view = threading.RLock(), threading.Event(), None

    # ── Lifecycle ────────────────────────────────────────────────────────────

    def __enter__(self) -> "ProgressUI":
        from IPython.display import HTML, display

        self._HTML = HTML
        display(HTML(f"<style>{_FONT}</style>"))  # once, so a redraw never reloads the font
        self._view = display(HTML(self._page()), display_id=True)
        threading.Thread(target=self._tick, daemon=True).start()
        return self

    def __exit__(self, kind: Any, error: BaseException | None, trace: Any) -> bool:
        if kind is not None and issubclass(kind, KeyboardInterrupt):
            self.interrupt()
        elif kind is not None and self._status not in FINAL:
            self.fail(f"{kind.__name__}: {str(error)[:200]}")
        elif self._status not in FINAL:
            self.fail("The run ended before it was complete.")
        self._stop.set()
        return False

    def _tick(self) -> None:
        while not self._stop.wait(1):  # keeps the clock and the bars moving between batches
            self._draw()

    def _draw(self) -> None:
        with self._lock:
            if self._view is not None and not self._stop.is_set():
                self._view.update(self._HTML(self._page()))

    # ── Events ───────────────────────────────────────────────────────────────

    def status(self, status: str, detail: str | None = None, *, resume_in: float | None = None, in_flight: int | None = None) -> None:
        """Say what the pipeline is doing, such as waiting, retrying or rate_limited."""
        with self._lock:
            if self._status not in FINAL:
                self._status, self._resume = status, time.time() + resume_in if resume_in else None

    def stage_started(self, stage: str, total: int | None = None, unit: str = "batches", completed: int = 0) -> None:
        with self._lock:
            if stage not in self._index:
                raise ValueError(f"Unknown stage {stage!r}. Known stages: {', '.join(self._index)}")
            i = self._index[stage]
            if i < self._now:
                return
            for step in self._steps[:i]:
                self._finish(step)
            self._now, self._status = i, "processing"
            self._steps[i].update(began=self._steps[i]["began"] or time.time(), total=int(total or 0), done=int(completed))

    def progress(self, completed: int, total: int | None = None, *, stage: str | None = None, in_flight: int | None = None) -> None:
        """Report how many batches are done so far."""
        with self._lock:
            i = self._now if stage is None else self._index[stage]
            if i < 0:
                raise RuntimeError("progress() was called before stage_started().")
            step = self._steps[i]
            step["done"] = max(step["done"], int(completed))
            step["total"] = max(step["done"], int(total if total is not None else step["total"]))
            if self._status not in FINAL:
                self._status = "processing"

    def result(self, review_id: str, review: str = "", topic: str | Iterable[str] = (), quote: Any = None, opinion: Any = None, *, stage: str | None = None) -> None:
        """Count one result. The review text is not kept."""
        with self._lock:
            names = [topic] if isinstance(topic, str) else list(topic)
            self._people.add(review_id)
            for name in names:
                self._topics.setdefault(name, set()).add(review_id)
                found = opinion.get(name) if isinstance(opinion, Mapping) else opinion
                if found:
                    self._opinions.add((name, found))

    def stage_completed(self, stage: str | None = None) -> None:
        with self._lock:
            i = self._now if stage is None else self._index[stage]
            if i >= 0:
                self._finish(self._steps[i])

    def complete(self, title: str = "Analysis complete", note: str = "", counts: Mapping[str, int] | None = None) -> None:
        """Show the summary. It lists the topics reported so far, or ``counts`` when a step has its own totals."""
        with self._lock:
            self._title, self._message, self._counts = title, note, counts
            for step in self._steps:
                self._finish(step)
            self._end("completed", note)

    def fail(self, message: str = "") -> None:
        self._end("failed", message)

    def interrupt(self) -> None:
        self._end("interrupted")

    def _finish(self, step: dict) -> None:
        if not step["finished"]:
            step.update(finished=True, ended=time.time(), done=max(step["done"], step["total"]))

    def _end(self, status: str, message: str = "") -> None:
        with self._lock:
            if self._status in FINAL:
                return
            self._status, self._message, self._ended = status, message, time.time()
            self._draw()
            self._stop.set()  # nothing can draw over the final state

    # ── Drawing ──────────────────────────────────────────────────────────────

    def _page(self) -> str:
        body = self._summary() if self._status == "completed" else self._running()
        look = "cpd-auto" if self.theme == "auto" else f"cpd-{self.theme}"
        return f'<style>{_CSS}</style><div class="cpd {look}" role="status">{body}</div>'

    def _running(self) -> str:
        step = self._steps[self._now] if self._now >= 0 else None
        clock = _clock((self._ended or time.time()) - self._started)
        if self._status in FINAL:
            title = "Stopped" if self._status == "interrupted" else "The run failed"
            note = self._message or "Run the cell again to continue"
        else:
            title = self.stages[self._now].title if step else "Getting ready"
            note = self._note(step)
        head = f'<div class="top"><div><h3>{_esc(title)}</h3><p>{_esc(note)}</p></div><time>{clock}</time></div>'
        return head + '<ol>' + "".join(self._row(i) for i in range(len(self.stages))) + "</ol>"

    def _note(self, step: dict | None) -> str:
        if self._status != "processing":
            if self._resume and self._resume > time.time():
                return f"Waiting for the model, continuing in {round(self._resume - time.time())} s"
            return NOTES.get(self._status, "Working")
        done, total = step["done"], step["total"]
        if total and done >= total:
            return "Last batch is in, wrapping up this step"
        spent = time.time() - step["began"]
        if done >= 3 and total and spent > 5:
            left = (total - done) * spent / done
            return "Less than a minute left in this step" if left < 55 else f"About {round(left / 60)} min left in this step"
        return f"Reading {self.reviews:,} reviews" if self.reviews else "Reading the reviews"

    def _row(self, i: int) -> str:
        step, active = self._steps[i], i == self._now and self._status not in FINAL
        share = 1.0 if step["finished"] else step["done"] / step["total"] if step["total"] else 0.0
        before, step["drawn"] = step["drawn"], share
        state = "done" if step["finished"] else "now" if active else "next"
        if step["finished"]:
            text = _clock(step["ended"] - step["began"]) if step["began"] else ""
        elif i == self._now and step["total"]:
            text = f"{int(share * 100)}%"  # batches are requests to the model, so a count here would read as a number of topics
        else:
            text = "Starting" if active else "" if self._status in FINAL else "Next"
        mark = _CHECK if step["finished"] else "<i></i>"
        beat = f' style="--beat:-{time.time() % 1.6:.2f}s"' if active else ""
        return (f'<li class="{state}"{beat}><span class="mark">{mark}</span><span class="name">{_esc(self.stages[i].label)}</span>'
                f'<span class="bar"><b style="--from:{before:.4f};--to:{share:.4f}"></b></span><span class="num">{text}</span></li>')

    def _summary(self) -> str:
        if self._counts is not None:
            rows, note = sorted(self._counts.items(), key=lambda c: -c[1]), self._message
        else:
            ranked = sorted(((name, len(ids)) for name, ids in self._topics.items()), key=lambda t: (-t[1], t[0]))
            rows = list(zip(_short([name for name, _ in ranked]), (n for _, n in ranked)))
            found = [_count(len(rows), "topic")] + ([_count(len(self._opinions), "subtopic")] if self._opinions else [])
            people = _count(self.reviews or len(self._people), "review")
            note = self._message or (f'{" and ".join(found)} from {people}' if rows else people)
        head = (f'<div class="top"><div><h3><span class="mark">{_CHECK}</span>{_esc(self._title)}</h3><p>{_esc(note)}</p></div>'
                f'<time>{_clock(self._ended - self._started)}</time></div>')
        if not rows:
            return head
        shown, most = rows[:ROWS_SHOWN], max(n for _, n in rows) or 1
        items = "".join(
            f'<li class="{"good" if name == "Positive" else ""}" style="--n:{i}"><span class="name" title="{_esc(name)}">{_esc(name)}</span>'
            f'<span class="bar"><b style="--from:0;--to:{n / most:.4f}"></b></span><span class="num">{n:,}</span></li>'
            for i, (name, n) in enumerate(shown))
        columns = 1 if len(shown) < 6 else 2
        more = f'<p class="more">And {_count(len(rows) - len(shown), "more topic")}</p>' if len(rows) > len(shown) else ""
        return head + f'<ol class="found c{columns}" style="--rows:{-(-len(shown) // columns)}">{items}</ol>{more}'


def _esc(text: str) -> str:
    return html.escape(str(text))


def _clock(seconds: float) -> str:
    minutes, rest = divmod(max(0, int(seconds)), 60)
    return f"{minutes // 60}:{minutes % 60:02d}:{rest:02d}" if minutes >= 60 else f"{minutes}:{rest:02d}"


def _count(n: int, word: str) -> str:
    return f"{n:,} {word}{'' if n == 1 else 's'}"


def _short(names: list[str]) -> list[str]:
    """Leave out the first word when every topic starts with it, such as the company name."""
    words = [name.split() for name in names]
    if len(words) > 1 and len({w[0] for w in words}) == 1 and all(len(w) > 1 for w in words):
        return [" ".join(w[1:]) for w in words]
    return names


def simulate_progress(total_reviews: int = 100, duration: float = 20, *, theme: str = "auto") -> None:
    """Play a run with made-up numbers and topics. No API key, no network, no cost."""
    topics = {"Fare transparency": 34, "Driver reliability": 27, "Customer support": 21, "Pickup accuracy": 14, "App experience": 9, "Lost items": 4}
    with ProgressUI(total_reviews=total_reviews, theme=theme) as ui:
        for stage, batches in zip(DEFAULT_STAGES, (18, 40, 26)):
            ui.stage_started(stage.key, total=batches)
            for n in range(1, batches + 1):
                time.sleep(duration / 84 * random.uniform(0.6, 1.4))
                ui.progress(n)
            ui.stage_completed(stage.key)
        for topic, n in topics.items():
            for i in range(n):
                ui.result(f"r{i}", topic=topic, opinion=f"Example {i % 4}")
        ui.complete()


_CHECK = '<svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true"><path d="m4 9.4 3.4 3.4L14 5.8"/></svg>'

_CSS = """
.cpd{--bg:#0d1114;--ink:#eef3f6;--mut:#9aa8b3;--dim:#8594a0;--line:#20292f;--fill:#c3d0da;--ok:#2fd49a;
  box-sizing:border-box;container-type:inline-size;padding:26px 30px 24px;border-radius:14px;background:var(--bg);color:var(--ink);
  font:400 15px/22px "CPD Progress",system-ui,sans-serif;text-align:left;-webkit-font-smoothing:antialiased}
.cpd-light{--bg:#f5f7f9;--ink:#10181f;--mut:#566472;--dim:#687684;--line:#dde4ea;--fill:#51626f;--ok:#0b8f63}
.vscode-light .cpd-auto,[data-jp-theme-light=true] .cpd-auto{--bg:#f5f7f9;--ink:#10181f;--mut:#566472;--dim:#687684;--line:#dde4ea;--fill:#51626f;--ok:#0b8f63}
.cpd *{box-sizing:border-box}
.cpd h3,.cpd p,.cpd ol{margin:0;padding:0;border:0}
.cpd .top{display:flex;justify-content:space-between;align-items:flex-start;gap:24px;margin-bottom:22px}
.cpd h3{display:flex;align-items:center;gap:8px;color:var(--ink);font:600 21px/28px "CPD Progress",system-ui,sans-serif;letter-spacing:-.015em}
.cpd p{margin-top:2px;color:var(--mut);font-size:15px;line-height:22px}
.cpd time{color:var(--mut);font-size:15px;line-height:28px;font-variant-numeric:tabular-nums}
.cpd ol{list-style:none}
.cpd li{display:grid;grid-template-columns:18px 96px minmax(0,1fr) 92px;gap:0 14px;align-items:center;min-height:38px;margin:0}
.cpd .mark{display:grid;place-items:center;width:18px;height:18px}
.cpd .mark i{width:8px;height:8px;border-radius:50%;background:var(--line)}
.cpd .mark svg{fill:none;stroke:var(--ok);stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.cpd .now .mark i{background:var(--ink);animation:cpd-beat 1.6s ease-in-out var(--beat) infinite}
.cpd .next .name,.cpd .next .num{color:var(--dim)}
.cpd .now .name{font-weight:600}
.cpd .bar{display:block;height:6px;border-radius:3px;background:var(--line);overflow:hidden}
.cpd .bar b{display:block;height:100%;border-radius:3px;background:var(--fill);transform-origin:0 50%;transform:scaleX(var(--to));animation:cpd-fill 1s cubic-bezier(.3,.7,.3,1)}
.cpd .num{color:var(--mut);text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.cpd .found{display:grid;grid-template:repeat(var(--rows),auto)/repeat(2,minmax(0,1fr));grid-auto-flow:column;gap:0 48px}
.cpd .found li{grid-template-columns:minmax(0,1.7fr) minmax(0,1fr) 40px}
.cpd .found .name{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.cpd .found .num{color:var(--ink)}
.cpd .found .bar{background:none}
.cpd .found b{animation-duration:.8s;animation-delay:calc(var(--n)*45ms);animation-fill-mode:backwards}
.cpd .c1{grid-template:none/minmax(0,1fr);grid-auto-flow:row}
.cpd .c1 li{grid-template-columns:96px minmax(0,1fr) 56px}
.cpd .good b{background:var(--ok)}
.cpd .more{margin-top:10px}
@container (max-width:640px){.cpd .c2{grid-template:none/minmax(0,1fr);grid-auto-flow:row}.cpd li{grid-template-columns:18px 78px minmax(0,1fr) 84px;gap:0 10px}}
@keyframes cpd-fill{from{transform:scaleX(var(--from))}}
@keyframes cpd-beat{50%{opacity:.35}}
@media (prefers-reduced-motion:reduce){.cpd *{animation:none!important}}
"""

_FONT = '@font-face{font-family:"CPD Progress";font-weight:400 600;src:url(data:font/woff;base64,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)}'