"""Clicking a highlight in the "ReadIN 笔记" note shows its spot in the PDF, whichever way the note is written (0.19.0): the paper's own
words, the translation instead of them, or the translation below them. Real clicks in Zotero's own note window, in a test Zotero.

    python3 dev/test_note_jump.py            (about 40 s; YIDU_ZOTERO_APP=/path/to/Zotero.app for another version)
"""

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from zotero_kit import TestZotero  # noqa: E402

SV = "const Services = Components.utils.getGlobalForObject(Zotero).Services;\n"
# The note in a window of its own: a note window, or from Zotero 11 on a main window with only that note
OPEN = SV + """
  const item = Zotero.Items.getByLibraryAndKey(Zotero.Libraries.userLibraryID, KEY); let w = Zotero.__shotWin;
  if (w && !w.closed) { w.close(); await Zotero.Promise.delay(300);
    // Zotero 11 still counts the note as open for a moment, and fails when it's opened again right then
    for (let i = 0; i < 100 && Zotero.Notes._editorInstances?.some((r) => r.itemID === item.id && r.viewMode === "tab"); i++) await Zotero.Promise.delay(100); }
  const old = new Set(Zotero.getMainWindows());
  await Zotero.getMainWindow().ZoteroPane.openNoteWindow(item.id); let ed = null; w = null;
  const drawn = (x) => [...x.document.querySelectorAll("note-editor")].find((n) => n.item?.id === item.id && n._iframe?.contentDocument?.querySelector(".ProseMirror h1"));
  for (let i = 0; i < 120 && !ed; i++) { await Zotero.Promise.delay(150);
    const all = Zotero.getMainWindows().filter((x) => !old.has(x)); const e = Services.wm.getEnumerator("zotero:note"); while (e.hasMoreElements()) all.push(e.getNext());
    for (const x of all) if ((ed = drawn(x))) { w = x; break; } }
  Zotero.__shotWin = w; Zotero.__shotNote = ed; w.resizeTo(700, 800); await Zotero.Promise.delay(900); return true;"""
CLICK = SV + """
  const f = Zotero.__shotNote._iframe; const d = f.contentDocument; const cw = f.contentWindow; const panes = Zotero.getMainWindows().map((x) => x.ZoteroPane);
  const calls = []; const old = panes.map((zp) => zp.viewPDF);
  for (const zp of panes) zp.viewPDF = (id, loc) => { calls.push([Zotero.Items.get(id).key, loc.position.pageIndex, JSON.stringify(loc.position.rects)]); return Promise.resolve(); };
  const h = [...d.querySelectorAll(".highlight")][INDEX]; const b = h.getClientRects()[0];
  const x = b.left + 30, y = b.top + b.height / 2; // Firefox 153 (Zotero 11) has the second one only
  for (const t of ["mousedown", "mouseup"]) cw.windowUtils.sendMouseEvent ? cw.windowUtils.sendMouseEvent(t, x, y, 0, 1, 0) : cw.synthesizeMouseEvent(t, x, y, { button: 0, clickCount: 1 });
  await Zotero.Promise.delay(900); const pop = d.querySelector(".highlight-popup button"); pop?.click(); await Zotero.Promise.delay(400);
  panes.forEach((zp, i) => { zp.viewPDF = old[i]; }); return { calls, popup: Boolean(pop), text: h.textContent };"""
bad = 0
def check(name, ok, detail=""):
    global bad
    bad += not ok
    print("  ok  " if ok else "  FAIL", name, "" if ok else detail)
t0 = time.time()
with TestZotero() as z:
    print("Zotero", z.eval("return Zotero.version;"), "plugin api", z.call("GET", "/readin/ping")[1]["api"])
    paper = {r["title"]: r for r in z.seed()}["Notes on Reading: How Annotation Shapes Memory"]
    marks = [("Constraints force us to choose.", "有限制，才逼着我们取舍。", "", 0, [72, 500, 300, 512]), ("The most useful notes tend to be short", "最有用的笔记往往简短而具体", "方法部分可以引", 0, [72, 600, 340, 612]), ("Transcription copies the text", "抄录是照着原文抄", "第 2 页的", 1, [72, 640, 280, 652])]
    items, want = [], []
    for text, zh, note, page, rect in marks:
        status, body = z.call("POST", "/readin/annotations/save", {"attachmentKey": paper["pdf"], "annotation": {"type": "highlight", "text": text, "comment": note, "color": "#ffd400", "pageIndex": page, "rects": [rect], "pageLabel": str(page + 1)}})
        assert status == 200, body
        items.append(({"kind": "highlight", "annotation": body["key"], "text": text, "comment": note, "page": str(page + 1)}, zh)); want.append([paper["pdf"], page, json.dumps([rect], separators=(",", ":"))])
    last = {}
    for mode in ("src", "quote", "under", "src"):
        doc = {"title": "ReadIN 笔记", "link": {"href": "https://beta.anqapdf.app/#zotero=" + paper["pdf"], "text": "在 ReadIN 打开这篇"}, "attachmentKey": paper["pdf"],
               "sections": [{"heading": "高亮和想法", "items": [{**it, **({mode: zh} if mode != "src" else {})} for it, zh in items]}]}
        status, now = z.call("POST", "/readin/notes/save", {"parentKey": paper["item"], "doc": doc, **({"noteKey": last["key"], "sig": last["sig"]} if last else {})})
        check(f"{mode}: saved, same note after it was open in the editor", status == 200 and (not last or (now["key"] == last["key"] and "kept" not in now)), now)
        last = now
        for i in range(3):
            z.eval(f"const KEY = {json.dumps(last['key'])};\n{OPEN}")
            r = z.eval(CLICK.replace("INDEX", str(i)))
            check(f"{mode}: click highlight {i + 1} ({r['text']}) -> its spot in the PDF", r["calls"] == [want[i]], r)
    z.eval("Zotero.__shotWin?.close(); return true;")
print(f"{'all passed' if not bad else str(bad) + ' failed'} in {time.time() - t0:.0f} s")
sys.exit(bool(bad))
