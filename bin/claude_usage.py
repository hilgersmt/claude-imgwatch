#!/usr/bin/env python3
"""claude-usage: plan usage (5-hour session and 7-day week) where you can always see it.

Claude Code hands its status-line command a JSON blob with `rate_limits.five_hour` and
`rate_limits.seven_day` (used_percentage, resets_at) on subscription logins. This script is that
command: it prints a status line and saves the numbers to ~/.claude/usage/, and an iTerm2
status-bar component (`claude-usage iterm`) shows them in every tab, with a popover on click.

  claude-usage statusline    status-line command (settings.json "statusLine"); reads stdin
  claude-usage iterm         iTerm2 status-bar component (Python API); one instance at a time
  claude-usage swiftbar      SwiftBar/xbar plugin output (menu bar title + dropdown)
  claude-usage show [--json] print what is known now
"""
import argparse, datetime as dt, fcntl, html, json, os, subprocess, sys, time

DIR = os.path.expanduser(os.environ.get("CLAUDE_USAGE_DIR", "~/.claude/usage"))
LATEST, SESSIONS, HISTORY, RAW = (os.path.join(DIR, f) for f in
                                  ("latest.json", "sessions.json", "history.jsonl", "raw.json"))
WINDOWS = {"five_hour": 5 * 3600, "seven_day": 7 * 86400}
LABEL = {"five_hour": "5h", "seven_day": "7d"}
STALE_S = 15 * 60          # data older than this is shown as stale
# How far back the session list reaches, and how much of a row you can believe.
# 6 h used to be the whole window, so this morning's sessions vanished by lunchtime. The bound is
# now 7 days -- NOT unbounded: `claude --resume` needs the transcript, and Claude Code deletes
# those after `cleanupPeriodDays` (30 by default), so an older row would offer a resume that
# cannot work. The list is capped by COUNT as well, because on a busy day 8 rows is already only
# today. Note what is deliberately NOT here: an age rule that calls an old session "ended".
# Liveness comes from the pid and nothing else -- judging a live-but-quiet session dead is the one
# mistake that opens `claude --resume` beside a session that is still running.
SESSION_TTL = 7 * 86400    # sessions not heard from for this long drop out of sessions.json
SESSION_MAX = 200          # ... and the file never holds more than this, newest kept
SESSION_ROWS = 8           # rows drawn in the menu and the popover
CTX_FRESH = 12 * 3600      # past this the stored context % is archaeology: show the age alone
HISTORY_DAYS = 15


# ------------------------------------------------------------------ data
def _read(p, default):
    try:
        with open(p) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _write(p, d):
    tmp = f"{p}.{os.getpid()}.tmp"
    with open(tmp, "w") as f:
        json.dump(d, f)
    os.replace(tmp, p)


def _epoch(v):
    """resets_at as epoch seconds: accepts seconds, milliseconds or an ISO string."""
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)):
        return v / 1000 if v > 1e11 else float(v)
    try:
        return dt.datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def _limit(d):
    if not isinstance(d, dict):
        return None
    pct = d.get("used_percentage", d.get("utilization", d.get("percent")))
    if pct is None:
        return None
    return {"pct": float(pct), "resets_at": _epoch(d.get("resets_at"))}


def owner(start=None):
    """The claude process this status line belongs to, as (pid, tty).

    Claude Code runs the status-line command as its own child, so walking up the parents finds it.
    One `ps` for the whole table, and only ever called once per session -- the answer cannot change
    for the life of a session, so record() caches it in sessions.json.
    """
    try:
        import subprocess
        tab = {}
        for line in subprocess.run(["ps", "-eo", "pid=,ppid=,tty=,comm="], capture_output=True,
                                   text=True, timeout=5).stdout.splitlines():
            f = line.split(None, 3)
            if len(f) == 4:
                tab[int(f[0])] = (int(f[1]), f[2], f[3])
        pid = start or os.getppid()
        for _ in range(8):                       # statusline -> (shell?) -> claude
            if pid not in tab:
                break
            ppid, tty, comm = tab[pid]
            if os.path.basename(comm.strip()) == "claude":
                return pid, (f"/dev/{tty}" if tty not in ("??", "-", "") else None)
            pid = ppid
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return None, None


def record(payload, now=None):
    """Save what one status-line payload tells us. Returns (limits, session) as stored."""
    now = now or time.time()
    os.makedirs(DIR, exist_ok=True)
    _write(RAW, payload)
    rl = payload.get("rate_limits") or {}
    limits = {k: _limit(rl.get(k)) for k in WINDOWS}
    limits = {k: v for k, v in limits.items() if v}
    cw = payload.get("context_window") or {}
    model = payload.get("model") or {}
    sess = {"id": payload.get("session_id", ""), "cwd": (payload.get("workspace") or {}).get("current_dir")
            or payload.get("cwd", ""), "ctx": cw.get("used_percentage"),
            "name": payload.get("session_name") or "",
            "model": model.get("display_name") or model.get("id", ""), "ts": now}
    with open(os.path.join(DIR, ".lock"), "w") as lk:   # parallel sessions write the same files
        fcntl.flock(lk, fcntl.LOCK_EX)
        if limits:
            old = _read(LATEST, {})
            # Carry a window forward when this payload doesn't mention it. Some status-line
            # payloads report only seven_day (48 of 274 here), and replacing the stored dict
            # wholesale made the 5 h row -- and its segment of the menu-bar title -- vanish
            # until a complete payload arrived. window() renders an entry whose resets_at has
            # passed as "window reset", so a carried-over entry degrades instead of lying.
            merged = dict(old.get("limits") or {})
            merged.update(limits)
            _write(LATEST, {"ts": now, "limits": merged, "plan": payload.get("subscription_type")})
            prev = {k: (old.get("limits") or {}).get(k, {}).get("pct") for k in WINDOWS}
            if any(prev.get(k) != v["pct"] for k, v in limits.items()):
                with open(HISTORY, "a") as f:
                    f.write(json.dumps({"ts": round(now), **{k: v["pct"] for k, v in limits.items()}}) + "\n")
                swiftbar_refresh()
        if sess["id"]:
            ss = _read(SESSIONS, {})
            was = ss.get(sess["id"]) or {}
            # Re-resolve as soon as the cached pid is gone. A session SURVIVES its process -- quit
            # and reopen, or resume, and the same session id runs under a new pid, often in a new
            # tab. Caching the first answer forever left live sessions reporting dead, which sent
            # their click to the resume branch and opened a duplicate tab beside the real one.
            # The ps only runs when the cache has actually gone stale, so this stays once-ish.
            if alive(was) is True:
                sess["pid"], sess["tty"] = was["pid"], was.get("tty")
            else:
                sess["pid"], sess["tty"] = owner()
            ss[sess["id"]] = sess
            fresh = [(k, v) for k, v in ss.items() if now - v.get("ts", 0) < SESSION_TTL]
            fresh.sort(key=lambda kv: -kv[1].get("ts", 0))
            _write(SESSIONS, dict(fresh[:SESSION_MAX]))
        _prune_history(now)
    return limits, sess


def _prune_history(now):
    try:
        if os.path.getsize(HISTORY) < 200_000:
            return
        keep = [l for l in open(HISTORY) if json.loads(l).get("ts", 0) > now - HISTORY_DAYS * 86400]
        with open(HISTORY + ".tmp", "w") as f:
            f.writelines(keep)
        os.replace(HISTORY + ".tmp", HISTORY)
    except (OSError, ValueError):
        pass


# ------------------------------------------------------------------ reading it back
def window(name, lim, now):
    """Everything the views need about one window."""
    w = WINDOWS[name]
    r = lim.get("resets_at")
    left = (r - now) if r else None
    reset_passed = left is not None and left <= 0
    elapsed = None if left is None else min(1.0, max(0.0, 1 - left / w))
    pct = 0.0 if reset_passed else lim["pct"]
    proj = pct / elapsed if elapsed and elapsed >= 0.1 and not reset_passed else None
    if pct >= 90:
        state = "bad"
    elif pct >= 75 or (proj or 0) >= 100:
        state = "warn"
    else:
        state = "ok"
    return {"name": name, "label": LABEL[name], "pct": pct, "elapsed": elapsed, "left": left,
            "resets_at": r, "reset_passed": reset_passed, "proj": proj, "state": state}


def session_label(s):
    """What to call a session in a list: its own name, else the folder it runs in.

    The rows used to show basename(cwd) and nothing else, so sessions sharing a parent folder all
    read the same and matched nothing you recognised -- meanwhile the payload had been carrying a
    real session_name all along and it was being thrown away.
    """
    name = (s.get("name") or "").strip() or os.path.basename((s.get("cwd") or "").rstrip("/")) or "~"
    return name if len(name) <= 26 else name[:25] + "…"


def alive(s):
    """True / False whether the process owning this session still exists, None if unrecorded.

    Nothing removes a session when it exits, so the list was really 'seen in the last 6 h'. A pid
    we never recorded (sessions from before pid capture) answers None, not False: claiming a live
    session is dead is the one mistake that would matter once clicking can resume it. Signal 0
    only probes. A recycled pid could report a dead session as live, which is just today's
    behaviour, never the dangerous direction.
    """
    pid = s.get("pid")
    if not pid:
        return None
    try:
        os.kill(int(pid), 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except (OSError, ValueError):
        return None
    return True


# iTerm2 only: the click action drives it by AppleScript. A machine without it simply gets rows
# with no action, which render exactly as before.
ITERM = os.environ.get("CLAUDE_USAGE_ITERM") or next(
    (d for d in ("/Applications/iTerm.app", os.path.expanduser("~/Applications/iTerm.app"))
     if os.path.isdir(d)), None)
SELF = os.path.join(os.path.dirname(os.path.abspath(__file__)), "claude-usage")


def _osa(src):
    """Run an AppleScript, return (ok, trimmed output)."""
    try:
        import subprocess
        r = subprocess.run(["osascript", "-"], input=src, capture_output=True, text=True, timeout=25)
        return r.returncode == 0, (r.stdout or r.stderr).strip()
    except (OSError, subprocess.SubprocessError):
        return False, ""


def _as(text):
    """A Python string as an AppleScript string literal."""
    return '"' + str(text).replace("\\", "\\\\").replace('"', '\\"') + '"'


def _iterm_running():
    """Whether iTerm2 is up. `pgrep` cannot see its main process, hence the AppleScript."""
    ok, out = _osa('return (application id "com.googlecode.iterm2" is running)')
    return ok and out.strip() == "true"


def _iterm_wake(timeout=25):
    """Make sure iTerm2 is actually up before scripting it.

    `tell application "iTerm2"` is supposed to launch it, but cold-start clicks did nothing at all,
    so don't depend on that: `open -a` is the launcher that works here, then wait until the app
    answers. A running app is still not a ready one, so the scripts also wait for a window.
    """
    if _iterm_running():
        return True
    try:
        import subprocess
        subprocess.run(["open", "-a", ITERM], timeout=20,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return False
    end = time.time() + timeout
    while time.time() < end:
        if _iterm_running():
            return True
        time.sleep(0.3)
    return False


def _open_log(*bits):
    """One line per click. A click that silently does nothing is impossible to debug otherwise."""
    try:
        path = os.path.join(DIR, "open.log")
        if os.path.exists(path) and os.path.getsize(path) > 64_000:
            keep = open(path).readlines()[-200:]
            open(path, "w").writelines(keep)
        with open(path, "a") as f:
            f.write(f"{dt.datetime.now():%F %T} " + " ".join(str(b) for b in bits) + "\n")
    except OSError:
        pass


def open_session(sid):
    """Click target for a session row: go to its terminal if it is still running, resume it if it
    is certainly not.

    It never resumes a session whose liveness is UNKNOWN. `claude --resume` on a conversation that
    is actually live would put a second process on it, and alive() answers None for every session
    recorded before pids were captured -- so unknown gets at most a plain 'bring iTerm2 forward'.
    """
    s = (_read(SESSIONS, {}) or {}).get(sid)
    if not s or not ITERM:
        _open_log(sid, "giving up: known=%s iterm=%s" % (bool(s), bool(ITERM)))
        return 1
    state, tty = alive(s), s.get("tty")
    _open_log(sid, f"live={state} tty={tty} pid={s.get('pid')}")
    if state is not False and tty and _iterm_running():
        ok, out = _osa(f"""
tell application "iTerm2"
  repeat with w in windows
    repeat with t in tabs of w
      repeat with ss in sessions of t
        if tty of ss is {_as(tty)} then
          select w
          tell w to select t
          tell t to select ss
          activate
          return "focused"
        end if
      end repeat
    end repeat
  end repeat
end tell
return "gone"
""")
        _open_log(sid, f"focus -> ok={ok} {out!r}")
        if ok and out == "focused":
            return 0
    if state is False:
        import shlex
        cwd = s.get("cwd") or ""
        if not os.path.isdir(cwd):
            cwd = os.path.expanduser("~")
        cmd = f"cd {shlex.quote(cwd)} && claude --resume {shlex.quote(sid)}"
        if not _iterm_wake():
            _open_log(sid, "resume -> iTerm2 would not start")
            return 1
        # A tab in the window already open, not another window. `activate` also LAUNCHES iTerm2
        # when it is not running, but the app needs a moment before it has any window to put a tab
        # in -- without the wait a cold start silently did nothing at all.
        ok, _ = _osa(f"""
tell application "iTerm2"
  activate
  repeat 60 times
    if (count of windows) > 0 then exit repeat
    delay 0.1
  end repeat
  if (count of windows) is 0 then
    set tgt to current session of (create window with default profile)
  else
    tell current window to set tgt to current session of (create tab with default profile)
  end if
  tell tgt to write text {_as(cmd)}
end tell""")
        _open_log(sid, f"resume -> ok={ok} cwd={cwd}")
        return 0 if ok else 1
    _iterm_wake()
    ok, _ = _osa('tell application "iTerm2" to activate')
    _open_log(sid, f"activate only -> ok={ok}")
    return 0


def snapshot(now=None):
    now = now or time.time()
    latest = _read(LATEST, {})
    wins = [window(k, latest["limits"][k], now) for k in WINDOWS if k in latest.get("limits", {})]
    sessions = [dict(s, live=alive(s)) for s in _read(SESSIONS, {}).values()
                if now - s.get("ts", 0) < SESSION_TTL]
    sessions.sort(key=lambda s: (s["live"] is False, -s.get("ts", 0)))   # ended ones last
    return {"now": now, "ts": latest.get("ts"), "age": (now - latest["ts"]) if latest.get("ts") else None,
            "plan": latest.get("plan"), "windows": wins, "sessions": sessions}


def per_day(days=7, now=None):
    """Week-meter increase per local day (sum of positive steps), oldest first: [(date, pct), ...]."""
    now = now or time.time()
    today = dt.date.fromtimestamp(now)
    out = {today - dt.timedelta(days=i): 0.0 for i in range(days)}
    prev = None
    try:
        for line in open(HISTORY):
            try:
                h = json.loads(line)
            except ValueError:
                continue
            v = h.get("seven_day")
            if v is None:
                continue
            if prev is not None and v > prev:
                d = dt.date.fromtimestamp(h["ts"])
                if d in out:
                    out[d] += v - prev
            prev = v
    except OSError:
        pass
    return sorted(out.items())


def dur(s):
    s = max(0, int(s))
    if s >= 86400:
        return f"{s // 86400}d{(s % 86400) // 3600}h"
    return f"{s // 3600}h{(s % 3600) // 60:02d}" if s >= 3600 else f"{s // 60}m"


def bar(pct, n=5):
    full = round(max(0, min(100, pct)) / 100 * n)
    return "▓" * full + "░" * (n - full)


# ------------------------------------------------------------------ status line
ANSI = {"ok": "\033[32m", "warn": "\033[33m", "bad": "\033[31m", "dim": "\033[2m", "off": "\033[0m"}


def statusline_text(payload, color=True):
    limits, sess = record(payload)
    snap = snapshot()
    c = ANSI if color else {k: "" for k in ANSI}
    parts = []
    if sess.get("model"):
        parts.append(sess["model"])
    for w in snap["windows"]:
        if not limits.get(w["name"]):
            continue   # this payload had no number for it: don't present the stored one as live
        s = f"{c[w['state']]}{w['label']} {bar(w['pct'])} {w['pct']:.0f}%{c['off']}"
        if w["name"] == "five_hour" and w["left"] and w["left"] > 0:
            s += f" {c['dim']}↻{dur(w['left'])}{c['off']}"
        if w["name"] == "seven_day" and w["state"] == "warn" and w["proj"]:
            s += f"{c['warn']} → {min(w['proj'], 999):.0f}%{c['off']}"
        parts.append(s)
    if not limits:
        parts.append(f"{c['dim']}no plan limits in this session{c['off']}")
    if sess.get("ctx") is not None:
        parts.append(f"ctx {sess['ctx']:.0f}%")
    return "✻ " + " · ".join(parts)


# ------------------------------------------------------------------ iTerm2 component
DOT = {"ok": "", "warn": "🟠 ", "bad": "🔴 "}


def component_variants(snap):
    """Longest-first texts for the status bar; iTerm2 shows the longest that fits."""
    if not snap["windows"]:
        return ["✻ Claude usage: no data yet", "✻ —"]
    stale = snap["age"] is not None and snap["age"] > STALE_S
    worst = max((w["state"] for w in snap["windows"]), key=["ok", "warn", "bad"].index)
    long, mid, short = [], [], []
    for w in snap["windows"]:
        if w["reset_passed"]:
            t = f"{w['label']} reset"
            long.append(t); mid.append(t); short.append(f"{w['label']} 0")
            continue
        extra = ""
        if w["name"] == "five_hour" and w["left"]:
            extra = f" ↻{dur(w['left'])}"
        if w["name"] == "seven_day" and w["state"] == "warn" and w["proj"]:
            extra = f" → {min(w['proj'], 999):.0f}%"
        long.append(f"{w['label']} {bar(w['pct'])} {w['pct']:.0f}%{extra}")
        mid.append(f"{w['label']} {w['pct']:.0f}%{extra}")
        short.append(f"{w['pct']:.0f}")
    age = f" · {dur(snap['age'])} old" if stale else ""
    head = "✻ " + ("" if stale else DOT[worst])
    return [head + "  ".join(long) + age, head + "  ".join(mid) + age, head + "·".join(short)]


POP_CSS = """
body{margin:0;padding:12px 14px;font:13px -apple-system,sans-serif;color:#e6e6e6;background:#2b2e34}
h4{margin:0 0 4px;font-size:13px;display:flex;justify-content:space-between}
h4 span{font-weight:400;color:#aab}
.row{margin-bottom:12px}.big{height:10px;background:#454a53;border-radius:5px;position:relative}
.big i{display:block;height:100%;border-radius:5px}.big b{position:absolute;top:-3px;width:2px;height:16px;background:#fffa}
.sub{color:#9aa0aa;font-size:11.5px;margin-top:3px}.ok{background:#4cc38a}.warn{background:#f0a33a}.bad{background:#ef5b5b}
.spark{display:flex;align-items:flex-end;gap:3px;height:36px;margin-top:4px}.spark span{flex:1;background:#6b8cff;border-radius:2px;min-height:2px}
.days{display:flex;gap:3px}.days span{flex:1;text-align:center;color:#9aa0aa;font-size:10.5px}
table{width:100%;border-collapse:collapse;font-size:12px}td{padding:1px 0}td+td{text-align:right;color:#aab}
"""


def popover_height(snap):
    """Pixel height that fits popover_html(snap) without a scrollbar."""
    return (60 + 72 * len(snap["windows"]) + (80 if any(v for _, v in per_day(now=snap["now"])) else 0)
            + (34 + 17 * min(SESSION_ROWS, len(snap["sessions"])) if snap["sessions"] else 0))


def popover_html(snap):
    e = html.escape
    out = [f"<html><head><meta charset='utf-8'><style>{POP_CSS}</style></head><body>"]
    if not snap["windows"]:
        out.append("<p>No usage numbers yet. They arrive with the next Claude Code status-line update "
                   "(subscription logins only).</p>")
    for w in snap["windows"]:
        name = "Session (5 h)" if w["name"] == "five_hour" else "Week (7 d)"
        when = ""
        if w["resets_at"]:
            t = dt.datetime.fromtimestamp(w["resets_at"])
            when = t.strftime("%H:%M") if w["name"] == "five_hour" else t.strftime("%a %H:%M")
        if w["reset_passed"]:
            sub = f"window reset at {when}; new numbers come with the next Claude request"
        else:
            el = w["elapsed"]
            sub = (f"{el * 100:.0f}% of the window gone (white tick)" if el is not None else "")
            if w["proj"]:
                verdict = "on pace" if w["state"] == "ok" else "ahead of pace" if w["state"] == "warn" else "near the limit"
                sub += f" · projected at reset ~{min(w['proj'], 999):.0f}% · {verdict}"
        tick = f"<b style='left:{w['elapsed'] * 100:.1f}%'></b>" if w["elapsed"] is not None else ""
        out.append(f"<div class='row'><h4>{name}<span>{w['pct']:.0f}% · resets {e(when)}"
                   f"{' (' + dur(w['left']) + ')' if w['left'] and w['left'] > 0 else ''}</span></h4>"
                   f"<div class='big'><i class='{w['state']}' style='width:{min(w['pct'], 100):.1f}%'></i>{tick}</div>"
                   f"<div class='sub'>{e(sub)}</div></div>")
    days = per_day(now=snap["now"])
    if any(v for _, v in days):
        top = max(v for _, v in days) or 1
        out.append("<div class='row'><h4>Week meter, per day<span>% points added</span></h4><div class='spark'>"
                   + "".join(f"<span title='{v:.1f}' style='height:{max(4, v / top * 100):.0f}%'></span>" for _, v in days)
                   + "</div><div class='days'>" + "".join(f"<span>{d.strftime('%a')}</span>" for d, _ in days)
                   + "</div></div>")
    if snap["sessions"]:
        out.append("<div class='row'><h4>Recent sessions<span>context</span></h4><table>")
        for s in snap["sessions"][:SESSION_ROWS]:
            where = session_label(s)
            ctx = ("ended" if s.get("live") is False else
                   f"{s['ctx']:.0f}%" if s.get("ctx") is not None
                   and snap["now"] - s["ts"] <= CTX_FRESH else "—")
            out.append(f"<tr><td>{e(where)} <span style='color:#9aa0aa'>· {dur(snap['now'] - s['ts'])} ago</span></td><td>{ctx}</td></tr>")
        out.append("</table></div>")
    age = f"updated {dur(snap['age'])} ago" if snap["age"] is not None else "no data yet"
    plan = f" · plan: {e(snap['plan'])}" if snap.get("plan") else ""
    out.append(f"<div class='sub'>{age}{plan} · numbers update when any Claude session talks to the API</div></body></html>")
    return "".join(out)


# ------------------------------------------------------------------ SwiftBar (menu bar)
SB_COLOR = {"ok": "#1f9d55,#4cc38a", "warn": "#c77700,#f0a33a", "bad": "#d12f2f,#ef5b5b"}
SB_GREY = "#5b5b61,#a8a8ae"   # small captions (CLAUDE USAGE, SESSIONS) -- quiet but legible
SB_SUB = "#4a4a50,#c6c6cc"    # secondary lines that carry real numbers; brighter than a caption
SB_WHITE = "#1d1d1f,#ffffff"  # the menu's own title; plain white would vanish in light mode
SZ_BODY, SZ_CAP = 13, 12      # just two sizes in the whole menu
# Title colours per span need ansi=true. SwiftBar ignores 24-bit codes and maps 256-colour ones to
# its own palette (173, the nearest xterm colour to the Claude mark #D97757, shows as orange).
CLAUDE_ORANGE = 173
SB_ANSI = {"warn": 214, "bad": 196, "stale": 246}   # 203 shows orange-red, too close to the ✻
SB_ORANGE = "#D97757"                               # the Claude mark's exact orange, for the week bars


def _ansi(text, code):
    return f"\033[38;5;{code}m{text}\033[0m"


def _sb(text, **params):
    def val(v):
        v = str(v).replace('"', "'")
        return f'"{v}"' if " " in v or "=" in v else v     # SwiftBar splits params on spaces:
    return (text.replace("|", "¦")                          # an unquoted value swallows the rest
            + (" | " + " ".join(f"{k}={val(v)}" for k, v in params.items()) if params else ""))


def _title_suffix():
    """Optional user marker appended to the menu-bar title, after the usage numbers.

    Set CLAUDE_USAGE_TITLE_SUFFIX_CMD in ~/.config/imgwatch/config to any shell command;
    the first line of its stdout is appended to the title. Intended for a one-glyph status
    dot from some other tool -- a build, a queue, a long-running job -- so its state is
    readable WITHOUT opening the menu, which is the point of a menu-bar item.

    The title line carries ansi=true, so the command may emit 256-colour ANSI escapes
    (SwiftBar ignores 24-bit ones, and color= would repaint the whole line).
    Keep it fast: it runs inline on every refresh. Anything that fails, times out or
    prints nothing leaves the title exactly as it was.
    """
    cmd = os.environ.get("CLAUDE_USAGE_TITLE_SUFFIX_CMD", "").strip()
    if not cmd:
        return ""
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=2)
    except Exception:
        return ""                       # a broken hook must never break the menu
    first = (r.stdout or "").splitlines()
    # A bare "|" would start SwiftBar's parameter list and swallow the rest of the title.
    return first[0].strip().replace("|", "\u00a6") if first else ""


def swiftbar_text(snap, style=None):
    """SwiftBar/xbar plugin output: header (menu-bar title), ---, dropdown lines."""
    style = style or os.environ.get("CLAUDE_USAGE_SWIFTBAR_TITLE", "labels")
    stale = snap["age"] is not None and snap["age"] > STALE_S
    wins = {w["name"]: w for w in snap["windows"]}
    out = []
    star = _ansi("✻", CLAUDE_ORANGE)
    sfx = _title_suffix()
    sfx = f" {sfx}" if sfx else ""
    if not wins:
        out.append(_sb(f"{star} –{sfx}", ansi="true", tooltip="Claude usage: no data yet"))
    else:
        worst = max((w["state"] for w in wins.values()), key=["ok", "warn", "bad"].index)
        def num(w, pct=""):   # each number in its own window's colour: amber ahead of pace / ≥75 %, red ≥90 %
            n = "↺" if w["reset_passed"] else f"{w['pct']:.0f}{pct}"
            return n if stale or w["state"] == "ok" else _ansi(n, SB_ANSI[w["state"]])
        five, week = wins.get("five_hour"), wins.get("seven_day")
        if style == "session" and five:
            t = f"5h {num(five, '%')}"
        elif style == "icon":
            t = ""
        elif style == "compact":
            t = "·".join(num(w) for w in (five, week) if w)
        else:   # labels
            t = " · ".join(f"{w['label']} {num(w, '%')}" for w in (five, week) if w)
        plain = lambda w: "↺" if w["reset_passed"] else f"{w['pct']:.0f}%"
        tips = []
        for w, name in ((five, "Session"), (week, "Week")):
            if not w:
                continue
            when = ""
            if w["resets_at"] and not w["reset_passed"]:
                r = dt.datetime.fromtimestamp(w["resets_at"])
                when = f", resets {r.strftime('%H:%M') if w is five else r.strftime('%a %H:%M')}"
            tips.append(f"{name} {plain(w)}{when}")
        if style == "icon" and (stale or worst != "ok"):
            star = _ansi("✻", SB_ANSI["stale" if stale else worst])   # icon only: the mark carries it
        elif stale:
            t = _ansi(t, SB_ANSI["stale"])
        out.append(_sb(f"{star} {t}".rstrip() + sfx, ansi="true",
                       tooltip="Claude usage: " + "; ".join(tips)))
    out.append("---")
    age = f"updated {dur(snap['age'])} ago" if snap["age"] is not None else "no data yet"
    out.append(_sb(f"CLAUDE USAGE · {age}" + (" (stale)" if stale else ""), size=SZ_CAP, color=SB_WHITE))
    if not wins:
        out.append(_sb("Numbers arrive with the next Claude Code status-line update", size=SZ_BODY))
        out.append(_sb("(subscription logins only; needs the claude-usage status line)", size=SZ_CAP, color=SB_GREY))
    for name, label in (("five_hour", "Session 5h"), ("seven_day", "Week 7d   ")):
        w = wins.get(name)
        if not w:
            continue
        if w["reset_passed"]:
            out.append(_sb(f"{label}  window reset", font="Menlo", size=SZ_BODY))
            continue
        out.append(_sb(f"{label}  {bar(w['pct'], 10)} {w['pct']:3.0f}%", font="Menlo", size=SZ_BODY,
                       color=SB_COLOR[w["state"]]))
        when = ""
        if w["resets_at"]:
            t = dt.datetime.fromtimestamp(w["resets_at"])
            when = t.strftime("%H:%M") if name == "five_hour" else t.strftime("%a %H:%M")
        left = f" ({dur(w['left'])})" if w["left"] and w["left"] > 0 else ""
        verdict = {"ok": "on pace", "warn": "ahead of pace", "bad": "near the limit"}[w["state"]]
        proj = f" · → ~{min(w['proj'], 999):.0f}% at reset" if w["proj"] else ""
        out.append(_sb(f"\u00a0\u00a0\u00a0resets {when}{left} · {verdict}{proj}", size=SZ_CAP, color=SB_SUB))
    days = per_day(now=snap["now"])
    if any(v for _, v in days):
        top = max(v for _, v in days)
        ticks = "▁▂▃▄▅▆▇█"
        # SwiftBar strips leading whitespace from a menu line, so nothing can be indented into
        # position: the chart gets its own caption and both rows start hard left, every cell the
        # same width in Menlo (which gives the block glyphs a letter's advance). A day with no
        # usage draws ░ rather than blanks for the same reason -- a blank leading cell would be
        # trimmed and slide the whole row off its labels. Rightmost column is today.
        cell = 4
        # color=, not ansi: SwiftBar ignores 24-bit ansi and maps 256-colour codes to its own
        # palette, so no escape code reproduces #D97757 -- 173, the nearest cube colour, renders
        # visibly yellower. color= is exact but paints the whole line, so a day with no usage is
        # told apart by weight (░ against a solid block) rather than by colour.
        # A day with no usage draws the ▁ baseline and a day with any usage starts at ▂, so the
        # lightest mark in the row always means zero. ░ used to fill that slot and was wrong twice
        # over: a 25% dither over the full cell height carries more ink than a small real bar, so
        # the empty days read as the loud ones.
        bars = " ".join("▁" * cell if v <= 0 else ticks[1 + min(6, int(v / top * 6.999))] * cell
                        for _, v in days)
        axis = " ".join(f"{d.strftime('%a')[:2]:<{cell}}" for d, _ in days).rstrip()
        out.append("---")
        out.append(_sb("THIS WEEK · % points added per day", size=SZ_CAP, color=SB_GREY))
        out.append(_sb(bars, font="Menlo", size=SZ_BODY, color=SB_ORANGE,
                       tooltip="Rightmost column is today"))
        out.append(_sb(axis, font="Menlo", size=SZ_BODY, color=SB_SUB))
    if snap["sessions"]:
        out.append("---")
        out.append(_sb("RECENT SESSIONS · context", size=SZ_CAP, color=SB_GREY))
        for s in snap["sessions"][:SESSION_ROWS]:
            ended = s.get("live") is False
            age = snap["now"] - s["ts"]
            # Clickable only when there is something safe to do: a terminal to go back to, or a
            # session known to have finished. Unknown liveness with no tty gets a plain row.
            click = bool(ITERM) and bool(s.get("tty") or ended)
            what = (" · click to resume it in a new window" if ended else
                    " · click to go to its window") if click else ""
            par = {"size": SZ_BODY,
                   "tooltip": f"{s.get('cwd') or '?'} · {s.get('model') or '?'}{what}"}
            if ended:
                par["color"] = SB_SUB
            if click:
                par.update(shell=SELF, param1="open", param2=s["id"], terminal="false")
            bits = [session_label(s)]
            if ended:
                bits.append("ended")
            elif s.get("ctx") is not None and age <= CTX_FRESH:
                bits.append(f"ctx {s['ctx']:.0f}%")
            bits.append(f"{dur(age)} ago")
            out.append(_sb(" · ".join(bits), **par))
    out.append("---")
    page = os.path.join(DIR, "usage.html")
    try:
        os.makedirs(DIR, exist_ok=True)
        with open(page, "w") as f:
            f.write(popover_html(snap))
        out.append(_sb("Details…", size=SZ_BODY, href="file://" + page, webview="true", webvieww=360,
                       webviewh=popover_height(snap)))
    except OSError:
        pass
    out.append(_sb("Refresh", size=SZ_BODY, refresh="true"))
    return "\n".join(out)


def swiftbar_refresh():
    """Ask SwiftBar to re-run the plugin now (status line saw new numbers)."""
    if os.environ.get("CLAUDE_USAGE") not in ("swiftbar", "both") or os.environ.get("CLAUDE_USAGE_NO_APPS"):
        return
    try:
        import subprocess
        subprocess.Popen(["open", "-g", "swiftbar://refreshplugin?name=claude-usage"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass


COMPONENT = dict(short_description="Claude usage",
                 detailed_description="Claude plan usage: 5-hour session and 7-day week (click for details)",
                 exemplar="✻ 5h ▓▓▓░░ 58% ↻2h10  7d ▓░░░░ 31%", identifier="io.github.hilgersmt.claude-usage")
DEFAULT_LAYOUT_ADV = {"remove empty components": False, "auto-rainbow style": 0, "algorithm": 0,
                      "draw separator between status bar and terminal": False}


def registration_b64(cadence=15):
    """The 'registration request v2' iTerm2 stores for this component in a profile's status-bar layout
    (the same message the component sends when it registers; checked against one iTerm2 saved)."""
    import base64
    from iterm2 import api_pb2
    m = api_pb2.RPCRegistrationRequest(name="usage", role=api_pb2.RPCRegistrationRequest.STATUS_BAR_COMPONENT)
    m.arguments.add(name="knobs")
    a = m.status_bar_component_attributes
    a.short_description, a.detailed_description = COMPONENT["short_description"], COMPONENT["detailed_description"]
    a.exemplar, a.update_cadence, a.unique_identifier = COMPONENT["exemplar"], cadence, COMPONENT["identifier"]
    a.format = api_pb2.RPCRegistrationRequest.StatusBarComponentAttributes.PLAIN_TEXT
    return base64.b64encode(m.SerializeToString()).decode()


def _is_ours(component):
    import base64
    from iterm2 import api_pb2
    b = (component.get("configuration") or {}).get("registration request v2")
    if component.get("class") != "iTermStatusBarRPCProvidedTextComponent" or not b:
        return False
    m = api_pb2.RPCRegistrationRequest()
    try:
        m.ParseFromString(base64.b64decode(b))
    except Exception:
        return False
    return m.status_bar_component_attributes.unique_identifier == COMPONENT["identifier"]


def add_to_layout(layout, cadence=15):
    """Return (layout with the component appended, changed?). Other components are kept as they are."""
    layout = json.loads(json.dumps(layout)) if layout else {"components": [], "advanced configuration": DEFAULT_LAYOUT_ADV}
    comps = layout.setdefault("components", [])
    if any(_is_ours(c) for c in comps):
        return layout, False
    comps.append({"class": "iTermStatusBarRPCProvidedTextComponent",
                  "configuration": {"knobs": {}, "registration request v2": registration_b64(cadence)}})
    return layout, True


def iterm_add_to_bar(cadence, profile_name=None):
    """Turn on a profile's status bar (default profile unless named) and put the component in it."""
    import iterm2
    result = {}

    async def main(connection):
        if profile_name:
            parts = [p for p in await iterm2.PartialProfile.async_query(connection) if p.name == profile_name]
            if not parts:
                result["error"] = f"no profile named '{profile_name}'"
                return
            part = parts[0]
        else:
            part = await iterm2.PartialProfile.async_get_default(connection)
        full = await part.async_get_full_profile()
        props = full.all_properties
        layout, changed = add_to_layout(props.get("Status Bar Layout"), cadence)
        if not props.get("Show Status Bar"):
            await full.async_set_status_bar_enabled(True)
            result["enabled"] = True
        if changed:
            await full._async_simple_set("Status Bar Layout", layout)
        result.update(profile=props.get("Name", "?"), added=changed)

    iterm2.run_until_complete(main)
    if "error" in result:
        print(result["error"], file=sys.stderr)
        return 1
    print(f"profile '{result['profile']}': status bar {'turned on' if result.get('enabled') else 'already on'}, "
          f"Claude usage {'added' if result['added'] else 'already in it'}")
    return 0


def run_iterm(cadence):
    import iterm2

    os.makedirs(DIR, exist_ok=True)
    lock = open(os.path.join(DIR, "iterm.lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("claude-usage iterm: already running", file=sys.stderr)
        return 0
    lock.write(str(os.getpid())); lock.flush()

    async def main(connection):
        component = iterm2.StatusBarComponent(knobs=[], update_cadence=cadence, **COMPONENT)

        @iterm2.StatusBarRPC
        async def usage(knobs):
            return component_variants(snapshot())

        async def onclick(session_id):
            snap = snapshot()
            await component.async_open_popover(session_id, popover_html(snap),
                                               iterm2.util.Size(360, popover_height(snap)))

        await component.async_register(connection, usage, onclick=onclick)

    iterm2.run_forever(main)


# ------------------------------------------------------------------ cli
def main(argv=None):
    ap = argparse.ArgumentParser(prog="claude-usage", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("statusline", help="status-line command: JSON on stdin, one line out")
    s.add_argument("--no-color", action="store_true")
    i = sub.add_parser("iterm", help="register the iTerm2 status-bar component and keep it updated")
    i.add_argument("--cadence", type=float, default=15, help="seconds between refreshes (15)")
    i.add_argument("--add-to-bar", action="store_true",
                   help="turn on the default profile's status bar, add the component to it, and exit")
    i.add_argument("--profile", metavar="NAME", help="with --add-to-bar: this profile instead of the default")
    sb = sub.add_parser("swiftbar", help="SwiftBar/xbar plugin output")
    sb.add_argument("--title", choices=["labels", "compact", "session", "icon"],
                    help="menu-bar title: '✻ 5h 9%% · 7d 18%%' (labels), '✻ 9·18' (compact), '✻ 5h 9%%' "
                         "(session), '✻' (icon); default CLAUDE_USAGE_SWIFTBAR_TITLE or labels")
    op = sub.add_parser("open", help="focus a session's iTerm2 window, or resume it if it ended")
    op.add_argument("session_id")
    sh = sub.add_parser("show", help="print the current numbers")
    sh.add_argument("--json", action="store_true")
    sh.add_argument("--html", action="store_true", help="print the popover page")
    a = ap.parse_args(argv)

    if a.cmd == "statusline":
        try:
            payload = json.load(sys.stdin)
        except ValueError:
            payload = {}
        try:
            print(statusline_text(payload, color=not a.no_color))
        except Exception as ex:  # a status line must never show a traceback
            print(f"✻ claude-usage: {type(ex).__name__}")
        return 0
    if a.cmd == "swiftbar":
        try:
            print(swiftbar_text(snapshot(), a.title))
        except Exception as ex:  # keep the menu bar item alive
            print(f"✻ ! | color=red\n---\nclaude-usage: {type(ex).__name__}: {ex}")
        return 0
    if a.cmd == "open":
        return open_session(a.session_id)
    if a.cmd == "iterm":
        return iterm_add_to_bar(a.cadence, a.profile) if a.add_to_bar else run_iterm(a.cadence)
    snap = snapshot()
    if a.json:
        print(json.dumps(snap, indent=1, default=str))
    elif a.html:
        print(popover_html(snap))
    else:
        print(component_variants(snap)[0])
    return 0


if __name__ == "__main__":
    sys.exit(main())
