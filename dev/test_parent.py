"""An item for a loose PDF (v0.23.0, ReadIN requirement 1440), and notes that don't repeat Translate for Zotero's translation.
A throwaway Zotero on a port of its own; about 15 seconds.

    python3 dev/test_parent.py        YIDU_ZOTERO_APP=/path/to/Zotero.app python3 dev/test_parent.py
"""

import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from zotero_kit import PORT, TEST_PDFS, TestZotero  # noqa: E402

failures = []


def check(name, ok, detail=""):
    print(("  ok   " if ok else "  FAIL ") + name + ("" if ok else f"  -> {detail}"))
    if not ok:
        failures.append(name)


started = time.time()
LIB = "Zotero.Libraries.userLibraryID"
with TestZotero(port=PORT + 60) as z:
    print(f"test Zotero {z.ping['zotero']}, plugin {z.ping['version']}")
    seeded = {row["title"]: row for row in z.seed()}
    loose = seeded["standalone"]["pdf"]
    paper = seeded["Notes on Reading: How Annotation Shapes Memory"]

    def look(key):
        """What Zotero itself says about an item, a PDF or a note"""
        return z.eval(f"""
          const i = Zotero.Items.getByLibraryAndKey({LIB}, "{key}");
          if (!i) return null;
          const at = (ids) => ids.map((id) => Zotero.Items.get(id).key);
          return {{
            type: Zotero.ItemTypes.getName(i.itemTypeID), title: i.getField("title"), deleted: i.deleted, parent: i.parentItem ? i.parentItem.key : null,
            collections: i.getCollections().map((id) => Zotero.Collections.get(id).name).sort(), tags: i.getTags().map((t) => t.tag),
            file: i.isAttachment() ? i.attachmentFilename : null, marks: i.isAttachment() ? i.getAnnotations().map((a) => a.key) : null,
            creators: i.isRegularItem() ? i.getCreators().map((c) => [c.firstName, c.lastName]) : null, date: i.isRegularItem() ? i.getField("date") : null,
            doi: i.isRegularItem() ? i.getField("DOI") : null, atts: i.isRegularItem() ? at(i.getAttachments()) : null, notes: i.isRegularItem() ? at(i.getNotes()) : null,
          }};""")

    def count():
        return z.eval(f"return Zotero.Items.getAll({LIB}, false, false).then((all) => all.length)")

    print("an item for a loose PDF")
    # The PDF as people have it: in a collection, with a tag and a highlight
    z.eval(f"""const a = Zotero.Items.getByLibraryAndKey({LIB}, "{loose}"); const c = Zotero.Collections.getByLibrary({LIB}, true).find((x) => x.name === "方法");
      a.setCollections([c.id]); a.addTag("to read"); a.setField("title", "带目录测试.pdf"); await a.saveTx(); return true;""")
    status, body = z.call("POST", "/readin/annotations/save", {"attachmentKey": loose, "annotation": {"type": "highlight", "text": "one line", "color": "#ffd400", "pageIndex": 0, "rects": [[60, 700, 200, 712]]}})
    mark = body.get("key")
    before = look(loose)
    status, body = z.call("POST", "/readin/notes/save", {"parentKey": loose, "html": "<p>x</p>"})
    check("(a note under a loose PDF: still refused)", status == 400, (status, body))
    n = count()
    status, body = z.call("POST", "/readin/parent", {"pdf": loose})
    made = body.get("item", {}).get("key", "")
    got, att = look(made), look(loose)
    check("made, with the PDF under it", status == 200 and body.get("existed") is False and got and got["atts"] == [loose] and att["parent"] == made and count() == n + 1, (status, body, got, att))
    check("nothing known: a Document named after the file, without .pdf", got["type"] == "document" and got["title"] == "带目录测试" and got["creators"] == [], got)
    check("its collection moved up to the item", got["collections"] == ["方法"] and att["collections"] == [], (got, att))
    check("the PDF keeps its title, file name, tag and highlight", {k: att[k] for k in ("title", "file", "tags", "marks")} == {k: before[k] for k in ("title", "file", "tags", "marks")} and att["marks"] == [mark], att)
    check("the answer reads like /readin/items", [p["key"] for p in body["item"]["pdfs"]] == [loose] and body["item"]["title"] == "带目录测试", body)
    status, again = z.call("POST", "/readin/parent", {"pdf": loose})
    check("asked again: the same item, nothing new", status == 200 and again.get("existed") is True and again["item"]["key"] == made and count() == n + 1, (status, again))
    status, listed = z.call("GET", "/readin/items")
    check("ReadIN's list has it once", [i["key"] for i in listed["items"] if any(p["key"] == loose for p in i["pdfs"])] == [made], [i["key"] for i in listed["items"]])
    status, note = z.call("POST", "/readin/notes/save", {"parentKey": made, "html": "<h1>ReadIN 笔记</h1>"})
    check("now a note can go under it", status == 200 and look(made)["notes"] == [note["key"]], (status, note))

    print("taking it back")
    status, body = z.call("POST", "/readin/parent/undo", {"pdf": loose, "item": paper["item"], "notes": [note["key"]]})
    check("another item's key: nothing happens", status == 200 and body == {"undone": False} and look(loose)["parent"] == made, (status, body))
    status, body = z.call("POST", "/readin/parent/undo", {"pdf": loose, "item": made, "notes": []})
    check("a note ReadIN didn't write is under it: nothing happens", body == {"undone": False} and look(loose)["parent"] == made and not look(made)["deleted"], (status, body))
    status, body = z.call("POST", "/readin/parent/undo", {"pdf": loose, "item": made, "notes": [note["key"]]})
    got, att = look(made), look(loose)
    check("undone: the PDF stands alone again, in its collection, as it was", status == 200 and body == {"undone": True} and att == before, (status, body, att, before))
    check("the item is in Zotero's trash with the note, not erased", got and got["deleted"] is True and look(note["key"])["parent"] == made, got)
    status, body = z.call("POST", "/readin/parent/undo", {"pdf": loose, "item": made, "notes": [note["key"]]})
    check("twice: nothing more", status == 200 and body == {"undone": False} and look(loose) == before, (status, body))

    print("with what ReadIN knows about the paper")
    csl = {"type": "article-journal", "title": "Reading on Paper", "author": [{"family": "Okada", "given": "Mei"}, {"literal": "読書研究会"}], "issued": {"date-parts": [[2024, 3]]},
           "container-title": "Journal of Reading", "DOI": "10.5555/paper.1"}
    status, body = z.call("POST", "/readin/parent", {"pdf": loose, "csl": csl})
    key = body.get("item", {}).get("key", "")
    got = look(key)
    check("a journal article with title, authors, date and DOI", status == 200 and got["type"] == "journalArticle" and got["title"] == "Reading on Paper" and got["creators"] == [["Mei", "Okada"], ["", "読書研究会"]]
          and "2024" in got["date"] and got["doi"] == "10.5555/paper.1" and got["atts"] == [loose], got)
    z.eval(f"""const p = Zotero.Items.getByLibraryAndKey({LIB}, "{key}"); await Zotero.Attachments.importFromFile({{ file: {json.dumps(str(TEST_PDFS / "中文测试-城市绿地.pdf"))}, parentItemID: p.id }}); return true;""")
    status, body = z.call("POST", "/readin/parent/undo", {"pdf": loose, "item": key})
    check("someone put another PDF under it: not taken back", body == {"undone": False} and look(loose)["parent"] == key, body)
    status, body = z.call("POST", "/readin/parent", {"pdf": paper["item"]})
    check("an item isn't a PDF: refused", status == 400, (status, body))
    status, body = z.call("POST", "/readin/parent", {"pdf": "ZZZZZZZZ"})
    check("unknown key: 404", status == 404, (status, body))
    status, body = z.call("POST", "/readin/parent", {"pdf": paper["pdf"]}, origin="https://evil.example.org")
    check("another website: refused", status == 403, (status, body))
    two = z.eval(f"""const f = await Zotero.Attachments.importFromFile({{ file: {json.dumps(str(TEST_PDFS / "中文测试-城市绿地.pdf"))}, libraryID: {LIB} }});
      const B = Zotero.__readinYidu.bridge; const make = () => B.oneAtATime(() => B.makeParent({{ pdf: f.key }}));
      const [a, b] = await Promise.all([make(), make()]); return [a.item.key === b.item.key, a.existed, b.existed];""")
    check("two tabs at the same moment: one item", two == [True, False, True], two)

    print("Translate for Zotero's translation in a comment")
    check("ping says its sign", z.ping.get("trMark") == "🔤", z.ping)
    words = lambda text: z.eval(f"return Zotero.__readinYidu.bridge.ownWords({json.dumps(text, ensure_ascii=False)})")
    # "\n🔤…🔤\n" after what was there: src/modules/services/index.ts of zotero-pdf-translate 2.5
    for text, own in [("\n🔤译文🔤\n", ""), ("my thought\n🔤译文\n第二行🔤\n", "my thought"), ("🔤译文🔤 typed right behind", "typed right behind"), ("before\n🔤译文🔤\nafter", "before\nafter"),
                      ("no translation", "no translation"), ("only one 🔤 sign", "only one 🔤 sign"), ("", ""), ("<b>bold</b> thought\n🔤译文🔤", "<b>bold</b> thought")]:
        check(f"own words of {text!r}", words(text) == own, words(text))

    def note_lines(**extra):
        doc = {"title": "ReadIN 笔记", "attachmentKey": paper["pdf"], "sections": [{"heading": "高亮和想法", "items": [
            {"kind": "highlight", "annotation": live, "text": "Notes on Reading", "page": "1", **extra},
            {"kind": "highlight", "annotation": None, "text": "Only in ReadIN", "comment": "\n🔤插件的译文🔤\n", "page": "2", **extra}]}]}
        status, body = z.call("POST", "/readin/notes/save", {"parentKey": paper["item"], "doc": doc})
        html = z.eval(f"""return Zotero.Items.getByLibraryAndKey({LIB}, "{body['key']}").getNote()""")
        return [re.sub(r"<[^>]+>", "", p.replace("<br>", "|")).strip() for p in re.findall(r"<p>(.*?)</p>", html, re.S)]

    status, body = z.call("POST", "/readin/annotations/save", {"attachmentKey": paper["pdf"], "annotation": {"type": "highlight", "text": "Notes on Reading", "comment": "my thought\n🔤插件的译文🔤\n", "color": "#ffd400", "pageIndex": 0, "rects": [[60, 700, 200, 712]]}})
    live = body["key"]
    both = note_lines(under="读书笔记")
    check("a translation below the quote: the plugin's own is left out, the thought stays", both[0].endswith("|读书笔记|my thought") and both[1].endswith("|读书笔记") and "🔤" not in "".join(both), both)
    quote = note_lines(quote="读书笔记")
    check("the translation as the quote: the same", quote[0].startswith("“读书笔记”") and quote[0].endswith("my thought") and quote[1].startswith("“读书笔记”") and "🔤" not in "".join(quote), quote)
    plain = note_lines()
    check("the paper's words only: the comment as it is, 🔤 included", all("🔤插件的译文🔤" in line for line in plain), plain)
    z.eval("""Zotero.Prefs.set("ZoteroPDFTranslate.splitChar", " - "); return true;""")
    check("another sign in its settings: ping says so", z.call("GET", "/readin/ping")[1].get("trMark") == "-")
    check("...it counts on a line of its own", words("my thought\n-译文-\n") == "my thought", words("my thought\n-译文-\n"))
    check("...but not in the middle of what someone wrote", words("a long-term, well-known one") == "a long-term, well-known one", words("a long-term, well-known one"))
    z.eval("""Zotero.Prefs.set("ZoteroPDFTranslate.splitChar", ""); return true;""")
    check("no sign: nothing is taken for a translation", z.call("GET", "/readin/ping")[1].get("trMark") == "" and words("🔤译文🔤") == "🔤译文🔤")

print(f"\n{'all passed' if not failures else str(len(failures)) + ' failed'} in {time.time() - started:.0f} s")
sys.exit(1 if failures else 0)
