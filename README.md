# claude-imgwatch

A live media pane for Claude Code in iTerm2. Every interactive `claude` session gets its own
split pane that shows the files that session produces or opens, as they appear:

| File | Shown as |
|---|---|
| PNG, JPEG, GIF, WebP, TIFF, BMP, SVG, HEIC | inline image (GIFs animate; HEIC via `sips`) |
| many stills at once | one labelled contact sheet |
| MP4, MOV, WebM, … | animated-GIF preview of the first 8 s |
| PDF | first page inline, "page 1 of N", name links to the file |
| HTML (Plotly, Bokeh, …) | live page in an iTerm2 browser pane |
| PDB, mmCIF, BinaryCIF, MOL2, single 3D SDF/MOL | interactive Mol* viewer in the browser pane |
| SMILES list (`.smi`), 2D or multi-molecule SDF/MOL | RDKit grid, dark style (white carbons), names as legends |
| PyMOL session (`.pse`) | ray-traced snapshot of the saved view (headless PyMOL) |
| PowerPoint, Word, Excel, Keynote, Pages, Numbers | first slide/page (Quick Look) |
| Markdown (`.md`, written or edited by Claude) | rendered page: tables, code, Obsidian `[[links]]`/`![[embeds]]`/callouts, mermaid |
| Jupyter notebook (`.ipynb`) | static page: markdown, code, saved outputs (plots, tables, tracebacks); not re-run |
| Sequences / alignments (FASTA, A3M, Clustal, Stockholm) | coloured alignment in 60-residue blocks, conservation track, % identity; unaligned sequences are aligned with MAFFT or Clustal Omega if installed |
| CSV / TSV (written by Claude or a script) | table: click a header to sort (numeric columns as numbers), filter box |
| JSON (written by Claude or a script) | collapsible tree, two levels open |
| REFMAC5 / phenix.refine log (`.log`) | R and Rfree per cycle (chart + table), rms bond/angle charts, initial → final; other logs are ignored |
| images returned inside a tool result (Chrome screenshots, MCP tools) | saved and shown like any still |

Every header's file name and folder are clickable (cmd-click opens them). An item shown again right
after itself (a figure being re-rendered, Write then Read) **replaces** its entry (`↻2`, `↻3`, …)
instead of stacking.

**Pin** (key `p` in the pane, or `imgwatch --pin PATH` from Claude): keeps an item at the top while the
newest item shows under it, both shrunk to fit, for "make it look like this". `p` again or
`imgwatch --unpin` releases it.

**Mark up** (key `a` in the pane, or `imgwatch --annotate [PATH]` from Claude): opens the latest item
(or PATH) in a page where you click for a point or drag for a box, type a note per mark, and press
**Send**. The marks go to Claude **with your next message**: a marked-up copy plus pixel coordinates
and your notes, so "this label" needs no describing. Pages (HTML, notebooks) are marked up from a
screenshot. **Structures** have a pick panel built into their Mol* view (the "✎ Pick atoms" button, top
right; `a` opens it too): click atoms, note each, Send, and Claude
gets each atom exactly (`A/CYS 481/SG`, the Coot/Moorhen CID `//A/481/SG`, a PyMOL selection, xyz) plus a
snapshot of the view. Marks older than 30 minutes (`IMGWATCH_MARK_MAX_MIN`) are assumed to belong to an
earlier message: Claude gets one line with their age instead of the full marks.

**Browse and compare** (keys in the pane): `←`/`→` step through earlier items one at a time (`→` past the
newest returns to live); every key acts on the item you are looking at. `b` opens **before/after**: the
pinned item (or the previous image) against this one, as a slider, blink, side by side, or a difference
image (black = identical); `imgwatch --compare A B` from Claude. `c` copies the image to the clipboard (pages:
the path), `o` opens the file in its default app.

**Updates apply themselves**: when `imgwatch.py` changes (`git pull`, an edit) the pane restarts in place
within a few seconds, keeping what it showed; a version that doesn't compile is reported and the old one
keeps running.

Files show up when Claude reads or writes them, when they appear in the session's scratch dir or
working dir, **or when a Bash command or MCP tool mentions a media file it just wrote** (a script
that prints `saved figure to …`, a PyMOL `png …` through an MCP server), wherever that file is.

![Claude Code on the left; imgwatch pane (top right) playing a GIF the session made; iTerm2 browser pane (bottom right) with a live, rotating Plotly 3D surface](docs/demo.gif)

macOS + iTerm2 (inline-image protocol, AppleScript, Python API). WezTerm, kitty and Ghostty
support is experimental and untested (see below).

## Quick start
```bash
git clone https://github.com/hilgersmt/claude-imgwatch ~/src/claude-imgwatch
cd ~/src/claude-imgwatch && ./setup.sh
```
`setup.sh` walks you through it in about 10 minutes: picks a Python, offers each optional extra
(explaining what it's for, installing only if you say yes), installs, then guides you through the two
manual iTerm2/macOS steps with exact clicks and checks each one worked before moving on, and ends
with a live demo pane that asks you what you see. Re-run any time; `./setup.sh --demo` repeats just
the demo. Prefer Claude to drive? Open `claude` in the repo and ask it to set up imgwatch: the repo's
`setup-imgwatch` skill makes it do the same steps, verifying each one. Unattended installs:
`./install.sh` (below).

## Versions
Releases are git tags (`v0.0.5`, …); see [CHANGELOG.md](CHANGELOG.md). `imgwatch -V` and the pane banner
show which one a machine runs, e.g. `v0.0.5 (1a2b3c4)`. Update with `git pull`.

## Reference versions (work Mac, 2026-11-13, all verified working together)

| Component | Version | Needed for |
|---|---|---|
| macOS | 26.5.1, arm64 | |
| iTerm2 | **3.7.3** | inline images (any 3.x); **Browser profiles need 3.7+ and the Browser Plugin** |
| Claude Code | 2.1.285 | `SessionStart` / `PostToolUse` / `UserPromptSubmit` hooks with `session_id`, `cwd`, `tool_input` on stdin |
| Python | 3.13.9 (Anaconda, `/opt/anaconda3/bin/python`) | stdlib is enough for stills |
| `iterm2` (pip) | 2.30 | HTML browser lane |
| `selenium` (pip) | 4.52.0 + Google Chrome 157 | HTML screenshot lane |
| `watchdog` (pip) | 4.0.2 | FSEvents instead of polling (optional) |
| Pillow (pip) | 11.3.0 | contact sheets, trimming Quick Look padding (optional) |
| Mol* | 5.10.1 (fetched once from jsDelivr into `~/.claude/imgwatch/vendor/`) | structures |
| ffmpeg | 8.0.1 (Homebrew, `/opt/homebrew/bin/ffmpeg`) | video lane |
| plotly | 6.4.0 | only for making test figures |

Pip gotchas seen with Anaconda:
- `pip install iterm2` pulls protobuf 7, which breaks streamlit 1.45. Pin back with
  `pip install --ignore-installed certifi 'protobuf<7'` (6.33.6 works for both).
- A plain `pip install selenium` fails trying to uninstall conda's RECORD-less certifi; use
  `pip install --ignore-installed certifi selenium`.

## Install / update

```bash
git clone <this repo> ~/src/claude-imgwatch
~/src/claude-imgwatch/install.sh -n    # dry run: shows what it would back up / link / add
~/src/claude-imgwatch/install.sh
imgwatch --doctor                       # re-check any time
```

`install.sh` is idempotent. It:
1. Writes `~/.config/imgwatch/config` if missing (picks the first Python that can `import iterm2`;
   edit it afterwards if that guess is wrong). An existing config is never touched.
2. Symlinks `~/bin/imgwatch`, `~/bin/imgpane`, `~/.claude/hooks/imgpane-autostart.sh`,
   `~/.claude/hooks/imgwatch-enqueue.sh` into the repo. Any existing non-symlink file at those
   paths is moved to `~/bin/backups/imgwatch_pre-repo_<stamp>/` first.
3. Copies `~/.claude/settings.json` to `~/.claude/backups/settings.json.<stamp>`, then *adds* the
   two hook entries if they are not there. Other hooks and settings are left alone.
4. If no iTerm2 profile named `imgbrowser` exists, installs one as a Dynamic Profile
   (`~/Library/Application Support/iTerm2/DynamicProfiles/imgwatch.json`, from
   `iterm2/imgbrowser.dynamic-profile.json`; the key that makes it a browser is
   `"Custom Command": "Browser"`). An existing profile of that name is never touched.
5. Runs `imgwatch --doctor`.

Updating later = `git pull` (the symlinks pick it up; the next new Claude session uses it).

### iTerm2 setup (manual, once)
**The iTerm2 Browser Plugin** must be installed, then iTerm2 restarted. `setup.sh` offers to do the
install for you (`imgwatch-plugin install`: downloads the official versioned zip from iterm2.com,
GitHub mirror as fallback, and installs into /Applications only if the bundle id, signature, Team ID
H7V7XYVQ7D (George Nachman) and notarization all check out; `imgwatch-plugin status` / `verify`
check an existing copy). Manual route: https://iterm2.com/browser-plugin.html, unzip and move `iTermBrowserPlugin.app` to
`/Applications` (don't run it). It also works from `~/Downloads`, but a Downloads cleanup would then
silently break the browser pane (`imgwatch-plugin move` relocates it). It is a separate
download; without it iTerm2 silently ignores every Browser-type profile (including `imgbrowser`) and
imgwatch's split fails with `INVALID_PROFILE_NAME`, so HTML and structures fall back to links.
`imgwatch --doctor` asks iTerm2 which profiles it actually loaded and flags this.

**Settings → General → Magic → Enable Python API** (browser lane). The `iterm2` module then
connects without a prompt; the first `osascript` call may trigger a macOS Automation prompt for
"iTerm2 controlling iTerm2": allow it (pane splitting needs it).

The `imgbrowser` Browser profile is created by `install.sh` (tested: the Dynamic Profile works
exactly like one made in Settings → Profiles → `+` → type *Browser*). Check with
`/Applications/iTerm.app/Contents/Resources/utilities/it2 profile list`. No browser profile
wanted? Set `IMGWATCH_BROWSER_PROFILE=` (empty) in the config and HTML/structures fall back to
headless screenshots (or a clickable link without selenium).

## How it works

```
claude (iTerm2 pane)                               imgwatch pane (right, ~1/3 width)
 │ SessionStart hook ── imgpane-autostart.sh ──► imgpane (AppleScript split) ──► imgwatch --owner PID --session SID
 │ PostToolUse (all tools) ── imgwatch-enqueue.sh ──► ~/.claude/imgwatch/queue ──► (tailed, filtered by SID)
 │ UserPromptSubmit ── imgwatch-annotations.sh ◄── annotations/<SID>.jsonl ◄──── mark-up page (localhost)
 │ figures written to scratch dir / cwd  ───────────────────────────────────────► (polled every 1 s)
 └ exits ───────────────────────────────────────────────────────────────────────► watcher sees owner gone, exits, pane closes
                                                     HTML ──► iTerm2 browser pane (below, via Python API)
```

### 1. `hooks/imgpane-autostart.sh` (SessionStart)
- Only runs when `TERM_PROGRAM=iTerm.app` with an `ITERM_SESSION_ID`, for interactive sessions
  (`CLAUDE_CODE_ENTRYPOINT` unset or `cli`, so `claude -p` / SDK runs are skipped), and not when
  `CLAUDE_NO_IMGPANE` is set (`CLAUDE_NO_IMGPANE=1 claude` = opt out for one launch).
- Skipped inside `screen`/`tmux` (`$STY`/`$TMUX` set, e.g. a detached `claude --remote-control`
  session): `ITERM_SESSION_ID` is inherited from where it was started, so the split would land there.
- Reads `session_id` and `cwd` from the hook JSON on stdin.
- Finds the owning Claude CLI PID: `$CLAUDE_PID` if set, else walks up the parent chain to the
  first process whose `comm` contains `claude`.
- Dedup: looks for a watcher with `pgrep -f '^[^ ]+ [^ ]*/imgwatch\.py --owner <PID>( |$)'`.
  Same session id → it's a resume/compact, keep the pane. Different session id → it's `/clear`,
  kill the old watcher (its pane closes) and open a new one. The pattern is anchored on
  "`<interpreter> <path>/imgwatch.py`" so it never matches the `zsh -c` wrapper or a shell that
  merely mentions imgwatch. **If you change how imgwatch is launched, re-check this with
  `pgrep -fl imgwatch`**: a mismatch gives duplicate panes or stale ones after `/clear`.
- Starts `imgpane --owner PID --session SID [--browser-profile NAME]` in the background from the
  session's cwd.

### 2. `bin/imgpane` (AppleScript)
- Finds the iTerm2 session matching `$ITERM_SESSION_ID` (falls back to the current session),
  `split vertically with default profile command "/bin/zsh -c 'cd <cwd> && imgwatch …'"`. There's no
  interactive shell in the pane, so it closes when imgwatch exits.
- Width: `IMGPANE_WIDTH` = percent of the tab (default 33) or `<n>c` columns; minimum 20.
  Setting a pane's `columns` in iTerm2 resizes the **whole window**, so imgpane saves the window
  bounds, then up to 5 rounds of "set columns → restore bounds" (0.1 s delays) until it converges.
- Gives focus back to the Claude pane.
- Manual use: `imgpane [imgwatch args…]`, e.g. `imgpane -w 80% ~/figs`.

### 3. `hooks/imgwatch-enqueue.sh` (PostToolUse, all tools)
- Read/Write/Edit: if `tool_input.file_path` has a media extension, appends
  `session_id<TAB>path` to `~/.claude/imgwatch/queue` (always, even for old files). Documents
  (Markdown, CSV/TSV, JSON) are the exception: only on Write/Edit (Claude reads them constantly;
  `IMGWATCH_DOCS_ON_READ=1` shows them on Read too) and never under `~/.claude` (memory, plans,
  settings). Markdown is never picked out of Bash output; no document is picked up by the watched
  folders. A `.log` is queued only if its first 200 kB say REFMAC or phenix.refine.
- Any tool but Read: images returned *inside* the result (`{"type":"image","source":{…base64…}}` or
  MCP's `{"type":"image","mimeType","data"}`, e.g. Claude-in-Chrome screenshots) are decoded to
  `~/.claude/imgwatch/inline/<tool>_<HHMMSS>_<hash>.<ext>` and queued (max 10 per call). Read is
  skipped because its image result is the file it already queued. `IMGWATCH_INLINE=off` turns this
  off; `IMGWATCH_INLINE_SKIP_TOOLS` (substrings of tool names) and `IMGWATCH_INLINE_SKIP_SITES` (hosts,
  comma-separated; `example.com` covers its subdomains, globs work) skip some. The site is the
  Chrome tab the action ran on, read from the tool result's tab list.
- Bash and `mcp__*` tools: scans the tool input and response text for media extensions; each hit
  is grown leftwards to the longest string that is an existing file, so paths with spaces work
  (OneDrive). Queued only if modified in the last 3 minutes and not under `~/.claude/imgwatch`.
  Other tools (Grep, Glob, …) are ignored, so listings don't flood the pane.
- Runs with `python -S` (≈17 ms per call); always exits 0 so it can never block Claude.
  Installs from before this change registered it for `Read|Write` only; `install.sh` widens that
  and the doctor warns about it.
- Note that when Claude `Read`s an image it also costs context (vision); writing figures into a
  polled dir shows them for free.

### 4. `hooks/imgwatch-annotations.sh` (UserPromptSubmit)
- If `~/.claude/imgwatch/annotations/<session id>.jsonl` exists, moves it aside (so each record is
  delivered once) and prints a summary that Claude Code adds to the prompt as context: the image path,
  the marked-up copy, each mark (box corners or point, in image pixels) with its note, and the overall
  note; for picked atoms: label, CID, PyMOL selection, xyz, note, and the view snapshot. Records older
  than `IMGWATCH_MARK_MAX_MIN` (30) minutes get one summary line with their age instead.
  Nothing pending → prints nothing. `python -S`, always exits 0.

### 5. `bin/imgwatch` → `bin/imgwatch.py`
`bin/imgwatch` is a 3-line launcher: sources the config (with `set -a`, so the values are exported)
and `exec`s `$IMGWATCH_PYTHON imgwatch.py`. The watcher loop, every `--interval` (1 s):
- **Queue**: reads new bytes since the last offset (resets if the file shrank), skips lines
  whose session id isn't `--session`, and shows every remaining path, *even if already shown*.
- **Watching**: the session's scratch dir(s) `/private/tmp/claude-<uid>/*/<session_id>`
  (re-globbed every loop since it appears lazily) plus the cwd unless the cwd is `~` (never
  watches all of home). With `watchdog` installed this uses macOS FSEvents (one recursive watch
  per root, events filtered to media files), so a big project cwd costs nothing between changes;
  without it (or with `--poll`) it rescans every second. Depth `--depth` 5; skips dot-dirs,
  `node_modules`, `.git`, `__pycache__`, `Library`. Existing files are never replayed; new or
  changed mtime → shown.
- **Batching**: new files are collected until 0.5 s pass without another (max 3 s), then the
  sizes must stop changing (max 3 s). More than `--burst` (6) stills in one batch become one
  contact sheet (3–5 columns, file names under each tile; needs Pillow, else the last 3 are
  drawn and the rest listed).
- **Provenance**: the hook writes what produced a file as a third queue field, and it is printed
  dimmed under that item's header (`↳ plot.py --id DEMO-42 --dark` for a Bash file, otherwise the
  tool name). Queue lines without the field — older watchers, the poller's own finds — render
  exactly as before. `--no-provenance` / `IMGWATCH_NO_PROVENANCE=1` turns the captions off.
- **Status banner**: every `IMGWATCH_STATUS_EVERY` (15) s the watcher runs `--status-cmd` and shows
  its first line in the banner, in yellow — and, when it *changes*, prints it again at the bottom
  of the pane, where you are actually looking; a cleared status prints `✓ clear`. The contract for
  the command is one line when something needs attention, nothing when all is well; its **exit code
  is ignored** (`jobstat --alert` exits 1 precisely when it has something to say). A command that
  is missing, broken, slow (> 5 s) or noisy is silently treated as "nothing to say", so a machine
  without the tool shows no banner and loses nothing else.
- **Owner check**: `os.kill(owner, 0)`; gone → exit. On exit (owner gone, SIGTERM from `/clear`,
  SIGHUP when the pane is closed, Ctrl-C) it also closes its browser pane (`--keep-browser`
  to leave it) and deletes the pane's state file.
- **Housekeeping at start**: cache files older than `--cache-days` (7) are deleted, then the
  oldest until the cache is under `--cache-mb` (500); the queue is cut to its last 64 kB once it
  passes 1 MB (other watchers notice it shrank and continue from the new end); stale
  `browser_session_*` files (> 1 day) are removed.
- **Keys** (when the pane is a real foreground tty): `p` pin/unpin the latest item, `a` mark up the
  latest item, `r` redraw, `?` help. cbreak mode, restored on exit.
- **Control channel**: `imgwatch --pin PATH`, `--unpin`, `--annotate [PATH]` run from a Bash call
  inside a Claude session find that session's Claude process (parent chain), check a watcher with
  `--owner <pid>` runs, and append the command to `~/.claude/imgwatch/control_<pid>`, which the
  watcher consumes each loop.
- **Mark-up server**: on first use, a `ThreadingHTTPServer` on `127.0.0.1:<random port>` (daemon
  thread; `server_bind` overridden because the stock one reverse-resolves the host, which can hang).
  Every URL carries a random per-watcher token, so other local pages can't read or post. GET serves the
  page and the image, POST takes `{marks, note}`, burns the marks into a copy with Pillow
  (`annotations/<sid8>_<time>_marked.png`), appends a record to `annotations/<sid>.jsonl`, and the
  pane shows the marked-up copy. Browser pane if there is one, else the default browser.
- **Replace / pin**: an item equal to the last one shown replaces it (terminal items redraw, pages just
  reload the browser pane; `--no-replace` turns this off). While pinned, every new item redraws the pane
  as pin + newest with image height capped at half the pane (`imgcat -H`).
- **Resize**: SIGWINCH sets a flag; after 0.4 s with no further resize it clears screen *and*
  scrollback (`ESC]1337;ClearScrollback`, because iTerm2 keeps stale, mis-sized images there) and
  redraws the last `--keep` (4) items, since inline images are sized at draw time.

Rendering per type (each item gets a cyan header: name, time, folder; name and folder are
OSC 8 hyperlinks, so cmd-click opens the file in its default app or the folder in Finder):
- **Stills** `.png .jpg .jpeg .gif .webp .tif .tiff .bmp`: `imgcat -l -W <width>` (iTerm2's
  bundled `/Applications/iTerm.app/Contents/Resources/utilities/imgcat`). `-l` = legacy
  single-sequence mode. The multipart protocol garbles when two writers interleave.
- **HEIC/HEIF** (iPhone photos): converted to JPEG with `sips`, cached, then imgcat.
- **SVG**: rasterised with Quick Look (`qlmanage -t -s 1200`), padding trimmed (Quick Look pads
  to a square), cached, then imgcat.
- **PDF**: Quick Look renders page 1 the same way; the header says "page 1 of N" (Spotlight's
  page count, or counted from the file when it isn't indexed, e.g. in /tmp).
- **Video** `.mp4 .mov .m4v .webm .avi .mkv .mpg .mpeg`: ffmpeg →
  `fps=N,scale=W:-1:flags=lanczos,split[s0][s1];[s0]palettegen[p];[s1][p]paletteuse`, loop
  forever, first `--video-seconds` only; iTerm2 animates GIFs inline. Cached in
  `~/.claude/imgwatch/cache/<sha1(path|mtime|params)>.gif` so a resize doesn't re-transcode.
  Missing, failed or timed-out (180 s) ffmpeg prints a warning and doesn't crash.
- **HTML** `.html .htm`, three lanes (`--html-mode auto` = browser if a browser profile is
  given, else shot if selenium imports, else link; files over `--html-max-mb` are skipped):
  - **browser**: on first use, splits the *imgwatch* pane horizontally with the Browser
    profile (`iterm2` API, `async_split_pane(vertical=False, profile=…)`), stores its session id
    in `~/.claude/imgwatch/browser_session_<session id>` and reuses it (re-splits if it was closed). Each page
    goes in with `async_load_url`. Two gotchas:
    - iTerm2's browser rejects `file:///path` ("Invalid URL") but accepts `file://localhost/path`.
    - The original page is never loaded directly. A cached copy goes in
      (`cache/<hash>.html`) with `<base href="file://localhost/<original dir>/">`, so relative
      assets still resolve, plus an injected script that runs `Plotly.Plots.resize` on load,
      +300 ms, +1 s and on every ResizeObserver tick, and relayouts fixed-width figures wider
      than the pane down to the pane width. The pane's address bar therefore shows the cache path.
    - A brand-new browser pane shows iTerm2's onboarding page until the first URL loads.
  - **Served pages** (`IMGWATCH_URLMAP` in the config): a page that loads its data from a web server
    (`fetch("/api/...")`, e.g. a local dashboard) renders empty as `file://`. Map the file, or a folder,
    to the URL that serves it (`"PATH=URL;PATH=URL"`, folder = URL + relative path, longest match wins)
    and every lane uses the live URL instead: browser pane loads it, shot screenshots it (never cached),
    link points at it. An unmapped page containing `fetch("/…")` prints a hint saying so.
    One-off without config: write a tiny page with `<meta http-equiv="refresh" content="0;url=http://…">`
    into the scratch dir and it follows the redirect.
  - **shot**: headless Chrome via selenium, viewport `--shot-px` (1400) wide at 2× scale,
    waits `--shot-wait` (2 s) for JS, grows the window to the page height (max 4000) and
    screenshots. Chrome **must** get `--use-gl=angle --use-angle=swiftshader
    --enable-unsafe-swiftshader` (not `--disable-gpu`), or Plotly 3D / Mol* screenshot as
    "WebGL is not supported". Cached like video.
  - **link**: prints an OSC 8 `file://` hyperlink (cmd-click opens the default browser).
- **Compounds** `.smi/.smiles` (one `SMILES [name]` per line; header and `#` lines skipped; CXSMILES
  extensions stripped), and `.sdf/.mol` that are 2D or hold several molecules: RDKit grid, 4 per
  row, 320×240 panels, transparent background with white carbons, names (or `#n`) as legends;
  unreadable entries are counted. Needs RDKit in `IMGWATCH_PYTHON`.
- **PyMOL sessions** `.pse`: `pymol -qc` in a subprocess loads the session and ray-traces
  1200×900 from its saved view (opaque background, 120 s timeout; PyMOL runs with the cache as
  its working dir, so nothing is ever written next to the session). Cached by path + mtime.
- **Office / iWork** `.pptx .ppt .docx .doc .xlsx .xls .key .pages .numbers`: Quick Look's
  first-slide/page thumbnail (macOS renders these natively, no Office needed). Not trimmed (only
  SVG thumbnails are, so page margins stay intact).
- **Markdown** `.md .markdown`: a cached page with the text embedded and rendered client-side by
  marked.js (vendored once from jsDelivr, pinned 12.0.2); frontmatter shown as a small block,
  `![[file]]` → image, `[[note|alias]]` → italic text, `> [!note]` → styled callout, ```` ```mermaid ````
  blocks drawn by mermaid 10.9.1 (vendored only when a note uses it). `<base>` points at the note's
  folder, so relative images resolve.
- **Notebooks** `.ipynb` (nbformat 3/4): markdown cells (incl. attachments), code with execution
  counts, and saved outputs: PNG/JPEG/SVG, HTML (pandas tables), markdown, text, stderr in amber,
  tracebacks with ANSI colour stripped. Nothing is executed.
- **Sequences** `.fasta .fa .faa .fas .a3m .aln .clustal .sto .stk`: FASTA, A3M (lowercase insertion
  columns dropped), Clustal (consensus lines skipped) and Stockholm. Equal lengths = an alignment:
  Clustal-X-like residue colours (nucleotide colours for DNA/RNA), residues that differ from the column
  consensus dimmed, a conservation track, mean identity to the first sequence. Otherwise each sequence
  is listed. 60 residues per line with position numbers; at most `--max-seqs` (300) rows.
- **Structures** `.pdb .ent .cif .mmcif .bcif .mol2` and single 3D `.sdf/.mol`: a self-contained Mol* page
  (`cache/<hash>_<name>.html`: Mol* JS/CSS inlined, the structure embedded as text or, for
  BinaryCIF, base64 → `Uint8Array`, loaded with `viewer.loadStructureFromData`) goes through the
  same HTML lanes. Embedding avoids `file://` fetches, which the browser pane may block. Mol* is
  downloaded once from jsDelivr (`IMGWATCH_MOLSTAR_VERSION`, default 5.10.1). Minimal UI, dark
  background, sequence panel on. In link mode the link opens that page in your browser.
  The browser pane is only ever reused (or closed) if it is in the same iTerm2 tab as the
  watcher, so one session can never take over another's.

### Flags (imgwatch)
| Flag | Default | |
|---|---|---|
| `dirs…` | scratch dir + cwd | explicit dirs to poll instead |
| `-w/--width` | `100%` | imgcat width (`80`, `600px`, …) |
| `-i/--interval` | 1.0 | poll seconds |
| `-d/--depth` | 5 | scan depth |
| `--no-poll` | off | queue only |
| `--no-provenance` | off | don't caption items with what produced them |
| `--status-cmd CMD` | `~/bin/jobstat --alert` | command whose one line becomes the status banner |
| `--no-status` | off | never run the status command |
| `-k/--keep` | 4 | items redrawn after resize |
| `--owner PID` | | exit when PID ends |
| `-s/--session ID` | | filter queue + poll that session's scratch dir |
| `--video-seconds` / `--video-fps` / `--video-px` / `--no-video` | 8 / 10 / 720 / off | video preview |
| `--html-mode` | auto | `browser`, `shot`, `link`, `off` |
| `--browser-profile` | `$IMGWATCH_BROWSER_PROFILE` | iTerm2 Browser profile name |
| `--shot-wait` / `--shot-px` / `--html-max-mb` | 2 / 1400 / 40 | screenshot lane; size cap also applies to structures |
| `--keep-browser` | off | leave the browser pane open on exit |
| `--pymol CMD` | `$IMGWATCH_PYMOL` or this python | interpreter that can `import pymol`, for `.pse` |
| `--max-mols N` | 48 | molecules per compound grid |
| `--poll` | off | poll even if watchdog is installed |
| `--burst N` | 6 | more than N stills together → contact sheet (0 = never) |
| `--cache-days` / `--cache-mb` | 7 / 500 | cache pruning at start (also `inline/`, `annotations/`) |
| `--no-replace` | off | always append, never replace the last item in place |
| `--max-seqs N` | 300 | alignment rows drawn |
| `--pin PATH` / `--unpin` / `--annotate [PATH]` / `--compare [A B]` | | from inside a Claude session: control that session's pane |
| `--no-reload` | off | don't restart in place when `imgwatch.py` changes |
| `-V/--version` | | print commit + date (also in the banner) |
| `--doctor` | | check the installation (below) |

### `imgwatch --doctor`
Checks, each reported ok / warn / FAIL (exit 1 on any FAIL): config and interpreter; iTerm2
version (3.7+ for browser panes) and imgcat; Python modules (`iterm2`, `selenium`, `watchdog`,
Pillow); ffmpeg; MAFFT or Clustal Omega (optional, aligning); Chrome; Mol* cache; iTerm2 Python API enabled; the browser profile exists and
is Browser-type; all three hooks are in `settings.json`, executable, and are this repo's copies;
`~/bin` links point here; the enqueue hook's extension list matches what imgwatch handles; and
it starts a throwaway watcher to prove the autostart hook's `pgrep` pattern matches it.

### Config (`~/.config/imgwatch/config`, see `config.example`)
`IMGWATCH_PYTHON`, `IMGWATCH_BROWSER_PROFILE` (default `imgbrowser`; empty = no browser lane),
`IMGPANE_WIDTH`, optionally `IMGWATCH_MOLSTAR_VERSION`, `IMGWATCH_PYMOL`, `IMGWATCH_URLMAP`,
`IMGWATCH_INLINE` / `IMGWATCH_INLINE_SKIP_SITES` / `IMGWATCH_INLINE_SKIP_TOOLS` (screenshots in tool
results), `IMGWATCH_DOCS_ON_READ` (documents on Read), `IMGWATCH_MARK_MAX_MIN` (when marks count as old),
`IMGWATCH_STATUS_CMD` / `IMGWATCH_STATUS_EVERY` / `IMGWATCH_NO_STATUS` (status banner) and
`IMGWATCH_NO_PROVENANCE` (item captions). These have to live here: env vars in `~/.zshrc` do **not** reach the pane,
which runs imgwatch without a login shell.

### Runtime state (`~/.claude/imgwatch/`)
`queue` (append-only, shared by all sessions; safe to truncate any time), `cache/` (GIF/PNG/HTML
previews, Mol* / note / notebook / alignment pages, contact sheets; pruned at start; safe to delete),
`vendor/` (Mol*, marked, mermaid), `inline/` (images pulled out of tool results), `annotations/`
(marked-up copies, pending `<sid>.jsonl`, delivered `<sid>.sent-*.jsonl`), `control_<pid>` (pin/annotate
commands in flight), `reload_<pid>.json` (what a pane showed, for the instant after it restarts itself), `browser_session_<session id>` (id of that session's reusable browser pane; `browser_session` without `--session`).

### Other terminals (experimental, untested)
The pane opener and image drawing have branches for **WezTerm** (iTerm2 image protocol written
directly; split with `wezterm cli split-pane`) and **kitty / Ghostty** (kitty graphics protocol,
PNG chunks; GIFs show their first frame; kitty splits with `kitty @ launch --location=vsplit`,
which needs `allow_remote_control` in kitty.conf; Ghostty has no split CLI, so start
`imgwatch --owner … --session …` in a split yourself). There are no browser panes outside
iTerm2: HTML and structures fall back to screenshots. None of this has been run yet.

## claude-usage (plan usage widget)

The 5-hour and weekly bars from `/usage`, always in view. Pick how much of it you want when you run
`install.sh`; all of it is optional and none of it is needed for the image pane.

| choice (`install.sh --usage=…`) | what you get |
|---|---|
| `statusline` | a Claude Code status line under the prompt |
| `iterm` | the status line + a **Claude usage** item in iTerm2's status bar, in every tab |
| `swiftbar` | the status line + a macOS menu-bar item (needs [SwiftBar](https://swiftbar.app), free) |
| `both` | the status line + the iTerm2 item + the menu-bar item |
| `none` | nothing (the default; removes a claude-usage status line installed earlier) |

<img src="docs/img/claude-usage-statusline.png" width="620" alt="Claude Code status line: model, 5h and 7d bars with percentages, time to reset, context">

**iTerm2 status bar**: the item shows both windows in every tab; click it for the details popover.

<img src="docs/img/claude-usage-iterm.png" width="620" alt="iTerm2 status bar item with its popover: session and week bars with an elapsed-time tick, projection, week meter per day, recent sessions">

**Menu bar (SwiftBar)**: an orange ✻ with both numbers, e.g.
<img src="docs/img/claude-usage-swiftbar-title.png" height="20" alt="menu bar: orange star, 5h 58% in amber, 7d 31%">,
and a dropdown with the details (*Details…* opens the same page as the iTerm2 popover):

<img src="docs/img/claude-usage-swiftbar-menu.png" width="330" alt="SwiftBar dropdown: session and week bars, reset times and pace, week per day, sessions with context, Details, Refresh">

Images are made from demo data by `docs/make-usage-images.py`.

### Installing, changing or removing it

```bash
./install.sh                    # asks (in a terminal) the first time; later runs keep the choice
./install.sh --usage=both       # choose or change without being asked
./install.sh --usage=none       # take it out again
```

The choice is saved as `CLAUDE_USAGE=…` in `~/.config/imgwatch/config`. What the installer does for each part:

- **Status line**: adds `"statusLine": {"command": "~/bin/claude-usage statusline"}` to
  `~/.claude/settings.json` (backed up first), **only if you have no status line**. If you do, it is kept
  and the installer says so; to have the numbers saved anyway, make your own status-line script pipe
  its stdin JSON through `~/bin/claude-usage statusline` too. With `none` it removes the line only if it is
  the claude-usage one.
- **iTerm2 item** (`iterm`, `both`): through the iTerm2 Python API it turns on the status bar of your
  **default profile** and appends *Claude usage* to it (your other status-bar items stay), then starts
  `claude-usage iterm`. After that the autostart hook starts it with each Claude session if it is not
  running (e.g. after an iTerm2 restart). Needs *Settings > General > Magic > Enable Python API*.
  Other profiles: `claude-usage iterm --add-to-bar --profile "Name"`. Changing away from `iterm` stops
  the item; its slot stays in the bar until you remove it (*Configure Status Bar*).
- **SwiftBar item** (`swiftbar`, `both`): offers `brew install --cask swiftbar` if SwiftBar is missing,
  sets SwiftBar's plugin folder to `~/Library/Application Support/SwiftBar/Plugins` if it has none yet
  (an existing one is used as is), links `swiftbar/claude-usage.1m.sh` into it and starts SwiftBar.
  Changing away from `swiftbar` removes the link.

**By hand** (no Python API, or another profile):
1. iTerm2 > Settings > Profiles > *your profile* > Session > tick **Status bar enabled**.
2. **Configure Status Bar**, drag **Claude usage** into the bar at the bottom of the sheet. It is listed only
   while `claude-usage iterm` runs (`~/bin/claude-usage iterm &`).
3. Optional: Settings > Appearance > General > *Status bar location*.

For SwiftBar by hand: install it, choose a plugin folder when it asks, and symlink
`swiftbar/claude-usage.1m.sh` into that folder.

**Keep SwiftBar after a restart**: System Settings > General > Login Items > add SwiftBar (the installer
does not change login items).

### Reading it

- Colours: green / no colour = on pace; **amber** = 75 % or more, or *ahead of pace* (the projection at
  reset, used ÷ share of the window gone, passes 100 % once 10 % of the window has gone); **red** = 90 %
  or more; grey = no update for 15 minutes. In the menu bar each number has its own colour; the ✻ is
  always the Claude orange.
- `↻2h10` is the time to the 5-hour reset. After a reset the item shows `reset` / `↺` until the next update.
- The numbers come from Claude Code's status-line JSON (`rate_limits.five_hour` / `seven_day`: used %,
  reset time) and change only when some Claude session talks to the API. All sessions share the
  account's limits, so the newest update wins. Subscription logins only: API-key, Bedrock and Vertex
  sessions have no plan limits and the status line says so.
- Menu-bar title style: `CLAUDE_USAGE_SWIFTBAR_TITLE` in the config, `labels` (`✻ 5h 58% · 7d 31%`,
  default), `compact` (`✻ 58·31`), `session` (`✻ 5h 58%`) or `icon` (`✻`, tinted on a warning).
- **RECENT SESSIONS**: the 8 most recent sessions (`SESSION_ROWS`), live ones first, each with its own
  name (the folder only when it has none), its context use and how long ago it was last heard from.
  Clicking one goes to its window, or resumes a finished one in a new tab. A session drops out
  after 7 days (`SESSION_TTL`), and `sessions.json` never holds more than `SESSION_MAX` (200): the
  bound is deliberate, since `claude --resume` needs the transcript and Claude Code deletes those
  after `cleanupPeriodDays` (30 by default), so an older row would offer a resume that cannot work.
  The context number is dropped from rows older than `CTX_FRESH` (12 h) — it describes a
  conversation as it was then, not now. Liveness comes from the pid and nothing else: an old
  session is never *assumed* finished, because resuming one that is still running would put two
  processes on the same session file.
- `claude-usage show [--json|--html]` prints the current state. Data lives in `~/.claude/usage/`
  (`CLAUDE_USAGE_DIR`); history is kept 15 days.

## Automated tests
`tests/run.sh` (about a minute; `-k` keeps the temp dir with logs) runs everything that doesn't
need a real pane, against a throwaway `HOME`, so your install, queue, cache and settings are never
touched: syntax; the enqueue hook's filter and line format; `install.sh` on an empty home
(links, settings merge, browser profile, idempotent second run, clean doctor including the pgrep
check); cache/queue pruning; and a headless watcher in link mode fed a PNG, a burst of 8 (contact
sheet), SVG, a 3-page PDF, HTML, a PDB (Mol* page with the data embedded), an mp4 (GIF preview),
a SMILES list, 2D and 3D SDFs, a PyMOL session and a PowerPoint deck, a Markdown note, a notebook,
FASTA/A3M/Clustal alignments and a single long sequence, a file shown twice (replaced in place), pin and
mark-up through the control channel (page, image, wrong token, POST → marked PNG + record → prompt hook
output, delivered once), an unaligned FASTA (aligned by a stand-in `mafft`), CSV, JSON, REFMAC and
phenix.refine logs (and a non-refinement log, ignored), ←/→ history, the compare page, atom picking on a
PDB (page, POST, prompt-hook output with CID / PyMOL selection / xyz), old marks summarised by age, plus
queue lines for its own and another session; a second watcher run from a copy of `imgwatch.py` restarts
itself in place when the copy changes and refuses a copy that doesn't compile; screenshot privacy
settings and the document/log rules in the enqueue hook; inline images in tool results; the hook is fed Bash/MCP/Grep events (paths with spaces, stale files, its own
cache); an old `Read|Write` hook is widened by `install.sh`. Missing optional pieces (ffmpeg,
Pillow, RDKit, PyMOL, python-pptx, network for Mol*) are reported as SKIP. Last run on the
reference Mac: 36 passed (v0.0.5); boxy (macOS 27, Homebrew 3.12 venv): 82 passed (unreleased, 2026-11-15).

## Test checklist (in a real pane)
1. Start `claude` in iTerm2: a right pane titled imgwatch opens and focus stays on the left.
2. Ask Claude for a matplotlib PNG, an SVG and an animated GIF in its scratch dir: all three
   appear, the GIF animates, the SVG is rasterised.
3. Ask it to `Read` one of the PNGs: it appears again (queue route).
4. Ask for a Plotly HTML (2D and 3D): it opens in a browser pane below imgwatch, hover/rotate
   work, and it refits when you drag the divider.
5. An mp4 (e.g. a matplotlib animation; even pixel dimensions or libx264 fails): plays as a GIF.
   A multi-page PDF: page 1 with "page 1 of N". Ten PNGs written at once: one contact sheet.
   A `.pdb`/`.cif`/`.sdf`: rotatable Mol* view in the browser pane.
6. Drag the divider: the pane clears and redraws the last 4 items at the new width.
7. `/clear` → old pane (and its browser pane) closes, new one opens. Quit Claude → both close.
   Two Claude tabs → each pane shows only its own session's media, in its own browser pane.
8. Have Claude re-render one figure a few times: one entry with `↻N`, not a stack. Click the imgwatch
   pane, press `p`, make another figure: pinned one on top, newest under it. `p` again unpins.
9. Press `a`: the mark-up page opens in the browser pane; drag a box, type a note, Send, then send
   Claude a message ("fix what I marked"): Claude gets the marked-up copy and coordinates.
10. Ask Claude to write a Markdown note with a table and a mermaid block, read a notebook, and read a
    FASTA alignment; ask it to take a Chrome screenshot (inline image shows).
11. Ask Claude to open a `.pdb`, press `a`, click two atoms, note one, Send, then message Claude: it names
    the exact atoms (chain/residue/atom, CID).
12. Press `←` a few times (earlier items, one at a time), `→` back to live; `c` then paste into Notes;
    `o` opens Preview. Pin a figure, have Claude change it, press `b`: slider / blink / difference.
13. Ask Claude to run REFMAC (or Read a refinement log): R/Rfree chart. Ask it to write a CSV and a JSON.
14. `git pull` (or touch `bin/imgwatch.py`): the pane says it's restarting and comes back with the same items.

## Uninstall
Remove the three hook entries from `~/.claude/settings.json`, delete the six symlinks,
`~/.config/imgwatch`, `~/.claude/imgwatch` and (if installed) `DynamicProfiles/imgwatch.json`. Pre-install files are in `~/bin/backups/imgwatch_pre-repo_*`.
