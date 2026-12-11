#!/usr/bin/env python3
"""Rebuild the claude-usage images in docs/img/ from demo data (no real sessions or paths).

  docs/make-usage-images.py              status line + iTerm2 status bar/popover (headless Chrome)
  docs/make-usage-images.py --swiftbar   also the SwiftBar menu-bar title: a demo item is added for a few
                                         seconds and captured (needs SwiftBar running; nothing is clicked)
  docs/make-usage-images.py --demo-dir D only write the demo data to D (for trying the widgets)

Needs selenium + Google Chrome (same as imgwatch's shot lane).
"""
import argparse, html, json, os, re, subprocess, sys, tempfile, time

repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out_dir = os.path.join(repo, "docs", "img")
cu = os.path.join(repo, "bin", "claude-usage")


def demo_data(d):
    """A believable afternoon: 5h window 58% used with ~2h left, week 31%, three sessions."""
    os.makedirs(d, exist_ok=True)
    for f in os.listdir(d):
        os.remove(os.path.join(d, f))
    now = time.time()
    hist, v = [], 0.0
    for back, step in ((6, 9), (5, 14), (4, 3), (3, 0), (2, 0), (1, 4), (0, 1)):  # days ago, % added
        if step:
            v += step
            hist.append({"ts": int(now - back * 86400 - 3600), "five_hour": 20, "seven_day": v})
    with open(os.path.join(d, "history.jsonl"), "w") as f:
        f.writelines(json.dumps(h) + "\n" for h in hist)
    env = dict(os.environ, CLAUDE_USAGE_DIR=d, CLAUDE_USAGE="none")
    for sid, cwd, ctx, ago in (("a", "/Users/me/src/my-app", 63, 1500), ("b", "/Users/me/notes", 12, 300),
                               ("c", "/Users/me/src/claude-imgwatch", 41, 0)):
        p = {"session_id": sid, "cwd": cwd, "model": {"display_name": "Opus 5.5"},
             "context_window": {"used_percentage": ctx},
             "rate_limits": {"five_hour": {"used_percentage": 58, "resets_at": int(now + 2 * 3600 + 600)},
                             "seven_day": {"used_percentage": 31, "resets_at": int(now + 4 * 86400 + 5 * 3600)}}}
        line = subprocess.run([cu, "statusline"], input=json.dumps(p), env=env, capture_output=True,
                              text=True).stdout.strip()
        ss = json.load(open(os.path.join(d, "sessions.json")))
        ss[sid]["ts"] -= ago
        json.dump(ss, open(os.path.join(d, "sessions.json"), "w"))
    return env, line


def ansi_to_html(s):
    col = {"32": "#4cc38a", "33": "#f0a33a", "31": "#ef5b5b", "2": "#8a8f98"}
    out, open_ = [], False
    for part in re.split(r"(\x1b\[[0-9;]*m)", s):
        m = re.match(r"\x1b\[([0-9;]*)m", part)
        if m:
            if open_:
                out.append("</span>"); open_ = False
            if m.group(1) in col:
                out.append(f"<span style='color:{col[m.group(1)]}'>"); open_ = True
        else:
            out.append(html.escape(part))
    return "".join(out) + ("</span>" if open_ else "")


PAGE = """<!doctype html><html><head><meta charset="utf-8"><style>
body{{margin:0;padding:24px;background:#ececec;font:13px -apple-system,sans-serif}}
.win{{width:{w}px;border-radius:10px;overflow:hidden;background:#1b1d21;box-shadow:0 8px 30px #0005;border:1px solid #bbb}}
.title{{height:28px;background:#2a2c31;display:flex;align-items:center;padding:0 12px;gap:7px;color:#aaa;font-size:12px}}
.d{{width:12px;height:12px;border-radius:50%}}
.term{{padding:10px 14px;color:#cfd3da;font:12.5px Menlo,monospace;line-height:1.55;white-space:pre}}
.sbar{{height:26px;background:#2b2e34;display:flex;align-items:center;gap:18px;padding:0 12px;border-top:1px solid #3a3d44;
      font:12px Menlo,monospace;color:#c8ccd3;position:relative}}
.pop{{position:absolute;bottom:34px;right:40px;width:360px;border:1px solid #4a4e57;border-radius:9px;overflow:hidden;
     box-shadow:0 8px 30px #000a;background:#2b2e34}}
</style></head><body>{body}</body></html>"""


def dots():
    return "".join(f"<span class='d' style='background:{c}'></span>" for c in ("#ff5f57", "#febc2e", "#28c840"))


def shoot(page_html, path, width, height):
    from selenium import webdriver
    o = webdriver.ChromeOptions()
    for a in ("--headless=new", "--hide-scrollbars", "--force-device-scale-factor=2", f"--window-size={width},{height}"):
        o.add_argument(a)
    drv = webdriver.Chrome(options=o)
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False) as f:
            f.write(page_html)
        drv.get("file://" + f.name)
        time.sleep(0.5)
        drv.find_element("tag name", "body").find_element("xpath", "./*").screenshot(path)
    finally:
        drv.quit()
    print("wrote", os.path.relpath(path, repo))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--swiftbar", action="store_true", help="also take a real screenshot of the SwiftBar menu")
    ap.add_argument("--demo-dir", help="only write demo data here")
    a = ap.parse_args()
    d = a.demo_dir or tempfile.mkdtemp(prefix="claude-usage-demo.")
    env, line = demo_data(d)
    if a.demo_dir:
        print(d); return
    os.makedirs(out_dir, exist_ok=True)
    sys.path.insert(0, os.path.join(repo, "bin"))
    os.environ["CLAUDE_USAGE_DIR"] = d
    import claude_usage as cu_mod
    cu_mod.DIR = d
    cu_mod.LATEST, cu_mod.SESSIONS, cu_mod.HISTORY, cu_mod.RAW = (
        os.path.join(d, f) for f in ("latest.json", "sessions.json", "history.jsonl", "raw.json"))
    snap = cu_mod.snapshot()

    # 1. Claude Code status line
    term = ("<span style='color:#d97757'>✻</span> <b>Ready</b> for your next message\n\n"
            "<span style='color:#8a8f98'>────────────────────────────────────────────────────────────────────────────</span>\n"
            "&gt; ▍\n"
            "<span style='color:#8a8f98'>────────────────────────────────────────────────────────────────────────────</span>\n"
            + ansi_to_html(line))
    shoot(PAGE.format(w=760, body=f"<div class='win'><div class='title'>{dots()}&nbsp; claude</div>"
                                  f"<div class='term'>{term}</div></div>"),
          os.path.join(out_dir, "claude-usage-statusline.png"), 820, 400)

    # 2. iTerm2 status bar with the popover open (the popover is the component's real HTML)
    comp = html.escape(cu_mod.component_variants(snap)[0])
    pop = cu_mod.popover_html(snap)
    ph = cu_mod.popover_height(snap)
    body = (f"<div class='win' style='padding-top:0'><div class='title'>{dots()}&nbsp; zsh — my-app</div>"
            f"<div class='term' style='height:470px'>~/src/my-app on main\n❯ ▍</div>"
            f"<div class='sbar'><span>📁 ~/src/my-app</span><span>⎇ main</span><span style='flex:1'></span>"
            f"<span style='background:#3a3e46;padding:2px 8px;border-radius:5px'>{comp}</span>"
            f"<div class='pop'><iframe srcdoc=\"{html.escape(pop)}\" style='border:0;width:360px;height:{ph}px;display:block'></iframe></div>"
            f"</div></div>")
    shoot(PAGE.format(w=860, body=body), os.path.join(out_dir, "claude-usage-iterm.png"), 920, 800)

    # 3. SwiftBar dropdown, drawn from the plugin's real output
    os.environ["CLAUDE_USAGE"] = "none"
    menu = swiftbar_menu_html(cu_mod.swiftbar_text(snap))
    shoot(PAGE.format(w=0, body=menu).replace("</style>", MENU_CSS + "</style>"),
          os.path.join(out_dir, "claude-usage-swiftbar-menu.png"), 420, 520)
    # 4. SwiftBar menu-bar title: real capture of a temporary demo item
    if a.swiftbar:
        swiftbar_shot(d)


def _sb_items():
    r = subprocess.run(["osascript", "-e", 'tell application "System Events" to tell process "SwiftBar" to '
                        'get {title, position, size} of every menu bar item of menu bar 1'], capture_output=True, text=True)
    v = [x.strip() for x in r.stdout.strip().split(",")]
    n = len(v) // 5
    return [(v[i], int(float(v[n + 2 * i])), int(float(v[n + 2 * i + 1])), int(float(v[3 * n + 2 * i])))
            for i in range(n)]


def swiftbar_shot(d):
    """Passive capture of a temporary demo copy of the menu-bar item (nothing is clicked)."""
    pd = subprocess.run(["defaults", "read", "com.ameba.SwiftBar", "PluginDirectory"],
                        capture_output=True, text=True).stdout.strip()
    if not pd:
        sys.exit("SwiftBar has no plugin folder yet (start it once)")
    before = {it[0] for it in _sb_items()}
    demo = os.path.join(pd, "zz-claude-usage-demo.1h.sh")
    with open(demo, "w") as f:
        f.write(f"#!/bin/bash\nexport CLAUDE_USAGE_DIR='{d}' CLAUDE_USAGE=none\nexec '{cu}' swiftbar\n")
    os.chmod(demo, 0o755)
    try:
        for _ in range(40):   # wait until it is drawn: titled and on screen
            time.sleep(0.5)
            new = [it for it in _sb_items() if it[0].startswith("✻") and it[0] not in before and it[1] >= 0 and it[2] < 50]
            if new:
                break
        else:
            sys.exit("demo item did not appear in the menu bar")
        time.sleep(1)
        _, x, y, w = new[0]
        shot = os.path.join(out_dir, "claude-usage-swiftbar-title.png")
        subprocess.run(["screencapture", "-x", f"-R{x - 4},{y - 3},{w + 8},{24}", shot])
        print("wrote", os.path.relpath(shot, repo))
    finally:
        os.remove(demo)


def swiftbar_menu_html(text):
    """Draw SwiftBar's dropdown (the lines after the first ---) the way macOS shows a menu."""
    rows = []
    for line in text.split("\n")[2:]:
        if line == "---":
            rows.append("<div class='sep'></div>"); continue
        t, _, params = line.partition(" | ")
        p = dict(kv.split("=", 1) for kv in params.split() if "=" in kv)
        col = p.get("color", "").split(",")[-1]
        style = f"color:{col};" if col else ""
        if p.get("font") == "Menlo":
            style += "font-family:Menlo,monospace;"
        if p.get("size"):
            style += f"font-size:{p['size']}px;"
        rows.append(f"<div class='mi' style='{style}'>{html.escape(t)}</div>")
    return ("<div class='menu'>" + "".join(rows) + "</div>")


MENU_CSS = """.menu{width:330px;background:rgba(40,40,44,.97);border:1px solid #555;border-radius:9px;padding:5px 0;
color:#eee;font:13px -apple-system,sans-serif;box-shadow:0 10px 30px #0008}
.mi{padding:3px 14px;white-space:pre}.sep{height:1px;background:#555;margin:5px 10px}"""

if __name__ == "__main__":
    main()
