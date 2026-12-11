#!/bin/bash
# Install or update claude-imgwatch: symlink scripts into ~/bin and ~/.claude/hooks, write
# ~/.config/imgwatch/config if missing, and merge the three hooks (and the claude-usage status line,
# unless one is already set) into ~/.claude/settings.json.
# Re-running is safe. Existing non-symlink files are backed up first.
#   ./install.sh [-n] [--usage=none|statusline|iterm|swiftbar|both]
#   -n        dry run
#   --usage   claude-usage, the plan-usage display (README "claude-usage"): status line only, plus the
#             iTerm2 status-bar item, the SwiftBar menu-bar item, both, or none. Asked interactively
#             when not given and not yet chosen; the choice is kept in ~/.config/imgwatch/config.
set -euo pipefail
repo=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
dry= usage=
while [ $# -gt 0 ]; do
  case "$1" in
    -n) dry=echo ;;
    --usage=*) usage=${1#--usage=} ;;
    --usage) usage=${2:-}; shift ;;
    *) echo "usage: $0 [-n] [--usage=none|statusline|iterm|swiftbar|both]" >&2; exit 2 ;;
  esac
  shift
done
case "$usage" in ""|none|statusline|iterm|swiftbar|both) ;; *) echo "--usage: none, statusline, iterm, swiftbar or both" >&2; exit 2 ;; esac
apps=1; [ -n "${CLAUDE_USAGE_NO_APPS:-}" ] && apps=   # tests: no brew/open/defaults/iTerm2 API/daemons
stamp=$(date +%Y-%m-%d_%H%M)
bak=~/bin/backups/imgwatch_pre-repo_$stamp

say() { printf '\033[1m%s\033[0m\n' "$*"; }
link() {  # link <repo file> <target>
  local src=$repo/$1 dst=$2
  if [ -L "$dst" ] && [ "$(readlink -f "$dst")" = "$(readlink -f "$src")" ]; then echo "  ok   $dst"; return; fi
  if [ -e "$dst" ] || [ -L "$dst" ]; then $dry mkdir -p "$bak"; $dry mv "$dst" "$bak/"; echo "  bak  $dst -> $bak/"; fi
  $dry mkdir -p "$(dirname "$dst")"; $dry ln -s "$src" "$dst"; echo "  link $dst -> $src"
}

say "prerequisites"
[ -d /Applications/iTerm.app ] && echo "  iTerm2 $(/usr/libexec/PlistBuddy -c 'Print :CFBundleShortVersionString' /Applications/iTerm.app/Contents/Info.plist)" || echo "  !! iTerm2 not found"
command -v ffmpeg >/dev/null && echo "  ffmpeg: $(command -v ffmpeg)" || echo "  (no ffmpeg: video lane disabled)"

say "config"
cfg=~/.config/imgwatch/config
if [ -f "$cfg" ]; then echo "  ok   $cfg (kept)"; else
  py=
  # an explicit IMGWATCH_PYTHON (IMGWATCH_PYTHON=~/venv/bin/python ./install.sh, tests/run.sh) wins
  if [ -n "${IMGWATCH_PYTHON:-}" ] && [ -x "$(command -v "$IMGWATCH_PYTHON")" ]; then py=$(command -v "$IMGWATCH_PYTHON"); fi
  [ -n "$py" ] || for c in /opt/anaconda3/bin/python /opt/homebrew/bin/python3 /usr/local/bin/python3 "$(command -v python3 || true)"; do
    [ -x "$c" ] && "$c" -c 'import iterm2' 2>/dev/null && { py=$c; break; }
  done
  [ -n "$py" ] || py=$(command -v python3)
  echo "  new  $cfg (IMGWATCH_PYTHON=$py)"
  if [ -z "$dry" ]; then mkdir -p "$(dirname "$cfg")"; sed "s|^IMGWATCH_PYTHON=.*|IMGWATCH_PYTHON=$py|" "$repo/config.example" > "$cfg"; fi
fi
if [ -f "$cfg" ]; then . "$cfg"; fi
py=${IMGWATCH_PYTHON:-python3}
for m in iterm2 selenium; do "$py" -c "import $m" 2>/dev/null && echo "  $py has $m" || echo "  ($py lacks $m)"; done

say "claude-usage (plan usage: 5-hour session, 7-day week)"
# choice: --usage, else what the config already says, else ask (terminal only), else none
if [ -z "$usage" ] && [ -n "${CLAUDE_USAGE:-}" ]; then usage=$CLAUDE_USAGE; echo "  ok   CLAUDE_USAGE=$usage (kept; change with --usage=...)"; fi
if [ -z "$usage" ] && [ -t 0 ] && [ -z "$dry" ]; then
  cat <<'TXT'
  Show your Claude plan usage? All options include a Claude Code status line
  (✻ Opus · 5h ▓▓░░░ 41% ↻2h10 · 7d ▓░░░░ 18% · ctx 12%), which is where the numbers come from.
    1) statusline  status line only
    2) iterm       + an iTerm2 status-bar item in every tab (turns the default profile's status bar on)
    3) swiftbar    + a macOS menu-bar item via SwiftBar (offers to install SwiftBar)
    4) both        iTerm2 and SwiftBar
    5) none        nothing (removes a claude-usage status line if there is one)
TXT
  read -r -p "  choice [1-5, Enter = 5]: " n
  case "$n" in 1) usage=statusline;; 2) usage=iterm;; 3) usage=swiftbar;; 4) usage=both;; *) usage=none;; esac
fi
if [ -z "$usage" ]; then usage=none; echo "  (not set up: re-run with --usage=statusline|iterm|swiftbar|both)"; fi
if [ "${CLAUDE_USAGE:-}" != "$usage" ]; then
  echo "  set  CLAUDE_USAGE=$usage in $cfg"
  if [ -z "$dry" ] && [ -f "$cfg" ]; then
    if grep -q '^CLAUDE_USAGE=' "$cfg"; then sed -i '' "s/^CLAUDE_USAGE=.*/CLAUDE_USAGE=$usage/" "$cfg"
    else printf '# claude-usage display: none, statusline, iterm, swiftbar or both (install.sh --usage=...)\nCLAUDE_USAGE=%s\n' "$usage" >> "$cfg"; fi
  fi
fi

say "files"
link bin/imgwatch      ~/bin/imgwatch
link bin/imgpane       ~/bin/imgpane
link bin/imgwatch-plugin ~/bin/imgwatch-plugin
link bin/claude-usage   ~/bin/claude-usage
link hooks/imgpane-autostart.sh ~/.claude/hooks/imgpane-autostart.sh
link hooks/imgwatch-enqueue.sh  ~/.claude/hooks/imgwatch-enqueue.sh
link hooks/imgwatch-annotations.sh ~/.claude/hooks/imgwatch-annotations.sh

say "settings.json hooks"
s=~/.claude/settings.json
if [ -n "$dry" ]; then echo "  (dry run: would merge hooks into $s)"; else
  [ -f "$s" ] && { mkdir -p ~/.claude/backups; cp "$s" ~/.claude/backups/settings.json.$stamp; }
  CLAUDE_USAGE=$usage "$py" - "$s" <<'PY'
import json, os, sys
p = sys.argv[1]
d = json.load(open(p)) if os.path.exists(p) else {}
# the enqueue hook runs on every tool (it reads paths out of Bash/MCP output); older installs had
# matcher "Read|Write", which is widened here
want = {"PostToolUse": (None, "~/.claude/hooks/imgwatch-enqueue.sh", 5),
        "SessionStart": (None, "~/.claude/hooks/imgpane-autostart.sh", 10),
        "UserPromptSubmit": (None, "~/.claude/hooks/imgwatch-annotations.sh", 5)}
for ev, (matcher, cmd, to) in want.items():
    groups = d.setdefault("hooks", {}).setdefault(ev, [])
    mine = [g for g in groups if any(h.get("command") == cmd for h in g.get("hooks", []))]
    if mine:
        g = mine[0]
        if g.get("matcher", "") not in ("", "*", matcher or ""):
            if len(g["hooks"]) == 1:
                g.pop("matcher")
            else:  # shared group: move our hook into its own all-tools group
                g["hooks"] = [h for h in g["hooks"] if h.get("command") != cmd]
                groups.append({"hooks": [{"type": "command", "command": cmd, "timeout": to}]})
            print(f"  fix  {ev}: {cmd} now runs for all tools")
        else:
            print(f"  ok   {ev}: {cmd}")
        continue
    g = {"hooks": [{"type": "command", "command": cmd, "timeout": to}]}
    if matcher: g = {"matcher": matcher, **g}
    groups.append(g); print(f"  add  {ev}: {cmd}")
# claude-usage status line: only if there is none, never replace someone's own status line;
# --usage=none removes it again (only if it is ours)
sl = "~/bin/claude-usage statusline"
cur = (d.get("statusLine") or {}).get("command", "")
if os.environ.get("CLAUDE_USAGE") == "none":
    if "claude-usage" in cur:
        d.pop("statusLine"); print(f"  del  statusLine: {cur}")
elif not cur:
    d["statusLine"] = {"type": "command", "command": sl, "padding": 0}; print(f"  add  statusLine: {sl}")
elif "claude-usage" in cur:
    print(f"  ok   statusLine: {cur}")
else:
    print(f"  keep statusLine: {cur} (yours; for plan usage there, pipe its JSON to: claude-usage statusline)")
json.dump(d, open(p, "w"), indent=2); open(p, "a").write("\n")
PY
fi

say "claude-usage: iTerm2 status-bar item"
iterm_running() { pgrep -qf 'claude_usage\.py iterm( |$)'; }
case "$usage" in
  iterm|both)
    if [ -z "$apps" ]; then echo "  (skipped: CLAUDE_USAGE_NO_APPS)"
    elif [ -n "$dry" ]; then echo "  (dry run: would turn on the default profile's status bar, add Claude usage, start the item)"
    elif [ "$(osascript -e 'application id "com.googlecode.iterm2" is running' 2>/dev/null)" != true ]; then echo "  !! iTerm2 is not running: start it and re-run, or do it by hand (README, claude-usage)"
    elif out=$("$repo/bin/claude-usage" iterm --add-to-bar 2>&1); then
      echo "  ok   $out"
      if iterm_running; then echo "  ok   item running"
      else mkdir -p ~/.claude/usage; nohup "$repo/bin/claude-usage" iterm >>~/.claude/usage/iterm.log 2>&1 & echo "  run  claude-usage iterm (also started by the autostart hook)"; fi
    else
      echo "  !! could not reach the iTerm2 Python API. Enable it (Settings > General > Magic > Enable Python API),"
      echo "     re-run, or by hand: Settings > Profiles > Session > Status bar enabled > Configure Status Bar,"
      echo "     drag \"Claude usage\" into the bar (listed while \`claude-usage iterm\` runs)."
    fi ;;
  *)
    if [ -n "$apps" ] && [ -z "$dry" ] && iterm_running; then pkill -f 'claude_usage\.py iterm( |$)' && echo "  stop claude-usage iterm (its slot in the status bar stays empty; remove it in Configure Status Bar)"
    else echo "  (not chosen)"; fi ;;
esac

say "claude-usage: SwiftBar menu-bar item"
sbdir=${CLAUDE_USAGE_SWIFTBAR_DIR:-}
if [ -z "$sbdir" ] && [ -n "$apps" ]; then sbdir=$(defaults read com.ameba.SwiftBar PluginDirectory 2>/dev/null || true); fi
sbplug=claude-usage.1m.sh
case "$usage" in
  swiftbar|both)
    if [ -n "$apps" ] && [ ! -d /Applications/SwiftBar.app ]; then
      if [ -z "$dry" ] && [ -t 0 ] && command -v brew >/dev/null; then
        read -r -p "  SwiftBar is not installed. Install it with Homebrew (brew install --cask swiftbar)? [Y/n] " yn
        case "$yn" in [nN]*) ;; *) brew install --cask swiftbar ;; esac
      fi
      [ -d /Applications/SwiftBar.app ] || echo "  !! SwiftBar not installed: brew install --cask swiftbar (or https://swiftbar.app), then re-run"
    fi
    if [ -z "$sbdir" ]; then   # SwiftBar asks for a plugin folder on first launch; pick one for it
      sbdir="$HOME/Library/Application Support/SwiftBar/Plugins"
      echo "  set  SwiftBar plugin folder: $sbdir"
      [ -z "$dry" ] && [ -n "$apps" ] && defaults write com.ameba.SwiftBar PluginDirectory "$sbdir"
    fi
    link swiftbar/$sbplug "$sbdir/$sbplug"
    if [ -n "$apps" ] && [ -z "$dry" ] && [ -d /Applications/SwiftBar.app ]; then
      # a plain `open -a` the first time: launched in the background (open -g) it loaded no plugins
      if pgrep -xq SwiftBar; then open -g "swiftbar://refreshplugin?name=claude-usage"; echo "  ok   SwiftBar running, plugin refreshed"
      else open -a SwiftBar; echo "  run  SwiftBar (add it to Login Items to keep it after a restart: System Settings > General > Login Items)"; fi
    fi ;;
  *)
    if [ -n "$sbdir" ] && [ -L "$sbdir/$sbplug" ] && [[ "$(readlink "$sbdir/$sbplug")" == "$repo/"* ]]; then
      $dry rm "$sbdir/$sbplug"; echo "  del  $sbdir/$sbplug"
    else echo "  (not chosen)"; fi ;;
esac

say "iTerm2 browser profile"
prof=${IMGWATCH_BROWSER_PROFILE-imgbrowser}
dyn="$HOME/Library/Application Support/iTerm2/DynamicProfiles"
if [ -z "$prof" ]; then echo "  (browser lane disabled in config)"
elif "$py" - "$prof" <<'PY'
import json, pathlib, plistlib, sys
name, home = sys.argv[1], pathlib.Path.home()
names = []
pl = home / "Library/Preferences/com.googlecode.iterm2.plist"
if pl.exists():
    names += [p.get("Name") for p in plistlib.load(open(pl, "rb")).get("New Bookmarks", [])]
d = home / "Library/Application Support/iTerm2/DynamicProfiles"
for f in d.glob("*") if d.exists() else []:
    try: names += [p.get("Name") for p in json.loads(f.read_text()).get("Profiles", [])]
    except Exception: pass
sys.exit(0 if name in names else 1)
PY
then echo "  ok   profile '$prof' exists"
else
  echo "  new  $dyn/imgwatch.json (Browser profile '$prof')"
  if [ -z "$dry" ]; then mkdir -p "$dyn"; sed "s/\"Name\": \"imgbrowser\"/\"Name\": \"$prof\"/" "$repo/iterm2/imgbrowser.dynamic-profile.json" > "$dyn/imgwatch.json"; fi
fi

say "check"
if [ -n "$dry" ]; then echo "  (dry run: would run imgwatch --doctor)"; else ~/bin/imgwatch --doctor || true; fi
echo "Manual, once: iTerm2 > Settings > General > Magic > Enable Python API (browser lane, claude-usage item)."
