#!/usr/bin/env python3
"""The test kit itself (dev/zotero_kit.py) must leave the Zotero you use every day alone.

    python3 dev/test_kit.py        (about 40 s, no network)

- tests run a copy, not the app in /Applications, and look for updates in another folder: an update waiting for the everyday
  Zotero is never picked up by a test (2026-12-31)
- macOS never opens zotero:// links or .ris files with the copy, even when it is told the copy exists
- a Zotero that doesn't come up in time is closed again and leaves no folder behind
"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import zotero_kit  # noqa: E402
from zotero_kit import COPIES, PORT, TestZotero, own_copy  # noqa: E402

REAL = Path("/Applications/Zotero.app")
LSREGISTER = "/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister"
WHO = """ObjC.import('AppKit'); const ws = $.NSWorkspace.sharedWorkspace; const paths = (all) => { const out = []; for (let i = 0; i < all.count; i++) out.push(all.objectAtIndex(i).path.js); return out; };
JSON.stringify({ link: paths(ws.URLsForApplicationsToOpenURL($.NSURL.URLWithString('zotero://select/library'))),
  file: paths(ws.URLsForApplicationsToOpenURL($.NSURL.fileURLWithPath('%s'))), same: paths(ws.URLsForApplicationsWithBundleIdentifier('org.zotero.zotero')) });"""
failures = []


def check(name, ok, detail=""):
    print(("✓ " if ok else "✗ ") + name + (f"  ({detail})" if not ok else ""), flush=True)
    if not ok:
        failures.append(name)


def running(words):
    return subprocess.run(["pgrep", "-fl", words], capture_output=True, text=True).stdout.strip()


def folders():
    return {p.name for p in Path(tempfile.gettempdir()).glob("yidu-zotero-*")}


before = (REAL / "Contents" / "Info.plist").stat().st_mtime
copy = own_copy(REAL)
check("the app in /Applications: tests get a copy", copy.parent == COPIES and (copy / "Contents" / "MacOS" / "zotero").exists(), copy)
check("the same copy the second time", own_copy(REAL) == copy)
check("a Zotero somewhere else is used as it is", own_copy("/somewhere/Zotero.app") == Path("/somewhere/Zotero.app"))
check("nothing half-made is left", not list(COPIES.glob("making-*")), list(COPIES.glob("making-*")))

with TestZotero(port=PORT + 84) as z:
    places = json.loads(z.eval("""return JSON.stringify({ app: Services.dirsvc.get("XREExeF", Ci.nsIFile).path, updates: Services.dirsvc.get("UpdRootD", Ci.nsIFile).path });"""))
    check("the test Zotero runs from the copy", places["app"].startswith(str(copy)), places)
    check("and keeps its updates apart from the everyday one", "/updates/Applications/" not in places["updates"], places)
    ris = z.tmp / "one.ris"
    ris.write_text("TY  - JOUR\nER  - \n")
    subprocess.run([LSREGISTER, "-f", str(copy)], capture_output=True)  # macOS does this by itself, sooner or later
    try:
        opens = json.loads(subprocess.run(["osascript", "-l", "JavaScript", "-e", WHO % ris], capture_output=True, text=True).stdout or "{}")
        check("links, files, 'which Zotero': the everyday one is known", str(REAL) in opens.get("link", []) and str(REAL) in opens.get("same", []), opens)
        check("and never the copy", opens and str(COPIES) not in json.dumps(opens), opens)
    finally:
        subprocess.run([LSREGISTER, "-u", str(copy)], capture_output=True)

had = folders()
zotero_kit.PATIENCE = 0.2
try:
    TestZotero(port=PORT + 86).start()
    check("too slow to answer: an error", False, "it started")
except RuntimeError as error:
    check("too slow to answer: an error", "did not answer" in str(error), error)
fresh = folders() - had
check("the folder is gone, nothing of it still runs", not any(running(name) for name in fresh) and not [n for n in fresh if (Path(tempfile.gettempdir()) / n / "zotero.log").exists()], fresh)
listening = subprocess.run(["lsof", "-nP", f"-iTCP:{PORT + 86}", "-sTCP:LISTEN"], capture_output=True, text=True).stdout
check("its port is free", not listening, listening)
check("the everyday Zotero wasn't changed", (REAL / "Contents" / "Info.plist").stat().st_mtime == before)

print("全部通过" if not failures else f"{len(failures)} 项没过:" + "、".join(failures))
sys.exit(1 if failures else 0)
