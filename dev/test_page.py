"""ReadIN starts where the PDF is open in Zotero (v0.20.0), and "Open in ReadIN" on a tab, in a throwaway test Zotero (about 40 seconds).

Clicked while the PDF is open in Zotero (the button in its toolbar, a right-click on its tab or on the paper): /readin/item says which page.
Not open: no page, also when Zotero remembers one from long ago (often the last page of the references). ReadIN decides whether to
follow: only for a paper it hasn't read yet. No real browser opens: launching is faked.

    python3 dev/test_page.py        YIDU_ZOTERO_APP=/path/to/Zotero.app python3 dev/test_page.py
"""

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
  const until = async (f, n = 100) => { for (let i = 0; i < n; i++) { try { const v = await f(); if (v) return v; } catch (e) {} await Zotero.Promise.delay(200); } return null; };
  const Y = Zotero.__readinYidu;
  const lib = Zotero.Libraries.userLibraryID;
  const item = (key) => Zotero.Items.getByLibraryAndKey(lib, key);
  const win = Zotero.getMainWindow();
  const live = (r) => r?._internalReader?._state?.primaryViewStats?.pageIndex;
  const opened = () => { const got = Zotero.__opened; Zotero.__opened = []; return got; };
  const go = async (r, page) => { await until(() => Number.isInteger(live(r))); await r.navigate({ pageIndex: page - 1 }); await until(() => live(r) === page - 1); await Zotero.Promise.delay(300); return live(r) + 1; };
  // Right-click a tab: the menu Zotero itself builds. A test Zotero has no screen, so say "showing" ourselves if it didn't open
  const tabMenu = async (id) => {
    const popup = win.Zotero_Tabs._openMenu(10, 10, id);
    await Zotero.Promise.delay(300);
    let line = [...popup.querySelectorAll('menuitem')].filter((m) => /ReadIN/.test(m.getAttribute('label')));
    if (!line.length) { popup.dispatchEvent(new win.Event('popupshowing')); await Zotero.Promise.delay(300); line = [...popup.querySelectorAll('menuitem')].filter((m) => /ReadIN/.test(m.getAttribute('label'))); }
    return { popup, line: line.filter((m) => !m.hidden) };
  };
  const shut = (popup) => { popup.hidePopup?.(); popup.remove(); };
  const paperMenu = async (key) => {
    await win.ZoteroPane.selectItem(item(key).id);
    await win.ZoteroPane.buildItemContextMenu();
    const popup = win.document.getElementById('zotero-itemmenu');
    popup.dispatchEvent(new win.Event('popupshowing'));
    await Zotero.Promise.delay(300);
    const line = [...popup.querySelectorAll('menuitem')].find((m) => !m.hidden && /ReadIN/.test(m.getAttribute('label')));
    line.doCommand();
    await Zotero.Promise.delay(200);
  };
"""


def main():
    started = time.time()
    with TestZotero(port=PORT + 74) as z:
        run = lambda js: z.eval(HELPERS + js)
        major = int(z.ping["zotero"].split(".")[0])
        print(f"test Zotero {z.ping['zotero']}, plugin {z.ping['version']}")
        rows = z.seed()
        paper = next(r for r in rows if r["title"].startswith("A Twenty-Page"))
        other = next(r for r in rows if r["title"].startswith("Notes on Reading"))
        pdf = paper["pdf"]
        page = lambda key=pdf: (z.call("GET", "/readin/item?key=" + key)[1] or {}).get("page")
        run("Zotero.__opened = []; Y.launchApp = async () => ''; Y.launch = async (url) => { Zotero.__opened.push(url); return 'test'; }; return 1;")

        print("not open in Zotero")
        run(f"await item('{pdf}').setAttachmentLastPageIndex(18); await paperMenu('{paper['item']}'); return 1;")
        got = run("return opened();")
        check("right-click the paper: ReadIN opens it, by the same address as always", len(got) == 1 and got[0].endswith("/#zotero=" + pdf), got)
        check("Zotero remembers page 19 from long ago: not passed on", page() is None, page())
        run(f"await item('{pdf}').setAttachmentLastPageIndex(0); return 1;")

        print("open in a tab")
        got = run(f"""await Zotero.Reader.open(item('{pdf}').id); const r = await until(() => Zotero.Reader._readers.find((x) => x.itemID === item('{pdf}').id));
          await until(() => r._iframeWindow.document.querySelector('.readin-yidu-open')); return [r.tabID ? 'tab' : 'window', await go(r, 1)];""")
        check("the PDF is open at page 1", got == ["tab", 1], got)
        click = f"const r = Zotero.Reader._readers.find((x) => x.itemID === item('{pdf}').id && x.tabID); "
        press = "r._iframeWindow.document.querySelector('.readin-yidu-open').click(); await Zotero.Promise.delay(200); "
        run(click + press + "return 1;")
        check("the toolbar button at page 1: no page to say", page() is None, page())
        got = run(click + "const at = await go(r, 5); " + press + "return [at, opened().pop()];")
        check("turned to page 5, the toolbar button: ReadIN is told page 5, the address stays as it was",
              got[0] == 5 and got[1].endswith("/#zotero=" + pdf) and page() == 5, (got, page()))
        check("asked again (ReadIN tries again when the first time fails): still page 5", page() == 5, page())
        check("asked about the paper itself, not the PDF: page 5 too", page(paper["item"]) == 5, page(paper["item"]))
        check("asked about another paper: no page", page(other["pdf"]) is None, page(other["pdf"]))
        run(click + "await go(r, 7); return 1;")
        run(f"await paperMenu('{paper['item']}'); return 1;")
        check("right-click the paper while its PDF is open at page 7", page() == 7, page())
        run(f"await paperMenu('{other['item']}'); return 1;")
        check("another paper opened after that: page 7 is forgotten", page() is None and page(other["pdf"]) is None, (page(), page(other["pdf"])))

        print("right-click a tab")
        if major < 8:
            print("       (Zotero 7 has no door for plugins in that menu)")
        else:
            got = run(click + """await go(r, 9); opened(); const { popup, line } = await tabMenu(r.tabID); const label = line.map((m) => m.getAttribute('label'));
              line[0]?.doCommand(); await Zotero.Promise.delay(200); shut(popup); return [label, opened()];""")
            check("one Open in ReadIN, and it opens that paper", got[0] == [run("return Y.t('open');")] and len(got[1]) == 1 and got[1][0].endswith("/#zotero=" + pdf), got)
            check("... at page 9", page() == 9, page())
            got = run("const T = win.Zotero_Tabs; const { popup, line } = await tabMenu(T._tabs.find((t) => /library/.test(t.type) || t.id === 'zotero-pane').id); shut(popup); return line.length;")
            check("the library's own tab: not there", got == 0, got)
            got = run(f"""const T = win.Zotero_Tabs; const {{ id }} = T.add({{ type: 'reader-unloaded', title: 'later', data: {{ itemID: item('{other['pdf']}').id }}, select: false }});
              await item('{other['pdf']}').setAttachmentLastPageIndex(1); const {{ popup, line }} = await tabMenu(id); line[0]?.doCommand(); await Zotero.Promise.delay(200); shut(popup); T.close(id); return line.length;""")
            check("a tab from last time that Zotero hasn't loaded yet: there, with the page it will open at", got == 1 and page(other["pdf"]) == 2, (got, page(other["pdf"])))
            got = run(f"""const note = new Zotero.Item('note'); note.libraryID = lib; note.setNote('<p>hello</p>'); await note.saveTx(); const T = win.Zotero_Tabs;
              const {{ id }} = T.add({{ type: 'note-unloaded', title: 'note', data: {{ itemID: note.id }}, select: false }});
              const {{ popup, line }} = await tabMenu(id); shut(popup); T.close(id); return line.length;""")
            check("a note's tab: not there", got == 0, got)

        print("the same PDF open twice")
        # Zotero 11 goes to the tab when asked for a window of its own, so there it is a second tab
        how = "allowDuplicate: true" + ("" if major >= 11 else ", openInWindow: true")
        got = run(f"""await Zotero.Reader.open(item('{pdf}').id, null, {{ {how} }});
          const r = await until(() => Zotero.Reader._readers.filter((x) => x.itemID === item('{pdf}').id).find((x, i, all) => all.length > 1 && i === all.length - 1), 40);
          await until(() => r._iframeWindow.document.querySelector('.readin-yidu-open')); const at = await go(r, 14); {press} return at;""")
        check("the button in the second one says its own page", got == 14 and page() == 14, (got, page()))
        run(click + "await go(r, 3); " + press + "return 1;")
        check("the button in the first tab says the first tab's page", page() == 3, page())
        if major >= 8:
            run("Y.asked = null; " + click + "const { popup, line } = await tabMenu(r.tabID); line[0]?.doCommand(); await Zotero.Promise.delay(200); shut(popup); return 1;")
            check("right-click on that tab: its page too", page() == 3, page())

        print("afterwards")
        run("Y.asked.at -= 11 * 60 * 1000; return 1;")
        check("more than 10 minutes later: no page", page() is None, page())
        got = run("""const link = await Zotero.Attachments.linkFromURL({ url: 'https://example.com/x.pdf', title: 'only a link', contentType: 'application/pdf', parentItemID: item('%s').id });
          return [Y.openPage(link), Y.openPage(null)];""" % other["item"])
        check("a PDF that is only a web link: no page, no error", got == [0, 0], got)
        if major >= 8:
            got = run(click + "Y.ui.stop(); const { popup, line } = await tabMenu(r.tabID); shut(popup); Y.ui.start(); const again = await tabMenu(r.tabID); shut(again.popup); return [line.length, again.line.length];")
            check("plugin turned off: gone from the tab's menu; on again: one", got == [0, 1], got)
    print(f"\n{'all passed' if not failures else str(len(failures)) + ' failed'} in {time.time() - started:.0f} s")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
