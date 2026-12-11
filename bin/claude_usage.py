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
import argparse, datetime as dt, fcntl, html, json, os, sys, time

DIR = os.path.expanduser(os.environ.get("CLAUDE_USAGE_DIR", "~/.claude/usage"))
LATEST, SESSIONS, HISTORY, RAW = (os.path.join(DIR, f) for f in
                                  ("latest.json", "sessions.json", "history.jsonl", "raw.json"))
WINDOWS = {"five_hour": 5 * 3600, "seven_day": 7 * 86400}
LABEL = {"five_hour": "5h", "seven_day": "7d"}
STALE_S = 15 * 60          # data older than this is shown as stale
SESSION_TTL = 6 * 3600     # sessions not heard from for this long drop out of the popover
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
            "model": model.get("display_name") or model.get("id", ""), "ts": now}
    with open(os.path.join(DIR, ".lock"), "w") as lk:   # parallel sessions write the same files
        fcntl.flock(lk, fcntl.LOCK_EX)
        if limits:
            old = _read(LATEST, {})
            _write(LATEST, {"ts": now, "limits": limits, "plan": payload.get("subscription_type")})
            prev = {k: (old.get("limits") or {}).get(k, {}).get("pct") for k in WINDOWS}
            if any(prev.get(k) != v["pct"] for k, v in limits.items()):
                with open(HISTORY, "a") as f:
                    f.write(json.dumps({"ts": round(now), **{k: v["pct"] for k, v in limits.items()}}) + "\n")
                swiftbar_refresh()
        if sess["id"]:
            ss = _read(SESSIONS, {})
            ss[sess["id"]] = sess
            _write(SESSIONS, {k: v for k, v in ss.items() if now - v.get("ts", 0) < SESSION_TTL})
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


def snapshot(now=None):
    now = now or time.time()
    latest = _read(LATEST, {})
    wins = [window(k, latest["limits"][k], now) for k in WINDOWS if k in latest.get("limits", {})]
    sessions = sorted(_read(SESSIONS, {}).values(), key=lambda s: -s.get("ts", 0))
    sessions = [s for s in sessions if now - s.get("ts", 0) < SESSION_TTL]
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
            + (34 + 17 * min(6, len(snap["sessions"])) if snap["sessions"] else 0))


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
        out.append("<div class='row'><h4>Sessions (last 6 h)<span>context</span></h4><table>")
        for s in snap["sessions"][:6]:
            where = os.path.basename((s.get("cwd") or "").rstrip("/")) or "~"
            ctx = f"{s['ctx']:.0f}%" if s.get("ctx") is not None else "—"
            out.append(f"<tr><td>{e(where)} <span style='color:#9aa0aa'>· {dur(snap['now'] - s['ts'])} ago</span></td><td>{ctx}</td></tr>")
        out.append("</table></div>")
    age = f"updated {dur(snap['age'])} ago" if snap["age"] is not None else "no data yet"
    plan = f" · plan: {e(snap['plan'])}" if snap.get("plan") else ""
    out.append(f"<div class='sub'>{age}{plan} · numbers update when any Claude session talks to the API</div></body></html>")
    return "".join(out)


# ------------------------------------------------------------------ SwiftBar (menu bar)
SB_COLOR = {"ok": "#1f9d55,#4cc38a", "warn": "#c77700,#f0a33a", "bad": "#d12f2f,#ef5b5b"}
SB_GREY = "#6e6e73,#98989d"
# Title colours per span need ansi=true. SwiftBar ignores 24-bit codes and maps 256-colour ones to
# its own palette (173, the nearest xterm colour to the Claude mark #D97757, shows as orange).
CLAUDE_ORANGE = 173
SB_ANSI = {"warn": 214, "bad": 196, "stale": 246}   # 203 shows orange-red, too close to the ✻


def _ansi(text, code):
    return f"\033[38;5;{code}m{text}\033[0m"


def _sb(text, **params):
    return text.replace("|", "¦") + (" | " + " ".join(f"{k}={v}" for k, v in params.items()) if params else "")


def swiftbar_text(snap, style=None):
    """SwiftBar/xbar plugin output: header (menu-bar title), ---, dropdown lines."""
    style = style or os.environ.get("CLAUDE_USAGE_SWIFTBAR_TITLE", "labels")
    stale = snap["age"] is not None and snap["age"] > STALE_S
    wins = {w["name"]: w for w in snap["windows"]}
    out = []
    star = _ansi("✻", CLAUDE_ORANGE)
    if not wins:
        out.append(_sb(f"{star} –", ansi="true", tooltip="Claude usage: no data yet"))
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
        plain = lambda w: "↺" if w["reset_passed"] else f"{w['pct']:.0f}"
        tips = []
        for w, name in ((five, "Session"), (week, "Week")):
            if not w:
                continue
            when = ""
            if w["resets_at"] and not w["reset_passed"]:
                r = dt.datetime.fromtimestamp(w["resets_at"])
                when = f", resets {r.strftime('%H:%M') if w is five else r.strftime('%a %H:%M')}"
            tips.append(f"{name} {plain(w)}%{when}")
        if style == "icon" and (stale or worst != "ok"):
            star = _ansi("✻", SB_ANSI["stale" if stale else worst])   # icon only: the mark carries it
        elif stale:
            t = _ansi(t, SB_ANSI["stale"])
        out.append(_sb(f"{star} {t}".rstrip(), ansi="true", tooltip="Claude usage: " + "; ".join(tips)))
    out.append("---")
    age = f"updated {dur(snap['age'])} ago" if snap["age"] is not None else "no data yet"
    out.append(_sb(f"CLAUDE USAGE · {age}" + (" (stale)" if stale else ""), size=11, color=SB_GREY))
    if not wins:
        out.append(_sb("Numbers arrive with the next Claude Code status-line update", size=12))
        out.append(_sb("(subscription logins only; needs the claude-usage status line)", size=11, color=SB_GREY))
    for name, label in (("five_hour", "Session 5h"), ("seven_day", "Week 7d   ")):
        w = wins.get(name)
        if not w:
            continue
        if w["reset_passed"]:
            out.append(_sb(f"{label}  window reset", font="Menlo", size=13))
            continue
        out.append(_sb(f"{label}  {bar(w['pct'], 10)} {w['pct']:3.0f}%", font="Menlo", size=13,
                       color=SB_COLOR[w["state"]]))
        when = ""
        if w["resets_at"]:
            t = dt.datetime.fromtimestamp(w["resets_at"])
            when = t.strftime("%H:%M") if name == "five_hour" else t.strftime("%a %H:%M")
        left = f" ({dur(w['left'])})" if w["left"] and w["left"] > 0 else ""
        verdict = {"ok": "on pace", "warn": "ahead of pace", "bad": "near the limit"}[w["state"]]
        proj = f" · → ~{min(w['proj'], 999):.0f}% at reset" if w["proj"] else ""
        out.append(_sb(f"   resets {when}{left} · {verdict}{proj}", size=12, color=SB_GREY))
    days = per_day(now=snap["now"])
    if any(v for _, v in days):
        top = max(v for _, v in days)
        ticks = "▁▂▃▄▅▆▇█"
        spark = "".join(" " if v <= 0 else ticks[min(7, int(v / top * 7.999))] for _, v in days)
        out.append(_sb(f"This week  {spark}  ({days[0][0].strftime('%a')}–today)", font="Menlo", size=13,
                       tooltip="Week meter: % points added per day"))
    if snap["sessions"]:
        out.append("---")
        out.append(_sb("SESSIONS (last 6 h) · context", size=11, color=SB_GREY))
        for s in snap["sessions"][:6]:
            where = os.path.basename((s.get("cwd") or "").rstrip("/")) or "~"
            ctx = f"{s['ctx']:.0f}%" if s.get("ctx") is not None else "–"
            out.append(_sb(f"{where} · ctx {ctx} · {dur(snap['now'] - s['ts'])} ago", size=13))
    out.append("---")
    page = os.path.join(DIR, "usage.html")
    try:
        os.makedirs(DIR, exist_ok=True)
        with open(page, "w") as f:
            f.write(popover_html(snap))
        out.append(_sb("Details…", href="file://" + page, webview="true", webvieww=360,
                       webviewh=popover_height(snap)))
    except OSError:
        pass
    out.append(_sb("Refresh", refresh="true"))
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
