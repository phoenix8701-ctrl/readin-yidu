"""Reading time from ReadIN in Zotero (v0.21.0): Zotero's own "Last Read", our column, and Ethereal Style's numbers per page
(about 30 seconds, in a throwaway test Zotero).

Ethereal Style itself isn't installed: a small stand-in keeps numbers the way it does (one record per paper, the whole record written back
from memory every so often by its page timer, "Record reading progress" that can be off). Read from Ethereal Style 2026-12.

    python3 dev/test_reading.py        YIDU_ZOTERO_APP=/path/to/Zotero.app python3 dev/test_reading.py
"""

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from zotero_kit import PORT, TestZotero  # noqa: E402

failures = []


def check(name, ok, detail=""):
    print(("  ok   " if ok else "  FAIL ") + name + ("" if ok else f"  -> {detail}"), flush=True)
    if not ok:
        failures.append(name)


HELPERS = """
  const Y = Zotero.__readinYidu;
  const lib = Zotero.Libraries.userLibraryID;
  const item = (key) => Zotero.Items.getByLibraryAndKey(lib, key);
  const copy = (x) => x === undefined ? undefined : JSON.parse(JSON.stringify(x));
  const S = Zotero.ZoteroStyle?.api.storage;
"""
STYLE = """
  Zotero.ZoteroStyle = { api: { on: true, cache: {}, memory: null, storage: {
    get(paper, key) { return copy(Zotero.ZoteroStyle.api.cache[paper.key]?.[key]); },
    async set(paper, key, value) {
      if (key === 'readingTime' && !Zotero.ZoteroStyle.api.on) return;
      await Zotero.Promise.delay(5); (Zotero.ZoteroStyle.api.cache[paper.key] ??= {})[key] = copy(value);
    } },
    // its page timer: keeps the last paper's record in memory and writes all of it back
    async read(paper, page, seconds, pages) {
      const api = Zotero.ZoteroStyle.api;
      if (api.memory?.key !== paper.key) api.memory = { key: paper.key, record: api.storage.get(paper, 'readingTime') ?? { page: 0, data: {} } };
      const r = api.memory.record; r.page = pages; r.data[page - 1] = (r.data[page - 1] ?? 0) + seconds;
      await api.storage.set(paper, 'readingTime', r);
    } } };
  return true;
"""


def main():
    started = time.time()
    with TestZotero(port=PORT + 78) as z:
        run = lambda js: z.eval(HELPERS + js)
        major = int(z.ping["zotero"].split(".")[0])
        print(f"test Zotero {z.ping['zotero']}, plugin {z.ping['version']}")
        rows = z.seed()
        paper = next(r for r in rows if r["title"].startswith("A Twenty-Page"))
        other = next(r for r in rows if r["title"].startswith("Notes on Reading"))
        loose = next(r for r in rows if r["title"] == "standalone")
        now = int(time.time() * 1000)

        def send(*papers):
            return z.call("POST", "/readin/reading", {"papers": list(papers)})

        def one(key, seconds, pages=None, last=now, count=20):
            return {"key": key, "seconds": seconds, "last": last, **({"pages": pages, "pageCount": count} if pages else {})}

        column = lambda: run("return Zotero.ItemTreeManager.getCustomColumns().filter((c) => /readinTime/.test(c.dataKey)).map((c) => c.label);")
        cell = lambda key: run(f"""const c = Zotero.ItemTreeManager.getCustomColumns().find((c) => /readinTime/.test(c.dataKey)); const d = c.dataProvider(item('{key}'), c.dataKey);
          return [d, c.renderCell(0, d, {{ className: 'x' }}, false, Zotero.getMainWindow().document).textContent];""")
        style = lambda key, name="readingTime": run(f"return S.get(item('{key}'), '{name}') ?? null;")

        print("nothing sent yet")
        check("ping: reading time is taken, no Ethereal Style", z.ping.get("reading") is True and z.ping.get("style") is False and z.ping["api"] == 17, z.ping)
        check("no column of ours yet", column() == [], column())

        print("our column and Zotero's own Last Read")
        before = run(f"return [item('{paper['pdf']}').dateModified, item('{paper['item']}').dateModified, item('{paper['item']}').getField('extra')];")
        status, got = send(one(paper["pdf"], 3 * 3600 + 5 * 60 + 9, {"1": 60, "3": 600}), one(other["item"], 45), one(loose["pdf"], 9 * 60), one("ZZZZZZZZ", 60))
        check("three papers taken, the one not in this Zotero named", status == 200 and got == {"saved": 3, "style": False, "missing": ["ZZZZZZZZ"]}, (status, got))
        check("the column is there now", len(column()) == 1, column())
        words = run("return [Y.reading.time(3 * 3600 + 5 * 60), Y.reading.time(45), Y.reading.time(9 * 60), Y.reading.time(7200)];")
        check("the paper: 3 h 5 min; under a minute; a PDF without a paper: 9 min", [cell(paper["item"])[1], cell(other["item"])[1], cell(loose["pdf"])[1]] == words[:3], (cell(paper["item"]), cell(other["item"]), cell(loose["pdf"]), words))
        check("... sorted as numbers (9 min before 3 h)", cell(other["item"])[0] < cell(loose["pdf"])[0] < cell(paper["item"])[0], "")
        check("a paper not read in ReadIN: empty", cell(rows[1]["item"]) == ["", ""], cell(rows[1]["item"]))
        if major >= 10:
            check("Zotero's Last Read is that time", run(f"return item('{paper['pdf']}').attachmentLastRead;") == now // 1000, run(f"return item('{paper['pdf']}').attachmentLastRead;"))
        send(one(paper["pdf"], 100, last=now - 86400_000))
        check("an older total and an older time change nothing", cell(paper["item"])[1] == words[0] and (major < 10 or run(f"return item('{paper['pdf']}').attachmentLastRead;") == now // 1000), cell(paper["item"]))
        after = run(f"return [item('{paper['pdf']}').dateModified, item('{paper['item']}').dateModified, item('{paper['item']}').getField('extra')];")
        check("Date Modified and Extra are as they were", after == before, (before, after))
        sums = run(f"""const a = await Zotero.Attachments.importFromFile({{ file: await item('{paper['pdf']}').getFilePathAsync(), parentItemID: item('{paper['item']}').id }}); return a.key;""")
        send(one(sums, 55 * 60))
        check("a second PDF of the same paper: added up", cell(paper["item"])[1] == run("return Y.reading.time(4 * 3600);"), cell(paper["item"]))
        kept = run("Y.reading.data = null; await Y.reading.load(); return Object.keys(Y.reading.data).length;")
        check("kept in its own file: read back after a restart", kept == 3, kept)
        check("other web pages get nothing", z.call("POST", "/readin/reading", {"papers": []}, origin="https://example.com")[0] == 403, "")
        check("no list: 400", z.call("POST", "/readin/reading", {})[0] == 400, "")

        print("Ethereal Style")
        z.eval(HELPERS + STYLE)
        key, pdf = paper["item"], paper["pdf"]
        check("ping says it is there", z.call("GET", "/readin/ping")[1]["style"] is True, "")
        run(f"await Zotero.ZoteroStyle.api.read(item('{key}'), 1, 20, 20); return 1;")
        got = send(one(pdf, 11200, {"1": 60, "3": 600, "21": 50}))[1]
        check("ReadIN's pages are added to its own (pages from 0; no page 21 in a paper of 20)", got["style"] is True and style(key) == {"page": 20, "data": {"0": 80, "2": 600}}, (got, style(key)))
        send(one(pdf, 11200, {"1": 60, "3": 600}))
        check("sent again: not added twice", style(key)["data"] == {"0": 80, "2": 600}, style(key))
        send(one(pdf, 11300, {"1": 60, "3": 640, "4": 60}))
        check("read on: only what is new", style(key)["data"] == {"0": 80, "2": 640, "3": 60}, style(key))
        run(f"await Zotero.ZoteroStyle.api.read(item('{key}'), 1, 20, 20); return 1;")
        check("(read in Zotero again: it writes back its old numbers, ours are gone)", style(key)["data"] == {"0": 40}, style(key))
        send(one(pdf, 11300, {"1": 60, "3": 640, "4": 60}))
        got = style(key)["data"]
        check("ours are back; page 1 (read on both sides) never counts more than was read", got["2"] == 640 and got["3"] == 60 and 80 <= got["0"] <= 100, got)
        run(f"Zotero.ZoteroStyle.api.memory = null; await Zotero.ZoteroStyle.api.read(item('{key}'), 5, 20, 20); await Zotero.ZoteroStyle.api.storage.set(item('{key}'), 'readingTime', {{ page: 20, data: {{ 4: 20 }} }}); await Y.reading.healAll(); return 1;")
        got2 = style(key)["data"]
        check("lost while ReadIN was closed: put back when Zotero starts", got2.get("2") == 640 and got2.get("3") == 60 and got2.get("4") == 20, got2)
        run(f"await Y.reading.healAll(); await Y.reading.healAll(); return 1;")
        check("looking again adds nothing", style(key)["data"] == got2, style(key))
        run(f"await S.set(item('{key}'), 'readingTime', {{ page: 20, data: {{}} }}); await Y.reading.healAll(); return 1;")
        check("you cleared this paper in Ethereal Style: it stays cleared", style(key)["data"] == {}, style(key))
        send(one(pdf, 11400, {"1": 60, "3": 700, "4": 60}))
        check("... and only what is read from now on is added", style(key)["data"] == {"2": 60}, style(key))
        data = run(f"const k = item('{key}').key; const d = copy(Y.reading.data); Y.reading.data = {{}}; return d;")
        send(one(pdf, 11400, {"1": 60, "3": 700, "4": 60}))
        check("another computer with the same synced note: not added again", style(key)["data"] == {"2": 60}, style(key))
        run("Zotero.ZoteroStyle.api.on = false; return 1;")
        got = send(one(other["pdf"], 600, {"2": 300}, count=2))[1]
        check("its recording is off: it takes nothing, we don't count it as written", got["style"] is False and style(other["item"]) is None and style(other["item"], "readinTime") is None, (got, style(other["item"])))
        run("Zotero.ZoteroStyle.api.on = true; return 1;")
        both = [send(one(other["pdf"], 600, {"2": 300}, count=2)), send(one(other["pdf"], 600, {"2": 300}, count=2))]
        check("on again: added, once", style(other["item"]) == {"page": 2, "data": {"1": 300}}, (both, style(other["item"])))
        got = run(f"""await Promise.all([1, 2, 3].map((n) => Y.reading.save({{ papers: [{{ key: '{other['pdf']}', seconds: 600 + n, last: 0, pageCount: 2, pages: {{ 1: 100 }} }}] }})));
          return S.get(item('{other['item']}'), 'readingTime').data;""")
        check("three at the same moment: added once", got == {"0": 100, "1": 300}, got)
        got = send(one(loose["pdf"], 700, {"1": 700}))[1]
        check("a PDF without a paper: Ethereal Style has no row for it, left out", got["style"] is False, got)
        run("Zotero.ZoteroStyle.api.storage.set = async () => { throw new Error('broken'); }; return 1;")
        status, got = send(one(pdf, 12000, {"5": 500}))
        check("Ethereal Style broken: the rest is still written", status == 200 and got["saved"] == 1 and got["style"] is False and cell(key)[1] != "", (status, got))

        print("plugin turned off")
        run("Y.reading.stop(); return 1;")
        check("the column goes with it", column() == [], column())
    print(f"\n{'all passed' if not failures else str(len(failures)) + ' FAILED'} in {time.time() - started:.0f} s")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
