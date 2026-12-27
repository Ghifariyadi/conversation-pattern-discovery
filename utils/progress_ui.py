"""Live progress interface for Conversation Pattern Discovery notebooks.

Quick start (no API key, no network, no cost)::

    from utils.progress_ui import simulate_progress
    simulate_progress(total_reviews=100, duration=30)

Real pipeline::

    from utils.progress_ui import ProgressUI
    with ProgressUI() as ui:
        ui.stage_started("topic_discovery", total=18, unit="batches")
        ui.progress(completed=1)
        ...
        ui.complete()

How the file is organised
    1. Stages            what the pipeline does, in order. Add future stages here.
    2. ProgressState     plain Python reducer: events in, one absolute snapshot out.
    3. Transports        how a snapshot reaches the browser (widget, HTML, terminal).
    4. ProgressUI        the public object that production code talks to.
    5. Synthetic data    fictional reviews, used by the simulation only.
    6. Simulation        a timed list of the same events a real run would send.
    7. Frontend          CSS and JavaScript, readable and unminified, plus fonts.

Python never draws a frame. It sends a small snapshot when something is
confirmed, and the browser animates toward it. Snapshots are absolute, so a
lost, late or repeated message cannot corrupt the display.

Privacy: review text is only ever sent as a transient message. It is not part
of the synced widget state, which is the part a notebook can save to disk.
With ``mask_reviews=True`` the text never leaves the kernel at all.
"""

from __future__ import annotations

import json
import logging
import math
import random
import threading
import time
import uuid
from collections import deque
from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Sequence

__all__ = ["ProgressUI", "Stage", "DEFAULT_STAGES", "simulate_progress"]

_log = logging.getLogger(__name__)


# ══ 1. Stages ════════════════════════════════════════════════════════════════


@dataclass(frozen=True)
class Stage:
    """One step of the pipeline.

    kind tells the interface what a result in this stage means:
      "assign"    a review was given one or more topics
      "evidence"  a supporting quote was looked for in a review
      "opinion"   a review was matched to an opinion inside its topic
      "generic"   progress only (use this for attribution or validation later)
    """

    key: str
    label: str  # short name under the progress line
    title: str  # what is happening now, beside the percentage
    feed: str = "Customer feedback"  # heading above the moving reviews
    kind: str = "generic"


DEFAULT_STAGES: tuple[Stage, ...] = (
    Stage("topic_discovery", "Topics", "Discovering and assigning topics", "Customer feedback", "assign"),
    Stage("quote_extraction", "Quotes", "Extracting supporting quotes", "Supporting quote", "evidence"),
    Stage("opinion_discovery", "Opinions", "Discovering and assigning opinions", "Quote and opinion", "opinion"),
)

RUNNING = ("initializing", "loading", "checkpoint", "processing", "waiting", "retrying", "rate_limited", "consolidating")
TERMINAL = ("completed", "failed", "interrupted", "empty")


# ══ 2. State ═════════════════════════════════════════════════════════════════


class ProgressState:
    """Turns irregular, repeated or out-of-order events into one safe snapshot.

    Guarantees: progress never goes backwards inside a stage, never exceeds its
    total, and a review is counted once per topic however often it is reported.
    """

    MAX_TOPICS_SENT = 40
    MAX_OPINIONS_SENT = 6

    def __init__(self, stages: Sequence[Stage], total_reviews: int | None = None) -> None:
        self.stages = tuple(stages)
        self._index = {s.key: i for i, s in enumerate(self.stages)}
        self.run = uuid.uuid4().hex[:12]
        self.seq = 0
        self.stage = -1
        self.status = "initializing"
        self.detail = ""
        self._working = ""  # last "processing" detail, restored after a wait
        self.message = ""
        self.resume_at: float | None = None
        self.in_flight = 0
        self.reviews = total_reviews or 0
        self.started = time.time()
        self.ended: float | None = None
        self.progress: list[dict[str, Any] | None] = [None] * len(self.stages)
        self._ids: dict[str, int] = {}  # review id -> small int, keeps the sets light
        self._topics: dict[str, dict[str, Any]] = {}
        self._merged: dict[str, str] = {}

    # -- events ----------------------------------------------------------------

    def start_stage(self, key: str, total: int | None, unit: str, completed: int = 0) -> None:
        if key not in self._index:
            raise ValueError(f"Unknown stage {key!r}. Known stages: {', '.join(self._index)}")
        i = self._index[key]
        if i < self.stage:
            return  # a late event from a stage that has already been left
        if i > self.stage or self.progress[i] is None:
            self.progress[i] = {"completed": 0, "total": 0, "unit": unit, "results": 0, "done": False}
        if i > self.stage:
            self._working = ""
        self.stage = i
        self.progress[i].update(total=max(0, int(total or 0)), unit=unit)
        self.set_status("processing")
        if completed:
            self.advance(completed)

    def advance(self, completed: int, total: int | None = None, stage: str | None = None) -> bool:
        i = self.stage if stage is None else self._index[stage]
        p = self.progress[i] if i >= 0 else None
        if p is None:
            raise RuntimeError("progress() was called before stage_started().")
        if total is not None:
            p["total"] = max(p["completed"], int(total))
        new = min(max(p["completed"], int(completed)), p["total"] or int(completed))
        changed = new != p["completed"]
        p["completed"] = new
        if i == self.stage and self.status in ("waiting", "retrying", "rate_limited") and changed:
            self.set_status("processing")
        return changed

    def add_result(self, review_id: str, topics: Sequence[str], quotes: Mapping[str, str], opinions: Mapping[str, str], stage: str | None) -> dict[str, Any] | None:
        """Record one confirmed result. Returns what may be shown, or None for a repeat."""
        i = self.stage if stage is None else self._index[stage]
        if i < 0:
            raise RuntimeError("result() was called before stage_started().")
        rid = self._ids.setdefault(str(review_id), len(self._ids) + 1)
        kind, fresh, ids = self.stages[i].kind, False, []
        for name in topics:
            tid = self._resolve(name)
            t = self._topics.setdefault(tid, {"name": " ".join(str(name).split()), "n": set(), "q": set(), "a": set(), "ops": {}})
            ids.append(tid)
            before = (len(t["n"]), len(t["q"]), len(t["a"]))
            t["n"].add(rid)
            opinion = opinions.get(name)
            if quotes.get(name):
                t["q"].add(rid)
            if opinion and kind == "opinion":
                t["a"].add(rid)
                t["ops"].setdefault(" ".join(opinion.split()), set()).add(rid)
            fresh = fresh or before != (len(t["n"]), len(t["q"]), len(t["a"]))
        p = self.progress[i]
        if p is not None:
            p["results"] += 1
        if not fresh and kind != "evidence":
            return None
        if kind in ("evidence", "opinion"):
            ids = ids[:1]  # a quote or an opinion is shown with the one topic it belongs to
        return {"stage": i, "kind": kind, "topics": ids, "names": [self._topics[t]["name"] for t in ids], "number": rid}

    def merge_topics(self, source: str, into: str) -> None:
        a, b = self._resolve(source), self._resolve(into)
        if a == b or a not in self._topics:
            return
        src = self._topics.pop(a)
        dst = self._topics.setdefault(b, {"name": " ".join(into.split()), "n": set(), "q": set(), "a": set(), "ops": {}})
        for k in ("n", "q", "a"):
            dst[k] |= src[k]  # set union: a review in both topics still counts once
        for name, members in src["ops"].items():
            dst["ops"].setdefault(name, set()).update(members)
        self._merged[a] = b

    def set_status(self, status: str, detail: str | None = None, resume_in: float | None = None, in_flight: int | None = None, message: str = "") -> None:
        if status not in RUNNING + TERMINAL:
            raise ValueError(f"Unknown status {status!r}. Use one of: {', '.join(RUNNING + TERMINAL)}")
        if self.status in TERMINAL:
            return
        if status == "processing":
            self._working = detail = self._working if detail is None else detail
        self.status, self.detail, self.message = status, detail or "", message
        self.resume_at = time.time() + resume_in if resume_in else None
        if in_flight is not None:
            self.in_flight = max(0, int(in_flight))
        if status in TERMINAL:
            self.ended, self.in_flight = time.time(), 0

    def finish_stage(self, key: str | None = None) -> None:
        i = self.stage if key is None else self._index[key]
        if i >= 0 and self.progress[i] is not None:
            self.progress[i]["done"] = True

    def unfinished(self) -> str | None:
        """Why the run may not be called complete, or None when it may."""
        if self.stage < len(self.stages) - 1:
            return "not every stage has started"
        for s, p in zip(self.stages, self.progress):
            if p is not None and p["completed"] < p["total"]:
                return f"{s.label} is at {p['completed']} of {p['total']} {p['unit']}"
        return None

    # -- snapshot --------------------------------------------------------------

    def snapshot(self) -> dict[str, Any]:
        """Counts, names and status only. Never contains review text."""
        self.seq += 1
        ranked = sorted(self._topics.items(), key=lambda kv: -len(kv[1]["n"]))[: self.MAX_TOPICS_SENT]
        topics = []
        for tid, t in ranked:
            ops = sorted(((n, len(m)) for n, m in t["ops"].items()), key=lambda o: (-o[1], o[0]))
            topics.append({"id": tid, "name": t["name"], "n": len(t["n"]), "q": len(t["q"]), "a": len(t["a"]), "on": len(ops), "ops": ops[: self.MAX_OPINIONS_SENT]})
        return {
            "seq": self.seq, "run": self.run, "ts": time.time(), "status": self.status, "detail": self.detail, "message": self.message,
            "resume_at": self.resume_at, "in_flight": self.in_flight, "stage": self.stage, "progress": [dict(p) if p else None for p in self.progress],
            "topics": topics, "merged": dict(self._merged), "reviews": self.reviews or len(self._ids), "started": self.started, "ended": self.ended,
        }

    def _resolve(self, name: str) -> str:
        tid = " ".join(str(name).lower().split())
        for _ in range(10):  # follow merges, and stop if they were declared in a loop
            if tid not in self._merged:
                break
            tid = self._merged[tid]
        return tid


# ══ 3. Transports ════════════════════════════════════════════════════════════


class _WidgetTransport:
    """Preferred. A Jupyter widget: one output, one comm channel, no re-rendering."""

    name = "widget"

    def __init__(self, config: dict[str, Any], state: dict[str, Any]) -> None:
        import anywidget
        import traitlets
        from IPython.display import display

        class ConversationProgress(anywidget.AnyWidget):
            _esm = frontend_module()
            run_config = traitlets.Dict().tag(sync=True)
            snapshot = traitlets.Dict().tag(sync=True)

        self.widget = ConversationProgress(run_config=config, snapshot=state)
        display(self.widget)

    def send_state(self, state: dict[str, Any]) -> None:
        self.widget.snapshot = state

    def send_result(self, item: dict[str, Any]) -> None:
        self.widget.send({"type": "result", "item": item})  # transient, never saved

    def close(self) -> None:
        self.widget.close()


class _HtmlTransport:
    """Fallback when anywidget is missing. Same engine in a plain HTML output.

    One hidden display is reused as a message channel and emptied at the end,
    so nothing that was streamed stays in the notebook.
    """

    name = "html"

    def __init__(self, config: dict[str, Any], state: dict[str, Any]) -> None:
        from IPython.display import HTML, display

        self._HTML, self.key = HTML, "cpd_" + uuid.uuid4().hex[:10]
        display(HTML(standalone_markup(self.key, config, state)))
        self.channel = display(HTML(""), display_id=True)

    def _push(self, method: str, payload: dict[str, Any]) -> None:
        self.channel.update(self._HTML(f"<script>(window.__cpd&&window.__cpd['{self.key}']||{{}}).{method}?.({_js(payload)})</script>"))

    def send_state(self, state: dict[str, Any]) -> None:
        self._push("receive", state)

    def send_result(self, item: dict[str, Any]) -> None:
        self._push("result", item)

    def close(self) -> None:
        self.channel.update(self._HTML(""))


class _TextTransport:
    """Last resort: scripts and terminals. Prints one line per five percent."""

    name = "text"

    def __init__(self, config: dict[str, Any], state: dict[str, Any]) -> None:
        self.stages, self.last = config["stages"], None

    def send_state(self, s: dict[str, Any]) -> None:
        p = s["progress"][s["stage"]] if s["stage"] >= 0 else None
        pct = int(20 * p["completed"] / p["total"]) * 5 if p and p["total"] else None
        key = (s["stage"], pct, s["status"])
        if key != self.last:
            self.last = key
            title = self.stages[s["stage"]]["title"] if s["stage"] >= 0 else "Preparing analysis"
            count = f"  {pct}%  {p['completed']} / {p['total']} {p['unit']}" if pct is not None else ""
            print(f"{title}{count}  [{s['status']}]{'  ' + s['message'] if s['message'] else ''}", flush=True)

    def send_result(self, item: dict[str, Any]) -> None: ...

    def close(self) -> None: ...


def _make_transport(renderer: str, config: dict[str, Any], state: dict[str, Any]) -> Any:
    if renderer not in ("auto", "widget", "html", "text"):
        raise ValueError("renderer must be 'auto', 'widget', 'html' or 'text'.")
    if renderer == "auto":
        try:
            from IPython import get_ipython
            notebook = getattr(get_ipython(), "kernel", None) is not None
        except ImportError:
            notebook = False
        if not notebook:
            renderer = "text"
        else:
            try:
                return _WidgetTransport(config, state)
            except ImportError:
                _log.info("anywidget is not installed, using the HTML fallback. Install it with: pip install anywidget")
                renderer = "html"
    return {"widget": _WidgetTransport, "html": _HtmlTransport, "text": _TextTransport}[renderer](config, state)


# ══ 4. Public API ════════════════════════════════════════════════════════════

_LIVE: dict[str, "ProgressUI"] = {}  # notebook cell -> its current interface


class ProgressUI:
    """The object a pipeline reports to. Safe to call from any thread.

    Use it as a context manager. Leaving the block because of an error shows
    "failed", Ctrl-C or the stop button shows "interrupted", and in both cases
    the exception still propagates. Success is only shown after ``complete()``.
    """

    MIN_INTERVAL = 0.08  # seconds between snapshots; the browser fills the gap

    def __init__(self, stages: Sequence[Stage] = DEFAULT_STAGES, *, total_reviews: int | None = None, theme: str = "dark",
                 mask_reviews: bool = False, show_details: bool = True, look: str = "type", renderer: str = "auto", _simulated: bool = False, _transport: Any = None) -> None:
        if theme not in ("dark", "transparent"):
            raise ValueError("theme must be 'dark' or 'transparent'.")
        if look not in ("type", "line"):
            raise ValueError("look must be 'type' or 'line'.")
        self.state = ProgressState(stages, total_reviews)
        self.mask_reviews = mask_reviews
        self.config = {"theme": theme, "look": look, "show_details": show_details, "simulated": _simulated,
                       "stages": [{"key": s.key, "label": s.label, "title": s.title, "feed": s.feed, "kind": s.kind} for s in self.state.stages]}
        self._renderer, self._transport = renderer, _transport
        self._lock, self._timer, self._sent = threading.RLock(), None, 0.0
        self._tokens, self._tokens_at = 6.0, time.monotonic()
        self._cell: str | None = None
        self._shown: deque[tuple[int, str]] = deque(maxlen=30)

    # -- lifecycle -------------------------------------------------------------

    def show(self) -> "ProgressUI":
        """Display the interface. Re-running a cell replaces its previous one."""
        self._cell = _current_cell()
        old = _LIVE.pop(self._cell, None) if self._cell else None
        if old is not None:
            old.close()
        if self._transport is None:
            self._transport = _make_transport(self._renderer, self.config, self.state.snapshot())
        else:
            self._transport.send_state(self.state.snapshot())
        if self._cell:
            _LIVE[self._cell] = self
        return self

    def close(self) -> None:
        """Release the comm channel and timer."""
        with self._lock:
            if self._timer:
                self._timer.cancel()
                self._timer = None
            if self._transport is not None:
                self._transport.close()
                self._transport = None

    def __enter__(self) -> "ProgressUI":
        return self.show()

    def __exit__(self, exc_type: Any, exc: BaseException | None, tb: Any) -> bool:
        if exc_type is not None and issubclass(exc_type, KeyboardInterrupt):
            self.interrupt()
        elif exc_type is not None:
            # Error text can quote customer data, so masked runs show only its type.
            self.fail(exc_type.__name__ if self.mask_reviews else f"{exc_type.__name__}: {str(exc)[:140]}")
        elif self.state.status not in TERMINAL:
            self.fail("The run ended without confirming completion.")
        return False

    # -- events ----------------------------------------------------------------

    def status(self, status: str, detail: str | None = None, *, resume_in: float | None = None, in_flight: int | None = None) -> None:
        """Say what the backend is doing: loading, waiting, retrying, rate_limited, consolidating, ..."""
        with self._lock:
            self.state.set_status(status, detail, resume_in, in_flight)
            self._flush()

    def stage_started(self, stage: str, total: int | None = None, unit: str = "batches", completed: int = 0) -> None:
        """Enter a stage. Use the unit the backend really counts in."""
        with self._lock:
            self.state.start_stage(stage, total, unit, completed)
            self._flush()

    def progress(self, completed: int, total: int | None = None, *, stage: str | None = None, in_flight: int | None = None) -> None:
        """Report the confirmed number of finished units (absolute, not an increment)."""
        with self._lock:
            if in_flight is not None:
                self.state.in_flight = max(0, in_flight)
            if self.state.advance(completed, total, stage) or total is not None or in_flight is not None:
                self._flush(soon=True)

    def result(self, review_id: str, review: str = "", topic: str | Iterable[str] = (), quote: str | Mapping[str, str] | None = None,
               opinion: str | Mapping[str, str] | None = None, *, stage: str | None = None) -> None:
        """Report one real result. Every result is counted; a readable sample is displayed.

        When a review has several topics, pass quote and opinion as {topic: value}.
        A plain string is credited to the first topic only, never to all of them.
        """
        topics = [topic] if isinstance(topic, str) else list(topic)
        first = topics[0] if topics else ""
        quotes = dict(quote) if isinstance(quote, Mapping) else {first: quote} if quote else {}
        opinions = dict(opinion) if isinstance(opinion, Mapping) else {first: opinion} if opinion else {}
        with self._lock:
            info = self.state.add_result(review_id, topics, quotes, opinions, stage)
            self._flush(soon=True)
            if info is None or not topics or self._transport is None or not self.config["show_details"] or (info["stage"], review) in self._shown or not self._take_token():
                return
            self._shown.append((info["stage"], review))  # near-identical feedback is counted, but not shown twice in a row
            info.update(self._presentable(info.pop("number"), review, quotes.get(first)), opinion=opinions.get(first, ""))
            self._transport.send_result(info)

    def topics_merged(self, source: str, into: str) -> None:
        """Fold one topic into another. Reviews found in both are counted once."""
        with self._lock:
            self.state.merge_topics(source, into)
            self._flush()

    def stage_completed(self, stage: str | None = None) -> None:
        with self._lock:
            self.state.finish_stage(stage)
            self._flush()

    def complete(self) -> None:
        """Declare success. Refuses while confirmed work is still missing."""
        with self._lock:
            gap = self.state.unfinished()
            if gap and self.state.status != "empty":
                raise RuntimeError(f"Cannot mark the analysis complete: {gap}.")
            self.state.set_status("completed")
            self._flush()

    def fail(self, message: str = "") -> None:
        with self._lock:
            self.state.set_status("failed", message=message)
            self._flush()

    def interrupt(self) -> None:
        with self._lock:
            self.state.set_status("interrupted")
            self._flush()

    def emit(self, event: Mapping[str, Any]) -> None:
        """Dictionary form of the methods above, for events read from a log or queue."""
        e = dict(event)
        name = e.pop("event", None)
        if name == "stage_started":
            self.stage_started(e["stage"], e.get("total"), e.get("unit", "batches"), e.get("completed", 0))
        elif name == "progress":
            self.progress(e["completed"], e.get("total"), stage=e.get("stage"), in_flight=e.get("in_flight"))
        elif name == "result":
            self.result(e["review_id"], e.get("review", ""), e.get("topics") or e.get("topic") or (), e.get("quote"), e.get("opinion"), stage=e.get("stage"))
        elif name == "status":
            self.status(e["status"], e.get("detail"), resume_in=e.get("resume_in"), in_flight=e.get("in_flight"))
        elif name == "topics_merged":
            self.topics_merged(e["source"], e["into"])
        elif name == "stage_completed":
            self.stage_completed(e.get("stage"))
        elif name == "analysis_completed":
            self.complete()
        elif name == "failed":
            self.fail(e.get("message", ""))
        elif name == "interrupted":
            self.interrupt()
        else:
            raise ValueError(f"Unknown event {name!r}.")

    # -- internals -------------------------------------------------------------

    def _presentable(self, number: int, review: str, quote: str | None) -> dict[str, Any]:
        quoted = bool(quote)
        if self.mask_reviews:
            words = min(11, max(5, round(len(review.split()) / 4) * 4))  # a coarse band, not the length
            return {"masked": {"id": f"R-{number:04d}", "words": words}, "quoted": quoted, "text": "", "quote": ""}
        text = " ".join(review.split())
        quote = " ".join(quote.split()) if quote else ""
        if len(text) > 420:
            at = max(0, text.find(quote) - 200) if quote else 0
            text = ("… " if at else "") + text[at : at + 420] + " …"
        return {"text": text, "quote": quote if quote in text else "", "quoted": quoted}

    def _take_token(self) -> bool:
        now = time.monotonic()
        self._tokens = min(6.0, self._tokens + (now - self._tokens_at) * 4.0)
        self._tokens_at = now
        if self._tokens < 1:
            return False
        self._tokens -= 1
        return True

    def _flush(self, soon: bool = False) -> None:
        if self._transport is None:
            return
        wait = self.MIN_INTERVAL - (time.monotonic() - self._sent)
        if soon and wait > 0:
            if self._timer is None:  # trailing send, so the last update of a burst always arrives
                self._timer = threading.Timer(wait, self._late_flush)
                self._timer.daemon = True
                self._timer.start()
            return
        if self._timer:
            self._timer.cancel()
            self._timer = None
        self._sent = time.monotonic()
        self._transport.send_state(self.state.snapshot())

    def _late_flush(self) -> None:
        with self._lock:
            self._timer = None
            self._flush()


def _current_cell() -> str | None:
    """Stable id of the running notebook cell, when the front end provides one."""
    try:
        from IPython import get_ipython
        return get_ipython().get_parent()["metadata"].get("cellId")
    except Exception:  # not a notebook, or a front end that does not say
        return None


# ══ 5. Synthetic data ════════════════════════════════════════════════════════
# Fictional ride-hailing feedback. «…» marks the supporting quote.

_FEEDBACK: dict[str, dict[str, list[str]]] = {
    "Fare transparency": {
        "Final fares end up higher than the estimate": [
            "The final fare was «much higher than the original estimate».",
            "I was quoted {price} and «charged {price2} for the same route».",
            "Took the usual trip to {place} and the total «jumped by almost half at the end».",
            "The estimate said {price}. My receipt «said something else entirely».",
            "Why does the price «change after I have already accepted it»?",
            "Booked at {price}, paid {price2}. «Nobody explained the difference».",
            "The driver took a longer road and «I paid for his detour».",
        ],
        "Surge pricing appears without explanation": [
            "Prices «doubled at {time} with no warning» on the booking screen.",
            "It was not raining, not rush hour, and it «still charged surge».",
            "I refreshed once and «the fare went up {pct} percent».",
            "Surge is fine, but «tell me why and for how long».",
            "By the time I found my card the price «had climbed another {pct} percent».",
        ],
        "Fees are hard to understand before booking": [
            "There is a service fee, a platform fee, and «no explanation for either».",
            "I only found the airport surcharge «after the trip was over».",
            "A waiting fee showed up and «nobody could tell me what it was for».",
        ],
        "Upfront prices build trust": [
            "I like that I «know the exact price before I book».",
            "The quote to {place} «matched the receipt to the cent».",
            "No surprises at the end, «the total was exactly what I agreed to».",
        ],
    },
    "Driver reliability": {
        "Drivers cancel close to pickup": [
            "My driver «canceled right before reaching the pickup point».",
            "Three drivers in a row «accepted and then canceled» on me.",
            "Waited {min} minutes and the driver «canceled two streets away».",
            "He called to ask where I was going, then «canceled when I told him».",
            "Got canceled on twice before «I gave up and took the train».",
            "He arrived, looked at my suitcase, and «canceled without a word».",
            "I could see the car on my street when it «canceled for no reason».",
        ],
        "Accepted trips do not start moving": [
            "The car «sat in the same spot for {min} minutes» after accepting.",
            "The app said 4 minutes away for {min} minutes. «It never moved».",
            "My driver was clearly «finishing another trip first».",
            "The map showed the car «driving away from me for {min} minutes».",
            "Accepted in seconds, then «parked at a gas station».",
        ],
        "Dependable drivers keep customers loyal": [
            "Every driver this month has been «on time and polite».",
            "He «waited while I ran back for my bag». I will keep using this app.",
            "I use it every morning because it «has never made me late».",
            "Got me to {place} «with time to spare» on a holiday weekend.",
            "The driver «found a way around the closed road» without being asked.",
        ],
    },
    "Pickup accuracy": {
        "Drivers are sent to the wrong entrance": [
            "The app keeps «sending drivers to the wrong entrance».",
            "Every pickup at {place} ends with «a phone call to explain where I am».",
            "The driver went to the back gate «even though I typed the front lobby».",
            "I walked {min} minutes because the car was «on the other side of the building».",
            "Pickup at the station always sends them to «the taxi rank I cannot enter».",
        ],
        "Customers want a saved pickup point": [
            "I wish I could «specify a preferred pickup location».",
            "Please let me «save the exact door I use every day».",
            "A note for the driver would help. I «type the same directions every time».",
            "Let me «name my pickup spots» the way I name my contacts.",
        ],
    },
    "Map pin errors": {
        "Drivers are sent to the wrong entrance": [
            "The pin «drops across the street from where I am standing».",
            "I move the pin to the lobby and it «snaps back to the main road».",
            "GPS put me «inside the river next to {place}».",
        ],
    },
    "Customer support": {
        "Automated replies block a resolution": [
            "I contacted support three times and «received the same reply».",
            "Support answered in seconds with «a message that ignored my question».",
            "The chat bot «closed my ticket before I finished typing».",
            "I sent screenshots and «got the same template back».",
            "Every answer starts with sorry and «ends with a link I already tried».",
        ],
        "Reaching a person takes too long": [
            "It took {days} days to «hear back from an actual human».",
            "I left my phone in the car and «there was no number to call».",
            "I just want to «talk to someone who can fix it».",
            "My case was passed between {days} agents and «I explained it each time».",
        ],
        "Refunds are resolved quickly": [
            "I received my refund «surprisingly quickly».",
            "They fixed a double charge «in under ten minutes».",
            "Reported a wrong toll and «the money was back the same day».",
        ],
    },
    "App experience": {
        "The app freezes during booking": [
            "The app «freezes on the payment screen» about once a week.",
            "It «logged me out in the middle of a booking».",
            "Since the last update the map «takes {sec} seconds to load».",
            "I tapped confirm and «the screen went white for {sec} seconds».",
        ],
        "Rebooking a regular trip is effortless": [
            "Booking my commute again takes «two taps and I am done».",
            "The new home screen is cleaner. I «find everything faster now».",
        ],
        "Arrival notifications come too late": [
            "The arrival alert came «after the driver had already left».",
            "I was charged for waiting but «never got a notification».",
        ],
    },
    "Safety and comfort": {
        "Fast driving makes riders uneasy": [
            "The driver was «on his phone for most of the ride».",
            "He took the highway far too fast and «I held on the whole way».",
            "He ran a late yellow twice and «I asked him to slow down».",
        ],
        "Trip sharing makes night rides feel safer": [
            "Sharing my trip with my sister «makes late rides feel safe».",
            "I like that my family «can see where I am after {time}».",
        ],
        "Clean cars leave a strong impression": [
            "The car was «spotless and smelled like nothing at all».",
            "Quiet ride, clean seats, and «he asked about the temperature».",
        ],
    },
}
_WEIGHTS = {"Fare transparency": 26, "Driver reliability": 22, "Pickup accuracy": 12, "Map pin errors": 5, "Customer support": 17, "App experience": 11, "Safety and comfort": 7}
_LONG_OPENINGS = [
    "I have been a customer since the week this launched in my city and I recommend it to everyone I work with, so this is not a complaint I write lightly.",
    "My mother is seventy one and I set the app up for her last spring so that she could get to her appointments without waiting for me.",
    "We were four people with luggage, it was past midnight, and there were no taxis left outside the terminal when I opened the app.",
]
_SLOTS = {
    "place": ["the airport", "Central Station", "the university", "the hospital", "the mall", "my office", "the stadium"],
    "min": ["12", "15", "18", "20", "25", "35"], "sec": ["15", "20", "30"], "days": ["three", "four", "six"], "pct": ["30", "40", "60"],
    "time": ["8 pm", "9 pm", "11 pm", "midnight"], "price": ["$11", "$14", "$16", "$18"], "price2": ["$23", "$27", "$29", "$34"],
}


def _synthetic_reviews(total: int, rng: random.Random) -> list[dict[str, Any]]:
    """Reproducible fictional reviews, arranged so that repeats stay far apart."""
    pools: dict[tuple[str, str], list[str]] = {}

    def sentence(topic: str) -> tuple[str, str, str]:
        opinions = _FEEDBACK[topic]
        opinion = rng.choices(list(opinions), weights=[len(v) ** 1.3 for v in opinions.values()])[0]
        pool = pools.setdefault((topic, opinion), [])
        if not pool:
            pool.extend(rng.sample(opinions[opinion], len(opinions[opinion])))
        raw = pool.pop()
        for k, options in _SLOTS.items():
            raw = raw.replace("{" + k + "}", rng.choice(options)) if "{" + k + "}" in raw else raw
        return raw.replace("«", "").replace("»", ""), raw[raw.index("«") + 1 : raw.index("»")], opinion

    names, weights, out = list(_WEIGHTS), list(_WEIGHTS.values()), []
    for i in range(total):
        topic = rng.choices(names, weights=weights)[0]
        text, quote, opinion = sentence(topic)
        r = {"id": f"review_{i + 1:05d}", "topics": [topic], "quote": {topic: quote}, "opinion": {topic: opinion}}
        roll = rng.random()
        if roll < 0.12:  # mixed experience, two topics
            other = rng.choice([n for n in names if n != topic and {n, topic} != {"Pickup accuracy", "Map pin errors"}])
            more, r["quote"][other], r["opinion"][other] = sentence(other)
            text += " " + more
            r["topics"].append(other)
        elif roll < 0.16:
            text = rng.choice(_LONG_OPENINGS) + " " + text
        if rng.random() < 0.05:
            r["quote"] = {}  # extraction can legitimately find nothing
        out.append({**r, "review": text})
    return out


# ══ 6. Simulation ════════════════════════════════════════════════════════════

_SCENARIOS = ("default", "batch_only", "failure", "slow")


def _timeline(total: int, duration: float, seed: int, scenario: str) -> list[tuple[float, dict[str, Any]]]:
    """Every event of a simulated run, with the second it happens at."""
    rng = random.Random(seed)
    reviews = _synthetic_reviews(total, rng)
    ev: list[tuple[float, dict[str, Any]]] = []
    D = duration

    def add(at: float, event: str, **fields: Any) -> None:
        ev.append((at * D, {"event": event, **fields}))

    add(0.0, "status", status="initializing")
    add(0.025, "status", status="loading", detail=f"{total:,} synthetic review{'' if total == 1 else 's'}")
    plan = [("topic_discovery", 0.07, 0.36), ("quote_extraction", 0.41, 0.67), ("opinion_discovery", 0.70, 0.93)]
    for si, (stage, t0, t1) in enumerate(plan):
        order = list(reviews)
        rng.shuffle(order)  # concurrent requests finish out of order
        n = max(1, min(max(3, round(total / 5)), 40, total))
        cuts = sorted(rng.sample(range(1, total), n - 1)) if total > 1 else []
        batches = [order[a:b] for a, b in zip([0, *cuts], [*cuts, total])]
        lanes, ends = [0.0] * min(3, n), []
        for _ in batches:  # three workers, uneven latency
            i = lanes.index(min(lanes))
            lanes[i] += rng.lognormvariate(0, 0.45)
            ends.append(lanes[i])
        pause_at, pause = (0.45, 0.16) if stage == "quote_extraction" and D >= 12 else (2.0, 0.0)
        scale = lambda x: t0 + (t1 - t0) * (0.03 + 0.97 * ((x * (1 - pause)) + (pause if x > pause_at else 0)))
        by_batch = scenario == "batch_only"
        add(t0, "stage_started", stage=stage, total=n if by_batch else total, unit="batches" if by_batch else "reviews")
        add(t0 + 0.0001, "status", status="processing", detail=f"{min(3, n)} requests in flight" if n > 1 else "1 request in flight", in_flight=min(3, n))
        if pause:
            add(scale(pause_at) + 0.001, "status", status="rate_limited", resume_in=(t1 - t0) * pause * D, in_flight=0)
            add(scale(pause_at) + (t1 - t0) * pause * 0.94, "status", status="retrying", detail="Retrying 3 requests, attempt 2 of 5", in_flight=3)
        done = 0
        for k, (end, batch) in enumerate(sorted(zip(ends, batches), key=lambda p: p[0])):
            at = scale(end / max(ends))
            done += len(batch)
            if not by_batch:
                for j, r in enumerate(batch):
                    add(at + j * 1e-7, "result", stage=stage, review_id=r["id"], review=r["review"], topics=r["topics"],
                        quote=r["quote"] if si else None, opinion=r["opinion"] if si == 2 else None)
            left = min(3, n - k - 1)
            add(at + 2e-5, "progress", stage=stage, completed=(k + 1) if by_batch else done, in_flight=left)
            if stage == "quote_extraction" and scenario == "failure" and k + 1 >= 0.62 * n:
                add(at + 0.03, "status", status="retrying", detail="Retrying 3 requests, attempt 5 of 5")
                add(at + 0.09, "failed", message="The model returned 503 after 5 attempts. Finished batches are kept.")
                return sorted(ev, key=lambda e: e[0])
            if 0 < left and k == n // 3 and si == 2 and D >= 12:
                add(at + 3e-5, "status", status="waiting", detail="Waiting for the model", in_flight=left)
        if si != 1:
            add(t1 + 0.004, "status", status="consolidating", detail="Merging similar topics" if si == 0 else "Merging similar opinions", in_flight=0)
        if si == 0 and not by_batch:
            add(t1 + 0.024, "topics_merged", source="Map pin errors", into="Pickup accuracy")
        add(t1 + 0.035, "stage_completed", stage=stage)
    add(1.0, "analysis_completed")
    return sorted(ev, key=lambda e: e[0])


def simulate_progress(total_reviews: int = 100, duration: float = 30, *, theme: str = "dark", mask_reviews: bool = False,
                      show_details: bool = True, look: str = "type", seed: int = 7, scenario: str = "default", renderer: str = "auto") -> None:
    """Play a complete run with fictional reviews. No API key, no network, no cost.

    total_reviews  how many synthetic reviews to analyse (0 shows the empty state)
    duration       length of the run in seconds
    theme          "dark" (near-black panel) or "transparent" (your editor's own background)
    mask_reviews   keep review text in the kernel and show typeset stand-ins
    look           "type" (words and numbers only) or "line" (one thin line per topic)
    show_details   False leaves only the header and the progress line
    seed           same seed, same run
    scenario       "default", "batch_only", "failure" or "slow"

    Stop it with the notebook's stop button to see the interrupted state.
    """
    if isinstance(total_reviews, bool) or not isinstance(total_reviews, int) or total_reviews < 0:
        raise ValueError("total_reviews must be a whole number, 0 or more.")
    if not duration > 0 or math.isinf(duration):
        raise ValueError("duration must be a positive number of seconds.")
    if scenario not in _SCENARIOS:
        raise ValueError(f"scenario must be one of: {', '.join(_SCENARIOS)}.")
    ui = ProgressUI(total_reviews=total_reviews, theme=theme, mask_reviews=mask_reviews, show_details=show_details, look=look, renderer=renderer, _simulated=True)
    if total_reviews == 0:
        ui.state.set_status("empty")
        ui.show()
        return
    events = _timeline(total_reviews, duration * (3 if scenario == "slow" else 1), seed, scenario)
    ui.show()
    start = time.monotonic()
    try:
        for at, event in events:
            while (wait := start + at - time.monotonic()) > 0:
                time.sleep(min(wait, 0.1))  # short naps, so the stop button reacts at once
            ui.emit(event)
    except KeyboardInterrupt:
        ui.interrupt()


# ══ 7. Frontend ══════════════════════════════════════════════════════════════


def _js(value: Any) -> str:
    """JSON that is safe inside a <script> element."""
    return json.dumps(value).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def _engine_source() -> str:
    return f"const CSS_TEXT = {json.dumps(_CSS)};\nconst FONTS = {json.dumps(_FONTS)};\n{_ENGINE_JS}"


def frontend_module() -> str:
    """The ES module that anywidget loads."""
    return _engine_source() + _WIDGET_JS


def standalone_markup(key: str, config: dict[str, Any], state: dict[str, Any]) -> str:
    """The same engine as a self-contained HTML fragment."""
    return (f'<div id="{key}"></div><script>(() => {{\n{_engine_source()}\nconst host = document.getElementById({_js(key)});\n'
            f"clearHostBackground(host);\nconst engine = new Engine(host, {_js(config)});\nengine.receive({_js(state)});\n"
            f"(window.__cpd = window.__cpd || {{}})[{_js(key)}] = engine;\n}})();</script>")


_WIDGET_JS = r"""
export default () => {
  // Called once per widget. Results that arrive before the first view exists wait here.
  let early = [];
  return {
    initialize({ model }) {
      model.on('msg:custom', m => { if (early && m && m.type === 'result' && early.length < 8) early.push(m.item); });
    },
    render({ model, el }) {
      clearHostBackground(el);
      requestAnimationFrame(() => clearHostBackground(el));
      const host = document.createElement('div');
      el.appendChild(host);
      const engine = new Engine(host, model.get('run_config'));
      const onState = () => engine.receive(model.get('snapshot'));
      const onMessage = m => { if (m && m.type === 'result') engine.result(m.item); };
      model.on('change:snapshot', onState);
      model.on('msg:custom', onMessage);
      onState();
      const waiting = early || [];
      early = null;
      waiting.forEach(item => engine.result(item));
      return () => { model.off('change:snapshot', onState); model.off('msg:custom', onMessage); engine.destroy(); };
    },
  };
};
"""

_CSS = r"""
:host{all:initial;display:block;contain:content}
.cpd{position:relative;overflow:hidden;border-radius:8px;background:var(--bg);color:var(--ink);
  font:400 15px/24px "CPD Sans",-apple-system,"SF Pro Text","Segoe UI",sans-serif;letter-spacing:0;word-spacing:.06em;
  -webkit-font-smoothing:antialiased;text-align:left;user-select:text;
  --bg:#070908;--ink:#f1f3ef;--mut:#a1a7a2;--dim:#7e857f;--accent:#3ddc97;--soft:#a0eccb}
.cpd.transparent{background:transparent}
.cpd *{box-sizing:border-box}
.abs{position:absolute;left:0;top:0;white-space:nowrap;will-change:transform,opacity}
canvas{position:absolute;left:0;top:0;pointer-events:none}
.num{font:500 46px/48px "CPD Num","CPD Sans",-apple-system,"SF Pro Display",sans-serif;letter-spacing:0}
.num .g{text-align:center}
.pct{font:500 21px/24px "CPD Num","CPD Sans",-apple-system,sans-serif;color:var(--accent)}
.title,.sub{overflow:hidden;text-overflow:ellipsis}
.title{font-weight:500;font-size:15px;line-height:20px}
.sub,.meta2{font-size:12.5px;line-height:16px;color:var(--mut);letter-spacing:0}
.right{right:0;left:auto;text-align:right}
.count{font-weight:500;font-size:15px;line-height:20px;font-feature-settings:"tnum"}
.count i{font-style:normal;font-weight:400;color:var(--dim)}
.time{font:400 11.5px/16px "CPD Mono",ui-monospace,"SF Mono",Menlo,monospace;color:var(--dim)}
.head{font-size:12px;line-height:16px;color:var(--dim);letter-spacing:.002em}
.row{height:24px}
.txt{position:absolute;left:0;top:0;width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.txt .q{position:relative;color:var(--ink)}
.txt .veil.q{color:var(--ink)}
.txt .q i{position:absolute;left:0;right:0;bottom:-3px;height:1.5px;background:linear-gradient(90deg,#1c9c6c,#3ddc97 70%,#ceffe6);transform-origin:0 50%;transform:scaleX(0)}
.id{font:400 12px/24px "CPD Mono",ui-monospace,"SF Mono",Menlo,monospace;color:var(--mut);margin-right:14px}
.veil{letter-spacing:.17em;color:var(--mut)}
.meta{position:absolute;left:0;top:23px;right:0;font-size:13px;line-height:18px;color:var(--mut);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.meta b{font-weight:400;color:var(--soft)}
.meta u{text-decoration:none;color:var(--ink);margin-left:10px}
.topic{font-size:13.5px;line-height:20px;overflow:hidden;text-overflow:ellipsis}
.tn{font-size:13px;line-height:20px;color:var(--mut);text-align:right}
.type .topic+.tn{font-size:15px;font-weight:500;color:var(--ink)}
.op{font-size:14px;line-height:20px;overflow:hidden;text-overflow:ellipsis}
.hit{position:absolute;left:0;top:0;background:none;border:0;padding:0;margin:0;cursor:default;border-radius:4px;outline:none}
.hit:focus-visible{box-shadow:0 0 0 1px rgba(241,243,239,.35)}
.seg{font-size:12px;line-height:16px}
.vh{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
"""

_ENGINE_JS = r"""
// ─────────────────────────────────────────────────────────────────────────
//  Conversation Pattern Discovery: progress engine (no dependencies)
//
//  Layers, top to bottom:
//    motion helpers   critically damped springs, easing, text faders, digits
//    Engine.receive   state in   (absolute snapshots + sampled results)
//    Engine.step      animation  (one time-based update per frame)
//    Engine.paint     rendering  (DOM transforms for text, canvas for lines)
//
//  Rule that everything here follows: what is drawn may lag behind the
//  confirmed numbers, and is never ahead of them.
// ─────────────────────────────────────────────────────────────────────────
const TERMINAL = { completed: 1, failed: 1, interrupted: 1, empty: 1 };
const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
const lerp = (a, b, t) => a + (b - a) * t;
const ramp = (t, a, b) => clamp((t - a) / (b - a), 0, 1);
const smooth = t => t * t * (3 - 2 * t);
const outQuint = t => 1 - Math.pow(1 - t, 5);
const inOut = t => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
const mix = (a, b, t) => [lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)];
const rgba = (c, a) => `rgba(${c[0] | 0},${c[1] | 0},${c[2] | 0},${a.toFixed(3)})`;
const fmt = new Intl.NumberFormat('en-US');
const C = {
  ink: [241, 243, 239], faint: [84, 91, 87], hot: [61, 220, 151], mint: [206, 255, 230],
  groups: [[61, 220, 151], [160, 236, 203], [104, 150, 131], [78, 98, 90]],
};

// Critically damped spring. Numerically stable for any dt, no overshoot.
class Spring {
  constructor(x = 0, time = 0.3) { this.x = x; this.v = 0; this.to = x; this.time = time; }
  step(dt) {
    const w = 2 / this.time, k = w * dt, e = 1 / (1 + k + 0.48 * k * k + 0.235 * k * k * k);
    const c = this.x - this.to, m = (this.v + w * c) * dt;
    this.v = (this.v - w * m) * e;
    this.x = this.to + (c + m) * e;
    if (Math.abs(this.x - this.to) < 0.0008 && Math.abs(this.v) < 0.004) { this.x = this.to; this.v = 0; return false; }
    return true;
  }
  snap(v = this.to) { this.x = this.to = v; this.v = 0; }
}

const el = (tag, cls, parent) => {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (parent) parent.appendChild(n);
  n._s = {};
  return n;
};
// Write a style only when it changes, so idle frames touch nothing.
const css = (n, k, v) => { if (n._s[k] !== v) { n._s[k] = v; n.style[k] = v; } };
const place = (n, x, y, a) => {
  css(n, 'transform', `translate3d(${x.toFixed(2)}px,${y.toFixed(2)}px,0)`);
  if (a !== undefined) { css(n, 'opacity', a < 0.004 ? '0' : a.toFixed(3)); css(n, 'visibility', a < 0.004 ? 'hidden' : 'visible'); }
};

// A band of light crosses a run of text once. p goes 0 to 1; at rest the text
// is an ordinary colour again, so nothing is left to repaint.
const gleam = (n, p, base) => {
  if (p <= 0 || p >= 1) { css(n, 'backgroundImage', 'none'); css(n, 'webkitTextFillColor', 'currentcolor'); return; }
  const c = rgba(base, 1), m = -30 + 160 * p, at = v => v.toFixed(1) + '%';
  css(n, 'webkitBackgroundClip', 'text'); css(n, 'backgroundClip', 'text'); css(n, 'webkitTextFillColor', 'transparent');
  css(n, 'backgroundImage', `linear-gradient(90deg,${c} ${at(m - 34)},${rgba(C.hot, 1)} ${at(m - 9)},${rgba(C.mint, 1)} ${at(m)},${c} ${at(m + 7)})`);
};

// One line of text that dissolves when its meaning changes. `key` lets a
// countdown update in place without re-triggering the dissolve.
class Fader {
  constructor(node, y = 4) { this.n = node; this.a = 0; this.cur = ''; this.key = null; this.next = ['', '']; this.dy = y; this.off = 0; }
  set(text, key = text) {
    this.next = [text, key];
    if (key === this.key && text !== this.cur) { this.cur = text; this.n.textContent = text; }
  }
  step(dt, instant) {
    const [text, key] = this.next;
    if (key !== this.key) {
      this.a = instant ? 0 : Math.max(0, this.a - dt / 0.13);
      this.off = -this.dy * (1 - this.a);
      if (this.a > 0) return true;
      this.key = key; this.cur = text; this.n.textContent = text;
    }
    if (this.a < 1 && this.cur) {
      this.a = instant ? 1 : Math.min(1, this.a + dt / 0.26);
      this.off = this.dy * (1 - outQuint(this.a));
      return true;
    }
    return false;
  }
}

// Percentage. Each decimal place owns a fixed-width slot. A changed digit
// leaves before its successor settles, so glyphs do not pile up. When the value
// changes faster than the eye can follow, it simply counts.
class Digits {
  constructor(parent) {
    this.places = [0, 1, 2].map(() => ({ nodes: [el('span', 'abs g', parent), el('span', 'abs g', parent)], front: 0, cur: '', t: 1, x: new Spring(0, 0.2), a: new Spring(0, 0.14) }));
    this.pct = el('span', 'abs pct', parent); this.pct.textContent = '%';
    this.px = new Spring(0, 0.2); this.w = 28; this.value = -1; this.len = 1; this.at = -9;
  }
  set(v, now, instant) {
    if (v === this.value) return;
    const s = String(v), fast = now - this.at < 0.26; this.value = v; this.len = s.length; this.at = now;
    this.places.forEach((p, i) => {
      const ch = i < s.length ? s[s.length - 1 - i] : '';
      p.a.to = ch ? 1 : 0; p.x.to = ch ? (s.length - 1 - i) * this.w : 0;
      if (ch && !p.cur) p.x.snap();
      if (ch && ch !== p.cur) {
        const still = instant || !p.cur || fast;
        if (still) { p.nodes[p.front].textContent = ch; p.t = 1; } else { p.front ^= 1; p.nodes[p.front].textContent = ch; p.t = 0; }
      }
      p.cur = ch;
      if (instant) { p.x.snap(); p.a.snap(); }
    });
    this.px.to = s.length * this.w + 2; if (instant) this.px.snap();
  }
  step(dt) {
    let live = this.px.step(dt);
    for (const p of this.places) { live = p.x.step(dt) || live; live = p.a.step(dt) || live; if (p.t < 1) { p.t = Math.min(1, p.t + dt / 0.3); live = true; } }
    return live;
  }
  paint(alpha) {
    for (const p of this.places) {
      const inn = ramp(p.t, 0.26, 1), out = ramp(p.t, 0, 0.4);
      place(p.nodes[p.front], p.x.x, (1 - outQuint(inn)) * 9, p.a.x * alpha * smooth(Math.min(1, inn * 1.6)));
      place(p.nodes[p.front ^ 1], p.x.x, -smooth(out) * 8, p.t < 1 ? p.a.x * alpha * (1 - out) : 0);
    }
    place(this.pct, this.px.x, 18, alpha);
  }
}

class Engine {
  constructor(host, config, opts = {}) {
    this.cfg = config; this.o = opts;
    this.now = opts.now || (() => performance.now() / 1000);
    this.wall = opts.wall || (() => Date.now() / 1000);
    this.raf = opts.raf || (f => requestAnimationFrame(f));
    this.caf = opts.caf || (h => cancelAnimationFrame(h));
    this.stages = config.stages;
    this.details = config.show_details !== false;
    this.S = null; this.recv = 0; this.hidden = 0; this.handle = 0; this.dead = false; this.last = 0;
    this.stage = -1; this.hold = 0; this.arrive = 0.8; this.lastProg = 0;
    this.count = new Spring(0, 0.6); this.total = new Spring(0, 0.4);
    this.numA = new Spring(0, 0.16); this.titleX = new Spring(0, 0.3);
    this.done = new Spring(0, 0.45); this.fieldA = new Spring(0, 0.3); this.bodyA = new Spring(0, 0.35);
    this.intro = new Spring(0, 0.5); this.introT = 0;
    this.segs = this.stages.map(() => new Spring(0, 0.42));
    this.slots = new Map(); this.backlog = []; this.nextIdx = 0; this.cur = -1; this.cursor = new Spring(-1, 0.2); this.lead = new Spring(-1, 0.16);
    this.focusT = 0; this.pend = {}; this.flights = []; this.topics = new Map(); this.px = null; this.finT = 0; this.batchT = 9; this.batchN = 0; this.asLine = config.look === 'line'; this.rankAt = 0; this.sel = null;
    this.reduceQ = typeof matchMedia === 'function' ? matchMedia('(prefers-reduced-motion: reduce)') : { matches: false };
    this.abort = new AbortController();
    this.build(host);
    this.layout(host.clientWidth || 900);
    this.watch(host);
    fontsReady().then(() => { if (!this.dead) { this.measure(); this.layout(this.W); this.wake(); } });
    this.wake();
  }

  // ── construction ────────────────────────────────────────────────────────
  build(host) {
    const sh = this.sh = host.shadowRoot || host.attachShadow({ mode: 'open' });
    sh.innerHTML = '';
    el('style', '', sh).textContent = CSS_TEXT;
    const r = this.root = el('div', 'cpd' + (this.cfg.theme === 'transparent' ? ' transparent' : '') + (this.asLine ? '' : ' type'), sh);
    r.setAttribute('role', 'group'); r.setAttribute('aria-label', 'Analysis progress');
    this.canvas = el('canvas', '', r); this.canvas.setAttribute('aria-hidden', 'true'); this.g = this.canvas.getContext('2d');
    this.num = el('div', 'abs num', r); this.num.setAttribute('aria-hidden', 'true'); this.digits = new Digits(this.num);
    this.title = new Fader(el('div', 'abs title', r)); this.sub = new Fader(el('div', 'abs sub', r));
    this.countN = el('div', 'abs right count', r); this.countA = document.createTextNode(''); this.countB = el('i');
    this.countN.append(this.countA, this.countB);
    this.time = el('div', 'abs right time', r);
    this.headL = new Fader(el('div', 'abs head', r)); this.headT = new Fader(el('div', 'abs head', r)); this.headR = new Fader(el('div', 'abs right head', r));
    this.stream = el('div', '', r);
    this.rows = Array.from({ length: 7 }, () => {
      const n = el('div', 'abs row', this.stream), txt = el('div', 'txt', n), meta = el('div', 'meta', n);
      const pre = el('span', '', txt), q = el('span', 'q', txt), post = el('span', '', txt);
      return { n, txt, meta, pre, q, post, u: null, idx: null, a: new Spring(0, 0.18) };
    });
    this.batch = ['Finished', 'Running', 'Waiting'].map(s => { const n = el('div', 'abs op', r); n.textContent = s; return { n, c: el('div', 'abs tn', r) }; });
    this.lead5 = Array.from({ length: 6 }, () => ({ n: el('div', 'abs op', r), c: el('div', 'abs tn', r), a: new Spring(0, 0.2), text: '', tone: 0 }));
    this.labels = this.stages.map(s => { const n = el('div', 'abs seg', r); n.textContent = s.label; return n; });
    this.bar = el('div', 'vh', r); this.bar.setAttribute('role', 'progressbar'); this.bar.setAttribute('aria-valuemin', 0); this.bar.setAttribute('aria-valuemax', 100);
    this.live = el('div', 'vh', r); this.live.setAttribute('aria-live', 'polite');
  }
  measure() {
    const p = el('span', 'abs count', this.num); p.style.font = 'inherit'; p.textContent = '0000000000'; p.style.visibility = 'hidden';
    this.digits.w = p.getBoundingClientRect().width / 10 || 28; p.remove();
    for (const d of this.digits.places) for (const n of d.nodes) n.style.width = this.digits.w + 'px';
    const v = this.digits.value; this.digits.value = -1; if (v >= 0) this.digits.set(v, 0, true);
    this.labelW = this.labels.map(n => Math.ceil(n.getBoundingClientRect().width));
    this.g.font = '400 15px "CPD Sans",-apple-system,sans-serif'; if ('wordSpacing' in this.g) this.g.wordSpacing = '0.9px';
    for (const r of this.rows) if (r.idx !== null) this.fillRow(r, this.slots.get(r.idx));
  }
  watch(host) {
    const sig = { signal: this.abort.signal };
    this.ro = new ResizeObserver(e => { const w = Math.round(e[0].contentRect.width); if (w > 40 && w !== this.W) { this.layout(w); this.wake(); } });
    this.ro.observe(host);
    this.visible = true;
    this.io = new IntersectionObserver(e => {
      const v = e[e.length - 1].isIntersecting;
      if (v === this.visible) return;
      this.visible = v;
      if (v) this.wake(); else { this.caf(this.handle); this.handle = 0; }
    });
    if (!this.o.now) this.io.observe(host);
    this.reduceQ.addEventListener && this.reduceQ.addEventListener('change', () => this.wake(), sig);
    // When finished, a topic can be opened to list its own opinions.
    const pick = e => {
      if (!this.S || !TERMINAL[this.S.status] || this.done.to !== 1) return;
      const r = this.root.getBoundingClientRect(), y = e.clientY - r.top, x = e.clientX - r.left;
      let id = null;
      for (const t of this.topics.values()) if (t.vis && x > this.L.lx - 12 && Math.abs(y - (this.L.ly + t.y.to + 10)) < this.L.lh / 2) id = t.id;
      this.select(id);
    };
    this.root.addEventListener('pointermove', pick, sig);
    this.root.addEventListener('pointerleave', () => this.select(null), sig);
  }
  select(id) { if (id !== this.sel) { this.sel = id; this.wake(); } }

  layout(W) {
    this.W = W;
    const narrow = W < 640, pad = W < 480 ? 16 : 24, L = this.L = { W, pad, narrow, w: W - pad * 2 };
    L.ny = 20; L.body = L.ny + 48 + 24; L.rowH = narrow ? 28 : 31; L.meta = 23;
    L.above = narrow ? 1 : 2; L.sy = L.body + 25;
    if (narrow) {
      L.sw = L.w; L.lx = pad; L.lw = L.w; L.rowsN = 4; L.lh = 26;
      L.sh = L.rowH * 3 + L.meta; L.hy2 = L.sy + L.sh + 12; L.ly = L.hy2 + 23; L.bottom = L.ly + L.rowsN * L.lh;
    } else {
      L.sw = Math.round(L.w * (W < 820 ? 0.52 : 0.56)); const g = W < 820 ? 28 : 48;
      L.lx = pad + L.sw + g; L.lw = L.w - L.sw - g; L.rowsN = 6;
      L.sh = L.rowH * 5 + L.meta; L.lh = L.sh / 6; L.hy2 = L.body; L.ly = L.sy; L.bottom = L.sy + L.sh;
    }
    L.cntW = 38; L.nameW = Math.round(clamp(L.lw * 0.46, 104, 190));
    if (!this.asLine) L.nameW = L.lw - L.cntW - 92; // no line to make room for
    L.mx = L.lx + L.nameW + 14; L.mw = L.lw - L.nameW - 14 - L.cntW;
    this.sizeBody();
    for (const r of this.rows) { css(r.n, 'width', L.sw + 'px'); if (r.idx !== null) this.fillRow(r, this.slots.get(r.idx)); }
    for (const t of this.topics.values()) { css(t.n, 'width', L.nameW + 'px'); css(t.c, 'width', L.cntW + 'px'); }
    this.relayout = true;
  }
  sizeBody() {
    const L = this.L; if (!L) return;
    const body = this.details && !(this.S && this.S.status === 'empty');
    L.line = body ? L.bottom + 20 : L.ny + 48 + 22; L.H = L.line + 14 + 16 + 16;
    const dpr = this.o.dpr || Math.min(3, (typeof devicePixelRatio === 'number' && devicePixelRatio) || 1);
    if (this.canvas.width !== Math.round(L.W * dpr) || this.canvas.height !== Math.round(L.H * dpr)) {
      this.canvas.width = Math.round(L.W * dpr); this.canvas.height = Math.round(L.H * dpr);
      this.canvas.style.width = L.W + 'px'; this.canvas.style.height = L.H + 'px';
      this.g.font = '400 15px "CPD Sans",-apple-system,sans-serif'; if ('wordSpacing' in this.g) this.g.wordSpacing = '0.9px';
    }
    this.dpr = dpr; css(this.root, 'height', L.H + 'px');
    this.showBody = body;
  }

  // ── events in ───────────────────────────────────────────────────────────
  receive(snap) {
    if (this.dead || !snap || (this.S && snap.seq <= this.S.seq && snap.run === this.S.run)) return;
    const first = !this.S, t = this.now();
    // Smooth over the real rhythm of confirmations: long gaps glide, bursts do not stutter.
    const p = snap.progress[snap.stage], q = this.S && this.S.progress[snap.stage];
    if (p && q && p.completed > q.completed) { this.arrive = lerp(this.arrive, clamp(t - this.lastProg, 0.1, 3), 0.35); this.lastProg = t; }
    this.S = snap; this.recv = t;
    if (first) {
      // Joining late, or reopening a saved notebook: show the present, do not replay the past.
      this.orphan = !TERMINAL[snap.status] && this.wall() - snap.ts > 90;
      const late = snap.stage > 0 || (p && p.completed > p.total * 0.05) || TERMINAL[snap.status];
      if (late) { this.stage = snap.stage; this.enterStage(snap.stage); this.count.snap(p ? p.completed : 0); this.total.snap(p ? p.total : 0); this.jump = true; }
    }
    this.sizeBody(); this.wake();
  }
  result(item) {
    if (this.dead || !this.details || this.reopened) return;
    if (item.stage < this.stage) return;
    for (const id of item.topics) this.pend[id] = (this.pend[id] || 0) + 1;
    this.backlog.push(item);
    if (this.backlog.length > 10) this.release(this.backlog.splice(1, 1)[0]);
    this.wake();
  }
  release(item) { if (item.freed) return; item.freed = true; for (const id of item.topics) if (this.pend[id]) this.pend[id]--; }

  // ── life cycle ──────────────────────────────────────────────────────────
  wake() { if (!this.handle && !this.dead && this.visible !== false) this.handle = this.raf(() => this.frame()); }
  frame() {
    this.handle = 0;
    if (this.dead) return;
    if (!this.root.isConnected && this.seen) { this.handle = this.o.now ? 0 : setTimeout(() => { this.handle = 0; this.wake(); }, 500); if (++this.lost > 20) this.destroy(); return; }
    this.seen = this.root.isConnected; this.lost = 0;
    const t = this.now(); let dt = t - (this.last || t);
    // Back from a hidden tab or a scrolled-away cell: settle, do not fast-forward.
    if (dt > 1) { this.jump = true; dt = 0.016; }
    // Nothing is moving except the idle pulse: half rate is indistinguishable and cheaper.
    if (this.idle && dt < 0.03) { this.handle = this.raf(() => this.frame()); return; }
    this.last = t; dt = Math.min(dt, 0.05);
    const c0 = this.o.stats ? performance.now() : 0;
    const moving = this.step(dt, t); this.paint(t);
    if (this.o.stats) this.o.stats(performance.now() - c0);
    this.jump = false;
    const ended = this.S && (TERMINAL[this.S.status] || this.orphan);
    this.idle = !moving;
    if (moving || !ended) this.handle = this.raf(() => this.frame());
  }
  destroy() {
    if (this.dead) return;
    this.dead = true; this.caf(this.handle); clearTimeout(this.handle); this.abort.abort(); this.ro.disconnect(); this.io.disconnect();
    this.canvas.width = this.canvas.height = 0; this.slots.clear(); this.backlog.length = 0; this.topics.clear(); this.sh.innerHTML = '';
  }

  // ── animation ───────────────────────────────────────────────────────────
  kind(i = this.stage) { return i >= 0 && this.stages[i] ? this.stages[i].kind : 'none'; }
  reached(kind) { for (let i = 0; i <= this.stage; i++) if (this.kind(i) === kind) return true; return false; }
  prog(i = this.stage) { return (this.S && this.S.progress[i]) || null; }
  enterStage(i) {
    for (const it of this.backlog) if (it.stage < i) this.release(it);
    this.backlog = this.backlog.filter(it => it.stage >= i);
    for (const [k, it] of this.slots) if (k > this.cur && it.stage < i) { it.gone = true; this.release(it); }
    this.segs.forEach((s, k) => { s.on = k === i; });
    this.arrive = 0.8; this.lastProg = this.now();
    if (this.stages[i]) this.live.textContent = `${this.stages[i].title}. Stage ${i + 1} of ${this.stages.length}.`;
  }
  step(dt, t) {
    const S = this.S, L = this.L; if (!S) return false;
    const instant = this.jump || this.reduceQ.matches, sp = s => (instant ? (s.x !== s.to && (s.snap(), true)) : s.step(dt));
    let live = !!this.relayout || instant; this.relayout = false;
    const stopped = S.status === 'failed' || S.status === 'interrupted';

    // Stage hand-over: finish what is on screen, hold a beat, then move on.
    let p = this.prog();
    if (S.stage > this.stage) {
      const settled = this.stage < 0 || !p || !p.total || this.count.x >= p.completed - 0.001;
      if (settled) this.hold += dt;
      if (instant || stopped || (settled && this.hold > (this.stage < 0 ? 0 : 0.55)) || S.stage > this.stage + 1) {
        this.fadeNum = this.stage >= 0 && !instant; this.stage = instant || stopped ? S.stage : this.stage + 1; this.hold = 0;
        this.enterStage(this.stage); this.count.snap(0); this.total.snap(0); p = this.prog(); if (instant && p) this.count.snap(p.completed);
      }
      live = true;
    }
    const lagging = S.stage > this.stage, known = !!(p && p.total > 0);

    // Confirmed progress. The spring approaches from below and is clamped.
    if (known) {
      this.count.to = Math.min(p.completed, p.total);
      this.count.time = lagging || p.completed >= p.total || TERMINAL[S.status] ? 0.28 : clamp(this.arrive * 0.75, 0.22, 1.6);
      if (sp(this.count)) live = true;
      if (this.count.x > this.count.to) this.count.snap();
    }
    // A stage can discover more work half-way. The percentage then glides to the new share.
    if (known) { this.total.to = p.total; if (!this.total.x) this.total.snap(); live = sp(this.total) || live; }
    const frac = known ? Math.min(this.count.x / this.total.x, this.count.x >= p.total ? 1 : 0.999) : 0;
    if (this.fadeNum) { this.numA.to = 0; if (this.numA.x < 0.03) this.fadeNum = false; }
    if (!this.fadeNum) { this.numA.to = known && S.status !== 'empty' ? 1 : 0; this.digits.set(known ? (frac >= 1 ? 100 : Math.floor(frac * 100 + 1e-6)) : 0, t, instant || this.numA.x < 0.05); }
    live = sp(this.numA) || live; live = this.digits.step(instant ? 1 : dt) || live;
    this.titleX.to = known && S.status !== 'empty' ? this.digits.w * Math.max(2, this.digits.len) + 44 : 0;
    live = sp(this.titleX) || live;

    // Words.
    const st = this.stages[this.stage], [title, sub, key] = this.words(S, st, p, lagging);
    this.title.set(title); this.sub.set(sub, key);
    const kind = this.kind(), fin = S.status === 'completed' && !lagging && this.count.x >= this.count.to && (this.hold += dt) > 0.7 || (S.status === 'completed' && instant);
    this.finished = fin;
    const nTop = this.topics.size;
    const first = st || (this.intro.to ? this.stages[0] : null);
    this.headL.set(!first ? '' : !st ? first.feed : fin && nTop ? (this.sel ? 'Opinions in this topic' : L.narrow ? 'Opinions in the largest topic' : 'Leading opinion') : this.fieldA.to ? p.unit[0].toUpperCase() + p.unit.slice(1) : st.feed, fin && nTop ? 'f' + !!this.sel : this.fieldA.to ? 'field' : first && first.feed);
    const heads = !this.fieldA.to || nTop;
    this.headT.set(first && heads ? (nTop > L.rowsN ? `Top ${L.rowsN} of ${nTop} topics` : 'Topic') : '', !heads ? '' : nTop > L.rowsN ? 'top' : 'topic');
    this.headR.set(!first ? '' : !heads ? (S.status === 'completed' ? '' : 'No review-level results reported yet') : !this.asLine || fin || kind === 'assign' || kind === 'none' || kind === 'generic' ? 'Reviews' : kind === 'evidence' ? 'White has a quote' : 'Split by opinion');
    if (fin) this.finT += dt; if (fin && this.finT < 1.8) live = true;
    for (const f of [this.title, this.sub, this.headL, this.headT, this.headR]) live = f.step(dt, instant) || live;

    // Body composition: stream, batch field, or finished table.
    this.bodyA.to = this.showBody && this.stage >= 0 ? 1 : 0; this.done.to = fin ? 1 : 0;
    this.fieldA.to = known && !p.results && (p.completed > 0 || !nTop) && (!fin || !nTop) && !this.slots.size && !(S.stage > this.stage && nTop) && (p.unit !== 'reviews' || p.completed > 0) ? 1 : 0;
    this.intro.to = this.showBody && this.stage < 0 && S.reviews > 0 && S.status !== 'initializing' && !TERMINAL[S.status] ? 1 : 0; if (this.intro.to || this.intro.x) this.introT += dt;
    for (const s of [this.bodyA, this.done, this.fieldA, this.intro]) live = sp(s) || live;

    live = this.stepStream(dt, instant, stopped || fin) || live;
    live = this.stepLedger(dt, t, instant, S, lagging) || live;
    live = this.stepFlights(dt, instant) || live;
    live = this.stepList(dt, instant, fin) || live;

    // One line, one segment per stage. The active stage takes the room.
    const lw = this.labelW || this.labels.map(() => 50), n = this.segs.length, stub = i => (L.narrow ? 14 : lw[i] + 4);
    const act = clamp(this.stage, 0, n - 1), rest = L.w - (n - 1) * 10 - this.segs.reduce((a, _, i) => a + (i === act ? 0 : stub(i)), 0);
    this.segs.forEach((s, i) => { s.to = i === act ? rest : stub(i); if (!s.x || this.segW !== L.W) s.snap(); live = sp(s) || live; });
    this.segW = L.W;
    if (known) { const v = Math.floor(frac * 20) * 5; if (this.bar._v !== v) { this.bar._v = v; this.bar.setAttribute('aria-valuenow', v); } }
    return live;
  }
  words(S, st, p, lagging) {
    const u = n => `${fmt.format(n)} ${n === 1 ? (p ? p.unit : 'reviews').replace(/(ch|sh|x|s)es$/, '$1').replace(/s$/, '') : p ? p.unit : 'reviews'}`;
    const at = p && p.total ? `Stopped at ${fmt.format(p.completed)} of ${u(p.total)}` : 'Stopped before processing began';
    if (this.orphan) return ['Session ended', `${at}. Run the cell again to continue.`, 'orphan'];
    if (S.status === 'empty') return ['No reviews to analyze', 'The input has no rows. Check the file and run the cell again.', 'empty'];
    if (S.status === 'failed') return ['Analysis failed', S.message ? `${at}. ${S.message}` : at, 'failed'];
    if (S.status === 'interrupted') return ['Analysis interrupted', `${at}.`, 'interrupted'];
    if (!lagging && S.status === 'completed') {
      const T = S.topics.length, O = S.topics.reduce((a, x) => a + (x.on || 0), 0);
      return ['Analysis complete', T ? `${fmt.format(T)} topic${T === 1 ? '' : 's'}${O ? ` and ${fmt.format(O)} opinion${O === 1 ? '' : 's'}` : ''} from ${fmt.format(S.reviews)} review${S.reviews === 1 ? '' : 's'}` : u(p ? p.total : S.reviews), 'completed'];
    }
    const title = st ? st.title : S.status === 'loading' ? 'Loading reviews' : S.status === 'checkpoint' ? 'Loading checkpoint' : 'Preparing analysis';
    if (lagging) return [title, st ? 'Stage complete' : '', 'lag'];
    const quiet = this.now() - this.recv;
    if (quiet > 40) return [title, `No update for ${this.clock(quiet)}`, 'quiet'];
    if (S.status === 'rate_limited') {
      const left = S.resume_at ? Math.ceil(S.resume_at - this.wall()) : 0;
      return [title, left > 0 ? `Rate limited. Resuming in ${left}s` : 'Rate limited. Waiting for quota', 'rate'];
    }
    const base = { processing: 'Reading reviews', waiting: 'Waiting for the model', retrying: 'Retrying a request', consolidating: 'Merging similar results', checkpoint: 'Restoring saved results', loading: '', initializing: '' }[S.status];
    return [title, S.detail || base || '', S.status + (S.detail_key || '')];
  }
  clock(s) { s = Math.max(0, Math.floor(s)); const m = Math.floor(s / 60), h = Math.floor(m / 60); return (h ? h + ':' + String(m % 60).padStart(2, '0') : m) + ':' + String(s % 60).padStart(2, '0'); }

  stepStream(dt, instant, stopped) {
    let live = false;
    for (const [k, it] of this.slots) if (it.gone) { const r = this.rows.find(r => r.idx === k); if (!r || r.a.x < 0.01) { this.slots.delete(k); if (r) r.idx = null; } }
    if (![...this.slots.values()].some(i => i.gone)) {
      this.nextIdx = Math.max(this.nextIdx, this.cur + 1); while (this.nextIdx > this.cur + 1 && !this.slots.has(this.nextIdx - 1)) this.nextIdx--;
      while (this.nextIdx <= this.cur + 2 && this.backlog.length && this.backlog[0].stage === this.stage) this.slots.set(this.nextIdx++, this.backlog.shift());
    }
    this.focusT += dt;
    const next = this.slots.get(this.cur + 1), pace = this.backlog.length > 2 ? 1.5 : 1.9;
    if (next && !next.gone && !stopped && (this.cur < 0 || this.focusT > pace || !this.slots.has(this.cur))) {
      const old = this.slots.get(this.cur); if (old) this.release(old);
      this.cur++; this.focusT = 0; this.launched = false; this.lead.to = this.cur;
      if (this.cur === 0) { this.lead.snap(-0.6); this.cursor.snap(-0.6); this.lead.to = 0; }
      for (const k of this.slots.keys()) if (k < this.cur - 3) this.slots.delete(k);
    }
    // Two springs in series: acceleration itself eases in, so rows never kick.
    if (instant) { this.lead.snap(this.cur); this.cursor.snap(this.cur); } else { live = this.lead.step(dt) || live; this.cursor.to = this.lead.x; live = this.cursor.step(dt) || live; }
    for (const r of this.rows) if (r.idx !== null && !this.slots.has(r.idx)) { r.idx = null; r.a.snap(0); }
    for (const [k, it] of this.slots) {
      let r = this.rows.find(r => r.idx === k);
      if (!r) { r = this.rows.find(r => r.idx === null); if (!r) continue; r.idx = k; r.a.snap(0); this.fillRow(r, it); }
      r.a.to = it.gone ? 0 : 1; if (instant) r.a.snap(); else live = r.a.step(dt) || live;
    }
    const f = this.slots.get(this.cur);
    if (f && !f.gone) {
      if (this.focusT < 2.2) live = true;
      if (!this.launched && this.focusT > 0.92) {
        this.launched = true;
        if (f.kind !== 'evidence' || f.quoted) f.topics.forEach((id, i) => this.flights.push({ id, i, t: -i * 0.12, item: f, dur: this.asLine ? 0.7 : 0.1 })); else this.release(f);
      }
    }
    if (stopped && this.backlog.length) { this.backlog.forEach(b => this.release(b)); this.backlog.length = 0; }
    return live;
  }
  fillRow(r, it) {
    if (!it) return;
    let { text, quote } = it; r.txt.textContent = '';
    if (it.masked) {
      // Typeset stand-in. The kernel never sent the words, only a length band.
      const id = el('span', 'id', r.txt); id.textContent = it.masked.id;
      let s = 0; for (const c of it.masked.id) s = (s * 31 + c.charCodeAt(0)) >>> 0;
      const words = Array.from({ length: it.masked.words }, () => { s = (s * 1103515245 + 12345) >>> 0; return '·'.repeat(2 + (s >>> 16) % 7); });
      const a = Math.floor(words.length * 0.35), b = Math.min(words.length, a + Math.max(2, Math.floor(words.length * 0.4)));
      r.pre = el('span', 'veil', r.txt); r.q = el('span', 'veil q', r.txt); r.post = el('span', 'veil', r.txt);
      r.pre.textContent = words.slice(0, a).join(' ') + ' '; r.q.textContent = words.slice(a, b).join(' '); r.post.textContent = ' ' + words.slice(b).join(' ');
    } else {
      r.pre = el('span', '', r.txt); r.q = el('span', 'q', r.txt); r.post = el('span', '', r.txt);
      const i = quote ? text.indexOf(quote) : -1;
      if (i < 0) { r.pre.textContent = text; } else {
        let pre = text.slice(0, i); const w = s => this.g.measureText(s).width, room = this.L.sw - 20;
        if (w(pre + quote) > room && pre) { const at = Math.max(pre.lastIndexOf('. '), pre.lastIndexOf('? '), pre.lastIndexOf('! ')); if (at > 0) pre = pre.slice(at + 2); }
        if (w(pre + quote) > room && pre) { const ws = pre.trimEnd().split(' '); while (ws.length > 1 && w('… ' + ws.join(' ') + ' ' + quote) > room) ws.shift(); pre = w('… ' + ws.join(' ') + ' ' + quote) > room ? '… ' : '… ' + ws.join(' ') + ' '; }
        r.pre.textContent = pre; r.q.textContent = quote; r.post.textContent = text.slice(i + quote.length);
      }
    }
    r.u = el('i', '', r.q); r.hasQ = !!(it.quoted && r.q.firstChild && r.q.textContent);
    r.meta.textContent = ''; const names = it.names || [];
    if (it.kind === 'evidence' && !it.quoted) { r.meta.append('No supporting quote found'); }
    else {
      names.forEach((nm, i) => { const b = el('b', '', r.meta); b.textContent = nm; if (i < names.length - 1) b.style.marginRight = '30px'; });
      if (it.kind === 'opinion' && it.opinion) { const u = el('u', '', r.meta); u.textContent = it.opinion; }
    }
    r.tickX = [...r.meta.querySelectorAll(r.meta.querySelector('u') ? 'u' : 'b')].map(b => Math.min(b.offsetLeft + b.offsetWidth + 8, this.L.sw - 2));
    r.item = it;
  }
  rowY(d) { const L = this.L; return L.sy + (L.above + d) * L.rowH + (d > 0 ? L.meta * smooth(Math.min(1, d)) : 0); }

  stepLedger(dt, t, instant, S, lagging) {
    let live = false; const L = this.L;
    const evid = this.reached('evidence'), opin = this.reached('opinion'), k = this.kind(), flush = lagging || TERMINAL[S.status];
    const list = this.stage < 0 ? [] : S.topics, seen = new Set();
    let peak = 0; for (const s of list) peak = Math.max(peak, s.n);
    const want = Math.max(peak, (S.reviews || 0) * 0.24); // line length scale: settles as the largest topic becomes known
    if (!this.px) this.px = new Spring(L.mw / Math.max(1, want * 1.06), 0.5); this.px.to = L.mw / Math.max(1, want * 1.06); if (instant || this.pxW !== L.mw) this.px.snap(); else live = this.px.step(dt) || live; this.pxW = L.mw;
    for (const s of list) {
      let T = this.topics.get(s.id);
      if (!T) {
        if (this.topics.size > 60) continue;
        T = { id: s.id, n: el('div', 'abs topic', this.root), c: el('div', 'abs tn', this.root), y: new Spring(0, 0.38), a: new Spring(0, 0.28), dx: new Spring(8, 0.32), k: new Spring(0, 0.4), lit: new Spring(0, 0.35), asg: new Spring(0, 0.35), dim: new Spring(1, 0.12), glow: 9, wf: null, fresh: true, rank: 99, shown: -1 };
        T.n.textContent = s.name; T.n.title = s.name; css(T.n, 'width', L.nameW + 'px'); css(T.c, 'width', L.cntW + 'px'); this.topics.set(s.id, T); this.rankAt = 0;
      }
      if (T.name !== s.name) { T.name = s.name; T.n.textContent = s.name; }
      T.s = s; T.gone = false; seen.add(s.id);
      const hold = flush ? 0 : this.pend[s.id] || 0;
      T.k.to = Math.max(k === 'assign' ? Math.max(0, s.n - hold) : s.n, 0);
      T.lit.to = evid ? Math.max(0, s.q - (k === 'evidence' ? hold : 0)) : 0;
      T.asg.to = opin ? Math.max(0, s.a - (k === 'opinion' ? hold : 0)) : 0;
    }
    for (const T of this.topics.values()) if (!seen.has(T.id)) {
      if (!T.gone) { T.gone = true; const into = S.merged && this.topics.get(S.merged[T.id]); T.into = into || null; }
      T.a.to = 0; if (T.into) T.y.to = T.into.y.to;
      if (T.a.x < 0.01) { if (T.w) T.w.remove(); T.n.remove(); T.c.remove(); this.topics.delete(T.id); live = true; continue; }
    }
    // Rank by size, on a slow beat, so order changes read as events and not noise.
    // Topics whose first review is still on its way do not reserve a row.
    let open = 0; for (const T of this.topics.values()) if (!T.gone && T.k.to > 0) open++;
    if (t - this.rankAt > 2.2 || instant || flush || this.rankN !== open) {
      this.rankAt = t; this.rankN = open;
      const live2 = [...this.topics.values()].filter(T => !T.gone).sort((a, b) => (b.k.to > 0) - (a.k.to > 0) || b.s.n - a.s.n || a.rank - b.rank || (a.id < b.id ? -1 : 1));
      live2.forEach((T, i) => { T.rank = i; T.y.to = Math.min(i, L.rowsN) * L.lh; T.lh = L.lh; if (T.fresh) { T.y.snap(); T.fresh = !(T.k.to > 0); } });
    }
    for (const T of this.topics.values()) {
      if (!T.gone && T.lh !== L.lh) { T.lh = L.lh; T.y.snap(Math.min(T.rank, L.rowsN) * L.lh); if (T.rank >= L.rowsN) T.a.snap(0); }
      T.vis = !T.gone && T.rank < L.rowsN; if (!T.gone) T.a.to = T.vis && T.k.to > 0 ? 1 : 0; T.a.time = T.a.to ? 0.28 : 0.12; if (T.a.to) T.dx.to = 0;
      T.dim.to = this.sel && this.finished && this.sel !== T.id ? 0.38 : 1;
      for (const s of [T.y, T.a, T.dx, T.k, T.lit, T.asg, T.dim]) { if (instant) { if (s.x !== s.to) { s.snap(); live = true; } } else live = s.step(dt) || live; }
      const v = Math.min(Math.round(T.k.x - 0.35 + 0.0001 < 0 ? 0 : T.k.x), T.k.to); if (v !== T.shown) { T.shown = v; T.c.textContent = fmt.format(v); }
      T.glow += dt; if (T.glow < 1.5) live = true; if (T.wf) live = T.wf.step(dt, instant) || live;
    }
    return live;
  }
  // A review reaches its topic.
  stepFlights(dt, instant) {
    for (const f of this.flights) {
      f.t += dt; if (f.t < 0) continue;
      const T = this.topics.get(f.id), r = this.rows.find(r => r.item === f.item && r.idx !== null);
      if (f.x0 === undefined) {
        // The line look sends the underline itself; the type look only needs the moment of arrival.
        const b = r && r.meta.querySelectorAll('b')[f.i], q = r && r.hasQ && f.item.kind !== 'assign';
        const box = q ? [r.q.offsetLeft, r.q.offsetTop + r.q.offsetHeight + 1, r.q.offsetWidth] : b ? [b.offsetLeft, 23 + b.offsetTop + b.offsetHeight, b.offsetWidth] : [0, 24, 40];
        f.x0 = this.L.pad + box[0]; f.y0 = this.rowY(r ? r.idx - this.cursor.x : 0) + box[1]; f.w0 = box[2];
      }
      if (!T || !T.vis) f.t = 1e9;
      if (f.t >= f.dur || instant) {
        f.end = true; if (this.pend[f.id] && !f.item.freed) this.pend[f.id]--;
        if (T) { const s = { assign: T.k, evidence: T.lit, opinion: T.asg }[f.item.kind]; if (s && s.x + 1 <= (f.item.kind === 'assign' ? T.s.n : f.item.kind === 'evidence' ? T.s.q : T.s.a)) s.x += 1; if (!instant) T.glow = 0; }
      }
    }
    const had = this.flights.length; this.flights = this.flights.filter(f => !f.end);
    for (const it of this.slots.values()) if (this.launched && it === this.slots.get(this.cur) && !this.flights.some(f => f.item === it)) it.freed = true;
    return had > 0;
  }
  stepList(dt, instant, fin) {
    // Finished: the space the stream used now lists what the stream became.
    const L = this.L; let live = false, items = [];
    const live2 = [...this.topics.values()].filter(T => T.vis).sort((a, b) => a.rank - b.rank), open = this.sel ? this.topics.get(this.sel) : L.narrow ? live2[0] : null;
    if (fin) items = open ? ((open.s && open.s.ops) || []).slice(0, L.narrow ? 4 : 6).map((o, i) => [o[0], o[1], i]) : live2.map(T => (T.s.ops && T.s.ops[0] ? [T.s.ops[0][0], T.s.ops[0][1], 0] : ['', 0, 0]));
    const key = fin ? 'x' + (open ? open.id : '') : '';
    if (key !== this.listKey) { this.listT = 0; this.listNext = key; }
    this.listT = (this.listT || 0) + dt;
    this.lead5.forEach((r, i) => {
      const swap = this.listNext !== this.listKey; r.a.time = swap ? 0.06 : 0.22; r.a.to = !swap && items[i] && items[i][0] && (instant || this.listT > i * 0.06) ? 1 : 0;
      if (instant && !swap) r.a.snap(); else live = r.a.step(dt) || live;
      if (!swap && items[i] && r.text !== items[i][0] + items[i][1]) { r.text = items[i][0] + items[i][1]; r.n.textContent = items[i][0]; r.n.title = items[i][0]; r.c.textContent = fmt.format(items[i][1]); }
      if (items[i]) r.tone = Math.min(3, items[i][2]);
    });
    if (this.listNext !== this.listKey) { live = true; if (instant || this.lead5.every(r => r.a.x < 0.02)) { this.listKey = this.listNext; this.listT = 0; } }
    return live || (fin && this.listT < 0.6);
  }

  // ── rendering ───────────────────────────────────────────────────────────
  paint(t) {
    const S = this.S, L = this.L, g = this.g; if (!S || !L) return;
    const D = this.dpr, px = v => Math.round(v * D) / D, status = this.orphan ? 'interrupted' : S.status;
    g.setTransform(D, 0, 0, D, 0, 0); g.clearRect(0, 0, L.W, L.H);
    const p = this.prog(), known = !!(p && p.total > 0), body = this.bodyA.x, doneA = this.done.x, still0 = this.reduceQ.matches;

    // Header
    place(this.num, L.pad - 2, L.ny, 1); this.digits.paint(this.numA.x);
    const tx = L.pad + this.titleX.x;
    place(this.title.n, tx, L.ny + 5 + this.title.off, this.title.a); place(this.sub.n, tx + 13, L.ny + 26 + this.sub.off, this.sub.a);
    const tiny = L.W < 480, side = tiny ? (known ? 78 : 40) : this.cfg.simulated ? (L.W < 520 ? 96 : 156) : 60;
    css(this.title.n, 'maxWidth', Math.max(80, L.W - tx - L.pad - (tiny || !known ? 0 : 130)) + 'px'); css(this.sub.n, 'maxWidth', Math.max(60, L.W - tx - 13 - L.pad - side) + 'px');
    if (this.sub.n.title !== this.sub.cur) this.sub.n.title = this.sub.cur;
    this.dot(tx + 3, L.ny + 34, status, t, this.sub.a);
    const n = known ? Math.floor(this.count.x + 1e-6) : 0;
    if (known && !this.fadeNum) { const a = fmt.format(n), b = ` / ${fmt.format(p.total)}${L.W < 480 ? '' : ' ' + p.unit}`; if (this.countA.data !== a) this.countA.data = a; if (this.countB.textContent !== b) this.countB.textContent = b; }
    place(this.countN, -L.pad, L.ny + (tiny ? 23 : 5), this.numA.x);
    const el0 = S.started ? this.clock((S.ended || this.wall()) - S.started) : '', tm = (this.cfg.simulated ? (L.W < 520 ? 'Demo  ' : 'Simulated data  ') : '') + (this.orphan ? '' : el0);
    if (this.time._t !== tm) { this.time._t = tm; this.time.textContent = tm; css(this.time, 'whiteSpace', 'pre'); }
    place(this.time, -L.pad, L.ny + 26, S.status === 'empty' ? 0 : tiny ? 1 - this.numA.x : 1);

    // Column heads
    const field = this.fieldA.x, stream = body * (1 - smooth(ramp(doneA, 0, 0.5))), top = Math.max(body, this.intro.x);
    place(this.headL.n, L.pad, L.body, this.headL.a * top); place(this.headT.n, L.lx, L.hy2, this.headT.a * top); place(this.headR.n, -L.pad, L.hy2, this.headR.a * top);
    if (top > 0.01) for (const [x, y, w, d] of [[L.pad, L.body + 20, L.sw, 0], [L.lx, L.hy2 + 20, L.lw, 0.12]]) {
      // Hairlines set the table before anything is in it, and carry the only light while loading.
      const wide = w * outQuint(ramp(this.introT || 9, d, d + 1.1)), q = ((t * 0.42 + d) % 1.35) / 1.0 - 0.1, h = g.createLinearGradient(x, 0, x + w, 0), a = this.intro.x * (still0 ? 0 : 0.75);
      g.fillStyle = rgba(C.ink, 0.075 * top); g.fillRect(x, px(y), wide, 1);
      if (a > 0.01) { h.addColorStop(clamp(q - 0.22, 0, 1), rgba(C.hot, 0)); h.addColorStop(clamp(q, 0, 1), rgba(C.hot, a * (q > 0 && q < 1 ? 1 : 0))); h.addColorStop(clamp(q + 0.03, 0, 1), rgba(C.hot, 0)); g.fillStyle = h; g.fillRect(x, px(y), wide, 1); }
    }

    // Stream
    const c = this.cursor.x, rest = Math.abs(this.lead.v) + Math.abs(this.cursor.v) < 0.002;
    for (const r of this.rows) {
      if (r.idx === null) { place(r.n, 0, 0, 0); continue; }
      const d = r.idx - c, ad = Math.abs(d), it = r.item, foc = r.idx === this.cur;
      const fade = ad < 1 ? lerp(1, 0.4, smooth(ad)) : ad < 2 ? lerp(0.4, 0.17, smooth(ad - 1)) : lerp(0.17, 0, smooth(Math.min(1, (ad - 2) / 0.7)));
      let y = this.rowY(d); if (rest) y = px(y);
      const lim = L.narrow ? smooth(1 - ramp(ad, 1, 1.7)) : 1;
      place(r.n, L.pad, y, fade * lim * r.a.x * stream);
      const ft = foc ? this.focusT : 9, near = smooth(1 - Math.min(1, ad)), hl = it.kind === 'assign' || !r.hasQ ? 0 : foc ? inOut(ramp(ft, 0.42, 0.95)) : r.idx < this.cur ? 1 : 0;
      css(r.u, 'transform', `scaleX(${hl.toFixed(4)})`); css(r.u, 'opacity', (0.35 + 0.65 * near).toFixed(2));
      const dim = (1 - hl * (it.kind === 'opinion' ? 0.62 : 0.48)).toFixed(3); css(r.txt, 'color', `rgba(241,243,239,${dim})`);
      const ma = foc ? outQuint(ramp(ft, 0.55, 1.05)) * near : r.idx < this.cur ? near * near : 0;
      css(r.meta, 'opacity', ma.toFixed(3)); css(r.meta, 'transform', `translate3d(${((1 - (foc ? outQuint(ramp(ft, 0.55, 1.05)) : 1)) * 6).toFixed(2)}px,0,0)`);
      gleam(r.q, foc && r.hasQ && it.kind !== 'assign' ? ramp(ft, 0.44, 1.35) : 0, C.ink);
    }
    // Batch-level progress: three plain counts, only what the backend confirmed
    if (field > 0.004 && p) {
      const fin = Math.floor(this.count.x + 1e-6), run = TERMINAL[status] ? 0 : Math.min(S.in_flight || 0, p.total - fin), split = run > 0, v = split ? [fin, run, p.total - fin - run] : [fin, p.total - fin, 0], names = split ? ['Finished', 'Running', 'Waiting'] : ['Finished', 'Remaining', ''];
      if (fin !== this.batchN) { this.batchN = fin; this.batchT = t; }
      const hot = 1 - smooth(ramp(t - this.batchT, 0.1, 1));
      this.batch.forEach((b, i) => { const s = names[i] ? fmt.format(v[i]) : ''; if (b.n.textContent !== names[i]) b.n.textContent = names[i]; if (b.c.textContent !== s) b.c.textContent = s; css(b.c, 'width', '70px'); css(b.c, 'color', i ? 'var(--mut)' : rgba(mix(C.ink, C.hot, hot), 1)); css(b.n, 'color', i ? 'var(--mut)' : 'var(--ink)'); });
    }
    this.batch.forEach((b, i) => { place(b.n, L.pad, L.sy + 4 + i * L.lh, field * body); place(b.c, L.pad + L.sw - 70, L.sy + 4 + i * L.lh, field * body); });
    // Ledger
    for (const T of this.topics.values()) {
      // When two topics trade places, the one stepping down gives way.
      const a = T.a.x * body * (1 - 0.8 * clamp(T.y.v / (L.lh * 1.6), 0, 1)), y = L.ly + T.y.x, yy = T.y.v === 0 ? px(y) : y;
      place(T.n, L.lx + T.dx.x, yy, a * T.dim.x * (this.finished ? 1 : 0.86)); place(T.c, L.lx + L.lw - L.cntW, yy, a * T.dim.x);
      if (a < 0.01) continue;
      const heat = T.glow > 1.5 ? 0 : 1 - smooth(ramp(T.glow, 0.35, 1.5));
      if (this.asLine) {
        const y0 = yy + 9, H = 3, al = a * T.dim.x, seg = (x, w, c) => { if (w < 0.4) return; g.fillStyle = c; g.beginPath(); g.roundRect(x, y0, w, H, 1.5); g.fill(); };
        const s1 = this.px.x, W = T.k.x * s1, lit = Math.min(T.lit.x, T.k.x) * s1, asg = Math.min(T.asg.x, T.k.x) * s1;
        seg(L.mx, L.mw, rgba(C.ink, 0.055 * al)); seg(L.mx, W, rgba(C.faint, 0.75 * al)); seg(L.mx, lit, rgba(C.ink, 0.9 * al));
        if (asg > 0.5) {
          const ops = (T.s && T.s.ops) || [], sum = ops.reduce((q, o) => q + o[1], 0) || 1; let x = L.mx;
          g.save(); g.beginPath(); g.rect(L.mx, y0, asg + 1, H); g.clip(); g.clearRect(L.mx, y0, asg, H);
          ops.forEach((o, i) => { const w = asg * o[1] / sum; const v = w - (i < ops.length - 1 ? 2 : 0); if (v > 0) { g.fillStyle = rgba(C.groups[Math.min(i, 3)], al); g.fillRect(x, y0, v, H); } x += w; }); g.restore();
        }
        const end = this.kind() === 'evidence' ? lit : this.kind() === 'opinion' ? asg : W;
        if (heat > 0.01 && end > 1) { const e = L.mx + end, w = Math.min(34, end), gr = g.createLinearGradient(e - w, 0, e, 0); gr.addColorStop(0, rgba(C.hot, 0)); gr.addColorStop(1, rgba(mix(C.hot, C.mint, heat), heat * al)); seg(e - w, w, gr); }
      } else {
        // Light crosses the topic name, reaches the number, and cools there.
        const num = smooth(ramp(T.glow, 0.3, 0.55)) * (1 - smooth(ramp(T.glow, 0.6, 1.5)));
        gleam(T.n, T.glow < 0.9 ? T.glow / 0.9 : 0, C.ink); css(T.c, 'color', rgba(mix(C.ink, C.hot, num), 1));
        if (!T.w) { T.w = el('div', 'abs tn', this.root); T.wf = new Fader(T.w, 0); }
        const k = this.kind(), li = Math.round(T.lit.x), on = T.s ? T.s.on : 0;
        T.wf.set(this.finished || k === 'opinion' ? (on ? `${on} opinion${on === 1 ? '' : 's'}` : '') : k === 'evidence' ? (li ? `${li} quote${li === 1 ? '' : 's'}` : '') : '', this.finished ? 'opinion' : k + (k === 'evidence' ? !!li : !!on));
        css(T.w, 'width', L.mw + 'px'); place(T.w, L.mx - 14, yy, a * T.dim.x * T.wf.a);
      }
    }
    // Finished table, left column
    const fin1 = this.finished && !still0;
    this.lead5.forEach((r, i) => {
      const y = px((L.narrow ? L.sy : L.ly) + i * (L.narrow ? 27 : L.lh)), a = r.a.x * smooth(ramp(doneA, 0.5, 1)) * body;
      place(r.n, L.pad + (this.asLine ? 22 : 0), y + (1 - r.a.x) * 5, a); css(r.n, 'width', L.sw - 12 - 44 + 'px'); place(r.c, L.pad + L.sw - 38, y + (1 - r.a.x) * 5, a * 0.9); css(r.c, 'width', '38px');
      gleam(r.n, fin1 ? ramp(this.finT, 0.25 + i * 0.11, 1.05 + i * 0.11) : 0, C.ink);
      if (a > 0.01) { if (this.asLine) { g.fillStyle = rgba(C.groups[r.tone], a); g.beginPath(); g.roundRect(L.pad, y + 9, 12, 3, 1.5); g.fill(); } }
    });
    // Line look: the underline slides out along its own baseline and hands over to the topic line.
    if (this.asLine) for (const f of this.flights) {
      if (f.t < 0 || f.x0 === undefined) continue;
      const e = inOut(clamp(f.t / f.dur, 0, 1)), x = lerp(f.x0, Math.max(f.x0, L.pad + L.sw - 14), e), w = lerp(f.w0, 14, e), al = stream * (1 - smooth(ramp(e, 0.72, 1))), h = g.createLinearGradient(x, 0, x + w, 0);
      h.addColorStop(0, rgba(C.hot, 0.25 * al)); h.addColorStop(1, rgba(C.mint, al)); g.fillStyle = h; g.beginPath(); g.roundRect(x, f.y0, w, 1.5, 0.75); g.fill();
    }
    this.line(t, status, known, p);
  }
  dot(x, y, status, t, a) {
    const g = this.g, col = { completed: C.hot, failed: [255, 107, 107], interrupted: [168, 163, 155], empty: [168, 163, 155], rate_limited: [232, 180, 90], retrying: [232, 180, 90] }[status] || C.hot;
    const busy = !TERMINAL[status] && status !== 'rate_limited', k = busy && !this.reduceQ.matches ? 0.5 + 0.5 * Math.sin(t * (status === 'waiting' ? 1.7 : 3.1)) : 1;
    if (busy) { g.fillStyle = rgba(col, 0.16 * k * a); g.beginPath(); g.arc(x, y, 3 + 2.6 * k, 0, 7); g.fill(); }
    g.fillStyle = rgba(col, a * (busy ? 0.6 + 0.4 * k : 1)); g.beginPath(); g.arc(x, y, 2.75, 0, 7); g.fill();
  }
  line(t, status, known, p) {
    const g = this.g, L = this.L, y = L.line, still = this.reduceQ.matches; let x = L.pad;
    const dead = status === 'failed' || status === 'interrupted', bar = (x, w, f) => { if (w <= 0) return; g.fillStyle = f; g.beginPath(); g.roundRect ? g.roundRect(x, y, w, 2, 1) : g.rect(x, y, w, 2); g.fill(); };
    this.segs.forEach((s, i) => {
      const act = i === this.stage, w = s.x, past = i < this.stage || (status === 'completed' && i === this.stage && this.count.x >= this.count.to && !(this.S.stage > this.stage));
      bar(x, w, 'rgba(255,255,255,.085)');
      const f = act ? (known ? Math.min(1, this.count.x / this.total.x) : past && this.finished ? 1 : 0) : past ? 1 : 0;
      if (f > 0) {
        const grd = g.createLinearGradient(x, 0, x + Math.max(w * f, 1), 0), k = act ? 1 : 0.5;
        if (dead && !act) { grd.addColorStop(0, 'rgba(168,163,155,.4)'); grd.addColorStop(1, 'rgba(168,163,155,.4)'); }
        else if (dead) { grd.addColorStop(0, 'rgba(168,163,155,.35)'); grd.addColorStop(1, status === 'failed' ? 'rgba(255,107,107,.95)' : 'rgba(168,163,155,.8)'); }
        else { grd.addColorStop(0, rgba([20, 112, 82], 0.75 * k)); grd.addColorStop(1, rgba(C.hot, k)); }
        bar(x, w * f, grd);
        if (act && !dead && status !== 'completed' && f < 1) {
          // Leading edge. It breathes while work is under way and does not move without a confirmation.
          const ex = x + w * f, b = still ? 0.7 : 0.62 + 0.38 * Math.sin(t * 2.2), tail = Math.min(w * f, 110), h = g.createLinearGradient(ex - tail, 0, ex, 0), r = g.createRadialGradient(ex, y + 1, 0, ex, y + 1, 16);
          h.addColorStop(0, rgba(C.mint, 0)); h.addColorStop(1, rgba(C.mint, 0.85)); bar(ex - tail, tail, h);
          r.addColorStop(0, rgba(C.hot, 0.4 * b)); r.addColorStop(1, rgba(C.hot, 0)); g.fillStyle = r; g.fillRect(ex - 16, y - 15, 32, 32);
          g.fillStyle = rgba([240, 255, 247], 0.98); g.beginPath(); g.arc(ex - 1, y + 1, 1.8, 0, 7); g.fill();
        }
      }
      // Ambient sweep: neutral white, for work that has no measurable progress.
      if ((act || (this.stage < 0 && i === 0)) && !TERMINAL[status] && !still && !this.orphan && (!known || status === 'consolidating' || status === 'waiting' || status === 'rate_limited')) {
        const T = 2.6, q = (t % T) / T, sw = Math.min(140, w * 0.35), sx = x - sw + (w + sw) * smooth(q), a0 = Math.max(x, sx), a1 = Math.min(x + w, sx + sw);
        if (a1 > a0) { const h = g.createLinearGradient(sx, 0, sx + sw, 0), al = known && status !== 'consolidating' ? 0.2 : 0.5; h.addColorStop(0, 'rgba(241,243,239,0)'); h.addColorStop(0.5, `rgba(241,243,239,${al})`); h.addColorStop(1, 'rgba(241,243,239,0)'); bar(a0, a1 - a0, h); }
      }
      if (this.finished && !still && this.finT > 0 && this.finT < 1.3) {
        // One pass of light through the whole line: the run is closed.
        const c = L.pad + (L.w + 240) * inOut(this.finT / 1.3) - 120, h = g.createLinearGradient(c - 120, 0, c + 40, 0); h.addColorStop(0, rgba(C.mint, 0)); h.addColorStop(0.8, rgba(C.mint, 0.95)); h.addColorStop(1, rgba(C.mint, 0));
        const a0 = Math.max(x, c - 120), a1 = Math.min(x + w, c + 40); if (a1 > a0) bar(a0, a1 - a0, h);
      }
      const lab = this.labels[i]; css(lab, 'color', act ? 'var(--ink)' : past ? 'var(--mut)' : 'var(--dim)');
      const la = L.narrow ? (act || (this.stage < 0 && i === 0) ? 1 : 0) : 1;
      place(lab, Math.min(x, L.pad + L.w - ((this.labelW || [])[i] || 0)), y + 11, this.S.status === 'empty' ? 0 : la);
      x += w + 10;
    });
  }
}

// Fonts travel inside the module. FontFace takes the bytes directly, which
// keeps working under a webview policy that forbids data: font URLs.
let fontPromise = null;
function fontsReady() {
  if (fontPromise) return fontPromise;
  const spec = { sans400: ['CPD Sans', '400'], sans500: ['CPD Sans', '500'], num500: ['CPD Num', '500'], mono400: ['CPD Mono', '400'] };
  fontPromise = Promise.all(Object.entries(spec).map(([k, [family, weight]]) => {
    try {
      if ([...document.fonts].some(f => f.family.replace(/"/g, '') === family && f.weight === weight)) return null;
      const bytes = Uint8Array.from(atob(FONTS[k]), c => c.charCodeAt(0));
      return new FontFace(family, bytes.buffer, { weight }).load().then(f => document.fonts.add(f)).catch(() => null);
    } catch (e) { return null; }
  }));
  return fontPromise;
}

// VS Code paints widget outputs white. Clear only our own ancestors.
function clearHostBackground(node) {
  for (let n = node, i = 0; n && i < 8; i++, n = n.parentNode || n.host) {
    if (n.style && n.classList && (n.classList.contains('cell-output-ipywidget-background') || n.classList.contains('jupyter-widgets') || n.classList.contains('lm-Widget') || i < 2)) {
      n.style.setProperty('background', 'transparent', 'important');
      if (n.classList.contains('cell-output-ipywidget-background')) n.style.setProperty('padding', '0', 'important');
    }
  }
}
"""

# Subsets of two Google Fonts: Instrument Sans (© 2022 The Instrument Sans Project
# Authors) and Geist Mono (© 2024 The Geist Project Authors), both under the SIL
# Open Font License 1.1, free for commercial use. The licence
# text is in utils/progress_ui_FONT_LICENSE.txt. WOFF2, base64.
_FONTS = {
    "sans400": (
        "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"
    ),
    "sans500": (
        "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"
    ),
    "num500": (
        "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"
    ),
    "mono400": (
        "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"
        "/qLUpocAAAA="
    ),
}
