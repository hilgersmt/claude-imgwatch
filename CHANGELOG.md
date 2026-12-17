# Changelog

Versions are git tags (`vMAJOR.MINOR.PATCH`); `imgwatch -V` and the pane banner show the tag and
commit, e.g. `v0.0.5 (1a2b3c4)`, or `v0.0.5+3 (abc1234)` for work three commits past a release.
Update with `git pull` in the repo; new Claude sessions pick it up.

## v0.0.13 — 2026-12-17

- **Each item says what made it.** The PostToolUse hook now appends the producing command to the
  queue line (a Bash file carries the command itself, whitespace collapsed and capped at 160
  characters; anything else carries the tool name), and the watcher prints it dimmed under the
  item's header. The field is **appended and omitted when empty**, so a line an older watcher reads
  is byte-identical to a v0.0.12 one unless there is provenance to carry. Off with
  `--no-provenance` / `IMGWATCH_NO_PROVENANCE=1`.
- **A status banner in the pane.** `--status-cmd` (default `~/bin/jobstat --alert`) is run every 15
  s; its one line of output sits in the banner and is reprinted at the bottom of the pane whenever
  it changes, so a job that dies at 3 a.m. is visible without looking at the menu bar. The exit
  code is ignored on purpose, and any failure — no such command, a hang, a traceback — counts as
  "nothing to say", so a machine without the tool simply never shows the line. Off with
  `--no-status` / `IMGWATCH_NO_STATUS=1`.
- **The session list reaches back a week instead of 6 hours.** Sessions used to be forgotten after
  6 h, so a morning's work vanished from the menu by lunchtime. The list now holds the 8 newest
  (live first) and keeps a session for 7 days, with `sessions.json` capped at 200 entries. Rows
  older than 12 h drop their context percentage, which describes a conversation as it was then and
  is misleading later. Liveness is still decided by the pid alone — an old session is never assumed
  to have finished, since resuming a live one would put two processes on one session file — and the
  7-day bound exists because `claude --resume` needs a transcript, which Claude Code deletes after
  `cleanupPeriodDays` (30 by default).
- Tests: 121 checks (up from 108).

## v0.0.12 — 2026-12-16

- **The 5-hour row no longer disappears.** Some status-line payloads report only the 7-day window
  (48 of 274 on one machine); `record()` replaced the stored limits wholesale, so those payloads
  erased the 5-hour numbers and every widget dropped the row until a full payload arrived. The
  windows are now merged onto what was last known. (History still logs only what was reported.)
- **SwiftBar menu: a labelled week chart.** Seven columns of blocks, one per day, with the weekday
  under each and `% points added` as the caption, in the Claude mark's orange (`#D97757`). A day
  with no usage draws the baseline `▁` and any usage starts at `▂`, so the lightest mark in the row
  always means zero. Font sizes across the menu are down to two.
- **SwiftBar menu: SESSIONS rows are real.** Each row shows the session's own name (it was showing
  `basename(cwd)`, so sessions under one parent folder were indistinguishable), whether it is still
  running, and its context use. Clicking a row **focuses that session's iTerm2 tab**, or, if the
  session is certainly gone, opens a new tab running `claude --resume <id>` in its old directory —
  also available as `claude-usage open <session-id>`. iTerm2 is launched if it is not running.
  A row does nothing when liveness cannot be determined, so a live conversation is never resumed
  twice. Clicks are logged to `~/.claude/usage/open.log`. Needs a one-time macOS Automation
  approval (SwiftBar → iTerm2); without iTerm2 the menu renders exactly as before.
- **Fix: menu parameters containing spaces are quoted.** SwiftBar splits parameters on spaces, so
  an unquoted `tooltip=` silently swallowed the `color=` after it and rows rendered grey. This had
  also been truncating the menu-bar title's tooltip.
- Nothing in the menu relies on indentation any more: SwiftBar strips leading whitespace from every
  line, including non-breaking spaces, which had been quietly flattening the `resets …` sub-lines.
- Tests: 108 checks (up from 97).

## v0.0.11 — 2026-12-11
- install.sh: the iTerm2 status-bar setup said "iTerm2 is not running" while it was (`pgrep` does not
  see iTerm2's main process) and skipped it. It now asks macOS by bundle id.

## v0.0.10 — 2026-12-11
- **Converters can't wedge the pane**: Quick Look (`IMGWATCH_QL_TIMEOUT`, 60 s) and sips
  (`IMGWATCH_SIPS_TIMEOUT`, 30 s) now have deadlines, like ffmpeg; a hung one is reported and skipped and
  the pane keeps updating (one qlmanage had held a pane for 22 h).
- **claude-usage**: plan usage (5-hour session, 7-day week) always in view; choose at install with
  `install.sh --usage=statusline|iterm|swiftbar|both|none` (asked in a terminal the first time, kept in
  the config as `CLAUDE_USAGE`). Parts: a Claude Code **status line** (model · 5h bar, % and time to reset ·
  7d bar · context %, coloured by pace) that also saves the numbers to `~/.claude/usage/`; an **iTerm2
  status-bar item** "Claude usage" with a details popover (bars with an elapsed-time tick, projection at
  reset, week meter per day, recent sessions' context), which install.sh adds to the default profile's
  status bar through the Python API and the autostart hook keeps running; a **SwiftBar menu-bar item**
  (orange ✻ + `5h 58% · 7d 31%`, each number amber/red on its own, dropdown with the details), which
  install.sh links into SwiftBar's plugin folder after offering to install SwiftBar. Numbers come from
  the status-line JSON (`rate_limits`, subscription logins only). README section with images
  (`docs/make-usage-images.py` renders them from demo data).

## v0.0.9 — 2026-11-15
- **Atom picking**: every structure in the browser pane has a "✎ Pick atoms" button (served from the local
  server; `a` / `--annotate` opens it expanded). Clicks only pick while it is open; Claude
  gets each clicked atom exactly (chain/residue/atom/altloc from the model, Coot/Moorhen CID, PyMOL
  selection, xyz) with your notes and a snapshot of the view.
- **Before/after** (key `b`, `imgwatch --compare [A B]`): pinned (or previous) image vs the current one as
  a slider, blink, side by side or difference image.
- **History keys**: `←`/`→` browse earlier items one at a time, `c` copies the image (pages: the path) to
  the clipboard, `o` opens it; all keys act on the item being viewed.
- **Self-reload**: the pane restarts in place when `imgwatch.py` changes (git pull), keeping its items;
  a version that doesn't compile is reported and not loaded. `--no-reload` to turn off.
- **Old marks**: marks older than 30 min (`IMGWATCH_MARK_MAX_MIN`) reach Claude as one line with their
  age, not as if they were about the new message.
- **Unaligned FASTA** is aligned with MAFFT or Clustal Omega when installed; otherwise the page says
  it is unaligned.
- **Screenshot privacy**: `IMGWATCH_INLINE=off`, `IMGWATCH_INLINE_SKIP_SITES`, `IMGWATCH_INLINE_SKIP_TOOLS`.
- New pages: **CSV/TSV** (sortable, filterable table), **JSON** (collapsible tree), **REFMAC5 /
  phenix.refine logs** (R/Rfree per cycle, geometry, initial → final). Documents on Read with
  `IMGWATCH_DOCS_ON_READ=1`. Phenix parsing is written from the documented log format and has not
  yet been run on a real phenix.refine log.
- **Mark up** an item (key `a` in the pane, `imgwatch --annotate [PATH]` from Claude): a localhost page
  where you click points / drag boxes and add notes; Send burns them into a copy and a new
  **UserPromptSubmit hook** (`imgwatch-annotations.sh`) hands Claude the marked-up copy, pixel
  coordinates and notes with your next message (once). Pages are marked up from a screenshot.
  Send clears the page, so a later Send carries only new marks; mark numbers are placed outside
  the box/point (above, else below/left) so they never cover what is marked.
- **Inline images from tool results**: Chrome screenshots and MCP tools that return an image instead of
  a file are saved to `~/.claude/imgwatch/inline/` and shown.
- **Replace in place**: an item shown again right after itself replaces its entry (`↻N`) instead of
  stacking (`--no-replace` to turn off). **Pin** (key `p`, `imgwatch --pin PATH` / `--unpin`): pinned
  item on top, newest under it, both sized to fit the pane.
- Keys in the pane: `p` pin/unpin, `a` mark up, `r` redraw, `?` help.
- New formats: **Markdown** (written/edited by Claude, never under `~/.claude`; marked.js, Obsidian
  links/embeds/callouts, mermaid), **Jupyter notebooks** (saved outputs, static), **sequences and
  alignments** (FASTA/A3M/Clustal/Stockholm; colours, conservation, identity, 60-residue blocks).
- Redraws (resize, replace, pin) reload only the newest page into the browser pane, not every page.
- Tests: 85 checks in `tests/run.sh`.
- **Served pages**: `IMGWATCH_URLMAP="PATH=URL;…"` (config) maps an HTML file or folder to the local server
  that serves it, so dashboards that `fetch("/api/…")` show live instead of as an empty `file://` page
  (browser, shot and link lanes). Unmapped pages that fetch from their server get a hint. Three new tests.

## v0.0.8 — 2026-11-13
- `imgwatch-plugin` (`status` / `verify APP` / `install`): installs the iTerm2 Browser Plugin for you —
  downloads the official versioned zip (iterm2.com, GitHub mirror as fallback) and installs into
  /Applications only if bundle id, signature, Team ID (George Nachman) and notarization check out.
  `setup.sh` offers it (the iTerm2 restart is the only manual part left); the skill uses it; the
  doctor's FAIL message names it; `install.sh` links it into `~/bin`.
- `imgwatch-plugin move` / `setup.sh`: a plugin left in `~/Downloads` is moved into /Applications (a Downloads
  cleanup would otherwise silently break browser panes); docs say /Applications for the manual route.

## v0.0.7 — 2026-11-13
- Doctor asks iTerm2 (Python API) which profiles it actually loaded. A Browser profile that exists on
  disk but isn't loaded is now a FAIL pointing at the **iTerm2 Browser Plugin**: without the plugin
  iTerm2 silently drops Browser profiles and splits fail with `INVALID_PROFILE_NAME`.
- README, CLAUDE.md, `setup.sh` and the `setup-imgwatch` skill include installing the plugin.
- Tests: the doctor's live check is stubbed (`IMGWATCH_DOCTOR_LIVE` / `IMGWATCH_DOCTOR_OFFLINE`); two new checks.

## v0.0.6 — 2026-11-13
- HEIC/HEIF stills (iPhone photos), converted to JPEG with `sips`.
- No pane for sessions inside `screen`/`tmux` (detached `--remote-control` runs).
- `install.sh` uses an explicit `IMGWATCH_PYTHON` when writing a new config (fixes `tests/run.sh` testing a
  different Python than the one asked for on machines without Anaconda).

## v0.0.5 — 2026-11-13
- **Guided setup**: `./setup.sh` walks through iTerm2, choosing a Python, optional extras (offered
  one by one, installed only on a yes), the install itself, then the two manual steps (iTerm2 Python
  API, macOS Automation prompt) with exact clicks and a check that each worked, a health check and
  a live demo that asks what you see. `./setup.sh --demo` repeats the demo.
- `setup-imgwatch` Claude skill: the same walkthrough, driven by Claude.
- Versioning: release tags, version in the banner and `-V`, this changelog.

## v0.0.4 — 2026-11-13
- The hook runs for every tool: media files a Bash command or MCP tool mentions (e.g. a script
  printing `saved figure to …`, a PyMOL `png` via an MCP server) are shown if just written; paths
  with spaces work. `install.sh` widens older `Read|Write`-only hooks; the doctor warns about them.
- Compounds: `.smi` lists and 2D / multi-molecule SDF/MOL as an RDKit grid (dark style).
- PyMOL sessions (`.pse`): ray-traced snapshot of the saved view via headless PyMOL.
- Office/iWork files: first slide/page via Quick Look.
- Fix: the Quick Look padding trim now only applies to SVGs, so PDF/Office page margins are kept.

## v0.0.3 — 2026-11-13
- `tests/run.sh`: headless test suite against a throwaway HOME (hook, installer, doctor, pruning,
  every renderer).

## v0.0.2 — 2026-11-13
- PDFs (first page, page count), structures (`.pdb/.cif/.bcif/.sdf/.mol/.mol2`) in a Mol* viewer,
  contact sheets for bursts, FSEvents instead of polling, clickable headers, version in the banner.
- `imgwatch --doctor`; `install.sh` creates the `imgbrowser` Browser profile and runs the doctor.
- Housekeeping: cache pruned by age/size, queue trimmed, browser pane closed with its session.
- Fixes: one browser pane per session, never reused or closed across tabs; iTerm2 API errors no
  longer kill the watcher.
- Experimental, untested: WezTerm and kitty/Ghostty.

## v0.0.1 — 2026-11-13
- First public version: a per-session iTerm2 pane for Claude Code showing images (inline), SVG,
  video (animated-GIF preview) and HTML (iTerm2 browser pane, headless screenshot or link);
  `install.sh` with backups and a settings.json merge.
