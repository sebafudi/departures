#!/usr/bin/env python3
"""Departures: a small ADHD-friendly task board drawn as a railway departure board.

One file, Python stdlib only. SQLite state lives outside the repo. Settings come from
~/.config/departures/config.toml (see config.example.toml), with DEPARTURES_* environment overrides.

  departures serve [--port N] [--bind ADDR]  run the web app
  departures export [--all]           print the board as JSON (agents read this first)
  departures upsert [items.json]      add or update items (agents write this; stdin if no file)
  departures note [note.json]         set the morning note and start order
  departures gh                       read-only GitHub snapshot with a computed stage per PR
  departures local [root...]          read-only scan for unpushed or uncommitted local work
  departures add "title"              quick manual item
  departures step KEY tick N|TEXT     tick a step (T3 threads; never closes the item)
  departures step KEY add TEXT [--after N|0]   add a step (default: before the closing step)
  departures step KEY edit N TEXT     reword an open step
  departures step KEY drop N          remove an open step
  departures report KEY TEXT [--moved-to KEY]  a thread's hand-off: what it did, what is left
  departures show KEY [--json]        one item for an agent (--json: the item and its history)
  departures config                   the effective settings as JSON (the morning scan reads them)
  departures job [--evening]          the morning scan (or evening check) job JSON for the scheduler
  departures evening [result.json]    the evening check writes its verdict (urgent items or all clear)

`focusboard` is an old name for the same CLI and still works if linked.

The web app also keeps the day's shape (meta `day`: picks, current item, shutdown) and focus
sessions (meta `session`); finished sessions are logged as `focus` events with their minutes.
"""
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse, unquote

APP_DIR = Path(__file__).resolve().parent
STATIC = APP_DIR / "static"

# Everything that differs between people lives in the config file, never in the repo.
# Every key can be overridden with DEPARTURES_<SECTION>_<KEY> (lists comma separated),
# for example DEPARTURES_SERVER_PORT=6200 or DEPARTURES_GITHUB_ORGS=acme,acme-labs.
DEFAULTS = {
    "owner": {"name": ""},
    "server": {"bind": "127.0.0.1", "port": 6120, "state_dir": "~/.local/state/departures"},
    "github": {"orgs": [], "user": ""},
    "jira": {"site": "", "projects": [], "acli": "acli", "acli_config": "~/.config/acli/jira_config.yaml",
             "dev_field": "customfield_10000", "sprint_field": "customfield_10021"},
    "paths": {"repo_roots": [], "daily_notes": "", "people": "~/.config/departures/people.md"},
    "t3": {"default_project": "", "scratch": "~/.t3/scratch", "bin": "",
           "models": [{"id": "claude-opus-5-5", "label": "Opus 5.5", "effort": "medium"},
                      {"id": "claude-sonnet-5-5", "label": "Sonnet 5.5", "effort": "high"},
                      {"id": "claude-haiku-5-5", "label": "Haiku 5.5", "effort": "medium"}]},
    "scan": {"job_id": "departures-morning", "scheduler": "scheduler", "model": "claude-sonnet-5-5",
             "timezone": "UTC", "open_hour": 8, "days": "1-5", "timeout_minutes": 40,
             "extra_dirs": [], "extra_tools": [], "evening_job_id": "", "evening_timeout_minutes": 15},
    "sound": {"melodies": "~/.local/share/departures/melodies"},
}


def config_path():
    return Path(os.path.expanduser(os.environ.get("DEPARTURES_CONFIG") or "~/.config/departures/config.toml"))


def load_config():
    import copy
    import tomllib
    cfg = copy.deepcopy(DEFAULTS)
    p = config_path()
    if p.is_file():
        with open(p, "rb") as f:
            for sec, vals in tomllib.load(f).items():
                if isinstance(vals, dict) and sec in cfg:
                    cfg[sec].update(vals)
    for sec, vals in cfg.items():
        for k, default in list(vals.items()):
            env = os.environ.get(f"DEPARTURES_{sec}_{k}".upper())
            if env is None or isinstance(default, list) and default and isinstance(default[0], dict):
                continue
            vals[k] = ([x.strip() for x in env.split(",") if x.strip()] if isinstance(default, list)
                       else int(env) if isinstance(default, int) else env)
    if os.environ.get("FOCUSBOARD_STATE") and not os.environ.get("DEPARTURES_SERVER_STATE_DIR"):
        cfg["server"]["state_dir"] = os.environ["FOCUSBOARD_STATE"]  # the old variable still works
    return cfg


CFG = load_config()


def xp(p):
    """A configured path with ~ expanded, or '' when it is not set."""
    return os.path.expanduser(str(p)) if p else ""


STATE_DIR = Path(xp(CFG["server"]["state_dir"]))
DB_PATH = STATE_DIR / "board.db"

KINDS = {"start", "finish", "review", "reply", "decide", "admin", "task", "ask"}
STATUSES = {"open", "done", "snoozed", "dropped", "discarded"}
ENERGIES = {"low", "ok", "sharp"}
# Discarded is final: the scan never reopens, resolves or re-adds it. Only he can restore it.

# Fields the agent owns. It refreshes them on every scan.
AGENT_FIELDS = ["title", "why", "source", "url", "links", "kind", "stage", "urgent",
                "important", "first_step", "estimate_min", "due", "since", "project", "message", "messages", "origin",
                "energy"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
  key TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  why TEXT DEFAULT '',
  source TEXT DEFAULT 'manual',
  project TEXT DEFAULT '',
  url TEXT DEFAULT '',
  links TEXT DEFAULT '[]',
  kind TEXT DEFAULT 'task',
  stage TEXT DEFAULT '',
  urgent INTEGER DEFAULT 0,
  important INTEGER DEFAULT 1,
  first_step TEXT DEFAULT '',
  steps TEXT DEFAULT '[]',
  estimate_min INTEGER,
  due TEXT,
  since TEXT,
  message TEXT DEFAULT '',
  notes TEXT DEFAULT '[]',
  messages TEXT DEFAULT '[]',
  origin TEXT DEFAULT '{}',
  prev_keys TEXT DEFAULT '[]',
  energy TEXT DEFAULT '',
  status TEXT DEFAULT 'open',
  snooze_until TEXT,
  pinned INTEGER DEFAULT 0,
  done_at TEXT,
  done_by TEXT,
  done_stage TEXT,
  resolution TEXT DEFAULT '',
  user_placed INTEGER DEFAULT 0,
  needs_triage INTEGER DEFAULT 0,
  first_seen TEXT,
  last_seen TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  at TEXT NOT NULL,
  key TEXT NOT NULL,
  actor TEXT NOT NULL,          -- 'ai' or 'me'
  type TEXT NOT NULL,           -- added, resolved, reopened, stage, moved, done, dropped, discarded, snoozed, step, captured
  detail TEXT DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS events_at ON events(at);
-- Every morning note the scan wrote, so the announcement history survives the next scan.
CREATE TABLE IF NOT EXISTS announcements (id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, note TEXT NOT NULL);
"""

QUAD = {(1, 1): "do", (0, 1): "plan", (1, 0): "quick", (0, 0): "later"}


def log(conn, key, actor, type_, **detail):
    conn.execute("INSERT INTO events (at,key,actor,type,detail) VALUES (?,?,?,?,?)",
                 (now(), key, actor, type_, json.dumps(detail, ensure_ascii=False)))


def changes_since(conn, since):
    rows = conn.execute("SELECT e.*, i.title, i.status FROM events e LEFT JOIN items i ON i.key=e.key "
                        "WHERE e.at > ? ORDER BY e.id", (since,)).fetchall()
    return [{**dict(r), "detail": json.loads(r["detail"] or "{}")} for r in rows]


def now():
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def db():
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(SCHEMA)
    cols = {r[1] for r in conn.execute("PRAGMA table_info(items)")}
    if "since" not in cols:
        conn.execute("ALTER TABLE items ADD COLUMN since TEXT")
    if "messages" not in cols:
        conn.execute("ALTER TABLE items ADD COLUMN messages TEXT DEFAULT '[]'")
    if "notes" not in cols:
        conn.execute("ALTER TABLE items ADD COLUMN notes TEXT DEFAULT '[]'")
    if "origin" not in cols:
        conn.execute("ALTER TABLE items ADD COLUMN origin TEXT DEFAULT '{}'")
    if "message" not in cols:
        conn.execute("ALTER TABLE items ADD COLUMN message TEXT DEFAULT ''")
    if "prev_keys" not in cols:
        conn.execute("ALTER TABLE items ADD COLUMN prev_keys TEXT DEFAULT '[]'")
    if "energy" not in cols:
        conn.execute("ALTER TABLE items ADD COLUMN energy TEXT DEFAULT ''")
    if not conn.execute("SELECT 1 FROM announcements LIMIT 1").fetchone():
        r = conn.execute("SELECT v FROM meta WHERE k='note'").fetchone()
        if r:
            conn.execute("INSERT INTO announcements (at, note) VALUES (?,?)", (json.loads(r["v"]).get("at") or now(), r["v"]))
            conn.commit()
    return conn


def row_to_item(r):
    d = dict(r)
    d["links"] = json.loads(d["links"] or "[]")
    d["steps"] = json.loads(d["steps"] or "[]")
    d["notes"] = json.loads(d.get("notes") or "[]")
    d["messages"] = json.loads(d.get("messages") or "[]")
    d["origin"] = json.loads(d.get("origin") or "{}")
    d["prev_keys"] = json.loads(d.get("prev_keys") or "[]")
    d["urgent"] = bool(d["urgent"])
    d["important"] = bool(d["important"])
    d["pinned"] = bool(d["pinned"])
    d["user_placed"] = bool(d["user_placed"])
    d["needs_triage"] = bool(d["needs_triage"])
    return d


# The board's day turns at 04:00, not midnight: a late night still belongs to the day before, so
# "tomorrow" snoozes wake and the day resets in the early morning, ahead of the first train.
DAY_TURN_HOUR = 4


def service_date():
    return (datetime.now() - timedelta(hours=DAY_TURN_HOUR)).date()


def cron_days(field):
    """Python weekdays (Mon=0) from a cron day-of-week field such as "1-5" or "1,3,5"."""
    out = set()
    for part in str(field).split(","):
        part = part.strip()
        if part in ("*", ""):
            return set(range(7))
        a, _, b = part.partition("-")
        for d in range(int(a), int(b or a) + 1):
            out.add((d - 1) % 7)
    return out or set(range(7))


# The days the station runs (the morning scan's days, Monday to Friday by default). "Tomorrow" means
# the next of these: on a Friday evening the next departure is Monday's first train.
SERVICE_DAYS = cron_days(CFG["scan"]["days"])


def next_service_date(base=None):
    d = (base or service_date()) + timedelta(days=1)
    while d.weekday() not in SERVICE_DAYS:
        d += timedelta(days=1)
    return d


def wake_snoozed(conn):
    today = service_date().isoformat()
    conn.execute("UPDATE items SET status='open', snooze_until=NULL WHERE status='snoozed' "
                 "AND snooze_until IS NOT NULL AND snooze_until <= ?", (today,))


def energy_of(i):
    """How much of him a task takes: what the scan set, or a guess from its kind and size."""
    if i.get("energy") in ENERGIES:
        return i["energy"]
    est = i.get("estimate_min")
    if i.get("kind") in ("admin", "reply", "ask") or (est is not None and est <= 10):
        return "low"
    if i.get("kind") in ("start",) or (est is not None and est >= 45):
        return "sharp"
    return "ok"


def focus_minutes(conn, keys=None):
    """Minutes spent in focus sessions, per item, from the events log."""
    out = {}
    for r in conn.execute("SELECT key, detail FROM events WHERE type='focus'"):
        if keys is None or r["key"] in keys:
            out[r["key"]] = out.get(r["key"], 0) + int(json.loads(r["detail"] or "{}").get("minutes") or 0)
    return out


def get_meta(conn, k, default=None):
    r = conn.execute("SELECT v FROM meta WHERE k=?", (k,)).fetchone()
    return json.loads(r["v"]) if r else default


def set_meta(conn, k, v):
    if v is None:
        conn.execute("DELETE FROM meta WHERE k=?", (k,))
    else:
        conn.execute("INSERT OR REPLACE INTO meta (k,v) VALUES (?,?)", (k, json.dumps(v, ensure_ascii=False)))


def day_state(conn):
    """Today's shape: the few items he picked, the one he chose to do now, and whether he shut down.
    A new day starts empty, or with the first departure he set the night before."""
    today = service_date().isoformat()
    day = get_meta(conn, "day") or {}
    if day.get("date") != today:
        nxt = get_meta(conn, "next_day") or {}
        day = {"date": today, "picks": nxt.get("picks", []) if nxt.get("date") == today else [],
               "current": None, "shutdown_at": None}
        set_meta(conn, "day", day)
        if nxt.get("date", "9999") <= today:
            set_meta(conn, "next_day", None)
        conn.commit()
    return day


def day_update(conn, p):
    day = day_state(conn)
    if "picks" in p:
        picks = [str(k) for k in p["picks"] if k][:5]
        if picks != day.get("picks"):
            log(conn, "day", "me", "planned", picks=picks)
        day["picks"] = picks
    if "current" in p:
        day["current"] = p["current"] or None
    if p.get("shutdown"):
        day["shutdown_at"] = now()
        log(conn, "day", "me", "shutdown", done=p.get("done", 0))
        evening_start(conn)
    if p.get("reopen"):
        day["shutdown_at"] = None
    if "tomorrow" in p:
        tmr = next_service_date().isoformat()
        set_meta(conn, "next_day", {"date": tmr, "picks": [str(k) for k in p["tomorrow"] if k][:3]})
    set_meta(conn, "day", day)
    conn.commit()
    return {"day": day, "next_day": get_meta(conn, "next_day")}


def session_elapsed(s, at=None):
    """Seconds of real work in a session, without its pauses."""
    t = datetime.fromisoformat(at or now())
    run = (t - datetime.fromisoformat(s["started_at"])).total_seconds() - s.get("paused_s", 0)
    if s.get("paused_at"):
        run -= (t - datetime.fromisoformat(s["paused_at"])).total_seconds()
    return max(0, run)


def session_action(conn, p):
    """One focus (or break) session at a time, shared by every device he opens the board on."""
    s = get_meta(conn, "session")
    act = p.get("action")
    if act == "start":
        if s:
            session_end(conn, s, "switched")
        minutes = max(1, min(int(p.get("minutes") or 25), 180))
        kind = "break" if p.get("kind") == "break" else "focus"
        key = p.get("key") or None  # a focus session without an item is free focus
        if key and not conn.execute("SELECT 1 FROM items WHERE key=?", (key,)).fetchone():
            raise ValueError("no such item")
        s = {"key": key, "kind": kind, "started_at": now(), "planned_s": minutes * 60, "paused_s": 0, "paused_at": None}
    elif not s:
        raise ValueError("no session running")
    elif act == "pause" and not s.get("paused_at"):
        s["paused_at"] = now()
    elif act == "resume" and s.get("paused_at"):
        s["paused_s"] = s.get("paused_s", 0) + (datetime.fromisoformat(now()) - datetime.fromisoformat(s["paused_at"])).total_seconds()
        s["paused_at"] = None
    elif act == "extend":
        # Time left: add to it. Time already up: that many more minutes from now.
        add, run = max(1, min(int(p.get("minutes") or 5), 120)) * 60, int(session_elapsed(s))
        s["planned_s"] = s["planned_s"] + add if s["planned_s"] > run else run + add
        if s.get("paused_at"):
            s["paused_s"] = s.get("paused_s", 0) + (datetime.fromisoformat(now()) - datetime.fromisoformat(s["paused_at"])).total_seconds()
            s["paused_at"] = None
    elif act == "stop":
        session_end(conn, s, str(p.get("outcome") or "stopped"))
        s = None
    set_meta(conn, "session", s)
    conn.commit()
    return {"session": s}


def session_end(conn, s, outcome):
    minutes = round(session_elapsed(s) / 60)
    if s.get("kind") == "focus" and s.get("key") and minutes >= 1:
        log(conn, s["key"], "me", "focus", minutes=minutes, outcome=outcome)


def board(conn, include_old=False):
    wake_snoozed(conn)
    conn.commit()
    week_ago = (datetime.now() - timedelta(days=7)).date().isoformat()
    if include_old:
        rows = conn.execute("SELECT * FROM items").fetchall()
    else:
        rows = conn.execute("SELECT * FROM items WHERE status IN ('open','snoozed') "
                            "OR (status IN ('done','dropped') AND done_at >= ?)", (week_ago,)).fetchall()
    day_state(conn)
    meta = {r["k"]: json.loads(r["v"]) for r in conn.execute("SELECT * FROM meta")}
    meta["open_hour"] = open_hour()
    meta["service_days"] = sorted((d + 1) % 7 for d in SERVICE_DAYS)  # JavaScript getDay numbers
    meta["service_date"] = service_date().isoformat()
    meta["next_service_date"] = next_service_date().isoformat()
    since = meta.get("last_ack") or (datetime.now().astimezone() - timedelta(days=1)).isoformat(timespec="seconds")
    return {"items": [row_to_item(r) for r in rows], "meta": meta, "now": now(),
            "changes": {"since": since, "events": changes_since(conn, since)}}


def done_page(conn, before=None, limit=30, status="done"):
    """Finished items, newest first, one page at a time for the Done timeline. Folded items are not wins.
    status='discarded' pages through the items he threw away instead."""
    if status not in ("done", "discarded"):
        raise ValueError("bad status")
    limit = max(1, min(int(limit), 100))
    rows = conn.execute("SELECT * FROM items WHERE status=? AND done_at IS NOT NULL AND done_at < ? "
                        "ORDER BY done_at DESC LIMIT ?", (status, before or "9999", limit + 1)).fetchall()
    items = [row_to_item(r) for r in rows[:limit]]
    return {"items": items, "more": len(rows) > limit, "next": items[-1]["done_at"] if items else None}


def norm_steps(steps):
    out = []
    for s in steps or []:
        if isinstance(s, str):
            out.append({"text": s, "done": False})
        elif isinstance(s, dict) and s.get("text"):
            out.append({"text": str(s["text"]), "done": bool(s.get("done"))})
    return out


def merge_steps(old, new):
    """Keep the user's ticks. Same text keeps its done flag; a ticked step is never dropped."""
    done = {s["text"] for s in old if s.get("done")}
    out = [{"text": s["text"], "done": s["done"] or s["text"] in done} for s in new]
    have = {s["text"] for s in out}
    for n, s in enumerate(old):
        if s.get("done") and s["text"] not in have:
            out.insert(min(n, len(out)), {"text": s["text"], "done": True})
    return out


def carry_progress(conn, src, target_key):
    """Folding never loses his work: ticked steps and notes move to the target item."""
    t = conn.execute("SELECT steps, notes FROM items WHERE key=?", (target_key,)).fetchone()
    if not t:
        return
    steps = json.loads(t["steps"] or "[]")
    texts = {s["text"] for s in steps}
    steps += [s for s in src["steps"] if s.get("done") and s["text"] not in texts]
    notes = json.loads(t["notes"] or "[]") + [dict(n, text=f"{n['text']} (from {src['title']})") for n in src["notes"]]
    conn.execute("UPDATE items SET steps=?, notes=? WHERE key=?",
                 (json.dumps(steps, ensure_ascii=False), json.dumps(notes, ensure_ascii=False), target_key))


def find_item(conn, key):
    """The item with this key, or the one that took it over (a ref copied before a branch became a PR)."""
    r = conn.execute("SELECT * FROM items WHERE key=?", (key,)).fetchone()
    return r or conn.execute("SELECT * FROM items WHERE prev_keys LIKE ? ORDER BY updated_at DESC",
                             (f"%{json.dumps(key)}%",)).fetchone()


def retired(conn, key):
    """A key that now lives on under another key. The scan must not bring it back as its own item."""
    if conn.execute("SELECT 1 FROM items WHERE key=?", (key,)).fetchone():
        return False
    r = find_item(conn, key)
    return bool(r) and key in json.loads(r["prev_keys"] or "[]")


def adopt(conn, old_key, new_key):
    """The same piece of work under a new key (a local branch became a PR): one item, not two.

    The item keeps his notes, ticked steps, matrix placement, pin, start date and history. If the new key
    already has its own item, the two are merged into it and the old row goes away."""
    if not old_key or old_key == new_key:
        return False
    old = conn.execute("SELECT * FROM items WHERE key=?", (old_key,)).fetchone()
    if not old:
        return False
    old = row_to_item(old)
    new = conn.execute("SELECT * FROM items WHERE key=?", (new_key,)).fetchone()
    prev = [k for k in old["prev_keys"] if k != new_key] + [old_key]
    conn.execute("UPDATE events SET key=? WHERE key=?", (new_key, old_key))
    if new is None:
        vals = {"key": new_key, "prev_keys": json.dumps(prev)}
        if old["status"] in ("done", "dropped") and old["done_by"] == "agent":
            # The scan closed it only because the work moved on ("PR opened"): it is still his to finish.
            vals.update(status="open", done_at=None, done_by=None, done_stage=None, resolution="")
    else:
        new = row_to_item(new)
        texts = {s["text"] for s in new["steps"]}
        steps = [s for s in old["steps"] if s.get("done") and s["text"] not in texts] + new["steps"]
        notes = sorted(old["notes"] + new["notes"], key=lambda n: n.get("at") or "")
        sent = [m for m in old["messages"] if m.get("sent")]
        firsts = [x for x in (old["first_seen"], new["first_seen"]) if x]
        sinces = [x for x in (old["since"], new["since"]) if x]
        vals = {"steps": json.dumps(steps, ensure_ascii=False), "notes": json.dumps(notes, ensure_ascii=False),
                "messages": json.dumps(sent + new["messages"], ensure_ascii=False),
                "pinned": int(old["pinned"] or new["pinned"]),
                "first_seen": min(firsts) if firsts else None, "since": min(sinces) if sinces else None,
                "prev_keys": json.dumps([k for k in new["prev_keys"] if k not in prev] + prev)}
        if old["user_placed"] and not new["user_placed"]:
            vals.update(urgent=int(old["urgent"]), important=int(old["important"]), user_placed=1)
        if old["status"] == "discarded" and new["status"] != "discarded":
            # He threw the work away under its old key; the new key is the same work.
            vals.update(status="discarded", done_at=old["done_at"], done_by="me", pinned=0)
        conn.execute("DELETE FROM items WHERE key=?", (old_key,))
    sets = ",".join(f"{k}=?" for k in vals)
    conn.execute(f"UPDATE items SET {sets} WHERE key=?",
                 [*vals.values(), old_key if new is None else new_key])
    log(conn, new_key, "ai", "continued", frm=old_key, title=old["title"])
    return True


def user_touched(item):
    """The user has put work into this item: ticked steps, notes, or a pin."""
    return any(s.get("done") for s in item["steps"]) or bool(item["notes"]) or item["pinned"]


def upsert(conn, items):
    """Agent writes. Never overrides what the user decided, except when the situation changed."""
    ts = now()
    report = {"added": 0, "updated": 0, "resolved": 0, "reopened": 0, "continued": 0, "retired": 0}
    # Folds go last, so a target that reopens in this same batch is open by the time something folds into it.
    for it in sorted(items, key=lambda i: bool(i.get("merged_into"))):
        key = it.get("key")
        if not key or not it.get("title"):
            raise ValueError(f"item needs key and title: {it}")
        continues = it.get("continues") or []
        for old_key in [continues] if isinstance(continues, str) else continues:
            report["continued"] += adopt(conn, old_key, key)
        if retired(conn, key):
            report["retired"] += 1
            continue
        if it.get("kind") and it["kind"] not in KINDS:
            raise ValueError(f"unknown kind {it['kind']} for {key}")
        if it.get("energy") and it["energy"] not in ENERGIES:
            raise ValueError(f"unknown energy {it['energy']} for {key} (low, ok, sharp)")
        cur = conn.execute("SELECT * FROM items WHERE key=?", (key,)).fetchone()
        vals = {f: it[f] for f in AGENT_FIELDS if f in it}
        if "links" in vals:
            vals["links"] = json.dumps(vals["links"])
        if "messages" in vals:
            vals["messages"] = json.dumps(vals["messages"], ensure_ascii=False)
        if "origin" in vals:
            vals["origin"] = json.dumps(vals["origin"] if isinstance(vals["origin"], dict) else {}, ensure_ascii=False)
        for b in ("urgent", "important"):
            if b in vals:
                vals[b] = int(bool(vals[b]))
        steps = norm_steps(it["steps"]) if "steps" in it else None

        if cur is None:
            if it.get("resolved"):
                continue
            vals.setdefault("source", key.split(":", 1)[0])
            vals.update(key=key, first_seen=ts, last_seen=ts, updated_at=ts, status="open",
                        steps=json.dumps(steps or []))
            cols = ",".join(vals)
            conn.execute(f"INSERT INTO items ({cols}) VALUES ({','.join('?' * len(vals))})",
                         list(vals.values()))
            report["added"] += 1
            log(conn, key, "ai", "added", title=it["title"],
                quad=QUAD[(vals.get("urgent", 0), vals.get("important", 1))])
            continue

        cur = row_to_item(cur)
        if cur["user_placed"]:
            vals.pop("urgent", None)
            vals.pop("important", None)
        old_q = QUAD[(int(cur["urgent"]), int(cur["important"]))]
        new_q = QUAD[(vals.get("urgent", int(cur["urgent"])), vals.get("important", int(cur["important"])))]
        if old_q != new_q:
            log(conn, key, "ai", "moved", frm=old_q, to=new_q)
        if "stage" in vals and vals["stage"] and vals["stage"] != cur["stage"] and not it.get("resolved"):
            log(conn, key, "ai", "stage", frm=cur["stage"], to=vals["stage"])
        if cur["needs_triage"]:
            log(conn, key, "ai", "sorted", quad=new_q)
        new_work = False
        if steps is not None:
            merged = merge_steps(cur["steps"], steps)
            known = {s["text"] for s in cur["steps"]}
            new_work = any(not s["done"] and s["text"] not in known for s in merged)
            vals["steps"] = json.dumps(merged)
        vals["last_seen"] = ts
        vals["updated_at"] = ts
        vals["needs_triage"] = 0

        # A closed item comes back when the situation moved on: a new stage, or a step that was not there.
        closed = cur["status"] in ("done", "dropped") and not it.get("merged_into") and not it.get("resolved")
        new_stage = it.get("stage", cur["stage"])
        reopen = closed and bool(it.get("reopen") or new_work
                                 or (new_stage and new_stage != (cur["done_stage"] or "")))
        touched = user_touched(cur)
        if touched:
            # Messages he already sent are frozen. New unsent ones (follow-ups) may be added.
            vals.pop("message", None)
            if "messages" in vals:
                sent = [m for m in cur["messages"] if m.get("sent")]
                frozen = {(m.get("via"), m.get("to")) for m in sent}
                new = [m for m in json.loads(vals["messages"])
                       if not m.get("sent") and ((m.get("via"), m.get("to")) not in frozen or m.get("followup") or reopen)]
                vals["messages"] = json.dumps(sent + new, ensure_ascii=False)
        target = conn.execute("SELECT status FROM items WHERE key=?", (it["merged_into"],)).fetchone() \
            if it.get("merged_into") else None
        if target and target["status"] not in ("open", "snoozed"):
            # Never fold into a closed item: the work would vanish from the board. Keep this one as it is.
            it = {k: v for k, v in it.items() if k != "merged_into"}
        if it.get("merged_into") and touched:
            carry_progress(conn, cur, it["merged_into"])
        if it.get("merged_into"):
            if cur["status"] in ("open", "snoozed"):
                vals.update(status="dropped", done_at=ts, done_by="agent", done_stage=vals.get("stage", cur["stage"]),
                            resolution=f"folded into {it['merged_into']}")
                log(conn, key, "ai", "folded", into=it["merged_into"])
        elif it.get("resolved"):
            if cur["status"] in ("open", "snoozed"):
                vals.update(status="done", done_at=ts, done_by="agent",
                            resolution=it.get("resolution", "resolved at the source"))
                report["resolved"] += 1
                log(conn, key, "ai", "resolved", resolution=vals["resolution"])
        elif reopen:
            vals.update(status="open", done_at=None, done_by=None, done_stage=None, resolution="")
            if steps is not None:
                # A new round: the steps sent now are to do again; older ticked ones stay as history.
                sent_now = {s["text"]: s["done"] for s in steps}
                vals["steps"] = json.dumps([dict(s, done=sent_now.get(s["text"], s["done"]))
                                            for s in json.loads(vals["steps"])])
            report["reopened"] += 1
            log(conn, key, "ai", "reopened", stage=new_stage)
        sets = ",".join(f"{k}=?" for k in vals)
        conn.execute(f"UPDATE items SET {sets} WHERE key=?", [*vals.values(), key])
        report["updated"] += 1
    conn.commit()
    return report


def user_patch(conn, key, p):
    cur = conn.execute("SELECT * FROM items WHERE key=?", (key,)).fetchone()
    if not cur:
        return None
    vals = {"updated_at": now()}
    if "status" in p:
        st = p["status"]
        if st not in STATUSES:
            raise ValueError("bad status")
        vals["status"] = st
        if st in ("done", "dropped", "discarded"):
            vals.update(done_at=now(), done_by="me", done_stage=cur["stage"] or "", pinned=0)
        else:
            vals.update(done_at=None, done_by=None, done_stage=None)
        if st == "snoozed":
            days = int(p.get("days", 1))
            base = service_date()
            # "Tomorrow" is the next service day: on a Friday it lands on Monday, not on Saturday.
            d = next_service_date(base) if days == 1 or p.get("until") == "next" else base + timedelta(days=days)
            if p.get("until") == "monday":
                d = base + timedelta(days=(7 - base.weekday()) or 7)
            vals["snooze_until"] = d.isoformat()
            vals["pinned"] = 0
    if isinstance(p.get("step"), dict):
        # One tick from the page, applied to the steps as they are now: a T3 thread may have ticked or
        # added steps since the page loaded, and sending the page's whole list would undo that.
        steps, s = norm_steps(json.loads(cur["steps"] or "[]")), p.pop("step")
        n = next((n for n, x in enumerate(steps) if x["text"] == s.get("text")), None)
        if n is None:
            raise ValueError("that step changed since the page loaded; reload")
        steps[n]["done"] = bool(s.get("done"))
        p["steps"] = steps
    if "steps" in p:
        vals["steps"] = json.dumps(norm_steps(p["steps"]))
    if "pinned" in p:
        vals["pinned"] = int(bool(p["pinned"]))
    for b in ("urgent", "important"):
        if b in p:
            vals[b] = int(bool(p[b]))
            vals["user_placed"] = 1
    if "title" in p:
        vals["title"] = str(p["title"])[:300]
    if "energy" in p:
        if p["energy"] and p["energy"] not in ENERGIES:
            raise ValueError("bad energy")
        vals["energy"] = p["energy"] or ""
    if p.get("note"):
        n = p["note"]
        text = str(n.get("text") if isinstance(n, dict) else n).strip()[:1000]
        if text:
            action = str(n.get("action", "")) if isinstance(n, dict) else ""
            notes = json.loads(cur["notes"] or "[]")
            notes.append({"at": now(), "text": text, "action": action})
            vals["notes"] = json.dumps(notes, ensure_ascii=False)
            log(conn, key, "me", "note", text=text, action=action)
    if "status" in p:
        log(conn, key, "me", {"open": "reopened"}.get(p["status"], p["status"]), until=vals.get("snooze_until"))
    if "urgent" in p or "important" in p:
        new_q = QUAD[(vals.get("urgent", cur["urgent"]), vals.get("important", cur["important"]))]
        log(conn, key, "me", "moved", frm=QUAD[(cur["urgent"], cur["important"])], to=new_q)
    if "steps" in p:
        before = sum(1 for s_ in json.loads(cur["steps"] or "[]") if s_.get("done"))
        after = sum(1 for s_ in norm_steps(p["steps"]) if s_["done"])
        if after > before:
            log(conn, key, "me", "step", done=after, total=len(p["steps"]))
    sets = ",".join(f"{k}=?" for k in vals)
    conn.execute(f"UPDATE items SET {sets} WHERE key=?", [*vals.values(), key])
    conn.commit()
    return row_to_item(conn.execute("SELECT * FROM items WHERE key=?", (key,)).fetchone())


# What a T3 thread may do to an item's steps. It never changes the item's status: only the owner closes an
# item, or the scan on evidence. Ticked steps are the owner's record, so a thread never rewords, moves or drops one.
STEP_OPS = {"tick", "add", "edit", "drop"}
STEP_MAX = 10       # an item is never grown past this many steps
STEP_ADD_MAX = 3    # steps a thread may add to one item in a day
STEP_DROP_MAX = 2   # open steps a thread may drop or reword on one item in a day


def step_index(steps, ref):
    """A step by its number as `departures show` prints it (1-based), or by its text (exact, then a
    unique case-insensitive substring)."""
    ref = str(ref).strip()
    if ref.isdigit():
        n = int(ref) - 1
        if 0 <= n < len(steps):
            return n
        raise ValueError(f"no step {ref}: the item has {len(steps)}")
    exact = [n for n, s in enumerate(steps) if s["text"] == ref]
    if exact:
        return exact[0]
    hits = [n for n, s in enumerate(steps) if ref.lower() in s["text"].lower()]
    if len(hits) == 1:
        return hits[0]
    raise ValueError(f"{'no step matches' if not hits else 'more than one step matches'} {ref!r}; use its number")


def agent_step(conn, key, op, ref=None, text=None, after=None, actor="ai"):
    """A thread's small change to an item's steps: tick one, add one, reword or drop an open one."""
    r = find_item(conn, key)
    if not r:
        raise ValueError(f"no item {key}")
    if op not in STEP_OPS:
        raise ValueError(f"unknown step op {op} ({', '.join(sorted(STEP_OPS))})")
    it = row_to_item(r)
    key, steps = it["key"], it["steps"]
    if it["status"] in ("dropped", "discarded"):
        raise ValueError(f"{key} is {it['status']}; leave it")
    today = conn.execute("SELECT detail FROM events WHERE key=? AND actor=? AND type='step' AND at >= ?",
                         (key, actor, service_date().isoformat())).fetchall()
    did = [json.loads(e["detail"] or "{}").get("op") for e in today]
    text = " ".join(str(text or "").split())[:200]
    if op == "tick":
        n = step_index(steps, ref)
        if steps[n]["done"]:
            return {"key": key, "changed": False, "steps": steps}
        steps[n]["done"] = True
        detail = {"op": "tick", "text": steps[n]["text"]}
    elif op == "add":
        if not text:
            raise ValueError("a new step needs its text")
        if any(s["text"] == text for s in steps):
            raise ValueError("the item already has that step")
        if len(steps) >= STEP_MAX:
            raise ValueError(f"the item already has {len(steps)} steps; leave reorganizing to the morning scan")
        if did.count("add") >= STEP_ADD_MAX:
            raise ValueError(f"already added {STEP_ADD_MAX} steps today; tell the owner what else is missing instead")
        if after is None:
            # By default before the closing step, the one that makes the item done.
            at = len(steps) - 1 if steps and not steps[-1]["done"] else len(steps)
        else:
            at = 0 if str(after).strip() == "0" else step_index(steps, after) + 1
        steps.insert(at, {"text": text, "done": False})
        detail = {"op": "add", "text": text}
    else:
        n = step_index(steps, ref)
        if steps[n]["done"]:
            raise ValueError("that step is ticked; ticked steps stay as they are")
        if sum(o in ("edit", "drop") for o in did) >= STEP_DROP_MAX:
            raise ValueError(f"already changed {STEP_DROP_MAX} steps today; tell the owner instead")
        if op == "drop" and sum(not s["done"] for s in steps) <= 1:
            raise ValueError("that is the last open step; it stays until the owner or the scan closes the item")
        old = steps[n]["text"]
        if op == "edit":
            if not text:
                raise ValueError("a reworded step needs its new text")
            steps[n]["text"] = text
            detail = {"op": "edit", "frm": old, "text": text}
        else:
            del steps[n]
            detail = {"op": "drop", "text": old}
    done = sum(s["done"] for s in steps)
    conn.execute("UPDATE items SET steps=?, updated_at=? WHERE key=?",
                 (json.dumps(steps, ensure_ascii=False), now(), key))
    log(conn, key, actor, "step", done=done, total=len(steps), **detail)
    conn.commit()
    return {"key": key, "changed": True, "steps": steps, "all_done": done == len(steps)}


def agent_report(conn, key, text, moved_to=None):
    """A thread's hand-off on the item: what it did and what is left for the owner. Shown with the notes,
    marked as the agent's. `moved_to` names the key the work lives on under (a new PR), so the next scan
    carries the item over instead of closing it as a win."""
    r = find_item(conn, key)
    if not r:
        raise ValueError(f"no item {key}")
    text = str(text or "").strip()[:800]
    if not text:
        raise ValueError("a report needs its text: what you did and what is left for the owner")
    it = row_to_item(r)
    note = {"at": now(), "text": text, "action": "report", "by": "ai"}
    if moved_to:
        note["moved_to"] = str(moved_to).strip()
    notes = it["notes"] + [note]
    conn.execute("UPDATE items SET notes=?, updated_at=? WHERE key=?",
                 (json.dumps(notes, ensure_ascii=False), now(), it["key"]))
    log(conn, it["key"], "ai", "report", text=text, moved_to=note.get("moved_to"))
    conn.commit()
    return note


def add_manual(conn, title):
    key = "manual:" + uuid.uuid4().hex[:10]
    ts = now()
    conn.execute("INSERT INTO items (key,title,source,kind,status,needs_triage,urgent,important,"
                 "first_seen,last_seen,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                 (key, title[:300], "manual", "task", "open", 1, 0, 1, ts, ts, ts))
    log(conn, key, "me", "captured", title=title[:300])
    conn.commit()
    return row_to_item(conn.execute("SELECT * FROM items WHERE key=?", (key,)).fetchone())



def uncapture(conn, key):
    """Undo of a brain dump: only a fresh, unsorted manual item can be taken back, and it leaves no trace."""
    r = conn.execute("SELECT first_seen, needs_triage FROM items WHERE key=? AND key LIKE 'manual:%'", (key,)).fetchone()
    if not r or not r["needs_triage"]:
        return False
    if (datetime.now(timezone.utc) - datetime.fromisoformat(r["first_seen"])).total_seconds() > 600:
        return False
    conn.execute("DELETE FROM items WHERE key=?", (key,))
    conn.execute("DELETE FROM events WHERE key=?", (key,))
    conn.commit()
    return True

def set_note(conn, note):
    note = dict(note)
    note["at"] = now()
    conn.execute("INSERT OR REPLACE INTO meta (k,v) VALUES ('note',?)", (json.dumps(note),))
    conn.execute("INSERT INTO announcements (at, note) VALUES (?,?)", (note["at"], json.dumps(note)))
    conn.commit()


def announcements(conn, limit=30):
    """The scan's announcements, newest first, each with what changed in the run up to it:
    the events since the announcement before it (or the 12 hours before the oldest one)."""
    rows = conn.execute("SELECT at, note FROM announcements ORDER BY at DESC LIMIT ?", (int(limit) + 1,)).fetchall()
    out = []
    for n, r in enumerate(rows[:int(limit)]):
        prev = rows[n + 1]["at"] if n + 1 < len(rows) else \
            (datetime.fromisoformat(r["at"]) - timedelta(hours=12)).isoformat(timespec="seconds")
        ev = conn.execute("SELECT e.*, i.title, i.status FROM events e LEFT JOIN items i ON i.key=e.key "
                          "WHERE e.at > ? AND e.at <= ? ORDER BY e.id", (prev, r["at"])).fetchall()
        out.append({**json.loads(r["note"]), "at": r["at"], "since": prev,
                    "events": [{**dict(e), "detail": json.loads(e["detail"] or "{}")} for e in ev]})
    return out


def local_scan(roots, days=30):
    """Read-only: local work that never reached a PR (unpushed or uncommitted)."""
    import subprocess

    def git(repo, *a):
        r = subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, timeout=30)
        return r.stdout.strip()

    out = []
    for root in roots:
        if not Path(root).is_dir():
            continue
        for repo in sorted(Path(root).iterdir()):
            if not (repo / ".git").exists():
                continue
            dirty = [l for l in git(repo, "status", "--porcelain").splitlines() if l]
            refs = git(repo, "for-each-ref", f"--format=%(refname:short)\t%(upstream:short)\t%(upstream:track)\t%(committerdate:iso-strict)",
                       "refs/heads").splitlines()
            branches = []
            cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
            for line in refs:
                name, upstream, track, date = (line.split("\t") + ["", "", "", ""])[:4]
                if date < cutoff or name in ("develop", "main", "master"):
                    continue
                if not upstream or "ahead" in track:
                    branches.append({"branch": name, "upstream": upstream or None, "track": track, "last_commit": date})
            if dirty or branches:
                out.append({"repo": str(repo), "current": git(repo, "branch", "--show-current"),
                            "uncommitted": len(dirty), "unpushed_branches": branches})
    return out


QNAME = {"do": "Do now", "plan": "Plan", "quick": "Quick", "later": "Later"}


# Departure melodies for the end-of-focus sound: any audio files in this folder, one picked at random.
# Never in the repo (station melodies are copyrighted); see README for one way to fill it.
MELODIES = Path(xp(CFG["sound"]["melodies"]))
AUDIO = {".mp3": "audio/mpeg", ".ogg": "audio/ogg", ".opus": "audio/ogg", ".m4a": "audio/mp4",
         ".wav": "audio/wav", ".webm": "audio/webm"}


def melodies():
    try:
        return sorted(f.name for f in MELODIES.iterdir() if f.is_file() and f.suffix.lower() in AUDIO)
    except OSError:
        return []


JIRA = CFG["jira"]["site"].rstrip("/") + "/browse/" if CFG["jira"]["site"] else ""


def origin_of(i):
    """Where the item came from: what the scan wrote in `origin`, filled in from the key where it left gaps."""
    src, _, rest = i["key"].partition(":")
    d = {}
    if src in ("gh", "review") and "#" in rest:
        repo, n = rest.rsplit("#", 1)
        d = {"via": "GitHub", "where": f"{repo.split('/')[-1]}#{n}", "url": f"https://github.com/{repo}/pull/{n}",
             "who": "you" if src == "gh" else ""}
        if src == "review":
            d["where"] += " (review requested)"
    elif src == "jira":
        d = {"via": "Jira", "where": rest, **({"url": JIRA + rest} if JIRA else {})}
    elif src == "teams":
        conv, _, msg = rest.rpartition(":")
        d = {"via": "Teams", "where": "a chat" if conv.startswith("19:") else conv}
        if conv.startswith("19:") and msg.isdigit():
            d["url"] = f"https://teams.microsoft.com/l/message/{conv}/{msg}"
    elif src == "slack":
        d = {"via": "Slack", "where": rest.split(":")[0]}
    elif src == "local":
        repo, _, branch = rest.partition(":")
        d = {"via": "Local branch", "where": f"{repo} {branch}".strip()}
    elif src == "note":
        d = {"via": "Daily note", "where": rest.split(":")[0]}
    elif src == "ask":
        d = {"via": "Bundled asks", "where": rest}
    elif src == "manual":
        d = {"via": "Brain dump", "who": "you", "at": (i.get("first_seen") or "")[:10]}
    else:
        d = {"via": i.get("source") or src}
    d.update({k: v for k, v in (i.get("origin") or {}).items() if v})
    return d


def origin_line(o):
    who = o.get("who")
    parts = [o.get("via", ""), o.get("where", ""), f"by {who}" if who and who != "you" else ("yours" if who else ""),
             (o.get("at") or "")[:10]]
    return " · ".join(p for p in parts if p)


def ref_line(i):
    """One line to hand an agent. The departures skill turns it into `departures show KEY`.
    (Older refs start with `focus-board item`; the skill reads both.)"""
    return f'departures item {i["key"]} "{i["title"]}"'


def share_text(i):
    """The item as plain text to paste to a person: what, why, where from, link, steps. No keys, no private notes."""
    out = [i["title"]]
    if i.get("why"):
        out.append(i["why"])
    o = origin_of(i)
    src = [o.get("via", ""), o.get("where", "")]
    who = o.get("who") if o.get("who") not in (None, "", "you") else ""
    line = "From " + " · ".join(x for x in src if x)
    if who:
        line += f", {who}"
    if o.get("at"):
        line += f", {o['at'][:10]}"
    out.append(line + (f': "{o["quote"]}"' if o.get("quote") else ""))
    state = [x for x in (i.get("stage"), f"due {i['due']}" if i.get("due") else "") if x]
    if state:
        out.append("Status: " + " · ".join(state))
    link = i.get("url") or o.get("url")
    if link:
        out.append(link)
    if i.get("steps"):
        out.append("")
        out += [f"{'✓' if s_['done'] else '•'} {s_['text']}" for s_ in i["steps"]]
    return "\n".join(out)


def reference(i, steps=True):
    """The whole item as compact text for an agent (`departures show KEY`, T3 prompts)."""
    q = QNAME[QUAD[(int(i["urgent"]), int(i["important"]))]]
    head = [f"kind {i['kind']}", f"box {q}"]
    if i.get("stage"):
        head.append(f"stage {i['stage']}")
    if i.get("project"):
        head.append(f"project {i['project']}")
    if i.get("status") != "open":
        head.append(f"status {i['status']}" + (f" until {i['snooze_until']}" if i.get("snooze_until") else ""))
    out = [f"Departures item `{i['key']}`: {i['title']}", " · ".join(head)]
    if i.get("why"):
        out.append(f"Why: {i['why']}")
    dates = [f"since {i['since'] or (i.get('first_seen') or '')[:10]}"]
    if i.get("due"):
        dates.append(f"due {i['due']}")
    out.append(" · ".join(dates))
    o = origin_of(i)
    out.append(f"From: {origin_line(o)}" + (f" ({o['url']})" if o.get("url") else ""))
    if o.get("quote"):
        out.append(f"> {o['quote']}")
    if i.get("url"):
        out.append(f"Open: {i['url']}")
    for l in i.get("links") or []:
        out.append(f"{l.get('label') or 'Link'}: {l.get('url')}")
    if i.get("first_step"):
        out.append(f"First step: {i['first_step']}")
    if steps and i.get("steps"):
        out.append("Steps:")
        out += [f"{n}. [{'x' if s['done'] else ' '}] {s['text']}" for n, s in enumerate(i["steps"], 1)]
    msgs = [m for m in i.get("messages") or [] if m.get("text")]
    if msgs:
        out.append("Messages to send (text he pastes himself):")
        for m in msgs:
            where = " to ".join(x for x in (m.get("via"), m.get("to")) if x) or "message"
            out.append(f"- {where}{' (sent)' if m.get('sent') else ''}: {m['text']}")
    if i.get("notes"):
        out.append("His notes (`report` ones are a T3 thread's hand-off):")
        out += [f"- {n['at'][:10]}{' (' + n['action'] + ')' if n.get('action') else ''}: {n['text']}"
                + (f" [work moved to {n['moved_to']}]" if n.get("moved_to") else "") for n in i["notes"]]
    out.append(f"Live state: `departures show '{i['key']}'`")
    return "\n".join(out)


# The goal line for a T3 thread per kind. The steps he picks and the completion line come after it.
T3_GOALS = {
    "finish": "Get this to its next stage (now: {stage}). Code changes go in a separate git worktree on the "
              "PR's branch, so the main checkout stays as it is.",
    "review": "Review {url} for correctness bugs. Read every changed file and the code it calls, and give me "
              "a ranked list of findings with file:line, each with a concrete failure case.",
    "reply": "Research what they asked, from the code, tickets and chat history. Back every answer with a "
             "source or mark it unknown, and end with one reply I can paste as is, written the way "
             "{people} says I write.",
    "decide": "Lay out the options with the cost and risk of each, then recommend one, so I can decide in two "
              "minutes from your answer.",
}
T3_GOAL_DEFAULT = "Help me move this item forward."

# Steps only he can do: anything that reaches people or a remote, or needs him in the room.
HUMAN_STEP = re.compile(r"\b(send|post|paste|message|reply|ping|nudge|mention|ask|tell|call|meeting|daily|standup|"
                        r"teams|slack|push|merge|approve|request review|re-request|reviewers|transition|"
                        r"move|tick|mark .* done|submit|close|closing|decide|survey|tag|link it|create the \w+ ticket|"
                        r"open (?:the|a) pr|open the prs?\b|open a pr|add a reviewer)\b", re.I)


AGENT_VERBS = ("draft", "write", "research", "find", "read", "check", "look", "fix", "review")


def t3_parts(i):
    """What the board's T3 dialog builds a prompt from. The dialog assembles it from the steps he picks."""
    goal = T3_GOALS.get(i["kind"], T3_GOAL_DEFAULT).format(stage=i.get("stage") or "unknown",
                                                          url=i.get("url") or "the PR",
                                                          people=CFG["paths"]["people"] or "my notes on people")
    steps = [{"n": n, "text": st["text"], "agent": st["text"].lower().startswith(AGENT_VERBS) or not HUMAN_STEP.search(st["text"])}
             for n, st in enumerate(i["steps"]) if not st["done"]]
    return {"goal": goal, "steps": steps, "context": reference(i, steps=False), "project": t3_project(i),
            "progress": t3_progress(i)}


def t3_progress(i):
    """How a thread keeps the item's steps current. It ticks and adjusts steps; the item itself stays open."""
    k = i["key"].replace("'", "'\\''")
    return (f"Keep the item's steps current as you go, with the `departures` CLI (try `focusboard` if it is missing):\n"
            f"- `departures step '{k}' tick <n>` as soon as a step is really finished (number from `departures show '{k}'`, "
            f"or the step's text). Tick only what is actually done: a draft waiting for me to send it is not done.\n"
            f"- If a step turns out wrong or missing, adjust a little: `departures step '{k}' add \"<text>\"`, "
            f"`edit <n> \"<text>\"` or `drop <n>` (open steps only, a few a day). Keep the plan recognisable; "
            f"bigger reorganizing is for the morning scan.\n"
            f"- Never close the item itself (no done, resolved or status change, not even when every step is ticked). "
            f"I close it, or the morning scan does.\n"
            f"- Before you finish, leave the board a hand-off. Add a step for each thing that is now on me "
            f"(`departures step '{k}' add \"Request a reviewer on the new PR\"`), then "
            f"`departures report '{k}' \"<what you did, in 1 to 3 lines>\"`. If the work now lives under another "
            f"PR or ticket, add `--moved-to <its key, e.g. gh:org/repo#123>` so the board follows it. "
            f"End your answer with the same: what changed and what is on me.")


def t3_project(i):
    """A folder inside the T3 project this item belongs to. T3 resolves any path inside a project."""
    roots = [Path(xp(r)) for r in CFG["paths"]["repo_roots"]]
    src, _, rest = i["key"].partition(":")
    if src in ("gh", "review", "local"):
        repo = rest.split("#")[0].split(":")[0].split("/")[-1]
        for d in [r / repo for r in roots] + [Path.home() / "code" / repo]:
            if d.is_dir():
                return str(d)
    work = xp(CFG["t3"]["default_project"]) or (str(roots[0]) if roots else "")
    if work and src in ("gh", "review", "local", "jira", "teams", "slack", "ask", "note"):
        return work
    return xp(CFG["t3"]["scratch"]) or str(Path.home())


# Model choices offered in the board. The t3 CLI can pick the model but not its options, so a thread
# always starts at the model's default effort.
# The first one is the default. Set them in [t3] models.
T3_MODELS = CFG["t3"]["models"]


def t3_bin():
    if CFG["t3"]["bin"]:
        return xp(CFG["t3"]["bin"])
    vers = sorted((p for p in (Path.home() / ".t3/runtime/versions").glob("*/t3") if p.is_file()),
                  key=lambda p: [int(x) if x.isdigit() else x for x in p.parent.name.split(".")])
    if not vers:
        raise RuntimeError("T3 Code binary not found under ~/.t3/runtime/versions")
    return str(vers[-1])


def t3_start(conn, key, body):
    cur = conn.execute("SELECT * FROM items WHERE key=?", (key,)).fetchone()
    if not cur:
        return None
    item = row_to_item(cur)
    prompt = (body.get("prompt") or "").strip()
    model = body.get("model") or T3_MODELS[0]["id"]
    if not prompt:
        raise ValueError("prompt is empty")
    if "departures step" not in prompt:
        # A page loaded before an update builds the prompt without these lines; the thread still needs them.
        prompt += "\n\n" + t3_progress(item)
    if model not in {m["id"] for m in T3_MODELS}:
        raise ValueError(f"unknown model {model}")
    project = os.path.expanduser(body.get("project") or t3_project(item))
    title = (body.get("title") or item["title"]).strip()[:90]
    bin_ = t3_bin()
    r = subprocess.run([bin_, "thread", "start", "--json", "--title", title, "--provider", "claudeAgent",
                        "--model", model, project, "-"], input=prompt, capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip()[:400] or "t3 thread start failed")
    th = json.loads(r.stdout)
    thread_id = th.get("threadId")
    link = None
    try:
        s = subprocess.run([bin_, "thread", "show", thread_id, "--json", "--messages", "0"],
                           capture_output=True, text=True, timeout=30)
        link = json.loads(s.stdout)["thread"].get("link")
    except Exception:
        pass
    label = next(m["label"] for m in T3_MODELS if m["id"] == model)
    picked = [str(x) for x in body.get("steps") or []]
    what = f" for: {'; '.join(picked)}" if picked else ""
    user_patch(conn, key, {"note": {"text": f"Started a T3 thread ({label}){what}: {link or thread_id}", "action": "t3"}})
    return {"threadId": thread_id, "link": link}


SCAN_JOB = CFG["scan"]["job_id"]


def scheduler(*args):
    name = CFG["scan"]["scheduler"]
    exe = shutil.which(xp(name)) or str(Path.home() / ".local/bin" / name)
    r = subprocess.run([exe, *args], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip()[:300] or f"scheduler {args[0]} failed")
    return r.stdout


# "Station opens at": one morning time for the board and the scan. The scheduler job is the source of truth;
# the board reads its hour and patches it when he picks another. ([scan] open_hour in the config is the default.)
OPEN = {"hour": None, "read": 0.0}


def open_hour():
    if OPEN["hour"] is None or time.time() - OPEN["read"] > 300:
        try:
            cron = json.loads(scheduler("job", "show", SCAN_JOB)).get("schedule", "").split()
            OPEN["hour"] = int(cron[1])
        except Exception:
            OPEN["hour"] = OPEN["hour"] or int(CFG["scan"]["open_hour"])
        OPEN["read"] = time.time()
    return OPEN["hour"]


def set_open_hour(h):
    h = int(h)
    if not 5 <= h <= 11:
        raise ValueError("pick an hour from 05 to 11")
    import tempfile
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump({"schedule": f"0 {h} * * {CFG['scan']['days']}"}, f)
    try:
        scheduler("job", "patch", SCAN_JOB, f.name)
    finally:
        os.unlink(f.name)
    OPEN.update(hour=h, read=time.time())
    return {"open_hour": h}


def scan_status(job=None):
    """The latest run of the morning scan job (or another one): running or how it ended."""
    snap = json.loads(scheduler("snapshot"))
    runs = sorted((r for r in snap.get("runs", []) if r.get("jobId") == (job or SCAN_JOB)),
                  key=lambda r: r.get("startedAt") or "", reverse=True)
    if not runs:
        return {"running": False}
    r = runs[0]
    # How long the last good run took, so the works screen can say when to expect the board back.
    took = next((x.get("durationMs") for x in runs if x.get("finishedAt") and (x.get("outcome") or x.get("status")) == "success"
                 and x.get("durationMs")), None)
    return {"running": not r.get("finishedAt"), "id": r["id"], "status": r.get("outcome") or r.get("status"),
            "startedAt": r.get("startedAt"), "finishedAt": r.get("finishedAt"), "typicalS": round(took / 1000) if took else None}


# The evening check: End service starts a short read-only agent run that looks for anything that cannot wait
# until the next service day. It writes its verdict with `departures evening FILE` into meta `evening`
# ({date, started_at, status, result, decided}). The cover shows the inspection while it runs, then the urgent
# items for him to decide on, then "Closed for tonight".
EVENING_JOB = CFG["scan"]["evening_job_id"] or (SCAN_JOB[:-len("-morning")] if SCAN_JOB.endswith("-morning") else SCAN_JOB) + "-evening"


def evening_start(conn):
    ev = {"date": service_date().isoformat(), "started_at": now(), "status": "running", "result": None, "decided": None}
    try:
        if not scan_status(EVENING_JOB).get("running"):
            scheduler("job", "run", EVENING_JOB)
    except (RuntimeError, OSError, subprocess.SubprocessError, json.JSONDecodeError) as e:
        ev.update(status="unavailable", error=str(e)[:200])
    set_meta(conn, "evening", ev)


def evening_status(conn):
    """Today's evening check, with the scheduler's word on whether its run is still going."""
    ev = get_meta(conn, "evening")
    if not ev or ev.get("date") != service_date().isoformat():
        return None
    if ev.get("status") == "running":
        try:
            st = scan_status(EVENING_JOB)
        except (RuntimeError, OSError, subprocess.SubprocessError, json.JSONDecodeError):
            st = {}
        started = datetime.fromisoformat(ev["started_at"])
        run_at = datetime.fromisoformat(st["startedAt"].replace("Z", "+00:00")) if st.get("startedAt") else None
        if st.get("typicalS"):
            ev["typicalS"] = st["typicalS"]
        # A finished run of this evening without a verdict: it failed or forgot to write one. The cover moves on.
        if run_at and run_at >= started - timedelta(seconds=30) and not st.get("running"):
            ev.update(status="failed", error=f"the check ended without a verdict ({st.get('status') or 'unknown'})")
            set_meta(conn, "evening", ev)
            conn.commit()
        elif (datetime.now(timezone.utc) - started).total_seconds() > 60 * (int(CFG["scan"]["evening_timeout_minutes"]) + 10):
            ev.update(status="failed", error="the check took too long")
            set_meta(conn, "evening", ev)
            conn.commit()
    return ev


def evening_result(conn, res):
    """The agent's verdict: a headline, a short report on the day and the items that cannot wait."""
    ev = get_meta(conn, "evening") or {}
    if ev.get("date") != service_date().isoformat():
        ev = {"date": service_date().isoformat(), "started_at": now(), "decided": None}
    urgent = []
    for u in res.get("urgent") or []:
        if isinstance(u, dict) and (u.get("key") or u.get("title")):
            urgent.append({k: str(u[k])[:400] for k in ("key", "title", "why", "first_step", "url", "deadline", "estimate_min") if u.get(k) is not None})
    ev.update(status="done", at=now(), result={"headline": str(res.get("headline") or "")[:200],
                                                "report": str(res.get("report") or res.get("body") or "")[:800],
                                                "urgent": urgent[:5]})
    ev.pop("error", None)
    set_meta(conn, "evening", ev)
    log(conn, "day", "ai", "evening", urgent=len(urgent))
    conn.commit()
    return ev


def evening_decide(conn, p):
    ev = get_meta(conn, "evening") or {}
    if ev.get("date") != service_date().isoformat():
        raise ValueError("no evening check today")
    ev["decided"] = str(p.get("decided") or "close")
    log(conn, "day", "me", "evening-decided", decided=ev["decided"])
    set_meta(conn, "evening", ev)
    conn.commit()
    return ev


def scan_now():
    st = scan_status()
    if st.get("running"):
        return st
    scheduler("job", "run", SCAN_JOB)
    return {**scan_status(), "started": True}


def gh_json(*args):
    import subprocess
    r = subprocess.run(["gh", *args], capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        return {"error": r.stderr.strip()[:300]}
    return json.loads(r.stdout or "null")


PR_FIELDS = ("number,title,url,state,isDraft,createdAt,updatedAt,reviewDecision,reviewRequests,"
             "mergeable,mergeStateStatus,latestReviews,statusCheckRollup,headRefName,baseRefName,author")


def pr_stage(pr, mine):
    if pr.get("state") == "MERGED":
        return "merged"
    if pr.get("state") == "CLOSED":
        return "closed"
    checks = pr.get("statusCheckRollup") or []
    failing = [c.get("name") or c.get("context") for c in checks
               if (c.get("conclusion") or c.get("state") or "").upper() in ("FAILURE", "ERROR", "TIMED_OUT")]
    humans = [r for r in pr.get("latestReviews") or [] if not is_bot(r.get("author", {}).get("login", ""))]
    human_approved = any(r.get("state") == "APPROVED" for r in humans)
    if not mine:
        return "review requested"
    if pr.get("isDraft"):
        return "draft"
    if pr.get("mergeable") == "CONFLICTING":
        return "conflicts"
    if pr.get("reviewDecision") == "CHANGES_REQUESTED":
        return "changes requested"
    if failing:
        return "CI failing"
    pending = [c for c in checks if (c.get("status") or "").upper() in ("QUEUED", "IN_PROGRESS", "PENDING", "WAITING")
               or (c.get("state") or "").upper() == "PENDING"]
    if pr.get("reviewDecision") == "APPROVED":
        # GitHub's decision is what counts (a Cursor approval is fine). If it is still blocked with
        # nothing failing or running, required checks never reported (legacy CI).
        if pr.get("mergeStateStatus") == "BLOCKED" and not pending:
            return "stuck: required checks never report"
        return "approved: merge it"
    if not pr.get("reviewRequests") and not humans:
        return "ready: request review"
    return "in review"


def is_bot(login):
    login = (login or "").lower()
    return login.endswith("[bot]") or login in ("cursor", "copilot", "coderabbitai", "sonarqubecloud")


def base_ci(repo, branch, cache={}):
    """Latest CI on the PR's base branch, and since when it has been red."""
    k = (repo, branch)
    if k not in cache:
        runs = gh_json("run", "list", "-R", repo, "--branch", branch, "--limit", "15",
                       "--json", "conclusion,status,createdAt,url,name")
        if not isinstance(runs, list):
            cache[k] = None
        else:
            done = [r for r in runs if r.get("status") == "completed"]
            red = []
            for r in done:
                if r.get("conclusion") != "failure":
                    break
                red.append(r)
            cache[k] = {"branch": branch, "red": bool(red), "red_since": red[-1]["createdAt"] if red else None,
                        "latest_url": done[0]["url"] if done else None}
    return cache[k]


def gh_scan(extra_keys=(), local_keys=()):
    """Read-only GitHub snapshot: his open PRs, reviews he owes, and the state of PRs already on the board.

    A PR opened from a branch that is on the board as `local:<repo>:<branch>` says so in `continues`."""
    out = {"mine": [], "review_requested": [], "board_prs": [], "errors": []}
    seen = set()
    owners = [f"--owner={o}" for o in CFG["github"]["orgs"]]
    for bucket, flag in (("mine", "--author=@me"), ("review_requested", "--review-requested=@me")):
        found = gh_json("search", "prs", flag, "--state=open", *owners, "--limit=50",
                        "--json", "repository,number")
        if isinstance(found, dict) and "error" in found:
            out["errors"].append(found["error"])
            continue
        for f in found:
            repo = f["repository"]["nameWithOwner"]
            pr = gh_json("pr", "view", str(f["number"]), "-R", repo, "--json", PR_FIELDS)
            if "error" in pr:
                out["errors"].append(pr["error"])
                continue
            key = f"gh:{repo}#{f['number']}"
            seen.add(key)
            s = summarize_pr(pr, repo, bucket == "mine")
            local = f"local:{repo.split('/')[-1]}:{s['branch']}"
            if bucket == "mine" and local in local_keys:
                s["continues"] = local
            out[bucket].append(s)
    for key in extra_keys:
        k = key.split(":", 1)[1] if ":" in key else key
        if key in seen or "#" not in k:
            continue
        repo, num = k.rsplit("#", 1)
        pr = gh_json("pr", "view", num, "-R", repo, "--json", PR_FIELDS)
        if "error" not in pr:
            out["board_prs"].append({"board_key": key, **summarize_pr(pr, repo, key.startswith("gh:"))})
    return out


def summarize_pr(pr, repo, mine):
    return {"key": f"{'gh' if mine else 'review'}:{repo}#{pr['number']}", "repo": repo, "number": pr["number"],
            "title": pr["title"], "url": pr["url"], "author": (pr.get("author") or {}).get("login"),
            "branch": pr.get("headRefName"), "created": pr.get("createdAt"), "updated": pr.get("updatedAt"),
            "stage": pr_stage(pr, mine), "review_decision": pr.get("reviewDecision"),
            "reviewers_requested": [r.get("login") or r.get("name") for r in pr.get("reviewRequests") or []],
            "reviews": [{"by": r.get("author", {}).get("login"), "state": r.get("state"),
                         "bot": is_bot(r.get("author", {}).get("login"))} for r in pr.get("latestReviews") or []],
            "merge_state": pr.get("mergeStateStatus")}


# Live PR status for refs shown on the board. The page asks every minute; GitHub is asked far less:
# results are cached for PR_TTL seconds, one batched GraphQL query (up to 40 PRs) runs at most every
# PR_GAP seconds, in a background thread, and only for PRs a page asked about in the last 15 minutes.
PR_TTL, PR_GAP, PR_WATCH = 120, 30, 900
PR_REF = re.compile(r"^([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)#(\d+)$")
PR_CACHE, PR_WANTED = {}, {}
PR_LOCK, PR_WAKE = threading.Lock(), threading.Event()


def pr_status(refs):
    """Cached status for each ref ('org/repo#123'); marks stale ones for the background refresh."""
    t, out = time.time(), {}
    with PR_LOCK:
        for ref in refs[:200]:
            if not PR_REF.match(ref):
                continue
            PR_WANTED[ref] = t
            c = PR_CACHE.get(ref)
            if c:
                out[ref] = c["s"]
            if not c or t - c["at"] > PR_TTL:
                PR_WAKE.set()
    return out


def pr_label(pr, me):
    """What the board shows for a PR: its state (the icon), the one thing it needs next, and every
    fact behind that as a tooltip line."""
    if not pr:
        return {"state": "unknown", "signals": [], "text": "PR not found."}
    state = {"MERGED": "merged", "CLOSED": "closed"}.get(pr["state"]) or ("draft" if pr["isDraft"] else "open")
    names = {"merged": "Merged", "closed": "Closed", "draft": "Draft", "open": "Open"}
    if state in ("merged", "closed"):
        return {"state": state, "signals": [], "text": names[state] + "."}
    author = (pr.get("author") or {}).get("login") or ""
    mine = bool(me) and author.lower() == me.lower()
    req = [(n.get("requestedReviewer") or {}) for n in (pr.get("reviewRequests") or {}).get("nodes") or []]
    req_users = [r.get("login") for r in req if r.get("login")]
    req_names = req_users + [r.get("name") for r in req if r.get("name")]
    reviews = [(((n.get("author") or {}).get("login")) or "", n.get("state")) for n in
               (pr.get("latestOpinionatedReviews") or {}).get("nodes") or []]
    by_me = next((st for who, st in reviews if me and who.lower() == me.lower()), None)
    approved = [who for who, st in reviews if st == "APPROVED" and who.lower() != (me or "").lower()]
    changes = [who for who, st in reviews if st == "CHANGES_REQUESTED" and who.lower() != (me or "").lower()]
    checks = ((((pr.get("commits") or {}).get("nodes") or [{}])[0].get("commit") or {}).get("statusCheckRollup") or {}).get("state")
    conflicts = pr.get("mergeable") == "CONFLICTING"
    head = names[state] + (", yours" if mine else f", by {author}" if author else "")
    sig = []  # (icon key, what it means), in the order the board draws them
    waiting_me = bool(me) and me.lower() in [u.lower() for u in req_users]
    if waiting_me:
        sig.append(("your-review", "Waiting for your review"))
    if by_me == "APPROVED":
        sig.append(("you-approved", "You approved"))
    elif by_me == "CHANGES_REQUESTED":
        sig.append(("you-changes", "You requested changes"))
    ready = pr.get("reviewDecision") == "APPROVED" and not conflicts and checks not in ("FAILURE", "ERROR")
    if ready and state == "open":
        sig.append(("ready", "Approved, ready to merge" + (f" ({', '.join(approved)})" if approved else "")))
    elif approved:
        sig.append(("approved", "Approved by " + ", ".join(approved)))
    if changes:
        sig.append(("changes", "Changes requested by " + ", ".join(changes)))
    others = [n for n in req_names if not (me and n.lower() == me.lower())]
    if others:
        sig.append(("waiting", "Waiting for review from " + ", ".join(others)))
    if conflicts:
        sig.append(("conflicts", "Merge conflicts"))
    if checks in ("FAILURE", "ERROR"):
        sig.append(("failing", "Checks failing"))
    elif checks in ("PENDING", "EXPECTED"):
        sig.append(("running", "Checks running"))
    return {"state": state, "signals": [{"k": k, "t": t} for k, t in sig],
            "text": ". ".join([head] + [t for _, t in sig]) + "."}


def pr_fetch(refs):
    parts = []
    for n, ref in enumerate(refs):
        owner, repo, num = PR_REF.match(ref).groups()
        parts.append(f'p{n}: repository(owner: {json.dumps(owner)}, name: {json.dumps(repo)}) {{ pullRequest(number: {int(num)}) '
                     '{ state isDraft reviewDecision mergeable author { login } '
                     'reviewRequests(first: 20) { nodes { requestedReviewer { ... on User { login } ... on Team { name } } } } '
                     'latestOpinionatedReviews(first: 20) { nodes { state author { login } } } '
                     'commits(last: 1) { nodes { commit { statusCheckRollup { state } } } } } }')
    r = subprocess.run(["gh", "api", "graphql", "-f", "query=query { viewer { login } " + " ".join(parts) + " }"],
                       capture_output=True, text=True, timeout=60)
    data = (json.loads(r.stdout or "{}").get("data") or {}) if r.stdout else {}
    if not data and r.returncode != 0:
        raise RuntimeError(r.stderr.strip()[:200])
    me = CFG["github"]["user"] or (data.get("viewer") or {}).get("login") or ""
    t = time.time()
    with PR_LOCK:
        for n, ref in enumerate(refs):
            PR_CACHE[ref] = {"at": t, "s": pr_label((data.get(f"p{n}") or {}).get("pullRequest"), me)}


def pr_worker():
    while True:
        PR_WAKE.wait()
        PR_WAKE.clear()
        t = time.time()
        with PR_LOCK:
            for ref in [r for r, at in PR_WANTED.items() if t - at > PR_WATCH]:
                del PR_WANTED[ref]
            stale = [r for r in PR_WANTED if t - PR_CACHE.get(r, {}).get("at", 0) > PR_TTL]
        try:
            for i in range(0, len(stale), 40):
                pr_fetch(stale[i:i + 40])
        except Exception as e:  # keep the board up; try again after a longer pause
            print(f"pr status: {e}", file=sys.stderr, flush=True)
            time.sleep(300)
        time.sleep(PR_GAP)


# Live Jira status, same shape as PR status: the page polls /api/jira, the server answers from a
# 5 minute cache and refreshes in a background thread through the signed-in `acli` (one small
# request per key, three at a time), only for keys a page asked about in the last 15 minutes.
JIRA_TTL = 300
JIRA_REF = re.compile(r"^[A-Z][A-Z0-9]+-\d+$")
JIRA_CACHE, JIRA_WANTED = {}, {}
JIRA_LOCK, JIRA_WAKE = threading.Lock(), threading.Event()
DEV_FIELD, SPRINT_FIELD = CFG["jira"]["dev_field"], CFG["jira"]["sprint_field"]
JIRA_FIELDS = f"status,issuetype,priority,assignee,{DEV_FIELD},{SPRINT_FIELD}"
ACLI = shutil.which(xp(CFG["jira"]["acli"])) or os.path.expanduser("~/.local/bin/acli")


def jira_status(keys):
    t, out = time.time(), {}
    with JIRA_LOCK:
        for k in keys[:200]:
            if not JIRA or not JIRA_REF.match(k):
                continue
            JIRA_WANTED[k] = t
            c = JIRA_CACHE.get(k)
            if c:
                out[k] = c["s"]
            if not c or t - c["at"] > JIRA_TTL:
                JIRA_WAKE.set()
    return out


def jira_me():
    try:
        m = re.search(r"account_id:\s*(\S+)", open(xp(CFG["jira"]["acli_config"])).read())
        return m.group(1) if m else ""
    except OSError:
        return ""


def jira_dev(raw):
    """The development panel summary (linked PRs) Jira keeps in the dev field (customfield_10000 by default)."""
    try:
        return json.loads(str(raw).split("json=", 1)[1][:-1])["cachedValue"]["summary"]["pullrequest"]["overall"]
    except (IndexError, KeyError, TypeError, ValueError):
        return {}


def jira_label(f, me):
    """What the board shows for a Jira item: its status (the icon) and the signals worth a glance."""
    if not f:
        return {"state": "unknown", "signals": [], "text": "Jira item not found."}
    st = f.get("status") or {}
    name, cat = st.get("name") or "?", (st.get("statusCategory") or {}).get("key")
    kind = ((f.get("issuetype") or {}).get("name") or "item").lower()
    if cat == "done":
        return {"state": "done", "signals": [], "text": f"{name}, {kind}."}
    low = name.lower()
    state = ("blocked" if re.search(r"block|hold|wait", low) else
             "review" if re.search(r"review|qa|test|verif|accept", low) else
             "progress" if cat == "indeterminate" else "todo")
    who = f.get("assignee") or {}
    head = f"{name}, {kind}" + (", yours" if me and who.get("accountId") == me else "")
    sig = []
    if kind == "bug":
        sig.append(("bug", "Bug"))
    prio = (f.get("priority") or {}).get("name") or ""
    if prio.lower() in ("highest", "high", "critical", "blocker", "urgent"):
        sig.append(("high", f"{prio} priority"))
    if not who:
        sig.append(("unassigned", "Unassigned"))
    elif who.get("accountId") != me:
        sig.append(("other", "Assigned to " + (who.get("displayName") or "someone else")))
    dev = jira_dev(f.get(DEV_FIELD))
    if dev.get("count"):
        n = dev["count"]
        pr_state = {"OPEN": "open", "MERGED": "merged", "DECLINED": "closed"}.get(dev.get("state"), "")
        if pr_state:
            sig.append(("pr-" + pr_state, f"{n} linked PR{'s' if n > 1 else ''}, {pr_state}"))
    sprints = f.get(SPRINT_FIELD) or []
    active = [x.get("name") for x in sprints if isinstance(x, dict) and x.get("state") == "active"]
    if active:
        sig.append(("sprint", "In " + active[0]))
    return {"state": state, "signals": [{"k": k, "t": t} for k, t in sig if k != "sprint"],
            "text": ". ".join([head] + [t for k, t in sig if k != "bug"]) + "."}


def jira_fetch_one(key, me):
    r = subprocess.run([ACLI, "jira", "workitem", "view", key, "--fields", JIRA_FIELDS, "--json"],
                       capture_output=True, text=True, timeout=30)
    if r.returncode == 0 and r.stdout.strip().startswith("{"):
        return jira_label(json.loads(r.stdout).get("fields"), me)
    err = (r.stderr + r.stdout).strip()
    if "does not exist" in err or "permission" in err:
        return jira_label(None, me)
    raise RuntimeError(err[:200] or f"acli exit {r.returncode}")


def jira_worker():
    from concurrent.futures import ThreadPoolExecutor
    me = jira_me()
    while True:
        JIRA_WAKE.wait()
        JIRA_WAKE.clear()
        t = time.time()
        with JIRA_LOCK:
            for k in [k for k, at in JIRA_WANTED.items() if t - at > PR_WATCH]:
                del JIRA_WANTED[k]
            stale = [k for k in JIRA_WANTED if t - JIRA_CACHE.get(k, {}).get("at", 0) > JIRA_TTL]
        try:
            with ThreadPoolExecutor(3) as pool:
                for k, res in zip(stale, pool.map(lambda k: jira_fetch_one(k, me), stale)):
                    with JIRA_LOCK:
                        JIRA_CACHE[k] = {"at": time.time(), "s": res}
        except Exception as e:  # keep the board up; try again after a longer pause
            print(f"jira status: {e}", file=sys.stderr, flush=True)
            time.sleep(300)
        time.sleep(PR_GAP)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send_json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n) or b"{}")

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/scan":
            try:
                return self.send_json(scan_status())
            except (RuntimeError, OSError, subprocess.SubprocessError, json.JSONDecodeError) as e:
                return self.send_json({"error": str(e)}, 502)
        if path == "/api/pr":
            refs = (parse_qs(urlparse(self.path).query).get("refs") or [""])[0].split(",")
            return self.send_json(pr_status([r for r in refs if r]))
        if path == "/api/jira":
            keys = (parse_qs(urlparse(self.path).query).get("keys") or [""])[0].split(",")
            return self.send_json(jira_status([k for k in keys if k]))
        if path == "/api/melodies":
            return self.send_json({"melodies": melodies()})
        if path.startswith("/melodies/"):
            return self.send_melody(unquote(path[len("/melodies/"):]))
        if path == "/api/evening":
            with db() as conn:
                return self.send_json({"evening": evening_status(conn)})
        if path == "/api/announcements":
            with db() as conn:
                return self.send_json({"announcements": announcements(conn)})
        if path == "/api/done":
            q = parse_qs(urlparse(self.path).query)
            with db() as conn:
                try:
                    page = done_page(conn, (q.get("before") or [None])[0], (q.get("limit") or [30])[0],
                                     (q.get("status") or ["done"])[0])
                except ValueError as e:
                    return self.send_json({"error": str(e)}, 400)
                mins = focus_minutes(conn, {i["key"] for i in page["items"]})
            for i in page["items"]:
                i["origin"] = origin_of(i)
                i["focus_min"] = mins.get(i["key"], 0)
            return self.send_json(page)
        if path == "/api/board":
            with db() as conn:
                b = board(conn)
                mins = focus_minutes(conn)
            for i in b["items"]:
                i["energy"] = energy_of(i)
                i["focus_min"] = mins.get(i["key"], 0)
                i["ref"] = ref_line(i)
                i["share"] = share_text(i)
                i["origin"] = origin_of(i)
                if i["kind"] != "ask":
                    i["t3"] = t3_parts(i)
            b["t3_models"] = T3_MODELS
            b["links"] = public_links()
            return self.send_json(b)
        page = {"/": "index.html", "": "index.html", "/classic": "classic.html"}.get(path)
        f = STATIC / (page or path.lstrip("/"))
        if not f.resolve().is_relative_to(STATIC) or not f.is_file():
            return self.send_json({"error": "not found"}, 404)
        ctype = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css",
                 ".svg": "image/svg+xml",
                 ".woff2": "font/woff2"}.get(f.suffix, "application/octet-stream")
        data = f.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "max-age=604800" if f.suffix == ".woff2" else "no-cache")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def send_melody(self, name):
        f = MELODIES / name
        if "/" in name or f.suffix.lower() not in AUDIO or not f.is_file():
            return self.send_json({"error": "not found"}, 404)
        data = f.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", AUDIO[f.suffix.lower()])
        self.send_header("Cache-Control", "max-age=604800")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        path = urlparse(self.path).path
        try:
            with db() as conn:
                if path == "/api/scan":
                    return self.send_json(scan_now())
                if path == "/api/settings":
                    return self.send_json(set_open_hour(self.body().get("open_hour")))
                if path == "/api/ack":
                    conn.execute("INSERT OR REPLACE INTO meta (k,v) VALUES ('last_ack',?)", (json.dumps(now()),))
                    conn.commit()
                    return self.send_json({"ok": True})
                if path == "/api/day":
                    return self.send_json(day_update(conn, self.body()))
                if path == "/api/evening":
                    return self.send_json({"evening": evening_decide(conn, self.body())})
                if path == "/api/session":
                    return self.send_json(session_action(conn, self.body()))
                if path == "/api/items":
                    title = (self.body().get("title") or "").strip()
                    if not title:
                        return self.send_json({"error": "title required"}, 400)
                    return self.send_json(add_manual(conn, title), 201)
                if path.startswith("/api/items/") and path.endswith("/t3"):
                    out = t3_start(conn, unquote(path[len("/api/items/"):-len("/t3")]), self.body())
                    return self.send_json(out or {"error": "no such item"}, 200 if out else 404)
        except (ValueError, json.JSONDecodeError) as e:
            return self.send_json({"error": str(e)}, 400)
        except (RuntimeError, OSError, subprocess.SubprocessError) as e:
            return self.send_json({"error": str(e)}, 502)
        self.send_json({"error": "not found"}, 404)

    def do_PATCH(self):
        path = urlparse(self.path).path
        if not path.startswith("/api/items/"):
            return self.send_json({"error": "not found"}, 404)
        key = unquote(path[len("/api/items/"):])
        try:
            with db() as conn:
                item = user_patch(conn, key, self.body())
        except (ValueError, json.JSONDecodeError) as e:
            return self.send_json({"error": str(e)}, 400)
        if item is None:
            return self.send_json({"error": "no such item"}, 404)
        self.send_json(item)


    def do_DELETE(self):
        path = urlparse(self.path).path
        if not path.startswith("/api/items/"):
            return self.send_json({"error": "not found"}, 404)
        with db() as conn:
            ok = uncapture(conn, unquote(path[len("/api/items/"):]))
        return self.send_json({"ok": True}) if ok else self.send_json({"error": "only a fresh brain dump can be taken back"}, 409)

def public_links():
    """What the page needs to turn repo#123 and PROJ-123 into links."""
    return {"gh_org": (CFG["github"]["orgs"] or [""])[0], "jira": JIRA,
            "jira_projects": [str(p).upper() for p in CFG["jira"]["projects"]]}


def scan_job():
    """The morning scan job for the scheduler, built from the config so no private path sits in the repo."""
    sc, inbox = CFG["scan"], STATE_DIR / "inbox"
    cli = "departures"
    dirs = [str(STATE_DIR)] + [xp(d) for d in [Path(xp(CFG["paths"]["daily_notes"])).parent if CFG["paths"]["daily_notes"] else ""]
                               + CFG["paths"]["repo_roots"] + sc["extra_dirs"] if d]
    people = xp(CFG["paths"]["people"])
    if people and Path(people).parent != STATE_DIR:
        dirs.append(str(Path(people).parent))
    return {
        "id": SCAN_JOB, "name": "Departures morning scan",
        "schedule": f"0 {int(sc['open_hour'])} * * {sc['days']}", "timezone": sc["timezone"],
        "prompt": f"Read {APP_DIR / 'agent/morning.md'} and follow it exactly. Run `{cli} config` first for your settings. "
                  "Today is a scheduled weekday run. Read-only everywhere except the board.",
        "cwd": str(APP_DIR), "runner": "claude-print", "model": sc["model"],
        "timeoutMinutes": int(sc["timeout_minutes"]), "enabled": True, "permissionMode": "dontAsk",
        "additionalDirectories": list(dict.fromkeys(dirs)),
        "allowedTools": ["Read", "Glob", "Grep", f"Edit(/{inbox}/**)"]
                        + [f"Bash({cli} {c}:*)" for c in ("config", "export", "upsert", "note", "local", "gh")]
                        + ["Bash(gh search prs:*)", "Bash(gh pr view:*)", "Bash(gh pr list:*)", "Bash(gh pr checks:*)",
                           "Bash(date:*)", "Bash(ls:*)"] + list(sc["extra_tools"]),
    }


def evening_job():
    """The evening check: the same read-only access as the morning scan, run only on demand (End service)."""
    job = scan_job()
    tools = [t for t in job["allowedTools"] if not t.startswith("Bash(departures note")] + ["Bash(departures evening:*)"]
    return {**job, "id": EVENING_JOB, "name": "Departures evening check", "enabled": False,
            "timeoutMinutes": int(CFG["scan"]["evening_timeout_minutes"]), "allowedTools": tools,
            "prompt": f"Read {APP_DIR / 'agent/evening.md'} and follow it exactly. Run `departures config` first for your settings. "
                      "The owner just ended service for the day. Read-only everywhere except the board."}


def public_config():
    """The settings an agent needs, with every path expanded."""
    return {"owner": CFG["owner"], "inbox": str(STATE_DIR / "inbox"), "state_dir": str(STATE_DIR),
            "people": xp(CFG["paths"]["people"]), "daily_notes": xp(CFG["paths"]["daily_notes"]),
            "repo_roots": [xp(r) for r in CFG["paths"]["repo_roots"]],
            "github": CFG["github"], "jira": {"site": CFG["jira"]["site"], "projects": CFG["jira"]["projects"]},
            "scan_job": SCAN_JOB, "evening_job": EVENING_JOB, "config_file": str(config_path()),
            "service_date": service_date().isoformat(), "next_service_date": next_service_date().isoformat(),
            "service_days": CFG["scan"]["days"]}


def main(argv):
    cmd = argv[1] if len(argv) > 1 else "help"
    if cmd == "serve":
        port = int(argv[argv.index("--port") + 1]) if "--port" in argv else int(CFG["server"]["port"])
        bind = argv[argv.index("--bind") + 1] if "--bind" in argv else CFG["server"]["bind"]
        db().close()
        threading.Thread(target=pr_worker, daemon=True).start()
        threading.Thread(target=jira_worker, daemon=True).start()
        print(f"departures on http://{bind}:{port}", flush=True)
        ThreadingHTTPServer((bind, port), Handler).serve_forever()
    elif cmd == "config":
        print(json.dumps(public_config(), indent=1, ensure_ascii=False))
    elif cmd == "job":
        print(json.dumps(evening_job() if "--evening" in argv else scan_job(), indent=2, ensure_ascii=False))
    elif cmd == "evening":
        with db() as conn:
            ev = evening_result(conn, json.load(open(argv[2]) if len(argv) > 2 else sys.stdin))
        print(f"evening verdict saved: {len(ev['result']['urgent'])} urgent")
    elif cmd == "export":
        with db() as conn:
            b = board(conn, include_old="--all" in argv)
            last_scan = (b["meta"].get("note") or {}).get("at") or "1970"
            b["my_changes_since_last_scan"] = [e for e in changes_since(conn, last_scan) if e["actor"] == "me"]
            del b["changes"]
        print(json.dumps(b, indent=1, ensure_ascii=False))
    elif cmd == "upsert":
        data = json.load(open(argv[2]) if len(argv) > 2 else sys.stdin)
        items = data["items"] if isinstance(data, dict) else data
        with db() as conn:
            print(json.dumps(upsert(conn, items)))
    elif cmd == "note":
        with db() as conn:
            set_note(conn, json.load(open(argv[2]) if len(argv) > 2 else sys.stdin))
        print("note saved")
    elif cmd == "gh":
        with db() as conn:
            keys = [r[0] for r in conn.execute("SELECT key FROM items WHERE status IN ('open','snoozed') "
                                              "AND (key LIKE 'gh:%' OR key LIKE 'review:%')")]
            local = {r[0] for r in conn.execute("SELECT key FROM items WHERE key LIKE 'local:%'")}
        print(json.dumps(gh_scan(keys, local), indent=1))
    elif cmd == "local":
        print(json.dumps(local_scan(argv[2:] or [xp(r) for r in CFG["paths"]["repo_roots"]]), indent=1))
    elif cmd == "show":
        with db() as conn:
            r = find_item(conn, argv[2]) if len(argv) > 2 else None
            if not r:
                sys.exit(f"no item {argv[2] if len(argv) > 2 else '(give a key)'}")
            it = row_to_item(r)
            if "--json" in argv:
                ev = conn.execute("SELECT at, actor, type, detail FROM events WHERE key=? ORDER BY id", (it["key"],))
                it["history"] = [{**dict(e), "detail": json.loads(e["detail"] or "{}")} for e in ev]
                print(json.dumps(it, indent=1, ensure_ascii=False))
            else:
                print(reference(it))
    elif cmd == "step":
        args = [a for a in argv[2:] if a != "--json"]
        after = None
        if "--after" in args:
            at = args.index("--after")
            after = args[at + 1] if at + 1 < len(args) else sys.exit("--after needs a step number")
            del args[at:at + 2]
        if len(args) < 2:
            sys.exit("usage: departures step KEY tick|add|edit|drop ...")
        key, op, rest = args[0], args[1], args[2:]
        ref = rest[0] if op in ("tick", "edit", "drop") and rest else None
        text = " ".join(rest[1:] if op == "edit" else rest) if op in ("add", "edit") else None
        try:
            with db() as conn:
                out = agent_step(conn, key, op, ref=ref, text=text, after=after)
        except ValueError as e:
            sys.exit(f"departures step: {e}")
        if "--json" in argv:
            print(json.dumps(out, indent=1, ensure_ascii=False))
        else:
            print(f"{out['key']}: {'updated' if out['changed'] else 'no change'}")
            print("\n".join(f"{n}. [{'x' if s['done'] else ' '}] {s['text']}" for n, s in enumerate(out["steps"], 1)))
            if out.get("all_done"):
                print("Every step is ticked. The item stays open until the owner or the morning scan closes it.")
    elif cmd == "report":
        args = argv[2:]
        moved = None
        if "--moved-to" in args:
            at = args.index("--moved-to")
            moved = args[at + 1] if at + 1 < len(args) else sys.exit("--moved-to needs a key")
            del args[at:at + 2]
        if len(args) < 2:
            sys.exit("usage: departures report KEY TEXT [--moved-to KEY]")
        try:
            with db() as conn:
                agent_report(conn, args[0], " ".join(args[1:]), moved)
        except ValueError as e:
            sys.exit(f"departures report: {e}")
        print("report saved" + (f"; the next scan carries the item over to {moved}" if moved else ""))
    elif cmd == "add":
        with db() as conn:
            print(json.dumps(add_manual(conn, " ".join(argv[2:]))))
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv)
