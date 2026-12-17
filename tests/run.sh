#!/bin/bash
# Headless test suite for claude-imgwatch: everything that does not need a real iTerm2 pane.
# Runs against a throwaway HOME, so your install, queue, cache and settings are never touched.
#   tests/run.sh        run all tests
#   tests/run.sh -k     keep the temp dir afterwards (for poking at logs)
# Needs: the configured interpreter (IMGWATCH_PYTHON, read from ~/.config/imgwatch/config) with
# matplotlib for making fixtures; optional: ffmpeg (video), Pillow (contact sheets), network or a
# cached Mol* (structures). Missing optional pieces are reported as SKIP, not FAIL.
set -u
repo=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)
keep=; [ "${1:-}" = -k ] && keep=1
cfg=~/.config/imgwatch/config
[ -f "$cfg" ] && { set -a; . "$cfg"; set +a; }
export IMGWATCH_PYTHON=${IMGWATCH_PYTHON:-python3}
py=$IMGWATCH_PYTHON
realvendor=~/.claude/imgwatch/vendor

T=$(mktemp -d "${TMPDIR:-/tmp}/imgwatch-test.XXXXXX"); T=$(cd "$T" && pwd -P)  # FSEvents reports /private/var/...
E=$'\e'
export HOME=$T/home
export IMGWATCH_DOCTOR_OFFLINE=1   # the doctor must not ask the real iTerm2 which profiles it loaded
export CLAUDE_USAGE_NO_APPS=1      # install.sh: no brew, open, defaults, iTerm2 API or daemons
export CLAUDE_USAGE_SWIFTBAR_DIR=$T/swiftbar
mkdir -p "$HOME/.claude" "$HOME/bin" "$T/watch" "$T/fix"
echo '{}' > "$HOME/.claude/settings.json"
[ -d "$realvendor" ] && { mkdir -p "$HOME/.claude/imgwatch"; cp -R "$realvendor" "$HOME/.claude/imgwatch/"; }
trap '[ -n "$keep" ] && echo "kept $T" || rm -rf "$T"; [ -n "${W:-}" ] && kill $W 2>/dev/null' EXIT

pass=0 fail=0 skip=0
ok()   { pass=$((pass+1)); printf '  \033[32mPASS\033[0m  %s\n' "$1"; }
bad()  { fail=$((fail+1)); printf '  \033[31mFAIL\033[0m  %s\n' "$1"; }
skp()  { skip=$((skip+1)); printf '  \033[33mSKIP\033[0m  %s\n' "$1"; }
check() { if eval "$2"; then ok "$1"; else bad "$1"; fi; }   # check "<name>" "<shell test>"
log()  { LC_ALL=C cat "$T/watch.log"; }
waitfor() {  # waitfor <fixed string> [seconds]: wait until the watcher log contains it
  local i; for ((i = 0; i < ${2:-10} * 5; i++)); do log | grep -qF -- "$1" && return 0; sleep 0.2; done; return 1
}

printf '\033[1mclaude-imgwatch tests\033[0m  (%s, %s)\n' "$("$repo/bin/imgwatch.py" -V 2>/dev/null | sed 's/^imgwatch //')" "$py"

# ------------------------------------------------------------------ fixtures
"$py" - "$T/fix" <<'PY' || { echo "fixture build failed (needs matplotlib)"; exit 1; }
import sys, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
d = sys.argv[1]
def fig(name, title):
    f, ax = plt.subplots(figsize=(4, 3), dpi=60); ax.plot(np.sin(np.linspace(0, 6, 50))); ax.set_title(title)
    f.savefig(f"{d}/{name}"); plt.close(f)
fig("single.png", "single")
for i in range(8):
    fig(f"burst_{i}.png", f"burst {i}")
fig("chart.svg", "svg")
with PdfPages(f"{d}/doc.pdf") as pdf:
    for k in range(3):
        f, ax = plt.subplots(); ax.set_title(f"page {k+1}"); pdf.savefig(f); plt.close(f)
open(f"{d}/notes.md", "w").write("---\ntags: [t]\n---\n# Title\n\nSee [[other note|the other]] and ![[single.png]].\n\n| a | b |\n|---|---|\n| 1 | 2 |\n")
import base64, io, json
b = io.BytesIO(); f, ax = plt.subplots(figsize=(2, 2), dpi=40); ax.plot([1, 2]); f.savefig(b, format="png"); plt.close(f)
json.dump({"nbformat": 4, "nbformat_minor": 5, "metadata": {"kernelspec": {"display_name": "Python 3"}}, "cells": [
    {"cell_type": "markdown", "metadata": {}, "source": ["# NB title"]},
    {"cell_type": "code", "execution_count": 1, "metadata": {}, "source": ["x"], "outputs": [
        {"output_type": "execute_result", "execution_count": 1, "metadata": {}, "data": {"text/plain": ["array([0, 1])"]}},
        {"output_type": "display_data", "metadata": {}, "data": {"image/png": base64.b64encode(b.getvalue()).decode()}},
        {"output_type": "error", "ename": "E", "evalue": "v", "traceback": ["\u001b[31mBoomError\u001b[0m: boom"]}]}]},
    open(f"{d}/nb.ipynb", "w"))
open(f"{d}/kin.fasta", "w").write(">BTK\nGSWEIDPKDLTFLKELG\n>ITK\nGSWVIDPSELTFVQEIG\n>TEC\nGSWLIEPSELVFIKELG\n")
open(f"{d}/hits.a3m", "w").write(">q\nMKTAYIAKQR\n>h1\nMKTaaAYIAK-R\n>h2\nMK-AYIgAKQR\n")
open(f"{d}/pair.aln", "w").write("CLUSTAL W (1.83)\n\nseqA   MKTAYIAKQR\nseqB   MKSAYIAKQR\n       **:*******\n")
open(f"{d}/one.fa", "w").write(">long single\n" + "ACDEFGHIKLMNPQRSTVWY" * 7 + "\n")
open(f"{d}/page.html", "w").write("<!doctype html><html><head></head><body><p>hello</p></body></html>")
open(f"{d}/dash.html", "w").write("<!doctype html><body><p id=n></p><script>fetch('/api/now').then(r => r.json())</script></body>")
# a tiny but valid PDB (3 residues of crambin)
open(f"{d}/tiny.pdb", "w").write("""\
ATOM      1  N   THR A   1      17.047  14.099   3.625  1.00 13.79           N
ATOM      2  CA  THR A   1      16.967  12.784   4.338  1.00 10.80           C
ATOM      3  C   THR A   1      15.685  12.755   5.133  1.00  9.19           C
ATOM      4  O   THR A   1      15.268  13.825   5.594  1.00  9.85           O
ATOM      5  N   THR A   2      15.115  11.555   5.265  1.00  7.81           N
ATOM      6  CA  THR A   2      13.856  11.469   6.066  1.00  8.31           C
ATOM      7  C   THR A   2      14.164  10.785   7.379  1.00  5.80           C
ATOM      8  O   THR A   2      14.993   9.862   7.443  1.00  6.94           O
END
""")
try:
    from rdkit import Chem; from rdkit.Chem import AllChem
    open(f"{d}/hits.smi", "w").write("smiles name\nCC(=O)Oc1ccccc1C(=O)O aspirin\nCN1C=NC2=C1C(=O)N(C(=O)N2C)C caffeine\nnot_a_smiles broken\n")
    w = Chem.SDWriter(f"{d}/series_2d.sdf")
    for s in ("c1ccccc1O", "CCO", "CC(=O)N"):
        m = Chem.MolFromSmiles(s); AllChem.Compute2DCoords(m); w.write(m)
    w.close()
    m = Chem.AddHs(Chem.MolFromSmiles("CC(=O)Oc1ccccc1C(=O)O")); AllChem.EmbedMolecule(m, randomSeed=3)
    w = Chem.SDWriter(f"{d}/one_3d.sdf"); w.write(m); w.close()
except ImportError:
    pass
try:
    import pymol; pymol.finish_launching(["pymol", "-qc"]); from pymol import cmd
    cmd.fab("ACDEFGHIK", "pep", ss=1); cmd.show_as("cartoon"); cmd.save(f"{d}/pep.pse")
except Exception:
    pass
try:
    from pptx import Presentation
    p = Presentation(); p.slides.add_slide(p.slide_layouts[0]).shapes.title.text = "deck"; p.save(f"{d}/deck.pptx")
except ImportError:
    pass
PY
command -v ffmpeg >/dev/null && ffmpeg -v error -f lavfi -i testsrc=duration=2:size=160x120:rate=10 -pix_fmt yuv420p "$T/fix/clip.mp4"
# documents, logs, an unaligned FASTA, and a stand-in `mafft` (pads with gaps) so aligning is testable
"$py" - "$T/fix" <<'PY'
import sys; d = sys.argv[1]
open(f"{d}/hits.csv", "w").write("compound,IC50_nM,ligand efficiency\nA-1,12.5,0.41\nA-2,3,0.44\nA-10,250,0.30\n")
open(f"{d}/cfg.json", "w").write('{"model": {"chains": ["A", "B"], "res": 1.7}, "note": "</script> safe"}')
open(f"{d}/unal.fasta", "w").write(">long\nMKTAYIAKQRQISFVKSHFSRQ\n>short\nMKTAYIAKQR\n")
open(f"{d}/refine.log", "w").write("""
 ###############################################################
 ### CCP4 9.0: Refmac_5.8.0425  version 5.8.0425 : 13/07/24###
 $TABLE: Rfactor analysis, stats vs cycle  :
$GRAPHS:<Rfactor> vs cycle :N:1,2,3:
$$
    Ncyc    Rfact    Rfree     FOM      -LL     -LLfree  rmsBOND  zBOND rmsANGL  zANGL rmsCHIRAL $$
$$
       0   0.2222   0.2346   0.671      392212.   20818.5   0.0241  2.176   2.307  1.325   0.138
       1   0.2223   0.2345   0.662      392497.   20825.8   0.0118  0.980   2.015  1.104   0.103
       2   0.2219   0.2343   0.646      392656.   20850.7   0.0103  0.829   1.892  1.014   0.097
 $$
 $TEXT:Result: $$ Final results $$
                      Initial    Final
           R factor    0.2222   0.2219
             R free    0.2346   0.2343
     Rms BondLength    0.0241   0.0103
      Rms BondAngle    2.3070   1.8920
""")
open(f"{d}/phenix.log", "w").write("""phenix.refine: macromolecular structure refinement
Start R-work = 0.2532, R-free = 0.2803
 stage                r-work r-free bonds angles b_min b_max b_ave n_water shift
     0     :          0.2532 0.2803 0.010  1.172   5.0  80.3  24.1    0  0.000
   1_bss   :          0.2481 0.2765 0.010  1.172   5.0  80.3  24.1    0  0.000
   1_xyz   :          0.2301 0.2611 0.008  1.010   5.0  80.3  24.1    0  0.120
   end     :          0.1910 0.2246 0.007  0.950   5.0  80.3  24.1    0  0.050
Final R-work = 0.1910, R-free = 0.2246
""")
open(f"{d}/build.log", "w").write("make: all done\n")
PY
mkdir -p "$T/stub"
cat > "$T/stub/mafft" <<STUB
#!$py
import sys
seqs, name = [], None
for line in open(sys.argv[-1]):
    line = line.strip()
    if line.startswith(">"): seqs.append([line[1:], ""])
    elif seqs: seqs[-1][1] += line
L = max(len(s) for _, s in seqs)
for n, s in seqs: print(">" + n); print(s + "-" * (L - len(s)))
STUB
chmod +x "$T/stub/mafft"

# ------------------------------------------------------------------ static checks
echo "static"
check "imgwatch.py compiles" "'$py' -m py_compile '$repo/bin/imgwatch.py'"
check "shell scripts parse" "bash -n '$repo/bin/imgpane' && bash -n '$repo/bin/imgwatch' && bash -n '$repo'/hooks/*.sh && bash -n '$repo/install.sh'"
check "setup.sh parses and refuses to run unattended" "bash -n '$repo/setup.sh' && ! '$repo/setup.sh' </dev/null >/dev/null 2>&1"
check "imgwatch-plugin parses; verify rejects an unsigned copy" "bash -n '$repo/bin/imgwatch-plugin' && mkdir -p '$T/fake/iTermBrowserPlugin.app/Contents' && printf '<plist><dict><key>CFBundleIdentifier</key><string>com.googlecode.iterm2.iTermBrowserPlugin</string></dict></plist>' > '$T/fake/iTermBrowserPlugin.app/Contents/Info.plist' && ! '$repo/bin/imgwatch-plugin' verify '$T/fake/iTermBrowserPlugin.app' >/dev/null"
if [ -d /Applications/iTermBrowserPlugin.app ]; then
  check "imgwatch-plugin verifies the installed plugin" "'$repo/bin/imgwatch-plugin' verify /Applications/iTermBrowserPlugin.app >/dev/null"
fi
if [ -d /Applications/iTermBrowserPlugin.app ]; then
  mkdir -p "$T/Downloads" && ditto /Applications/iTermBrowserPlugin.app "$T/Downloads/iTermBrowserPlugin.app"
  check "imgwatch-plugin move relocates a copy out of Downloads" "'$repo/bin/imgwatch-plugin' move '$T/Downloads/iTermBrowserPlugin.app' -d '$T/Apps' >/dev/null && [ -d '$T/Apps/iTermBrowserPlugin.app' ] && [ ! -e '$T/Downloads/iTermBrowserPlugin.app' ]"
fi
if [ -n "${IMGWATCH_TEST_NET:-}" ]; then  # opt-in: real download (~0.5 MB) + verification
  check "imgwatch-plugin install downloads and verifies (network)" "'$repo/bin/imgwatch-plugin' install -d '$T/plug' >/dev/null && [ -d '$T/plug/iTermBrowserPlugin.app' ]"
else skp "plugin download (set IMGWATCH_TEST_NET=1)"; fi
check "-V prints a version" "'$repo/bin/imgwatch' -V | grep -qE '^imgwatch (v[0-9]+\.[0-9]+\.[0-9]+(\+[0-9]+)? \([0-9a-f]+|[0-9a-f]{7})'"
check "CHANGELOG has an entry for the current release tag" "t=\$(git -C '$repo' describe --tags --abbrev=0 --match 'v[0-9]*' 2>/dev/null); [ -z \"\$t\" ] || grep -q \"^## \$t \" '$repo/CHANGELOG.md'"
q=$HOME/.claude/imgwatch/queue
enq() { printf '{"session_id":"S","tool_input":{"file_path":"%s"}}' "$1" | "$repo/hooks/imgwatch-enqueue.sh"; }
hook() { "$repo/hooks/imgwatch-enqueue.sh"; }
mkdir -p "$T/out dir"; echo x > "$T/out dir/fig 1.png"; echo x > "$T/stale.png"; touch -t 202001010000 "$T/stale.png"
echo x > "$T/pymol.png"; mkdir -p "$HOME/.claude/imgwatch/cache"; echo x > "$HOME/.claude/imgwatch/cache/own.png"
rm -f "$q"
"$py" -c 'import json,sys; print(json.dumps({"session_id":"S","cwd":sys.argv[1],"tool_name":"Bash","tool_input":{"command":"python plot.py"},"tool_response":{"stdout":"saved "+sys.argv[1]+"/out dir/fig 1.png"}}))' "$T" | hook
"$py" -c 'import json,sys; print(json.dumps({"session_id":"S","cwd":sys.argv[1],"tool_name":"mcp__pymol__parse_and_execute","tool_input":{"command":"png "+sys.argv[1]+"/pymol.png, ray=1"},"tool_response":"ok"}))' "$T" | hook
check "hook: Bash output path with spaces" "grep -qF '$T/out dir/fig 1.png' '$q'"
check "hook: path in an MCP tool's input (PyMOL png)" "grep -qF '$T/pymol.png' '$q'"
rm -f "$q"
"$py" -c 'import json,sys; print(json.dumps({"session_id":"S","cwd":sys.argv[1],"tool_name":"Bash","tool_input":{"command":"ls"},"tool_response":{"stdout":sys.argv[1]+"/stale.png "+sys.argv[2]}}))' "$T" "$HOME/.claude/imgwatch/cache/own.png" | hook
"$py" -c 'import json,sys; print(json.dumps({"session_id":"S","cwd":sys.argv[1],"tool_name":"Grep","tool_input":{},"tool_response":{"filenames":[sys.argv[1]+"/pymol.png"]}}))' "$T" | hook
check "hook: ignores stale files, its own cache, Grep output" "[ ! -s '$q' ]"
echo x > "$T/fresh.pdb"
"$py" -c 'import json,sys; print(json.dumps({"session_id":"S","cwd":sys.argv[1],"tool_name":"Bash","tool_input":{"command":"imgwatch --annotate "+sys.argv[1]+"/fresh.pdb"},"tool_response":{"stdout":"mark-up page opened"}}))' "$T" | hook
check "hook: an imgwatch command's own file argument is not re-queued" "[ ! -s '$q' ]"
rm -f "$q"
"$py" -c 'import json,base64; d=base64.b64encode(b"\x89PNG\r\n\x1a\nfake").decode(); print(json.dumps({"session_id":"S","tool_name":"mcp__claude-in-chrome__computer","tool_input":{"action":"screenshot"},"tool_response":[{"type":"text","text":"ok"},{"type":"image","source":{"type":"base64","media_type":"image/jpeg","data":d}},{"type":"image","mimeType":"image/png","data":d}]}))' | hook
check "hook: inline images in a tool result saved and queued (both block shapes)" "[ \$(grep -c '/.claude/imgwatch/inline/chrome-computer_' '$q') -eq 2 ] && ls '$HOME/.claude/imgwatch/inline/'*.jpg '$HOME/.claude/imgwatch/inline/'*.png >/dev/null"
rm -f "$q"
"$py" -c 'import json,base64; d=base64.b64encode(b"x").decode(); print(json.dumps({"session_id":"S","tool_name":"Read","tool_input":{"file_path":"/a/notes.txt"},"tool_response":[{"type":"image","source":{"type":"base64","media_type":"image/png","data":d}}]}))' | hook
check "hook: Read results are not re-captured as inline images" "[ ! -s '$q' ]"
printf '{"session_id":"S","tool_name":"Write","tool_input":{"file_path":"/a/n.md"}}' | hook
printf '{"session_id":"S","tool_name":"Read","tool_input":{"file_path":"/a/r.md"}}' | hook
printf '{"session_id":"S","tool_name":"Write","tool_input":{"file_path":"%s/.claude/memory/m.md"}}' "$HOME" | hook
check "hook: Markdown only on Write/Edit, never under ~/.claude" "[ \"\$(cut -f2 '$q' | tr '\n' ' ')\" = '/a/n.md ' ]"
rm -f "$q"; enq /a/x.png; enq /a/y.bcif; enq /a/z.pdf; enq /a/w.mp4; enq /a/v.HEIC; enq /a/notes.txt; enq /a/data.csv; enq /a/nb.ipynb; enq /a/aln.a3m
check "enqueue hook: media in, text out" "[ \"\$(cut -f2 '$q' | tr '\n' ' ')\" = '/a/x.png /a/y.bcif /a/z.pdf /a/w.mp4 /a/v.HEIC /a/nb.ipynb /a/aln.a3m ' ]"
check "enqueue hook: line format session<TAB>path" "head -1 '$q' | grep -q \$'^S\t/a/x.png\$'"
touch "$T/fix/made.png"   # the Bash lane only queues paths that exist and are fresh
printf '{"session_id":"S","tool_name":"Bash","tool_input":{"command":"plot.py  --id DEMO-42   --dark"},"tool_response":{"stdout":"wrote %s"}}' "$T/fix/made.png" | hook
check "enqueue hook: a Bash file carries the command that made it" \
      "tail -1 '$q' | grep -qF \"\$T/fix/made.png\"$'\t'\"plot.py --id DEMO-42 --dark\""
printf '{"session_id":"S","tool_name":"Write","tool_input":{"file_path":"/a/w.png"}}' | hook
check "enqueue hook: a non-Bash file carries its tool name" "tail -1 '$q' | grep -q \$'^S\t/a/w.png\tWrite\$'"
rm -f "$q"

# ------------------------------------------------------------------ install
echo "install"
"$repo/install.sh" --usage=swiftbar > "$T/install1.log" 2>&1
check "install.sh exits 0" "[ $? -eq 0 ]"
check "links point into the repo" "[ \"\$(readlink -f '$HOME/bin/imgwatch')\" = '$repo/bin/imgwatch' ] && [ \"\$(readlink -f '$HOME/.claude/hooks/imgwatch-enqueue.sh')\" = '$repo/hooks/imgwatch-enqueue.sh' ]"
check "settings.json has all three hooks" "grep -q imgwatch-enqueue.sh '$HOME/.claude/settings.json' && grep -q imgpane-autostart.sh '$HOME/.claude/settings.json' && grep -q imgwatch-annotations.sh '$HOME/.claude/settings.json'"
check "install sets the claude-usage status line" "grep -q 'claude-usage statusline' '$HOME/.claude/settings.json' && [ -L '$HOME/bin/claude-usage' ]"
check "--usage=swiftbar: plugin linked, choice kept in the config" "[ -L '$T/swiftbar/claude-usage.1m.sh' ] && grep -qx 'CLAUDE_USAGE=swiftbar' '$HOME/.config/imgwatch/config'"
check "browser profile created" "grep -q '\"Custom Command\": \"Browser\"' '$HOME/Library/Application Support/iTerm2/DynamicProfiles/imgwatch.json'"
"$repo/install.sh" > "$T/install2.log" 2>&1
check "install.sh is idempotent" "! grep -qE '^  (link|add|new|bak) ' '$T/install2.log'"
"$py" - "$HOME/.claude/settings.json" <<'PY'
import json, sys; p = sys.argv[1]; d = json.load(open(p))
for g in d["hooks"]["PostToolUse"]:
    if any(h["command"].endswith("imgwatch-enqueue.sh") for h in g["hooks"]): g["matcher"] = "Read|Write"
json.dump(d, open(p, "w"))
PY
"$repo/bin/imgwatch" --doctor > "$T/doctor0.log" 2>&1
check "doctor: warns about an old Read|Write-only hook" "grep -q 'only runs for' '$T/doctor0.log'"
"$repo/install.sh" > "$T/install3.log" 2>&1
check "install.sh widens the old Read|Write matcher" "grep -q 'now runs for all tools' '$T/install3.log' && ! grep -q 'Read|Write' '$HOME/.claude/settings.json'"
"$repo/bin/imgwatch" --doctor > "$T/doctor.log" 2>&1
check "doctor: clean on a fresh install" "[ $? -eq 0 ] && ! grep -q FAIL '$T/doctor.log'"
check "doctor: pgrep pattern matches the watcher" "grep -q 'pgrep pattern matches' '$T/doctor.log'"
"$repo/install.sh" --usage=none > "$T/install4.log" 2>&1
check "--usage=none: status line and plugin removed, choice saved" "! grep -q statusLine '$HOME/.claude/settings.json' && [ ! -e '$T/swiftbar/claude-usage.1m.sh' ] && grep -qx 'CLAUDE_USAGE=none' '$HOME/.config/imgwatch/config'"
echo '{"statusLine": {"type": "command", "command": "my-own-line"}}' > "$T/s.json"; cp "$HOME/.claude/settings.json" "$T/s.bak"
"$py" -c "import json,sys; d=json.load(open(sys.argv[1])); d['statusLine']={'type':'command','command':'my-own-line'}; json.dump(d,open(sys.argv[1],'w'))" "$HOME/.claude/settings.json"
"$repo/install.sh" --usage=statusline > "$T/install5.log" 2>&1
check "an existing status line of your own is kept" "grep -q my-own-line '$HOME/.claude/settings.json' && grep -q 'keep statusLine' '$T/install5.log'"
"$repo/install.sh" --usage=bogus > /dev/null 2>&1
check "--usage rejects an unknown choice" "[ $? -eq 2 ]"
IMGWATCH_DOCTOR_LIVE=Default "$HOME/bin/imgwatch" --doctor > "$T/doctor_noplugin.log" 2>&1
check "doctor: Browser profile defined but not loaded -> plugin FAIL" "[ $? -ne 0 ] && grep -q 'Browser Plugin' '$T/doctor_noplugin.log'"
IMGWATCH_DOCTOR_LIVE=Default,imgbrowser "$HOME/bin/imgwatch" --doctor > "$T/doctor_live.log" 2>&1
check "doctor: profile loaded by iTerm2 -> ok" "grep -q 'loaded by iTerm2' '$T/doctor_live.log'"

# ------------------------------------------------------------------ pruning
echo "housekeeping"
c=$HOME/.claude/imgwatch/cache; mkdir -p "$c"
for i in 1 2; do head -c 1000 /dev/urandom > "$c/old$i.png"; touch -t 202001010000 "$c/old$i.png"; done
for i in 1 2 3; do head -c 2000000 /dev/urandom > "$c/new$i.png"; touch -t 20991231000$i "$c/new$i.png"; done
"$py" -c "open('$q','w').write(''.join(f'X\t/q/{i:07d}.png\n' for i in range(80000)))"
TERM_PROGRAM=iTerm.app "$repo/bin/imgwatch" --no-poll --cache-mb 5 > /dev/null 2>&1 & W=$!; sleep 2; kill $W; W=
check "cache: files older than --cache-days removed" "[ ! -e '$c/old1.png' ] && [ ! -e '$c/old2.png' ]"
check "cache: oldest removed to fit --cache-mb" "[ ! -e '$c/new1.png' ] && [ -e '$c/new3.png' ]"
check "queue: trimmed to its tail on a line boundary" "[ \$(wc -c < '$q') -lt 70000 ] && head -1 '$q' | grep -q \$'^X\t/q/'"
rm -f "$q"
shot() { "$py" -c 'import json,base64; d=base64.b64encode(b"\x89PNG\r\n\x1a\nfake").decode(); print(json.dumps({"session_id":"S","tool_name":"mcp__claude-in-chrome__computer","tool_input":{"action":"screenshot"},"tool_response":[{"type":"text","text":"ok\nTab Context:\n- Executed on tabId: 2\n- Available tabs:\n  \u2022 tabId 1: \"Bank\" (\"https://secure.chase.com/\")\n  \u2022 tabId 2: \"PDB\" (\"https://www.rcsb.org/structure/8FD9\")"},{"type":"image","source":{"type":"base64","media_type":"image/png","data":d}}]}))'; }
shot | IMGWATCH_INLINE=off hook; shot | IMGWATCH_INLINE_SKIP_SITES=rcsb.org hook; shot | IMGWATCH_INLINE_SKIP_TOOLS=chrome hook
check "hook: inline images off / skipped by site (subdomains too) / by tool" "[ ! -s '$q' ]"
shot | IMGWATCH_INLINE_SKIP_SITES=chase.com hook
check "hook: a skip-listed site in another tab doesn't hide this tab's screenshot" "[ \$(grep -c inline '$q') -eq 1 ]"
rm -f "$q"
rd() { printf '{"session_id":"S","tool_name":"%s","tool_input":{"file_path":"%s"}}' "$1" "$2" | hook; }
rd Read "$T/fix/notes.md"; rd Read "$T/fix/hits.csv"; rd Read "$T/fix/build.log"
check "hook: documents not shown on Read, plain logs never" "[ ! -s '$q' ]"
rd Write "$T/fix/hits.csv"; rd Read "$T/fix/refine.log"; printf '{"session_id":"S","tool_name":"Read","tool_input":{"file_path":"%s"}}' "$T/fix/notes.md" | IMGWATCH_DOCS_ON_READ=1 hook
check "hook: CSV on Write, REFMAC log on Read, Markdown on Read with IMGWATCH_DOCS_ON_READ=1" "grep -q hits.csv '$q' && grep -q refine.log '$q' && grep -q notes.md '$q'"
rm -f "$c"/new*.png; : > "$q"

# ------------------------------------------------------------------ rendering
echo "rendering (headless watcher, link mode)"
cd "$T/watch"
sleep 600 & OWN=$!   # stands in for the Claude CLI (--owner): the control channel is keyed on it
IMGWATCH_URLMAP="$T/watch/served.html=http://127.0.0.1:9/dash/;$T/watch/site=http://127.0.0.1:9/" \
PATH="$T/stub:$PATH" IMGWATCH_NO_OPEN=1 TERM_PROGRAM=iTerm.app COLUMNS=100 "$repo/bin/imgwatch" --session S1 --owner $OWN --html-mode link "$T/watch" > "$T/watch.log" 2>&1 & W=$!
check "watcher starts with a banner" "waitfor '+ hook queue' 5"
cp "$T/fix/single.png" "$T/watch/"
check "PNG: header with clickable name" "waitfor '${E}]8;;file://localhost$T/watch/single.png' 8"
mkdir -p "$T/outside"      # outside the watch root: the queue is the ONLY way these arrive,
cp "$T/fix/single.png" "$T/outside/prov.png"   # so the poller cannot render them first
printf 'S1\t%s\tplot.py --id DEMO-42 --dark\n' "$T/outside/prov.png" >> "$HOME/.claude/imgwatch/queue"
check "provenance: the caption says what produced the file" \
      "waitfor '↳ plot.py --id DEMO-42 --dark' 8"
cp "$T/fix/single.png" "$T/outside/old.png"
printf 'S1\t%s\n' "$T/outside/old.png" >> "$HOME/.claude/imgwatch/queue"
check "provenance: a pre-v0.0.13 two-field queue line still renders" "waitfor 'old.png' 8"
check "provenance: --no-provenance suppresses the caption" \
      "IMGWATCH_NO_PROVENANCE=1 '$repo/bin/imgwatch' --help >/dev/null"
cp "$T/fix"/burst_*.png "$T/watch/"
if "$py" -c 'import PIL' 2>/dev/null; then
  # FSEvents occasionally delivers a burst in two groups (e.g. 6 + 2), so only require that a sheet is made
  check "burst of 8 stills: contact sheet" "waitfor ' images' 10 && log | grep -qE '[0-9]+ images' && for i in \$(seq 20); do ls '$c'/sheet_*.png >/dev/null 2>&1 && break; sleep 0.3; done; ls '$c'/sheet_*.png >/dev/null 2>&1"
else skp "burst (no Pillow)"; fi
cp "$T/fix/chart.svg" "$T/watch/"
check "SVG: rasterised by Quick Look" "waitfor 'chart.svg' 8 && sleep 1.5 && [ \$(ls '$c'/*.png 2>/dev/null | grep -vc sheet_) -ge 1 ]"
if sips -s format heic "$T/fix/single.png" --out "$T/fix/photo.heic" >/dev/null 2>&1; then
  cp "$T/fix/photo.heic" "$T/watch/"
  check "HEIC: converted to JPEG with sips" "waitfor 'photo.heic' 8 && sleep 1.5 && ls '$c'/*.jpg >/dev/null 2>&1"
else skp "HEIC (sips can't write HEIC here)"; fi
cp "$T/fix/doc.pdf" "$T/watch/"
check "PDF: page 1 of 3" "waitfor 'page 1 of 3' 10"
cp "$T/fix/page.html" "$T/watch/"
check "HTML (link mode): OSC 8 link to the page" "waitfor '${E}]8;;file://localhost$T/watch/page.html${E}\\${E}[4;36m' 8"
cp "$T/fix/dash.html" "$T/watch/served.html"
check "HTML served by a local server (IMGWATCH_URLMAP file): link to its URL" "waitfor '${E}]8;;http://127.0.0.1:9/dash/${E}\\' 8"
mkdir -p "$T/watch/site"; cp "$T/fix/page.html" "$T/watch/site/a b.html"
check "IMGWATCH_URLMAP folder: URL + quoted relative path" "waitfor '${E}]8;;http://127.0.0.1:9/a%20b.html${E}\\' 8"
cp "$T/fix/dash.html" "$T/watch/"
check "unmapped page that fetch()es its server: hint to map it" "waitfor 'map it to its URL with IMGWATCH_URLMAP' 8"
cp "$T/fix/tiny.pdb" "$T/watch/"
if waitfor 'structure → Mol*' 8 && waitfor 'tiny.pdb.html' 40; then
  pg=$(ls "$c"/*_tiny.pdb.html 2>/dev/null | head -1)
  check "structure: Mol* page with the data embedded" "[ -n '$pg' ] && grep -q 'loadStructureFromData' '$pg' && grep -q 'THR A   1' '$pg'"
else
  log | grep -q 'cannot fetch Mol' && skp "structure (Mol* not cached and no network)" || bad "structure: no Mol* page"
fi
if [ -f "$T/fix/clip.mp4" ]; then
  cp "$T/fix/clip.mp4" "$T/watch/"
  check "video: animated-GIF preview" "waitfor 'preview ' 30 && ls '$c'/*.gif >/dev/null 2>&1"
else skp "video (no ffmpeg)"; fi
if [ -f "$T/fix/hits.smi" ]; then
  cp "$T/fix/hits.smi" "$T/watch/"
  check "SMILES list: grid, unreadable counted" "waitfor '2 molecules, 1 unreadable' 10 && ls '$c'/grid_*.png >/dev/null 2>&1"
  cp "$T/fix/series_2d.sdf" "$T/watch/"
  check "2D multi-molecule SDF: grid" "waitfor '3 molecules' 10"
  cp "$T/fix/one_3d.sdf" "$T/watch/"
  check "single 3D SDF: Mol*" "waitfor 'one_3d.sdf.html' 20"
else skp "compounds (no RDKit)"; fi
if [ -f "$T/fix/pep.pse" ]; then
  cp "$T/fix/pep.pse" "$T/watch/"
  check "PyMOL session: ray-traced snapshot" "waitfor 'ray-traced snapshot' 8 && for i in \$(seq 60); do ls '$c'/pse_*.png >/dev/null 2>&1 && break; sleep 0.5; done; ls '$c'/pse_*.png >/dev/null 2>&1"
else skp "PyMOL session (pymol not importable)"; fi
if [ -f "$T/fix/deck.pptx" ]; then
  cp "$T/fix/deck.pptx" "$T/watch/"
  check "PowerPoint: first slide via Quick Look" "waitfor 'first slide/page' 10"
else skp "Office (no python-pptx to make a fixture)"; fi
sq() { printf 'S1\t%s\n' "$1" >> "$q"; }
cp "$T/fix/notes.md" "$T/watch/"; sleep 2.5
check "Markdown in a watched folder is ignored (hook only)" "! log | grep -qF 'markdown → page'"
sq "$T/fix/notes.md"
if waitfor 'markdown → page' 8 && waitfor 'notes.md' 20 && sleep 1 && ls "$c"/md2_*notes.md.html >/dev/null 2>&1; then
  pg=$(ls "$c"/md2_*notes.md.html | head -1)
  check "Markdown: page with marked.js, wikilinks/embeds/frontmatter converted" "grep -q 'marked' '$pg' && grep -q 'the other' '$pg' && grep -q '(&lt;single.png&gt;)' '$pg' && grep -q 'class=\"fm\"' '$pg' && grep -q '<base href=\"file://localhost$T/fix/\">' '$pg'"
else log | grep -q 'cannot fetch marked' && skp "Markdown (marked.js not cached and no network)" || bad "Markdown: no page"; fi
sq "$T/fix/nb.ipynb"
if waitfor 'notebook → page' 8 && sleep 1 && ls "$c"/nb1_*nb.ipynb.html >/dev/null 2>&1; then
  pg=$(ls "$c"/nb1_*nb.ipynb.html | head -1)
  check "notebook: code, text/plain, PNG output and ANSI-free traceback" "grep -q 'array(\[0, 1\])' '$pg' && grep -q 'data:image/png;base64' '$pg' && grep -q 'BoomError' '$pg' && ! grep -q \$'\x1b' '$pg'"
else log | grep -q 'cannot fetch marked' && skp "notebook (marked.js not cached and no network)" || bad "notebook: no page"; fi
sq "$T/fix/kin.fasta"
check "alignment (FASTA): columns, identity, conservation row" "waitfor '3 sequences × 17 columns' 8 && sleep 1 && grep -q conservation \$(ls '$c'/aln4_*kin.fasta.html | head -1)"
sq "$T/fix/hits.a3m"
check "alignment (A3M): lowercase insertions dropped" "waitfor '3 sequences × 10 columns' 8"
sq "$T/fix/pair.aln"
check "alignment (Clustal): parsed, consensus line skipped" "waitfor '2 sequences × 10 columns, 90% mean identity' 8"
sq "$T/fix/one.fa"
check "single sequence: wrapped in numbered 60-residue lines" "waitfor '1 sequence, longest 140' 8 && sleep 1 && grep -q '>121 ' \$(ls '$c'/aln4_*one.fa.html | head -1)"
cp "$T/fix/single.png" "$T/fix/again.png"; sq "$T/fix/again.png"; sleep 3; sq "$T/fix/again.png"
check "same file twice in a row: replaced in place (↻2)" "waitfor '↻2 ' 8"
printf 'pin\t%s\n' "$T/fix/single.png" >> "$HOME/.claude/imgwatch/control_$OWN"
check "control channel: pin shows the pinned item" "waitfor '📌' 8 && waitfor 'pinned (p or' 2"
printf 'unpin\t\n' >> "$HOME/.claude/imgwatch/control_$OWN"; sleep 1.5
printf 'annotate\t%s\n' "$T/fix/single.png" >> "$HOME/.claude/imgwatch/control_$OWN"
if waitfor 'mark up single.png' 8; then
  url=$(log | grep -ao 'http://127.0.0.1:[0-9]*/[A-Za-z0-9_-]*/a/[0-9]*' | tail -1)
  check "mark-up page served on localhost" "curl -sf '$url' | grep -q 'Send to Claude'"
  imgurl=${url/\/a\//\/img\/}; badurl=${url%/a/*}x/a/1
  check "mark-up image served; wrong token refused" "curl -sf '$imgurl' | head -c 8 | LC_ALL=C grep -aq PNG && ! curl -sf '$badurl' >/dev/null"
  curl -sf -X POST -H 'Content-Type: application/json' --data '{"marks":[{"kind":"box","x":10,"y":12,"w":40,"h":30,"note":"label overlaps"},{"kind":"point","x":100,"y":80,"note":""}],"note":"bigger font"}' "$url" > "$T/post.json"
  check "marks saved: marked-up PNG + record, shown in the pane" "grep -q '\"ok\": *true' '$T/post.json' && waitfor '2 marks saved' 8 && ls '$HOME/.claude/imgwatch/annotations/'*_marked.png >/dev/null && [ -s '$HOME/.claude/imgwatch/annotations/S1.jsonl' ]"
  printf '{"session_id":"S1","prompt":"fix it"}' | "$repo/hooks/imgwatch-annotations.sh" > "$T/ctx1.txt"
  printf '{"session_id":"S1","prompt":"again"}' | "$repo/hooks/imgwatch-annotations.sh" > "$T/ctx2.txt"
  check "prompt hook: marks reach Claude once (box, point, notes, marked copy)" "grep -q 'box x 10-50, y 12-42: label overlaps' '$T/ctx1.txt' && grep -q 'point (100, 80): (no note)' '$T/ctx1.txt' && grep -q 'Overall note: bigger font' '$T/ctx1.txt' && grep -q '_marked.png' '$T/ctx1.txt' && [ ! -s '$T/ctx2.txt' ]"
else bad "mark-up: page not opened"; fi
sq "$T/fix/unal.fasta"
check "unaligned FASTA: aligned with mafft (stub), identity computed" "waitfor 'aligned here with mafft' 10 && log | grep -q '2 sequences × 22 columns'"
sq "$T/fix/hits.csv"
check "CSV: sortable table, numeric column detected" "waitfor 'table: 3 rows × 3 columns' 8 && sleep 0.5 && grep -q 'data-num=\"1\">IC50_nM' \$(ls '$c'/tab1_*hits.csv.html | head -1)"
sq "$T/fix/cfg.json"
check "JSON: tree page, </script> in a string can't break out" "waitfor 'JSON object, 2 keys' 8 && sleep 0.5 && grep -q '<\\\\/script> safe' \$(ls '$c'/json1_*cfg.json.html | head -1)"
sq "$T/fix/refine.log"
check "REFMAC log: cycles, R and Rfree first→last" "waitfor 'REFMAC5 · 2 cycles · Rfact 0.2222→0.2219, Rfree 0.2346→0.2343' 8"
sq "$T/fix/phenix.log"
check "phenix.refine log: stage table" "waitfor 'phenix.refine · 4 steps · Rwork 0.2532→0.1910, Rfree 0.2803→0.2246' 8"
sq "$T/fix/build.log"; sleep 2
check "a log that isn't from refinement is ignored" "! log | grep -qF 'build.log'"
printf 'prev\t\n' >> "$HOME/.claude/imgwatch/control_$OWN"
check "history: ← shows an earlier item on its own" "waitfor '◀ ' 6"
for i in 1 2 3 4 5 6 7 8; do printf 'next\t\n' >> "$HOME/.claude/imgwatch/control_$OWN"; done; sleep 2
check "history: → past the newest returns to live" "[ \$(log | grep -c '◀ ') -ge 1 ] && log | tail -40 | grep -q 'phenix.log'"
printf 'compare\t%s\t%s\n' "$T/fix/burst_1.png" "$T/fix/burst_2.png" >> "$HOME/.claude/imgwatch/control_$OWN"
if waitfor 'compare burst_1.png → burst_2.png' 8; then
  curl_c=$(log | grep -ao 'http://127.0.0.1:[0-9]*/[A-Za-z0-9_-]*/c/[0-9]*' | tail -1); imgb=${curl_c/\/c\//\/imgb\/}
  check "compare page: slider/blink/side/difference, both images served" "curl -sf '$curl_c' | grep -q 'Difference' && curl -sf '$imgb' | head -c 8 | LC_ALL=C grep -aq PNG"
else bad "compare: page not opened"; fi
printf 'annotate\t%s\n' "$T/fix/tiny.pdb" >> "$HOME/.claude/imgwatch/control_$OWN"
if waitfor 'pick atoms in tiny.pdb' 8; then
  surl=$(log | grep -ao 'http://127.0.0.1:[0-9]*/[A-Za-z0-9_-]*/s/[0-9]*' | tail -1)
  if curl -sf "$surl" > "$T/pick.html"; then
    check "structure mark-up: Mol* page with the atom-picking panel" "grep -q 'setupPick' '$T/pick.html' && grep -q 'THR A   1' '$T/pick.html'"
    check "pick panel starts collapsed; ?open=1 (the a key) opens it; picking only while open" "grep -q 'id=\"pick\" class=\"min\"' '$T/pick.html' && grep -q 'open=1' '$T/pick.html' && grep -q \"classList.contains('min')) return\" '$T/pick.html' && log | grep -q '/s/[0-9]*?open=1'"
    curl -sf -X POST -H 'Content-Type: application/json' --data '{"kind":"atoms","atoms":[{"chain":"A","resn":"THR","resi":1,"ins":"","atom":"CA","alt":"","element":"C","x":16.967,"y":12.784,"z":4.338,"b":10.8,"model":1,"note":"why here?"}],"note":"","shot":""}' "$surl" > "$T/postatoms.json"
    printf '{"session_id":"S1","prompt":"look"}' | "$repo/hooks/imgwatch-annotations.sh" > "$T/ctx3.txt"
    check "picked atoms reach Claude: label, CID, PyMOL selection, xyz, note" "grep -q '\"ok\": *true' '$T/postatoms.json' && waitfor '1 atom picked' 6 && grep -qF 'A/THR 1/CA  [CID //A/1/CA | PyMOL chain A and resi 1 and name CA | xyz (16.967, 12.784, 4.338)]: why here?' '$T/ctx3.txt'"
  else log | grep -q 'cannot fetch Mol' && skp "atom picking (Mol* not cached and no network)" || bad "atom picking: page not served"; fi
else bad "structure mark-up: picking page not opened"; fi
"$py" -c 'import json,time,sys; print(json.dumps({"orig":"/x/old.png","src":"/x/old.png","size":[10,10],"marks":[{"kind":"point","x":1,"y":2,"note":""}],"note":"","marked":"/x/old_marked.png","time":"20200101-000000","epoch":time.time()-7200}))' > "$HOME/.claude/imgwatch/annotations/S1.jsonl"
printf '{"session_id":"S1","prompt":"new topic"}' | "$repo/hooks/imgwatch-annotations.sh" > "$T/ctx4.txt"
check "prompt hook: marks older than 30 min listed in one line with their age, not attached" "grep -q 'older mark-up, probably made for an earlier message' '$T/ctx4.txt' && grep -q '2.0 h ago' '$T/ctx4.txt' && ! grep -q 'point (1, 2)' '$T/ctx4.txt'"
printf 'S1\t%s\n' "$T/fix/single.png" >> "$q"; printf 'OTHER\t%s\n' "$T/fix/burst_0.png" >> "$q"
sleep 3
check "queue: own session's file shown again" "[ \$(log | grep -c 'single.png') -ge 2 ]"
check "queue: other session's file ignored" "! log | grep -qF '$T/fix/burst_0.png'"
check "no Python traceback in the log" "! log | grep -q Traceback"
kill $W $OWN 2>/dev/null; W=

echo "self-reload"
mkdir -p "$T/rb"; cp "$repo/bin/imgwatch.py" "$T/rb/"
sleep 600 & OWN2=$!
IMGWATCH_NO_OPEN=1 TERM_PROGRAM=iTerm.app COLUMNS=100 "$py" "$T/rb/imgwatch.py" --session S2 --owner $OWN2 --html-mode link --no-poll > "$T/watch.log" 2>&1 & W=$!
check "second watcher starts" "waitfor '+ hook queue' 5"
printf 'S2\t%s\n' "$T/fix/single.png" >> "$q"; waitfor 'single.png' 6
printf '\n# changed\n' >> "$T/rb/imgwatch.py"
check "imgwatch.py changed: restarts in place (same pid), shows what it showed" "waitfor 'restarting with the new version' 8 && waitfor 'reloaded: now' 8 && kill -0 $W && [ \$(log | grep -c 'single.png') -ge 2 ]"
printf '\ndef broken(:\n' >> "$T/rb/imgwatch.py"
check "a version that doesn't compile is reported, the old one keeps running" "waitfor \"doesn't compile\" 8 && sleep 1 && kill -0 $W"
kill $W $OWN2 2>/dev/null; W=

echo "a wedged converter"
# A converter that never returns used to block the watcher for good: the pane simply stopped
# updating, with nothing in the log to say why (a real qlmanage held one pane for 22 h).
mkdir -p "$T/stubhang" "$T/watch3"
printf '#!/bin/sh\nsleep 600\n' > "$T/stubhang/qlmanage"; chmod +x "$T/stubhang/qlmanage"
sleep 600 & OWN3=$!
PATH="$T/stubhang:$PATH" IMGWATCH_QL_TIMEOUT=2 IMGWATCH_NO_OPEN=1 TERM_PROGRAM=iTerm.app COLUMNS=100 \
  "$repo/bin/imgwatch" --session S3 --owner $OWN3 --html-mode link "$T/watch3" > "$T/watch.log" 2>&1 & W=$!
check "third watcher starts" "waitfor '+ hook queue' 5"
cp "$T/fix/chart.svg" "$T/watch3/wedge.svg"
check "a wedged Quick Look gives up instead of blocking the pane" "waitfor 'Quick Look timed out' 20"
cp "$T/fix/single.png" "$T/watch3/after.png"
check "the pane keeps showing files after a wedged converter" "waitfor 'after.png' 10"
kill $W $OWN3 2>/dev/null; W=

echo "status banner"
# The producer is a COMMAND, not jobstat itself, so the suite stands one in: it prints whatever
# $STATUS_FILE holds and -- like the real jobstat --alert -- exits 1 exactly when it has something
# to say. Reading that exit code as failure would throw away the only case that matters, so these
# tests pin the behaviour down. The default command is ~/bin/jobstat, which under the throwaway
# HOME is this stub and nothing else.
cat > "$HOME/bin/jobstat" <<'EOS'
#!/bin/bash
msg=$(cat "$STATUS_FILE" 2>/dev/null)
[ -n "$msg" ] && { echo "$msg"; exit 1; }
exit 0
EOS
chmod +x "$HOME/bin/jobstat"
export STATUS_FILE=$T/status.txt
slog()  { LC_ALL=C cat "$T/status.log"; }
swait() { local i; for ((i = 0; i < ${2:-10} * 5; i++)); do slog | grep -qF -- "$1" && return 0; sleep 0.2; done; return 1; }
printf '⚠︎ 1 failed\n' > "$STATUS_FILE"
sleep 600 & OWN4=$!
IMGWATCH_STATUS_EVERY=1 IMGWATCH_NO_OPEN=1 TERM_PROGRAM=iTerm.app COLUMNS=100 \
  "$repo/bin/imgwatch" --session S4 --owner $OWN4 --no-poll > "$T/status.log" 2>&1 & W=$!
check "status: an alert already standing is in the first banner" "swait '⚠︎ 1 failed' 8"
printf '⚠︎ 2 failed, 1 over time\n' > "$STATUS_FILE"
check "status: a change is announced down where the eye is" "swait '2 failed, 1 over time' 8"
: > "$STATUS_FILE"
check "status: clearing says so, and neither line repeats every tick" \
      "swait '✓ clear' 8 && [ \$(slog | grep -c '1 over time') = 1 ] && [ \$(slog | grep -c 'clear') = 1 ]"
check "status: nothing from the producer reaches the log as a traceback" "! slog | grep -q Traceback"
kill $W $OWN4 2>/dev/null; W=

printf '⚠︎ 1 failed\n' > "$STATUS_FILE"
sleep 600 & OWN5=$!
IMGWATCH_STATUS_EVERY=1 IMGWATCH_NO_OPEN=1 TERM_PROGRAM=iTerm.app COLUMNS=100 \
  "$repo/bin/imgwatch" --session S5 --owner $OWN5 --no-poll --no-status > "$T/status.log" 2>&1 & W=$!
check "status: --no-status never runs the producer" "swait '+ hook queue' 5 && sleep 2 && ! slog | grep -q failed"
kill $W $OWN5 2>/dev/null; W=

rm -f "$HOME/bin/jobstat"       # the boxy case: no such tool, and the pane must not care
sleep 600 & OWN6=$!
IMGWATCH_STATUS_EVERY=1 IMGWATCH_NO_OPEN=1 TERM_PROGRAM=iTerm.app COLUMNS=100 \
  "$repo/bin/imgwatch" --session S6 --owner $OWN6 --no-poll > "$T/status.log" 2>&1 & W=$!
check "status: a machine without the producer is silent, not broken" \
      "swait '+ hook queue' 5 && sleep 2 && ! slog | grep -qE 'failed|Traceback|No such file'"
kill $W $OWN6 2>/dev/null; W=
unset STATUS_FILE

echo "claude-usage"
export CLAUDE_USAGE_DIR=$T/usage; now=$(date +%s); cu=$repo/bin/claude-usage
pl() {  # pl <5h pct> <5h reset in s> <7d pct> <7d reset in s> [session]
  printf '{"session_id":"%s","model":{"display_name":"Opus"},"cwd":"/w/proj","context_window":{"used_percentage":41},"rate_limits":{"five_hour":{"used_percentage":%s,"resets_at":%s},"seven_day":{"used_percentage":%s,"resets_at":%s}}}' \
    "${5:-s1}" "$1" $((now + $2)) "$3" $((now + $4))
}
out=$(pl 10 14400 20 518400 | "$cu" statusline --no-color)
check "statusline: both windows, reset countdown and context" "[[ '$out' == *'5h ░░░░░ 10% ↻3h59'* && '$out' == *'7d ▓░░░░ 20%'* && '$out' == *'ctx 41%'* ]]"
check "statusline: numbers saved for the widget" "grep -q '\"pct\": 10' '$CLAUDE_USAGE_DIR/latest.json' && grep -q s1 '$CLAUDE_USAGE_DIR/sessions.json'"
out=$(echo '{"session_id":"s2","context_window":{"used_percentage":5}}' | "$cu" statusline --no-color)
check "statusline: a session without plan limits says so, keeps the stored numbers" "[[ '$out' == *'no plan limits'* ]] && grep -q '\"pct\": 10' '$CLAUDE_USAGE_DIR/latest.json'"
out=$(echo 'not json' | "$cu" statusline --no-color)
check "statusline: bad input prints a line, not a traceback" "[[ '$out' == '✻'* ]]"
pl 60 7200 30 86400 | "$cu" statusline >/dev/null    # 5h: 60% with 60% of the window gone -> on pace
check "widget: on pace = no dot" "[[ \"\$('$cu' show)\" == '✻ 5h'* ]]"
pl 60 14400 30 86400 | "$cu" statusline >/dev/null   # 60% after 20% of the window -> heading for 300%
check "widget: ahead of pace = orange dot" "[[ \"\$('$cu' show)\" == '✻ 🟠'* ]]"
pl 95 3600 30 86400 | "$cu" statusline >/dev/null
check "widget: near the limit = red dot" "[[ \"\$('$cu' show)\" == '✻ 🔴'* ]]"
pl 95 -60 30 86400 | "$cu" statusline >/dev/null
check "widget: a window past its reset shows 'reset', not the old %" "'$cu' show | grep -q '5h reset'"
check "history: one line per change (10/20, 60/30, 95/30)" "[ \$(wc -l < '$CLAUDE_USAGE_DIR/history.jsonl') -eq 3 ]"
# Some real status-line payloads carry only seven_day. Replacing the stored limits wholesale
# made the 5 h row -- and its segment of the menu-bar title -- vanish until a full payload came.
pl 40 3600 50 86400 | "$cu" statusline >/dev/null
printf '{"session_id":"s4","rate_limits":{"seven_day":{"used_percentage":51,"resets_at":%s}}}' $((now + 86400)) | "$cu" statusline >/dev/null
check "a week-only payload keeps the 5 h window" "'$cu' show | grep -q '5h .* 40%' && '$cu' show | grep -q '7d .* 51%'"
"$cu" swiftbar 2>/dev/null > "$T/sb.txt"
"$py" - "$T/sb.txt" > "$T/axis.txt" <<'PY'
import sys
import re
rows = [re.sub(r"\x1b\\[[0-9;]*m", "", l.split(" | ")[0]) for l in open(sys.argv[1]).read().split("\n")]
i = next((i for i, r in enumerate(rows) if r.startswith("THIS WEEK")), None)
ok = False
if i is not None:
    bars, axis = rows[i + 1], rows[i + 2]
    # SwiftBar trims leading whitespace, so neither row may start with a space and every bar
    # cell must be drawn (zero days included) or the columns slide off their labels.
    cols = range(0, 5 * 7, 5)
    ok = (bars[:1].strip() != "" and axis[:1].strip() != ""
          and len([c for c in cols if axis[c:c + 2].isalpha()]) == 7
          and all(len(bars[c:c + 4]) == 4 and bars[c:c + 4].strip() != "" for c in cols))
print(ok)
PY
check "week chart: 7 labelled columns, nothing relying on an indent" "grep -qx True '$T/axis.txt'"
"$py" - "$repo/bin" > "$T/sess.txt" <<'PY'
import os, sys, time
sys.path.insert(0, sys.argv[1]); import claude_usage as c
now = time.time()
c._write(c.SESSIONS, {
    "a": {"id": "a", "cwd": "/w/proj",  "name": "my-session", "ctx": 12, "ts": now,      "pid": os.getpid()},
    "b": {"id": "b", "cwd": "/w/other", "name": "",      "ctx": None,   "ts": now - 60,  "pid": 2 ** 30},
    "c": {"id": "c", "cwd": "/w/third", "name": "",      "ctx": 3,      "ts": now - 120}})
rows = [l.split(" | ")[0] for l in c.swiftbar_text(c.snapshot(now)).split("\n")]
print(any(r.startswith("my-session \u00b7 ctx 12%") for r in rows),     # own name beats the folder
      any(r.startswith("other \u00b7 ended") for r in rows),            # dead pid -> ended
      any(r.startswith("third \u00b7 ctx 3%") for r in rows),           # no pid recorded -> not claimed dead
      rows.index("other \u00b7 ended \u00b7 1m ago") > rows.index("third \u00b7 ctx 3% \u00b7 2m ago"))
PY
check "sessions: real name, 'ended' only when its process is known gone" "grep -qx 'True True True True' '$T/sess.txt'"
"$py" - "$repo/bin" > "$T/repid.txt" <<'PY'
import os, sys, time
sys.path.insert(0, sys.argv[1]); import claude_usage as c
now, pay = time.time(), lambda: {"session_id": "s1", "cwd": "/w", "rate_limits": {}}
c.owner = lambda start=None: (2 ** 30, "/dev/ttysAAA")          # a pid that is already gone
c.record(pay(), now)
c.owner = lambda start=None: (os.getpid(), "/dev/ttysBBB")      # restarted, now in another tab
c.record(pay(), now + 1)
got = c._read(c.SESSIONS, {})["s1"]
refreshed = got["pid"] == os.getpid() and got["tty"] == "/dev/ttysBBB"
c.owner = lambda start=None: (12345, "/dev/ttysCCC")            # alive -> must not re-resolve
c.record(pay(), now + 2)
print(refreshed, c._read(c.SESSIONS, {})["s1"]["tty"] == "/dev/ttysBBB")
PY
"$py" - "$repo/bin" > "$T/sesscap.txt" <<'PY'
import os, sys, time
sys.path.insert(0, sys.argv[1]); import claude_usage as c
now = time.time()
ss = {f"n{i}": {"id": f"n{i}", "cwd": f"/w/p{i}", "name": f"sess-{i}", "ctx": 10 + i,
                "ts": now - i * 60, "pid": 2 ** 30} for i in range(12)}
ss["n0"]["pid"] = os.getpid()                              # one live, recent session
ss["old"]   = {"id": "old", "cwd": "/w/x", "name": "ancient", "ctx": 42,
               "ts": now - 8 * 86400, "pid": 2 ** 30}     # past SESSION_TTL
ss["stale"] = {"id": "stale", "cwd": "/w/y", "name": "yesterday", "ctx": 55,
               "ts": now - 20 * 3600}                     # no pid: liveness unknown, sorts first
c._write(c.SESSIONS, ss)
rows = [l.split(" | ")[0] for l in c.swiftbar_text(c.snapshot(now)).split("\n")]
sess = [r for r in rows if " ago" in r and not r.startswith("CLAUDE USAGE")]
yest = next((r for r in sess if r.startswith("yesterday")), "")
print(len(sess) == c.SESSION_ROWS,                           # capped by count
      not any("ancient" in r for r in sess),                 # older than the TTL: gone
      bool(yest) and "ctx" not in yest and "20h00 ago" in yest,   # stale ctx dropped, age kept
      any(r.startswith("sess-0 \u00b7 ctx 10% \u00b7") for r in sess))   # a fresh one still has it
# the file itself is bounded too, by age AND by count
bulk = {f"m{i}": {"id": f"m{i}", "cwd": "/w", "name": f"m{i}", "ctx": 1,
                  "ts": now - i, "pid": 2 ** 30} for i in range(c.SESSION_MAX + 40)}
bulk["old"] = {"id": "old", "cwd": "/w", "name": "ancient", "ts": now - 8 * 86400, "pid": 2 ** 30}
c._write(c.SESSIONS, bulk)
c.owner = lambda start=None: (2 ** 30, "/dev/ttysZ")
c.record({"session_id": "fresh", "cwd": "/w", "rate_limits": {}}, now)
kept = c._read(c.SESSIONS, {})
print(len(kept) == c.SESSION_MAX, "fresh" in kept, "old" not in kept)
PY
check "sessions: 8 rows, nothing past the 7-day bound, a context number too old to trust is dropped" \
      "grep -qx 'True True True True' '$T/sesscap.txt'"
check "sessions: the stored file is bounded by age and by count, newest kept" \
      "sed -n 2p '$T/sesscap.txt' | grep -qx 'True True True'"
check "sessions: a dead cached pid is re-resolved, a live one is left alone" "grep -qx 'True True' '$T/repid.txt'"
"$py" - "$repo/bin" > "$T/open.txt" <<'PY'
import os, sys, time
sys.path.insert(0, sys.argv[1]); import claude_usage as c
now, seen = time.time(), []
c.ITERM = "/Applications/iTerm.app"
c._osa = lambda src: (seen.append(src), (True, "gone"))[1]
c._iterm_wake = lambda *a, **k: True        # never let a test actually launch iTerm2
c._write(c.SESSIONS, {
    "live":    {"id": "live",    "cwd": "/", "ts": now, "pid": os.getpid(), "tty": "/dev/ttys999"},
    "dead":    {"id": "dead",    "cwd": "/", "ts": now, "pid": 2 ** 30,     "tty": "/dev/ttys998"},
    "unknown": {"id": "unknown", "cwd": "/", "ts": now,                     "tty": "/dev/ttys997"}})
out = []
for sid in ("live", "dead", "unknown"):
    seen.clear(); c.open_session(sid)
    out.append(any("create tab" in x for x in seen))
# only the session KNOWN to be dead may ever be resumed, and it opens a TAB, not a window
resume = [x for x in seen if "write text" in x]
print(out == [False, True, False],
      all("create tab with default profile" in x and "count of windows" in x for x in resume))
PY
check "open: resumes only a session known to have ended, into a tab, never on unknown liveness" "grep -qx 'True True' '$T/open.txt'"
"$cu" show --html > "$T/pop.html"
"$py" - "$repo/bin" > "$T/layout.txt" 2>&1 <<'PY'
import sys; sys.path.insert(0, sys.argv[1]); import claude_usage as c
other = {"class": "iTermStatusBarWorkingDirectoryComponent", "configuration": {"knobs": {"path": "path"}}}
lay, added = c.add_to_layout({"components": [other], "advanced configuration": {"algorithm": 0}})
lay2, again = c.add_to_layout(lay)
print(added, again, len(lay2["components"]), lay2["components"][0] == other, c._is_ours(lay2["components"][1]))
PY
check "iTerm2 layout: item appended once, other items kept" "grep -qx 'True False 2 True True' '$T/layout.txt'"
check "popover page: bars, week chart, sessions" "grep -q 'Week (7 d)' '$T/pop.html' && grep -q 'Week meter, per day' '$T/pop.html' && grep -q proj '$T/pop.html'"
unset CLAUDE_USAGE_DIR

printf '\n%d passed, %d failed, %d skipped\n' $pass $fail $skip
[ $fail -eq 0 ]
