"""Zotero 11's several main windows and library tabs, in a throwaway test Zotero (about 1 minute).

Until Zotero 10 there was one main window with one library view that was always there. Now there can be several, and a window can have
none (only PDFs). Checks: "save to the collection selected in Zotero" follows the window in use; the right-click menu and the toolbar
button are in every window, and stay (once) when a PDF is dragged to another window; with every library tab closed, saving, showing a
paper and opening a PDF still work.

    YIDU_ZOTERO_APP=/path/to/Zotero.app python3 dev/test_windows.py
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
  const until = async (f, n = 120) => { for (let i = 0; i < n; i++) { try { const v = await f(); if (v) return v; } catch (e) {} await Zotero.Promise.delay(250); } return null; };
  const lib = Zotero.Libraries.userLibraryID;
  const item = (key) => Zotero.Items.getByLibraryAndKey(lib, key);
  const buttons = (r) => r._iframeWindow?.document?.querySelectorAll('.toolbar .readin-yidu-open').length ?? null;
  const drawn = (r) => r?._iframeWindow?.document?.querySelector('.toolbar .custom-sections');
  const wins = Zotero.getMainWindows();
"""


def main():
    started = time.time()
    with TestZotero(port=PORT + 72) as z:
        run = lambda js: z.eval(HELPERS + js)
        print(f"test Zotero {z.ping['zotero']}, plugin {z.ping['version']}")
        if int(z.ping["zotero"].split(".")[0]) < 11:
            print("needs Zotero 11 or later")
            return 0
        papers = z.seed()
        first, second = papers[0], papers[2]  # in 论文 and in 方法

        print("two windows, each on its own collection")
        got = run(f"""
          const col = (key) => Zotero.Collections.getByLibraryAndKey(lib, key).id;
          await wins[0].ZoteroPane.collectionsView.selectCollection(col("{first['collection']}"));
          const w = Zotero.openMainWindow();
          await until(() => w.ZoteroPane?.libraryView?.loaded && w.ZoteroPane.itemsView?.tree);
          await w.ZoteroPane.collectionsView.selectCollection(col("{second['collection']}"));
          return Zotero.getMainWindows().map((x) => x.ZoteroPane.getSelectedCollection().name).sort();""")
        check("both open, one on 方法 and one on 论文", got == sorted(["方法", "论文"]), got)
        for n, name in ((0, "论文"), (1, "方法")):
            front = run(f"""const w = wins.find((x) => x.ZoteroPane.getSelectedCollection().name === "{name}"); w.focus();
              await until(() => Zotero.getActiveZoteroPane() === w.ZoteroPane, 12); return Zotero.getActiveZoteroPane().getSelectedCollection().name;""")
            status, body = z.call("POST", "/readin/add", {"doi": f"10.5555/win.{n}", "csl": {"title": f"Added from window {n}"}, "selected": True})
            check(f"window on {name} used last ({front}): the paper goes into {front}", status == 200 and body.get("collectionName") == front, (status, body))
            if front != name:
                print(f"       (this Mac kept the other window in front, without a screen: checked with {front})")
        menus = run(f"""
          const out = [];
          for (const [w, key] of [[wins[0], "{first['item']}"], [wins[1], "{first['item']}"]]) {{
            await w.ZoteroPane.selectItem(item(key).id);
            await w.ZoteroPane.buildItemContextMenu();
            const popup = w.document.getElementById('zotero-itemmenu');
            popup.dispatchEvent(new w.Event('popupshowing'));
            await Zotero.Promise.delay(400);
            out.push([...popup.querySelectorAll('menuitem.zotero-custom-menu-item')].filter((m) => !m.hidden && /ReadIN/.test(m.getAttribute('label'))).length);
          }}
          return out;""")
        check("right-click a paper: one Open in ReadIN in each window", menus == [1, 1], menus)

        print("a PDF dragged to another window")
        got = run(f"""
          const Y = Zotero.__readinYidu;
          const r = await Zotero.Reader.open(item("{first['pdf']}").id, null, {{ window: wins[0] }}) || await until(() => Zotero.Reader._readers[0]);
          await until(() => drawn(r) && buttons(r));
          const before = [r._window === wins[0], buttons(r)];
          await wins[0].Zotero_Tabs.moveToWindow(r.tabID, wins[1]);
          await Zotero.Promise.delay(1500);
          const all = Zotero.Reader._readers.filter((x) => !x._isTabClosed);
          const now = all[0];
          const real = Y.openInReadIN; let clicked = null; Y.openInReadIN = (key) => {{ clicked = key; return Promise.resolve("test"); }};
          try {{ now._iframeWindow.document.querySelector('.readin-yidu-open').click(); await Zotero.Promise.delay(200); }} finally {{ Y.openInReadIN = real; }}
          return {{ before, count: all.length, moved: now._window === wins[1], buttons: buttons(now), clicked }};""")
        check("still one button, and it opens that paper", got == {"before": [True, 1], "count": 1, "moved": True, "buttons": 1, "clicked": first["pdf"]}, got)
        got = run(f"""
          const r = await Zotero.Reader.open(item("{second['pdf']}").id, null, {{ openInWindow: true }});
          await until(() => drawn(r) && buttons(r));
          return {{ windows: Zotero.getMainWindows().length, library: Boolean(r._window.ZoteroPane.libraryView), buttons: buttons(r) }};""")
        check("a PDF in a window of its own (no library there): one button", got == {"windows": 3, "library": False, "buttons": 1}, got)

        print("no library tab left in any window")
        got = run("""
          for (const w of wins) for (const id of [...w.Zotero_Tabs._tabs].filter((t) => w.Zotero_Tabs.isLibraryTab(t.id)).map((t) => t.id)) {
            if (w.Zotero_Tabs._tabs.length > 1) w.Zotero_Tabs.close(id); else w.close();
          }
          await until(() => Zotero.getMainWindows().every((w) => !w.ZoteroPane?.libraryView));
          return Zotero.getMainWindows().map((w) => [Boolean(w.ZoteroPane.libraryView), w.Zotero_Tabs._tabs.length]);""")
        check("only PDFs are open", got and all(not lib for lib, _ in got), got)
        status, body = z.call("GET", "/readin/items")
        check("the list of papers", status == 200 and len(body["items"]) >= 5, (status, str(body)[:200]))
        status, body = z.call("POST", "/readin/add", {"doi": "10.5555/win.none", "csl": {"title": "Added with no library open"}, "selected": True})
        check("saving a paper: into My Library", status == 200 and body.get("exists") is False and body.get("collection") is False, (status, body))
        status, body = z.call("POST", "/readin/open", {"key": first["pdf"]})
        check("opening a PDF in Zotero's reader", status == 200, (status, body))
        status, body = z.call("POST", "/readin/open", {"key": second["item"]})
        got = run("await until(() => Zotero.getActiveZoteroPane()?.libraryView?.loaded && Zotero.getActiveZoteroPane().getSelectedItems().length, 40); return Zotero.getActiveZoteroPane()?.getSelectedItems?.().map((i) => i.key);")
        check("showing a paper in Zotero: a library tab opens with it selected", status == 200 and got == [second["item"]], (status, body, got))
    print(f"\n{'all passed' if not failures else str(len(failures)) + ' failed'} in {time.time() - started:.0f} s")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
