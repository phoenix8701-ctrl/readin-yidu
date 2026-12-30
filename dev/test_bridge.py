"""Tests for the bridge, against a throwaway Zotero (about 30 seconds).

    python3 dev/test_bridge.py
"""

import base64
import hashlib
import json
import os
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


def unb64(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def web_app_id(site):
    """The id Chrome and Edge give an installed web app (checked against a real Chrome 159)"""
    digest = hashlib.sha256(hashlib.sha256((site + "/").encode()).digest()).hexdigest()[:32]
    return "".join(chr(97 + int(c, 16)) for c in digest)


def main():
    started = time.time()
    with TestZotero() as z:
        print(f"test Zotero {z.ping['zotero']}, plugin {z.ping['version']}")
        seeded = {row["title"]: row for row in z.seed()}
        notes = seeded["Notes on Reading: How Annotation Shapes Memory"]
        long_doc = seeded["A Twenty-Page Study of Long Documents"]

        print("who may connect")
        status, body = z.call("GET", "/readin/ping")
        check("ReadIN page gets an answer", status == 200 and body["plugin"] == "readin-yidu" and body["api"] == 19 and body.get("update") is True, body)
        check("answer allows that page (CORS)", z.last_headers.get("Access-Control-Allow-Origin") == "https://beta.anqapdf.app", z.last_headers)
        for origin in ["https://cn-beta.anqapdf.app", "https://readin.cc"]:
            status, _ = z.call("GET", "/readin/ping", origin=origin)
            check(f"{origin} allowed", status == 200, status)
        status, body = z.call("GET", "/readin/items", origin="https://evil.example.org")
        check("other website refused", status == 403 and "Access-Control-Allow-Origin" not in z.last_headers, (status, body))
        status, _ = z.call("GET", "/readin/items", origin="null")
        check("file:// page refused (no test origins set)", status == 403, status)
        status, _ = z.call("GET", "/readin/items", origin=None, headers={"User-Agent": "Mozilla/5.0"})
        check("browser request without Origin refused", status in (403, 0) or status >= 400, status)

        mark = body.get("mark", "") if status == 200 else z.call("GET", "/readin/ping")[1].get("mark", "")
        check("ping carries a random mark, the same one every time (v0.18.1)", re.fullmatch(r"[A-Za-z0-9]{24}", mark) and z.call("GET", "/readin/ping")[1]["mark"] == mark, mark)
        check("the mark is kept in this Zotero's preferences", z.eval('return Zotero.Prefs.get("extensions.readin-yidu.mark", true)') == mark, mark)

        print("which ReadIN to open")
        check("default is the international site", z.ping["site"] == "https://beta.anqapdf.app", z.ping)
        status, body = z.call("POST", "/readin/hello", {}, origin="https://cn-beta.anqapdf.app")
        check("hello from the mainland site switches to it", status == 200 and body["site"] == "https://cn-beta.anqapdf.app", body)
        z.call("POST", "/readin/hello", {})
        status, body = z.call("GET", "/readin/ping")
        check("hello from the international site switches back", body["site"] == "https://beta.anqapdf.app", body)

        print("which browser to open (v0.4.0)")
        url = "https://beta.anqapdf.app/#zotero=ABCD2345"
        check("not known yet", body.get("browser") == "", body)
        status, body = z.call("POST", "/readin/hello", {"browser": "edge", "ready": False})
        check("a browser where ReadIN isn't set up doesn't count", body.get("browser") == "", body)
        status, body = z.call("POST", "/readin/hello", {"browser": "edge", "ready": True})
        check("set up in Edge: remembered", body.get("browser") == "edge", body)
        check("ping says which browser", z.call("GET", "/readin/ping")[1].get("browser") == "edge")
        # Fake the launching: record what would be opened, never open a real browser
        z.eval("""Zotero.__calls = []; Zotero.__saved = { exec: Zotero.Utilities.Internal.exec, launch: Zotero.launchURL, isMac: Zotero.isMac, isWin: Zotero.isWin, program: Zotero.__readinYidu.windowsProgram };
          Zotero.Utilities.Internal.exec = async (cmd, args) => { Zotero.__calls.push(['exec', String(cmd), ...args]); if (args.includes('com.nosuch.browser')) throw new Error('exit status 1'); return true; };
          Zotero.launchURL = (u) => { if (u.startsWith('nosuch-scheme:')) throw new Error('no handler'); Zotero.__calls.push(['launch', u]); };
          return true;""")
        opened = "Zotero.__calls = []; return Zotero.__readinYidu.openInReadIN('ABCD2345').then((how) => [how, Zotero.__calls]);"
        how, calls = z.eval("Zotero.isMac = true; Zotero.isWin = false; " + opened)
        check("Mac: opens Edge by name (open -b), not the default browser", how == "edge" and calls == [["exec", "/usr/bin/open", "-b", "com.microsoft.edgemac", url]], (how, calls))
        how, calls = z.eval("Zotero.__readinYidu.BROWSERS.edge.mac = 'com.nosuch.browser'; " + opened)
        check("Mac: that browser isn't installed -> the default browser", how == "default" and calls[-1] == ["launch", url], (how, calls))
        z.eval("Zotero.__readinYidu.BROWSERS.edge.mac = 'com.microsoft.edgemac'; return true;")
        how, calls = z.eval("Zotero.isMac = false; Zotero.isWin = true; " + opened)
        check("Windows: Edge through microsoft-edge:", how == "edge" and calls == [["launch", "microsoft-edge:" + url]], (how, calls))
        how, calls = z.eval("Zotero.__readinYidu.BROWSERS.edge.scheme = 'nosuch-scheme'; Zotero.__readinYidu.windowsProgram = (exe) => exe === 'msedge.exe' ? 'C:\\\\Edge\\\\msedge.exe' : null; " + opened)
        check("Windows: no microsoft-edge: handler -> msedge.exe from App Paths", how == "edge" and calls == [["exec", "C:\\Edge\\msedge.exe", url]], (how, calls))
        z.eval("Zotero.__readinYidu.BROWSERS.edge.scheme = 'microsoft-edge'; return true;")
        z.call("POST", "/readin/hello", {"browser": "chrome", "ready": True})
        how, calls = z.eval("Zotero.__readinYidu.windowsProgram = (exe) => exe === 'chrome.exe' ? 'C:\\\\Chrome\\\\chrome.exe' : null; " + opened)
        check("Windows: set up in Chrome -> chrome.exe from App Paths", how == "chrome" and calls == [["exec", "C:\\Chrome\\chrome.exe", url]], (how, calls))
        how, calls = z.eval("Zotero.__readinYidu.windowsProgram = () => null; " + opened)
        check("Windows: Chrome not found -> the default browser", how == "default" and calls == [["launch", url]], (how, calls))
        status, body = z.call("POST", "/readin/hello", {"browser": "other", "ready": True})
        how, calls = z.eval(opened)
        check("set up in a browser we can't open by name -> the default browser", body.get("browser") == "default" and how == "default" and calls == [["launch", url]], (body, how, calls))
        print("ReadIN installed as an app (v0.18.0)")
        chrome_data, edge_data = z.tmp / "chrome", z.tmp / "edge"
        site = "https://beta.anqapdf.app"
        app_id = web_app_id(site)
        def install(data, profile, ident, used):
            (data / profile / "Web Applications" / "Manifest Resources" / ident).mkdir(parents=True, exist_ok=True)
            (data / profile / "Preferences").write_text("{}")
            os.utime(data / profile / "Preferences", (used, used))
        folders = json.dumps({"chrome": str(chrome_data), "edge": str(edge_data)})
        real_folders = z.eval("""const Y = Zotero.__readinYidu, out = {};
          for (const [mac, win] of [[true, false], [false, true]]) { Zotero.isMac = mac; Zotero.isWin = win;
            try { out[mac ? 'mac' : 'win'] = [Y.browserData('chrome'), Y.browserData('edge')]; } catch (e) { out[mac ? 'mac' : 'win'] = String(e); } }
          return out;""")
        home = os.path.expanduser("~")
        check("Mac: the browsers' folders", real_folders["mac"] == [f"{home}/Library/Application Support/Google/Chrome", f"{home}/Library/Application Support/Microsoft Edge"], real_folders)
        z.eval(f"""const Y = Zotero.__readinYidu; Zotero.__saved.data = Y.browserData; Zotero.__saved.wait = Y.APP_WAIT; Y.APP_WAIT = 700;
          Y.browserData = (name) => ({folders})[name]; Zotero.isMac = true; Zotero.isWin = false; return true;""")
        check("the app's id is worked out as the browser does", z.eval(f"return Zotero.__readinYidu.appId('{site}');") == app_id, app_id)
        prefs = "[Zotero.__readinYidu.pref('app', ''), Zotero.__readinYidu.pref('appFailed', '0')]"
        plain = [["exec", "/usr/bin/open", "-b", "com.google.Chrome", url]]
        def in_app(profile):
            return [f"--profile-directory={profile}", f"--app-id={app_id}", f"--app-launch-url-for-shortcuts-menu-item={url}"]
        z.call("POST", "/readin/hello", {"browser": "chrome", "ready": True})
        install(chrome_data, "Default", app_id, 1_000_000)
        how, calls = z.eval(opened)
        check("installed, but an older ReadIN doesn't say it runs as the app -> a tab", how == "chrome" and calls == plain, (how, calls))
        z.call("POST", "/readin/hello", {"browser": "chrome", "ready": True, "home": False, "app": True})
        check("a ReadIN address that isn't home doesn't count", z.eval(f"return {prefs};")[0] == "")
        z.call("POST", "/readin/hello", {"browser": "edge", "ready": False, "app": True})
        check("the app in another browser, not set up there, doesn't count", z.eval(f"return {prefs};")[0] == "")
        status, body = z.call("POST", "/readin/hello", {"browser": "chrome", "ready": True, "home": True, "app": True})
        check("hello from the app: remembered", body.get("app") == "chrome" and body.get("appFailed") is False, body)
        how, calls = z.eval(opened)
        check("Mac: opens in the app", how == "app:chrome" and calls == [["exec", "/usr/bin/open", "-n", "-b", "com.google.Chrome", "--args", *in_app("Default")]], (how, calls))
        z.call("GET", f"/readin/item?key=ABCD2345")
        time.sleep(1.1)
        check("ReadIN asked for the paper: nothing else opens", z.eval("return Zotero.__calls;") == calls and z.eval(f"return {prefs};") == ["chrome", "0"], z.eval("return Zotero.__calls;"))
        install(chrome_data, "Profile 3", app_id, 2_000_000)
        install(chrome_data, "Profile 4", "a" * 32, 3_000_000)
        install(chrome_data, "Guest Profile", app_id, 4_000_000)
        how, calls = z.eval(opened)
        check("in several profiles: the one used last that has it", calls[0][-3:] == in_app("Profile 3"), calls)
        z.eval("Zotero.__readinYidu.stopWaiting(); return true;")
        how, calls = z.eval("Zotero.isMac = false; Zotero.isWin = true; Zotero.__readinYidu.windowsProgram = (exe) => exe === 'chrome.exe' ? 'C:\\\\Chrome\\\\chrome.exe' : null; " + opened)
        check("Windows: chrome.exe with the app's id", how == "app:chrome" and calls == [["exec", "C:\\Chrome\\chrome.exe", *in_app("Profile 3")]], (how, calls))
        z.eval("Zotero.__readinYidu.stopWaiting(); return true;")
        how, calls = z.eval("Zotero.__readinYidu.windowsProgram = () => null; " + opened)
        check("Windows: Chrome not found -> the default browser", how == "default" and calls == [["launch", url]], (how, calls))
        z.call("POST", "/readin/hello", {"browser": "edge", "ready": True, "home": True, "app": True})
        how, calls = z.eval("Zotero.__readinYidu.windowsProgram = (exe) => exe === 'msedge.exe' ? 'C:\\\\Edge\\\\msedge.exe' : null; " + opened)
        check("Edge: the app isn't installed there -> a tab, as before", how == "edge" and calls == [["launch", "microsoft-edge:" + url]], (how, calls))
        install(edge_data, "Default", app_id, 1_000_000)
        how, calls = z.eval(opened)
        check("Windows: msedge.exe with the app's id", how == "app:edge" and calls == [["exec", "C:\\Edge\\msedge.exe", *in_app("Default")]], (how, calls))
        z.call("GET", f"/readin/item?key=OTHER234")
        time.sleep(1.1)
        check("nobody asked for this paper: it opens in the browser after all", z.eval("return Zotero.__calls;")[1:] == [["launch", "microsoft-edge:" + url]], z.eval("return Zotero.__calls;"))
        status, body = z.call("POST", "/readin/hello", {"browser": "edge", "ready": True, "home": True, "app": True})
        check("...and ReadIN hears about it", body.get("appFailed") is True and body.get("app") == "edge", body)
        how, calls = z.eval(opened)
        check("...the next clicks go straight to the browser", how == "edge" and calls == [["launch", "microsoft-edge:" + url]], (how, calls))
        how, calls = z.eval("Zotero.__readinYidu.setPref('appFailed', String(Date.now() - 8 * 24 * 3600 * 1000)); " + opened)
        check("...and after a week the app is tried again", how == "app:edge", (how, calls))
        z.call("GET", "/readin/item?key=ABCD2345")
        check("...this time it asked for the paper: forgiven", z.eval(f"return {prefs};") == ["edge", "0"], z.eval(f"return {prefs};"))
        how2, calls = z.eval(opened.replace("ABCD2345", "WXYZ6789"))
        time.sleep(1.1)
        again = z.eval("return Zotero.__calls;")
        check("two papers in a row: only the last one is waited for", how2 == "app:edge" and [c[-1] for c in again[1:]] == ["microsoft-edge:" + url.replace("ABCD2345", "WXYZ6789")], again)
        z.eval("Zotero.__readinYidu.setPref('appFailed', '0'); return true;")
        status, body = z.call("POST", "/readin/hello", {"browser": "edge", "ready": True, "home": True, "app": False})
        how, calls = z.eval(opened)
        check("used in a tab since -> a tab again", body.get("app") == "" and how == "edge" and calls == [["launch", "microsoft-edge:" + url]], (body, how, calls))
        z.eval("""const Y = Zotero.__readinYidu; Y.stopWaiting(); Y.browserData = Zotero.__saved.data; Y.APP_WAIT = Zotero.__saved.wait; Y.setPref('app', ''); return true;""")

        print("the first time, before ReadIN says where it's set up (v0.11.0)")
        z.eval("Zotero.__saved.mdb = Zotero.__readinYidu.macDefaultBrowser; Zotero.__readinYidu.setPref('browser', ''); return true;")
        how, calls = z.eval("Zotero.isMac = true; Zotero.isWin = false; Zotero.__readinYidu.macDefaultBrowser = async () => 'com.apple.safari'; " + opened)
        check("Mac whose default browser is Safari -> Chrome (open -b)", how == "chrome" and calls == [["exec", "/usr/bin/open", "-b", "com.google.Chrome", url]], (how, calls))
        how, calls = z.eval("Zotero.__readinYidu.BROWSERS.chrome.mac = 'com.nosuch.browser'; " + opened)
        check("...Chrome isn't installed -> the default browser (Safari)", how == "default" and calls[-1] == ["launch", url], (how, calls))
        z.eval("Zotero.__readinYidu.BROWSERS.chrome.mac = 'com.google.Chrome'; return true;")
        how, calls = z.eval("Zotero.__readinYidu.macDefaultBrowser = async () => 'com.microsoft.edgemac'; " + opened)
        check("Mac whose default browser is Edge -> Edge (the default), not Chrome", how == "default" and calls == [["launch", url]], (how, calls))
        how, calls = z.eval("Zotero.__readinYidu.macDefaultBrowser = async () => { throw new Error('no plist'); }; " + opened)
        check("Mac, can't tell the default browser -> the default browser", how == "default" and calls == [["launch", url]], (how, calls))
        how, calls = z.eval("Zotero.__readinYidu.macDefaultBrowser = async () => 'com.apple.safari'; Zotero.isMac = false; Zotero.isWin = true; " + opened)
        check("Windows -> the default browser (Edge users stay in Edge)", how == "default" and calls == [["launch", url]], (how, calls))
        z.call("POST", "/readin/hello", {"browser": "safari", "ready": True})
        how, calls = z.eval("Zotero.isMac = true; Zotero.isWin = false; " + opened)
        check("set up in Safari on purpose -> Safari, not Chrome", how == "safari" and calls == [["exec", "/usr/bin/open", "-b", "com.apple.Safari", url]], (how, calls))
        z.eval("Zotero.__readinYidu.macDefaultBrowser = Zotero.__saved.mdb; return true;")
        z.eval("""const s = Zotero.__saved; Zotero.Utilities.Internal.exec = s.exec; Zotero.launchURL = s.launch; Zotero.isMac = s.isMac; Zotero.isWin = s.isWin;
          Zotero.__readinYidu.windowsProgram = s.program; return true;""")
        real = z.eval("return Zotero.isMac ? Zotero.__readinYidu.macDefaultBrowser().then((id) => id, (e) => 'error: ' + e) : 'not a mac';")
        check("this Mac's real default browser can be read (a bundle id)", real == "not a mac" or (isinstance(real, str) and real.count(".") >= 2 and not real.startswith("error")), real)

        print("papers and collections")
        status, body = z.call("GET", "/readin/collections")
        names = sorted(c["name"] for c in body["collections"])
        check("collections listed", names == ["方法", "论文"], names)
        status, body = z.call("GET", "/readin/items")
        titles = sorted(i["title"] for i in body["items"])
        check("all papers listed, incl. standalone PDF", len(titles) == 5, titles)
        paper = next(i for i in body["items"] if i["key"] == notes["item"])
        check("CSL title and authors", paper["csl"]["title"].startswith("Notes on Reading") and paper["csl"]["author"][1]["family"] == "Chen", paper["csl"])
        check("paper lists its PDF", [p["key"] for p in paper["pdfs"]] == [notes["pdf"]], paper["pdfs"])
        check("paper says when it was added (v0.13.1)", re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", paper.get("dateAdded") or "") is not None, paper.get("dateAdded"))
        no_pdf = next(i for i in body["items"] if i["title"] == "A Paper Without Its PDF")
        check("paper without PDF has empty pdfs", no_pdf["pdfs"] == [], no_pdf)
        status, body = z.call("GET", "/readin/items?collection=" + notes["collection"])
        check("filter by collection", sorted(i["title"] for i in body["items"]) == sorted(["Notes on Reading: How Annotation Shapes Memory", "城市绿地与居民健康的关系"]), body)
        chinese = next(i for i in body["items"] if i["title"].startswith("城市"))
        check("Chinese title and author", chinese["csl"]["author"][0]["family"] == "王" and chinese["csl"]["container-title"] == "城市规划学刊", chinese["csl"])
        status, body = z.call("GET", "/readin/items?collection=NOPE1234")
        check("unknown collection -> 404", status == 404, (status, body))

        print("journal tags from Ethereal Style (v0.10.0)")
        check("no Ethereal Style: no journalTags", all("journalTags" not in i for i in z.call("GET", "/readin/items")[1]["items"]))
        # A stand-in for Ethereal Style: its "publicationTags" cell holds one node per tag (padded, like the plugin's own cells).
        z.eval("""Zotero.__styleCalls = 0;
          Zotero.ZoteroStyle = { api: { renderCell(item, key) {
            Zotero.__styleCalls++;
            if (key !== "publicationTags") throw new Error("wrong column");
            const doc = Zotero.getMainWindow().document;
            const box = doc.createElement("span");
            const journal = item.getField("publicationTitle");
            if (journal === "Journal of Reading Research") throw new Error("easyScholar is down");
            const tags = { "城市规划学刊": ["CSSCI", "北大核心"], "Document Studies": ["\u3164 SCI Q1 \u3164", " IF 11.9 ", "中科院 工程技术 1区", ""] }[journal] || [];
            for (const text of tags) { const tag = doc.createElement("span"); tag.textContent = text; box.append(tag); }
            return box;
          } } };
          Zotero.__readinYidu.bridge.styleCache.clear(); return true;""")
        by_title = lambda body: {i["title"]: i for i in body["items"]}
        got = by_title(z.call("GET", "/readin/items")[1])
        check("tags as Ethereal Style shows them, padding trimmed, empty ones dropped",
              got["A Twenty-Page Study of Long Documents"].get("journalTags") == ["SCI Q1", "IF 11.9", "中科院 工程技术 1区"], got["A Twenty-Page Study of Long Documents"])
        check("Chinese journal tags too", got["城市绿地与居民健康的关系"].get("journalTags") == ["CSSCI", "北大核心"], got["城市绿地与居民健康的关系"])
        check("Ethereal Style throwing: that paper just has none, the list still works",
              "journalTags" not in got["Notes on Reading: How Annotation Shapes Memory"] and len(got) == 5, got["Notes on Reading: How Annotation Shapes Memory"])
        check("paper without a PDF is not asked", "journalTags" not in got["A Paper Without Its PDF"], got["A Paper Without Its PDF"])
        calls = z.eval("return Zotero.__styleCalls")
        z.call("GET", "/readin/items")
        check("asked once per journal: listing again asks nothing new", z.eval("return Zotero.__styleCalls") == calls, (calls, z.eval("return Zotero.__styleCalls")))
        status, body = z.call("GET", "/readin/item?key=" + seeded["A Twenty-Page Study of Long Documents"]["item"])
        check("/readin/item carries them as well", body["item"].get("journalTags") == ["SCI Q1", "IF 11.9", "中科院 工程技术 1区"], body["item"])
        z.eval("delete Zotero.ZoteroStyle; delete Zotero.__styleCalls; Zotero.__readinYidu.bridge.styleCache.clear(); return true;")

        status, body = z.call("GET", "/readin/item?key=" + notes["pdf"])
        check("item by PDF key -> parent paper + that PDF", body["item"]["key"] == notes["item"] and body["pdf"]["key"] == notes["pdf"], body)
        status, body = z.call("GET", "/readin/item?key=" + notes["item"])
        check("item by paper key -> its PDF", body["pdf"]["key"] == notes["pdf"], body)
        status, body = z.call("GET", "/readin/item?key=ZZZZZZZZ")
        check("unknown key -> 404", status == 404, (status, body))

        print("PDF files")
        t0 = time.time()
        status, body = z.call("GET", "/readin/file?key=" + long_doc["pdf"])
        raw = unb64(body["base64url"])
        original = (TEST_PDFS / "长文档测试-20页.pdf").read_bytes()
        check(f"20-page PDF arrives byte for byte ({len(raw)} bytes, {int((time.time() - t0) * 1000)} ms)", raw == original, (len(raw), len(original)))
        status, body = z.call("GET", "/readin/file?key=" + notes["item"])
        check("asking for a paper (not a PDF) -> 400", status == 400, (status, body))
        z.eval(f"""
          const att = Zotero.Items.getByLibraryAndKey(Zotero.Libraries.userLibraryID, "{seeded['城市绿地与居民健康的关系']['pdf']}");
          await IOUtils.remove(await att.getFilePathAsync());
        """)
        status, body = z.call("GET", "/readin/file?key=" + seeded["城市绿地与居民健康的关系"]["pdf"])
        check("PDF missing on disk -> 404 with a reason", status == 404 and "not on this computer" in body["error"], (status, body))

        print("highlights")
        rect = [63, 701.67, 267.99, 719.67]
        status, body = z.call("POST", "/readin/annotations/save", {
            "attachmentKey": notes["pdf"],
            "annotation": {"type": "highlight", "text": "Chapter 1. Notes on Reading", "comment": "随想：这是重点", "color": "#ffd400", "pageIndex": 0, "rects": [rect], "top": 72},
        })
        check("create highlight", status == 200 and len(body.get("key", "")) == 8, (status, body))
        key = body["key"]
        status, body = z.call("GET", "/readin/annotations?key=" + notes["pdf"])
        a = body["annotations"][0]
        check("read it back", len(body["annotations"]) == 1 and a["text"] == "Chapter 1. Notes on Reading" and a["comment"] == "随想：这是重点", a)
        check("position and sort order", a["position"] == {"pageIndex": 0, "rects": [rect]} and a["sortIndex"] == "00000|000000|00072", a)
        status, body = z.call("POST", "/readin/annotations/save", {
            "attachmentKey": notes["pdf"],
            "annotation": {"key": key, "type": "highlight", "text": "Chapter 1. Notes on Reading", "comment": "改过的随想", "color": "#2ea8e5", "pageIndex": 0, "rects": [rect]},
        })
        status, body = z.call("GET", "/readin/annotations?key=" + notes["pdf"])
        a = body["annotations"][0]
        check("update same highlight (comment, color)", len(body["annotations"]) == 1 and a["comment"] == "改过的随想" and a["color"] == "#2ea8e5", body)
        # v0.4.1: tags added in Zotero survive when ReadIN saves the highlight again without tags
        z.eval(f"const a = Zotero.Items.getByLibraryAndKey(Zotero.Libraries.userLibraryID, '{key}'); a.addTag('方法'); a.addTag('样本量'); return a.saveTx().then(() => true);")
        z.call("POST", "/readin/annotations/save", {
            "attachmentKey": notes["pdf"],
            "annotation": {"key": key, "type": "highlight", "text": "Chapter 1. Notes on Reading", "comment": "又改了一次", "color": "#2ea8e5", "pageIndex": 0, "rects": [rect]},
        })
        status, body = z.call("GET", "/readin/annotations?key=" + notes["pdf"])
        a = body["annotations"][0]
        check("saving again without tags keeps the tags added in Zotero (v0.4.1)", a["comment"] == "又改了一次" and sorted(t["name"] for t in a.get("tags", [])) == ["方法", "样本量"], a.get("tags"))
        z.call("POST", "/readin/annotations/save", {
            "attachmentKey": notes["pdf"],
            "annotation": {"key": key, "type": "highlight", "text": "Chapter 1. Notes on Reading", "comment": "又改了一次", "color": "#2ea8e5", "pageIndex": 0, "rects": [rect], "tags": ["方法", " 研究空白 "]},
        })
        status, body = z.call("GET", "/readin/annotations?key=" + notes["pdf"])
        a = body["annotations"][0]
        check("ReadIN sends its own tags: they replace the list", sorted(t["name"] for t in a.get("tags", [])) == ["方法", "研究空白"], a.get("tags"))
        status, body = z.call("POST", "/readin/annotations/save", {
            "attachmentKey": notes["pdf"],
            "annotation": {"type": "note", "comment": "一张便签", "pageIndex": 1, "rects": [[100, 500, 122, 522]]},
        })
        check("create sticky note on page 2", status == 200, (status, body))
        # v0.6.0: boxes (image) and text annotations can be saved too (ReadIN shows them and sends its edits)
        box = [80, 300, 260, 420]
        status, body = z.call("POST", "/readin/annotations/save", {
            "attachmentKey": notes["pdf"],
            "annotation": {"type": "image", "comment": "框住的公式", "color": "#2ea8e5", "pageIndex": 0, "rects": [box], "tags": ["公式"]},
        })
        check("create a box (image annotation)", status == 200 and len(body.get("key", "")) == 8, (status, body))
        box_key = body.get("key")
        z.call("POST", "/readin/annotations/save", {
            "attachmentKey": notes["pdf"],
            "annotation": {"key": box_key, "type": "image", "comment": "改过的想法", "color": "#ff6666", "pageIndex": 0, "rects": [box]},
        })
        status, body = z.call("GET", "/readin/annotations?key=" + notes["pdf"])
        b = next((x for x in body["annotations"] if x.get("key") == box_key), None)
        check("box read back as an image annotation with the new thought and color, tags kept", b and b["type"] == "image" and b["comment"] == "改过的想法"
              and b["color"] == "#ff6666" and b["position"]["rects"] == [box] and [t["name"] for t in b.get("tags", [])] == ["公式"], b)
        status, body = z.call("POST", "/readin/annotations/save", {
            "attachmentKey": notes["pdf"],
            "annotation": {"type": "text", "comment": "页边写的字", "color": "#ffd400", "pageIndex": 0, "rects": [[300, 650, 420, 670]], "fontSize": 12},
        })
        check("create a text annotation (keeps its font size)", status == 200, (status, body))
        status, body = z.call("GET", "/readin/annotations?key=" + notes["pdf"])
        t = next((x for x in body["annotations"] if x["type"] == "text"), None)
        check("text annotation read back with font size", t and t["comment"] == "页边写的字" and t["position"].get("fontSize") == 12, t)
        # v0.12.0: ink drawn with ReadIN's pen (circling a node on a figure)
        circle = [[200, 400, 230, 430, 260, 400, 230, 370, 205, 395], [270, 380, 300, 360]]
        status, body = z.call("POST", "/readin/annotations/save", {
            "attachmentKey": notes["pdf"],
            "annotation": {"type": "ink", "comment": "这个节点", "color": "#ff6666", "pageIndex": 0, "paths": circle, "width": 2.5, "rects": [[195, 355, 305, 435]], "tags": ["图"]},
        })
        check("create an ink annotation (a drawing from ReadIN's pen)", status == 200 and len(body.get("key", "")) == 8, (status, body))
        ink_key = body.get("key")
        z.call("POST", "/readin/annotations/save", {
            "attachmentKey": notes["pdf"],
            "annotation": {"key": ink_key, "type": "ink", "comment": "改过的想法", "color": "#2ea8e5", "pageIndex": 0, "paths": circle[:1], "width": 2.5},
        })
        status, body = z.call("GET", "/readin/annotations?key=" + notes["pdf"])
        k = next((x for x in body["annotations"] if x.get("key") == ink_key), None)
        check("ink read back with its strokes, width, new thought and color, tags kept", k and k["type"] == "ink" and k["comment"] == "改过的想法"
              and k["color"] == "#2ea8e5" and k["position"].get("paths") == circle[:1] and k["position"].get("width") == 2.5
              and [t["name"] for t in k.get("tags", [])] == ["图"], k)
        status, body = z.call("POST", "/readin/annotations/delete", {"attachmentKey": notes["pdf"], "keys": [box_key, (t or {}).get("key", ""), ink_key or ""]})
        check("delete box, text and ink annotation", len(body.get("trashed", [])) == 3, body)
        bad_cases = [
            ({"type": "squiggle", "pageIndex": 0, "rects": [rect]}, "unsupported type"),
            ({"type": "ink", "pageIndex": 0, "paths": [[1, 2, 3]], "width": 2}, "ink with a broken stroke"),
            ({"type": "ink", "pageIndex": 0, "paths": [[1, 2, 3, 4]], "width": 0}, "ink without a width"),
            ({"type": "highlight", "pageIndex": -1, "rects": [rect]}, "negative page"),
            ({"type": "highlight", "pageIndex": 0, "rects": [[1, 2, 3]]}, "bad rect"),
            ({"key": notes["item"], "type": "highlight", "pageIndex": 0, "rects": [rect]}, "key of a paper"),
            ({"key": "not-a-key!", "type": "highlight", "pageIndex": 0, "rects": [rect]}, "malformed key"),
        ]
        for annotation, label in bad_cases:
            status, body = z.call("POST", "/readin/annotations/save", {"attachmentKey": notes["pdf"], "annotation": annotation})
            check(f"refuse {label}", status == 400, (status, body))
        status, body = z.call("POST", "/readin/annotations/save", {"attachmentKey": long_doc["pdf"], "annotation": {"key": key, "type": "highlight", "pageIndex": 0, "rects": [rect]}})
        check("refuse moving a highlight to another PDF", status == 400, (status, body))
        status, body = z.call("POST", "/readin/annotations/save", "not json")
        check("refuse a body that is not JSON", status == 400, (status, body))

        status, body = z.call("POST", "/readin/annotations/delete", {"attachmentKey": notes["pdf"], "keys": [key, "ZZZZZZZZ"]})
        check("delete -> only real keys trashed", body == {"trashed": [key]}, body)
        in_trash = z.eval(f'return Zotero.Items.getByLibraryAndKey(Zotero.Libraries.userLibraryID, "{key}").deleted')
        check("deleted highlight is in Zotero's trash (can undo)", in_trash is True, in_trash)
        status, body = z.call("GET", "/readin/annotations?key=" + notes["pdf"])
        check("trashed highlight no longer listed", [x["type"] for x in body["annotations"]] == ["note"], body)
        status, body = z.call("POST", "/readin/annotations/save", {
            "attachmentKey": notes["pdf"],
            "annotation": {"key": key, "type": "highlight", "text": "Chapter 1. Notes on Reading", "pageIndex": 0, "rects": [rect]},
        })
        restored = z.eval(f'return Zotero.Items.getByLibraryAndKey(Zotero.Libraries.userLibraryID, "{key}").deleted')
        check("saving a trashed highlight again brings it back", status == 200 and restored is False, (status, body, restored))
        external = z.eval(f"""
          const att = Zotero.Items.getByLibraryAndKey(Zotero.Libraries.userLibraryID, "{notes['pdf']}");
          const a = await Zotero.Annotations.saveFromJSON(att, {{ key: Zotero.DataObjectUtilities.generateKey(), type: "highlight", text: "x", comment: "", color: "#ffd400",
            pageLabel: "1", sortIndex: "00000|000000|00010", position: {{ pageIndex: 0, rects: [[1, 1, 2, 2]] }}, isExternal: true }});
          return a.key;
        """)
        status, body = z.call("POST", "/readin/annotations/save", {"attachmentKey": notes["pdf"], "annotation": {"key": external, "type": "highlight", "pageIndex": 0, "rects": [rect]}})
        check("refuse editing a highlight stored inside the PDF file", status == 400, (status, body))
        status, body = z.call("POST", "/readin/annotations/delete", {"attachmentKey": notes["pdf"], "keys": [external]})
        check("refuse deleting a highlight stored inside the PDF file", body == {"trashed": []}, body)

        print("notes")
        html = "<h1>ReadIN 笔记</h1><p>AI 总结：批注帮助记忆。</p>"
        status, body = z.call("POST", "/readin/notes/save", {"parentKey": notes["item"], "html": html})
        check("create note under the paper", status == 200, (status, body))
        note_key = body["key"]
        saved = z.eval(f'return Zotero.Items.getByLibraryAndKey(Zotero.Libraries.userLibraryID, "{note_key}").getNote()')
        check("note text kept (Chinese)", "AI 总结：批注帮助记忆。" in saved, saved)
        status, body = z.call("POST", "/readin/notes/save", {"parentKey": notes["item"], "noteKey": note_key, "html": html.replace("记忆", "理解")})
        count = z.eval(f'return Zotero.Items.getByLibraryAndKey(Zotero.Libraries.userLibraryID, "{notes["item"]}").getNotes().length')
        check("update the same note, not a second one", body["key"] == note_key and count == 1, (body, count))
        z.eval(f'await Zotero.Items.trashTx([Zotero.Items.getByLibraryAndKey(Zotero.Libraries.userLibraryID, "{note_key}").id])')
        status, body = z.call("POST", "/readin/notes/save", {"parentKey": notes["item"], "noteKey": note_key, "html": html})
        check("user trashed our note -> a new one is made", status == 200 and body["key"] != note_key, body)
        status, body = z.call("POST", "/readin/notes/save", {"parentKey": notes["pdf"], "html": html})
        check("refuse a note under a PDF", status == 400, (status, body))

        print("notes with live citations (v0.5.0)")
        status, body = z.call("GET", "/readin/ping")
        check("api 19 (v0.24.0 PDFs not on this computer; v0.23.0 an item for a loose PDF; v0.22.0 the collection chosen in ReadIN; v0.21.0 reading time; v0.20.0 the page open in Zotero; v0.19.0 translations in the ReadIN note; v0.15.0 papers with their PDF, two-page highlights; v0.13.0 EPUB books; v0.12.0 ink from ReadIN's pen; v0.10.0 journal tags; v0.9.0 add papers)", body.get("api") == 19 and body.get("reading") is True, body)
        # a ReadIN highlight with the page number printed on the paper
        status, body = z.call("POST", "/readin/annotations/save", {
            "attachmentKey": notes["pdf"],
            "annotation": {"type": "highlight", "text": "Chapter 1. Notes on Reading", "comment": "这是想法", "color": "#ffd400", "pageIndex": 0, "rects": [rect], "pageLabel": "347"},
        })
        live_key = body["key"]
        label = z.eval(f'return Zotero.Items.getByLibraryAndKey(Zotero.Libraries.userLibraryID, "{live_key}").annotationPageLabel')
        check("highlight keeps the printed page ReadIN sends", label == "347", label)
        z.call("POST", "/readin/annotations/save", {
            "attachmentKey": notes["pdf"],
            "annotation": {"key": live_key, "type": "highlight", "text": "Chapter 1. Notes on Reading", "comment": "这是想法", "color": "#ffd400", "pageIndex": 0, "rects": [rect]},
        })
        label = z.eval(f'return Zotero.Items.getByLibraryAndKey(Zotero.Libraries.userLibraryID, "{live_key}").annotationPageLabel')
        check("saved again without a page label: keeps the one it has (not the PDF page number)", label == "347", label)
        doc = {
            "title": "ReadIN 笔记",
            "link": {"href": "https://beta.anqapdf.app/#zotero=" + notes["pdf"], "text": "在 ReadIN 打开这篇"},
            "attachmentKey": notes["pdf"],
            "sections": [
                {"heading": "我的理解", "items": [{"kind": "insight", "question": "这篇的结论是什么?", "text": "批注帮助记忆 & 理解 <b>尤其</b>是复习时"}]},
                {"heading": "高亮和想法", "items": [
                    {"kind": "highlight", "annotation": live_key, "text": "Chapter 1. Notes on Reading", "comment": "这是想法", "page": "347"},
                    {"kind": "highlight", "annotation": None, "text": "译文上的一句", "comment": "译文上画的", "page": "348", "label": "（译文）"},
                    {"kind": "highlight", "annotation": "ZZZZZZZZ", "text": "A highlight Zotero no longer has", "page": "348–349"},
                ]},
                {"heading": "随想", "items": [{"kind": "note", "text": "第一行\n第二行", "page": "350"}, {"kind": "note", "text": "   "}]},
                {"heading": "空的一节", "items": []},
            ],
        }
        status, body = z.call("POST", "/readin/notes/save", {"parentKey": notes["item"], "doc": doc})
        check("save a note from ReadIN's items", status == 200 and body.get("key") and body.get("sig"), (status, body))
        live_note, live_sig = body.get("key"), body.get("sig")
        info = z.eval(f"""
          const lib = Zotero.Libraries.userLibraryID;
          const note = Zotero.Items.getByLibraryAndKey(lib, "{live_note}");
          const paper = Zotero.Items.getByLibraryAndKey(lib, "{notes['item']}");
          const html = note.getNote();
          const Parser = typeof DOMParser !== "undefined" ? DOMParser : Zotero.getMainWindow().DOMParser;
          const d = new Parser().parseFromString(html, "text/html");
          const box = d.querySelector("div[data-schema-version]");
          const items = box ? JSON.parse(decodeURIComponent(box.getAttribute("data-citation-items"))) : [];
          const highlights = [...d.querySelectorAll("span.highlight[data-annotation]")].map((s) => JSON.parse(decodeURIComponent(s.dataset.annotation)).annotationKey);
          const cites = [...d.querySelectorAll("span.citation[data-citation]")].map((s) => JSON.parse(decodeURIComponent(s.dataset.citation)));
          // what Word's "Add Note" does with a note: Zotero's own code that turns citations into live fields
          const session = Object.create(Zotero.Integration.Session.prototype);
          const [text, citations] = await session._processNote(note);
          return {{
            title: note.getNoteTitle(), paperURI: Zotero.URI.getItemURI(paper), items: items.map((i) => i.uris[0]), itemTitle: items[0] && items[0].itemData.title,
            highlights, locators: cites.map((c) => c.citationItems[0].locator || null), uris: [...new Set(cites.map((c) => c.citationItems[0].uris[0]))],
            word: citations.map((c) => c.citationItems[0].locator || null), wordText: text,
            headings: [...d.querySelectorAll("h2")].map((h) => h.textContent), link: d.querySelector("a") && d.querySelector("a").getAttribute("href"),
            body: d.body.textContent,
          }};
        """)
        check("note title is ReadIN 笔记; link back to ReadIN", info["title"] == "ReadIN 笔记" and info["link"].endswith("#zotero=" + notes["pdf"]), info["title"])
        check("metadata container names the paper (like Zotero's own notes)", info["items"] == [info["paperURI"]] and info["itemTitle"].startswith("Notes on Reading"), info["items"])
        check("the live highlight links to its Zotero annotation (click → shows it in the PDF)", info["highlights"] == [live_key], info["highlights"])
        check("every citation points at the paper", info["uris"] == [info["paperURI"]], info["uris"])
        check("citations: 我的理解 without a page, highlights and 随想 with the printed page", info["locators"] == [None, "347", "348", "348–349", "350"], info["locators"])
        check("Word's Add Note finds 5 live citations in it (Zotero's integration code)", info["word"] == [None, "347", "348", "348–349", "350"], info["word"])
        check("empty sections and blank items are left out", info["headings"] == ["我的理解", "高亮和想法", "随想"], info["headings"])
        check("text is escaped, not run as HTML; the thought follows its highlight", "批注帮助记忆 & 理解" in info["body"] and "<b>" not in info["body"] and "这是想法" in info["body"] and "译文上画的" in info["body"], info["body"][:300])
        check("a highlight on the translation says so right after the quote", "“译文上的一句”（译文）" in info["body"], info["body"][:400])
        status, body = z.call("POST", "/readin/notes/save", {"parentKey": notes["item"], "noteKey": live_note, "sig": live_sig, "doc": doc})
        check("save again with the sig: same note", body.get("key") == live_note and not body.get("kept"), body)
        live_sig = body.get("sig")
        # v0.19.0: the same note with ReadIN's translation instead of, or below, the paper's own words
        def written(key):
            return z.eval(f"""
              const note = Zotero.Items.getByLibraryAndKey(Zotero.Libraries.userLibraryID, "{key}");
              const Parser = typeof DOMParser !== "undefined" ? DOMParser : Zotero.getMainWindow().DOMParser;
              const d = new Parser().parseFromString(note.getNote(), "text/html");
              const ps = [...d.querySelectorAll("p")];
              const session = Object.create(Zotero.Integration.Session.prototype);
              const [, citations] = await session._processNote(note);
              return {{
                // one line per <br>, grey words in [ ]
                lines: ps.map((p) => {{ const c = p.cloneNode(true); c.querySelectorAll("span[style]").forEach((s) => {{ s.textContent = "[" + s.textContent + "]"; }}); c.querySelectorAll("br").forEach((b) => b.replaceWith("|")); return c.textContent.replace(/\\s+/g, " ").trim(); }}),
                grey: [...d.querySelectorAll("span[style]")].map((s) => s.getAttribute("style")),
                marks: [...d.querySelectorAll("span.highlight[data-annotation]")].map((s) => ({{ key: JSON.parse(decodeURIComponent(s.dataset.annotation)).annotationKey, pos: JSON.parse(decodeURIComponent(s.dataset.annotation)).position, text: s.textContent }})),
                word: citations.map((c) => c.citationItems[0].locator || null), html: note.getNote(),
              }};
            """)

        def with_words(**extra):
            changed = json.loads(json.dumps(doc))
            for it in changed["sections"][1]["items"]:
                it.update(extra)
            return changed

        before = written(live_note)
        status, body = z.call("POST", "/readin/notes/save", {"parentKey": notes["item"], "noteKey": live_note, "sig": live_sig, "doc": with_words(quote="第一章 读书笔记 <u>a</u> & b")})
        live_sig = body.get("sig")
        shown = written(live_note)
        check("quote (v0.19.0): the translation stands between the quotation marks, the paper's own words don't", shown["marks"][0]["text"] == "“第一章 读书笔记 <u>a</u> & b”" and not any("Notes on Reading" in l for l in shown["lines"][3:6]), shown["lines"])
        check("…it still links to the same highlight at the same spot in the PDF, with the same page", [m["key"] for m in shown["marks"]] == [live_key] and shown["marks"][0]["pos"] == before["marks"][0]["pos"] and shown["word"] == before["word"], shown["marks"])
        check("…the thought stays where it was, and nothing is grey", shown["lines"][3].endswith("这是想法") and "|" not in shown["lines"][3] and not shown["grey"], shown["lines"])
        check("…a highlight Zotero doesn't have gets the translation too", "“第一章 读书笔记 <u>a</u> & b” " in shown["lines"][5], shown["lines"])
        check("…same note, rewritten in place", body.get("key") == live_note and not body.get("kept"), body)
        status, body = z.call("POST", "/readin/notes/save", {"parentKey": notes["item"], "noteKey": live_note, "sig": live_sig, "doc": with_words(under="第一章 <u>读书</u>笔记")})
        live_sig = body.get("sig")
        shown = written(live_note)
        check("under (v0.19.0): the paper's words and the page, the translation in grey below, the thought below that", shown["lines"][3].startswith("“Chapter 1. Notes on Reading” (") and shown["lines"][3].endswith("|[第一章 <u>读书</u>笔记]|这是想法"), shown["lines"])
        check("…the same for highlights Zotero doesn't have (with and without a thought)", shown["lines"][4].endswith("|[第一章 <u>读书</u>笔记]|译文上画的") and shown["lines"][5].endswith("|[第一章 <u>读书</u>笔记]"), shown["lines"])
        check("…three grey lines, still one link to the PDF and 5 live citations", shown["grey"] == ["color: #777777"] * 3 and shown["marks"] == before["marks"] and shown["word"] == before["word"], [shown["grey"], shown["word"]])
        check("…same note again", body.get("key") == live_note and not body.get("kept"), body)
        # someone who changed Zotero's own template for highlights keeps their layout; the translation gets a paragraph of its own
        z.eval("""Zotero.Prefs.set("annotations.noteTemplates.highlight", "<blockquote>{{highlight}}</blockquote><p>{{citation}} {{comment}}</p>"); return true;""")
        status, body = z.call("POST", "/readin/notes/save", {"parentKey": notes["item"], "noteKey": live_note, "sig": live_sig, "doc": with_words(under="第一章")})
        live_sig = body.get("sig")
        shown = written(live_note)
        z.eval("""Zotero.Prefs.clear("annotations.noteTemplates.highlight"); return true;""")
        check("…with the person's own highlight template: their layout, thought included, then the translation", "这是想法" in shown["lines"][3] and "[" not in shown["lines"][3] and shown["lines"][4] == "[第一章]" and "<blockquote>" in shown["html"], shown["lines"])
        status, body = z.call("POST", "/readin/notes/save", {"parentKey": notes["item"], "noteKey": live_note, "sig": live_sig, "doc": doc})
        live_sig = body.get("sig")
        shown = written(live_note)
        check("back to neither: letter for letter the note it was (nothing of the translation left)", shown["html"] == before["html"] and body.get("key") == live_note, [shown["html"][:600], before["html"][:600]])
        # Zotero's note editor rewrites markup and refreshes citation text: not an edit
        z.eval(f"""
          const note = Zotero.Items.getByLibraryAndKey(Zotero.Libraries.userLibraryID, "{live_note}");
          note.setNote(note.getNote().replace(/<span class="citation-item">[^<]*<\\/span>/g, '<span class="citation-item">Smith and Chen, 2021</span>').replace("<h2>", '<h2 style="">'));
          await note.saveTx(); return true;
        """)
        status, body = z.call("POST", "/readin/notes/save", {"parentKey": notes["item"], "noteKey": live_note, "sig": live_sig, "doc": doc})
        check("Zotero rewrote markup / citation text only: still ours, updated in place", body.get("key") == live_note and not body.get("kept"), body)
        live_sig = body.get("sig")
        # the user writes in the note in Zotero
        z.eval(f"""
          const note = Zotero.Items.getByLibraryAndKey(Zotero.Libraries.userLibraryID, "{live_note}");
          note.setNote(note.getNote().replace("</h1>", "</h1><p>我自己加的一句话</p>"));
          await note.saveTx(); return true;
        """)
        status, body = z.call("POST", "/readin/notes/save", {"parentKey": notes["item"], "noteKey": live_note, "sig": live_sig, "doc": doc})
        kept = z.eval(f'return Zotero.Items.getByLibraryAndKey(Zotero.Libraries.userLibraryID, "{live_note}").getNote()')
        check("the user edited our note: left alone (kept), a fresh note written", body.get("kept") == live_note and body.get("key") != live_note and "我自己加的一句话" in kept, body)
        fresh_note, fresh_sig = body.get("key"), body.get("sig")
        status, body = z.call("POST", "/readin/notes/remove", {"parentKey": notes["item"], "noteKey": live_note, "sig": live_sig})
        check("remove refuses a note the user edited", body == {"trashed": False}, body)
        status, body = z.call("POST", "/readin/notes/remove", {"parentKey": notes["item"], "noteKey": fresh_note, "sig": fresh_sig})
        gone = z.eval(f'return Zotero.Items.getByLibraryAndKey(Zotero.Libraries.userLibraryID, "{fresh_note}").deleted')
        check("remove trashes our own unedited note", body == {"trashed": True} and gone is True, (body, gone))
        status, body = z.call("POST", "/readin/notes/save", {"parentKey": notes["item"], "html": "<h1>ReadIN AI 整理</h1><p>要点</p>"})
        check("old-style html still works (older ReadIN), and now returns a sig", status == 200 and body.get("sig"), body)
        z.eval(f'await Zotero.Items.trashTx([Zotero.Items.getByLibraryAndKey(Zotero.Libraries.userLibraryID, "{body.get("key")}").id, Zotero.Items.getByLibraryAndKey(Zotero.Libraries.userLibraryID, "{live_note}").id])')
        z.call("POST", "/readin/annotations/delete", {"attachmentKey": notes["pdf"], "keys": [live_key]})

        print("translated PDFs back into Zotero (v0.2.0)")
        pdf_bytes = sorted(TEST_PDFS.glob("*.pdf"))[0].read_bytes()
        b64 = base64.urlsafe_b64encode(pdf_bytes).decode().rstrip("=")
        status, body = z.call("GET", f"/readin/translations?key={notes['item']}")
        check("no translations yet", status == 200 and body == {"items": []}, body)
        status, body = z.call("POST", "/readin/attach", {"parentKey": notes["pdf"], "files": [{"name": "Notes（中文译文）.pdf", "title": "Notes（中文译文）", "base64url": b64}]})
        check("attach a translated PDF (given the PDF's key, it goes under the paper)", status == 200 and len(body.get("items", [])) == 1, (status, body))
        first = body["items"][0]["key"] if status == 200 else ""
        info = z.eval(f"""
          const a = Zotero.Items.getByLibraryAndKey(Zotero.Libraries.userLibraryID, "{first}");
          const path = await a.getFilePathAsync();
          return {{ parent: a.parentItem.key, title: a.getField("title"), tag: a.hasTag("ReadIN 译文"), pdf: a.isPDFAttachment(), size: (await IOUtils.read(path)).length }};
        """)
        check("saved as a child PDF with title and tag, same bytes", info == {"parent": notes["item"], "title": "Notes（中文译文）", "tag": True, "pdf": True, "size": len(pdf_bytes)}, info)
        status, body = z.call("GET", f"/readin/translations?key={notes['item']}")
        check("translations lists it", [i["key"] for i in body["items"]] == [first], body)
        status, body = z.call("POST", "/readin/attach", {"parentKey": notes["item"], "replace": [first, notes["pdf"]], "files": [
            {"name": "Notes（中文译文）.pdf", "title": "Notes（中文译文）", "base64url": b64},
            {"name": "Notes（中英对照）.pdf", "title": "Notes（中英对照）", "base64url": b64}]})
        newer = [i["key"] for i in body.get("items", [])]
        status2, listed = z.call("GET", f"/readin/translations?key={notes['item']}")
        original_ok = z.eval(f'return !Zotero.Items.getByLibraryAndKey(Zotero.Libraries.userLibraryID, "{notes["pdf"]}").deleted')
        check("save again replacing the earlier one: old one in the trash, the original PDF untouched (not ours)", status == 200 and body.get("trashed") == 1
              and sorted(i["key"] for i in listed["items"]) == sorted(newer) and original_ok, (body, listed, original_ok))
        # v0.11.1: Zotero sorts attachments by title, so "Notes（中文译文）" could come before the paper's own PDF; the paper's PDF comes first
        status, info = z.call("GET", f"/readin/item?key={notes['item']}")
        pdfs = info.get("item", {}).get("pdfs", []) if status == 200 else []
        check("a paper with translations: Open in ReadIN gets the paper's own PDF, translations listed last and marked",
              status == 200 and info["pdf"]["key"] == notes["pdf"] and pdfs and pdfs[0]["key"] == notes["pdf"] and "translation" not in pdfs[0]
              and sorted(p["key"] for p in pdfs[1:]) == sorted(newer) and all(p.get("translation") is True for p in pdfs[1:]), info)
        readable = z.eval(f'const it = Zotero.Items.getByLibraryAndKey(Zotero.Libraries.userLibraryID, "{notes["item"]}"); return Zotero.__readinYidu.readable(it).key')
        check("right-click Open in ReadIN on the paper opens its own PDF", readable == notes["pdf"], readable)
        status, info = z.call("GET", f"/readin/item?key={newer[0] if newer else ''}")
        check("asking for a translated PDF itself still opens that one", status == 200 and info["pdf"]["key"] == (newer[0] if newer else ""), info)

        # v0.13.2 (ReadIN requirement 924): the article before its supporting information, whatever Zotero's title order says
        print("the article before its supporting information (v0.13.2)")
        made = z.eval("""
          const libraryID = Zotero.Libraries.userLibraryID;
          const src = SRC;
          const tmp = PathUtils.join(PathUtils.tempDir, "yidu-si-" + Date.now());
          await IOUtils.makeDirectory(tmp);
          async function paper(title, creators, url) {
            const item = new Zotero.Item("journalArticle"); item.libraryID = libraryID;
            item.setField("title", title); if (url) item.setField("url", url);
            item.setCreators(creators.map((n) => ({ firstName: n[0], lastName: n[1], creatorType: "author" })));
            await item.saveTx(); return item;
          }
          async function pdf(item, name, title, added, url) {
            const path = PathUtils.join(tmp, name); await IOUtils.copy(src, path);
            const att = await Zotero.Attachments.importFromFile({ file: path, parentItemID: item.id });
            att.setField("title", title); if (url) att.setField("url", url); att.setField("dateAdded", added); await att.saveTx();
            return att.key;
          }
          const raw = (item) => Zotero.Items.get(item.getAttachments()).map((a) => a.key);
          const out = {};
          let it = await paper("Graphene Membranes for Water", [["Ann", "Smith"]], "");
          out.si = { item: it.key, main: await pdf(it, "Smith - 2022 - Graphene Membranes.pdf", "Smith - 2022 - Graphene Membranes.pdf", "2022-01-01 10:00:00"),
                     si: await pdf(it, "ja2c01234_si_001.pdf", "ACS Supporting Information", "2022-01-01 10:05:00") };
          out.si.raw = raw(it);
          it = await paper("Plain Names", [["Bo", "Li"]], "");
          out.old = { item: it.key, older: await pdf(it, "b.pdf", "B", "2022-01-01 10:00:00"), newer: await pdf(it, "a.pdf", "A", "2022-01-01 11:00:00") };
          it = await paper("Saved From The Page", [["Bo", "Li"]], "https://example.org/article");
          out.url = { item: it.key, other: await pdf(it, "a.pdf", "A", "2022-01-01 10:00:00"), page: await pdf(it, "z.pdf", "Z", "2022-01-01 11:00:00", "https://example.org/article") };
          it = await paper("Dietary Supplements and Sleep", [["Wei", "Si"]], "");
          out.words = { item: it.key, mmc: await pdf(it, "mmc1.pdf", "mmc1.pdf", "2022-01-01 10:00:00"),
                        main: await pdf(it, "Si - 2021 - Dietary Supplements and Sleep.pdf", "Si - 2021 - Dietary Supplements and Sleep.pdf", "2022-01-01 11:00:00") };
          out.words.raw = raw(it);
          return out;
        """.replace("SRC", json.dumps(str(TEST_PDFS / "English test - Notes on Reading.pdf"))))
        si = made["si"]
        check("(setup) Zotero itself lists the SI first (sorted by title)", si["raw"] == [si["si"], si["main"]], si)
        status, info = z.call("GET", f"/readin/item?key={si['item']}")
        pdfs = info.get("item", {}).get("pdfs", []) if status == 200 else []
        check("a paper with its SI: Open in ReadIN gets the article; the SI is listed second, marked si",
              status == 200 and info["pdf"]["key"] == si["main"] and [(p["key"], p["si"]) for p in pdfs] == [(si["main"], False), (si["si"], True)], info)
        readable = z.eval(f'return Zotero.__readinYidu.readable(Zotero.Items.getByLibraryAndKey(Zotero.Libraries.userLibraryID, "{si["item"]}")).key')
        check("right-click Open in ReadIN on that paper opens the article", readable == si["main"], readable)
        status, info = z.call("GET", f"/readin/item?key={si['si']}")
        check("asking for the SI itself (right-click the attachment) still opens the SI", status == 200 and info["pdf"]["key"] == si["si"], info)
        status, info = z.call("GET", f"/readin/item?key={made['old']['item']}")
        check("two PDFs with plain names: the one added first, like Zotero's double-click", status == 200 and info["pdf"]["key"] == made["old"]["older"]
              and all(p["si"] is False for p in info["item"]["pdfs"]), info)
        status, info = z.call("GET", f"/readin/item?key={made['url']['item']}")
        check("the PDF saved from the paper's own URL comes first, like Zotero's double-click", status == 200 and info["pdf"]["key"] == made["url"]["page"], info)
        words = made["words"]
        status, info = z.call("GET", f"/readin/item?key={words['item']}")
        pdfs = info.get("item", {}).get("pdfs", []) if status == 200 else []
        check("words from the paper's own title or authors don't count (Supplements, an author called Si); mmc1 is the SI",
              words["raw"][0] == words["mmc"] and status == 200 and info["pdf"]["key"] == words["main"]
              and [(p["key"], p["si"]) for p in pdfs] == [(words["main"], False), (words["mmc"], True)], (words, info))
        names = z.eval("""
          const Y = Zotero.__readinYidu, ctx = { words: new Set(["graphene"]), plain: "graphene" };
          return ["ja2c01234_si_001.pdf", "41586_2020_2012_MOESM1_ESM.pdf", "1-s2.0-S0092867420301234-mmc2.pdf", "pnas.2001234117.sapp.pdf",
            "aaz1234_Smith_SM.pdf", "adma202001234-sup-0001-SuppMat.pdf", "media-1.pdf", "Supplementary Information.pdf", "Appendix S1.pdf",
            "Table S2.pdf", "Additional file 1.pdf", "补充材料.pdf", "支持信息.pdf", "附録 | 補足資料.pdf", "ESI.pdf",
            "Full Text PDF", "Smith - 2022 - Graphene Membranes.pdf", "Physics of supersonic flows.pdf", "Social media in 2020.pdf",
            "Support vector machines.pdf", "Vitamin D supplementation.pdf", "Accepted Version"].map((n) => Y.looksSupplement(n, ctx));
        """)
        check("names that look like supplementary material, and ones that don't", names == [True] * 15 + [False] * 7, names)
        status, body = z.call("POST", "/readin/attach", {"parentKey": notes["item"], "files": [{"name": "x.pdf", "base64url": base64.urlsafe_b64encode(b"hello world").decode()}]})
        check("refuse something that is not a PDF", status == 400, (status, body))
        status, body = z.call("POST", "/readin/attach", {"parentKey": notes["item"], "files": []})
        check("refuse an empty list", status == 400, (status, body))

        # v0.16.0 (ReadIN requirement 979): Zotero says so too, when the person is looking at Zotero
        print("a note in the corner when a translation is saved (v0.16.0)")
        listed_before = [i["key"] for i in z.call("GET", f"/readin/translations?key={notes['item']}")[1]["items"]]
        z.eval("""
          const S = Zotero.__readinYidu.saved;
          globalThis.__front = S.inFront; S.close(); S.waiting = []; S.shown = [];
          Zotero.__front = false; S.inFront = () => Zotero.__front; S.SHOW_MS = 2500; return 1;
        """)
        state = """
          const S = Zotero.__readinYidu.saved; const w = [...Services.wm.getEnumerator("alert:alert")].filter((x) => !x.closed);
          return { waiting: S.waiting.map((x) => x.text), shown: S.shown, watching: S.watching.size, windows: w.length,
            text: w.map((x) => x.document.getElementById("zotero-progress-text-box")?.textContent ?? ""),
            head: w.map((x) => x.document.querySelector("#zotero-progress-text-headline label")?.getAttribute("value") ?? "") };
        """
        two = [{"name": "Notes（中文译文）.pdf", "title": "Notes（中文译文）", "base64url": b64}, {"name": "Notes（中英对照）.pdf", "title": "Notes（中英对照）", "base64url": b64}]
        status, body = z.call("POST", "/readin/attach", {"parentKey": notes["item"], "replace": listed_before, "files": two})
        got = z.eval(state)
        check("saved while the person is elsewhere: nothing pops up yet, one line is kept for the two files", status == 200 and got["windows"] == 0 and len(got["waiting"]) == 1 and got["watching"] >= 1, (status, got))
        status, body = z.call("POST", "/readin/attach", {"parentKey": notes["item"], "replace": [i["key"] for i in body["items"]], "files": two})
        check("saved again before they came: still one line", len(z.eval(state)["waiting"]) == 1)
        z.eval("""Zotero.__front = true; const win = Zotero.getMainWindow(); win.dispatchEvent(new win.Event("activate")); await Zotero.Promise.delay(1500); return 1""")
        got = z.eval(state)
        check("they come to Zotero: it says which ones and under which paper, once", got["windows"] == 1 and len(got["shown"]) == 1 and "中文译文" in got["shown"][0] and "中英对照" in got["shown"][0]
              and "Notes on Reading" in got["shown"][0] and got["shown"][0] in got["text"][0] and got["head"][0].startswith("ReadIN") and not got["waiting"] and got["watching"] == 0, got)
        time.sleep(3)
        check("it goes away by itself", z.eval(state)["windows"] == 0, z.eval(state))
        status, body = z.call("POST", "/readin/attach", {"parentKey": notes["item"], "replace": [i["key"] for i in body["items"]], "files": two[1:]})
        time.sleep(1)
        got = z.eval(state)
        check("already in Zotero: said right away", got["windows"] == 1 and "中英对照" in got["shown"][0] and "中文译文" not in got["shown"][0], got)
        said = z.eval("""
          const S = Zotero.__readinYidu.saved;
          const paper = (title, regular = true) => ({ getField: () => title, isRegularItem: () => regular });
          const files = [{ title: "A（中文译文）" }, { title: "A（中英对照）" }];
          return [S.text(paper("Short one"), files, "zh-CN"), S.text(paper("Short one"), files, "zh-TW"), S.text(paper("Short one"), [{ title: "A (translation)" }], "en-US"),
            S.text(paper("Short one"), files, "ja-JP"), S.text(paper("Short one"), [{ title: "A（对照）" }], "ko-KR"), S.text(paper("Short one", false), files, "zh-CN"),
            S.text(paper("Short one"), [{ title: "no brackets" }], "zh-CN"),
            S.text(paper("Effects of <i>Escherichia coli</i> on the long-term memory of readers who annotate"), files, "zh-CN"),
            S.text(paper("城市绿地与居民健康的关系研究以某某市为例的长期追踪调查和若干政策建议汇总"), files, "zh-CN")];
        """)
        check("words in each language; long titles cut, tags in titles left out", said == [
            "中文译文、中英对照存好了，在「Short one」下面", "中文译文、中英对照存好了，在「Short one」下面", "Saved under “Short one”: translation",
            "「Short one」の下に保存しました：中文译文、中英对照", "“Short one” 아래에 저장했습니다: 对照", "中文译文、中英对照存好了，在「Short one」旁边",
            "译文 PDF存好了，在「Short one」下面", "中文译文、中英对照存好了，在「Effects of Escherichia coli on the long-term…」下面",
            "中文译文、中英对照存好了，在「城市绿地与居民健康的关系研究以某某市为例的长期追…」下面"], said)
        if os.environ.get("YIDU_SHOT"):
            z.eval("""
              const S = Zotero.__readinYidu.saved; S.close(); S.SHOW_MS = 60000;
              const real = Zotero.locale; Zotero.locale = "zh-CN";
              S.note(Zotero.Items.getByLibraryAndKey(Zotero.Libraries.userLibraryID, "KEY"), [{ title: "Notes（中英对照）" }]);
              Zotero.locale = real; await Zotero.Promise.delay(1500);
              const w = [...Services.wm.getEnumerator("alert:alert")].find((x) => !x.closed);
              const bitmap = await w.browsingContext.currentWindowGlobal.drawSnapshot(new w.DOMRect(0, 0, w.innerWidth, w.innerHeight), 2, "rgb(255,255,255)");
              const c = new w.OffscreenCanvas(bitmap.width, bitmap.height); c.getContext("2d").drawImage(bitmap, 0, 0);
              await IOUtils.write("OUT", new Uint8Array(await (await c.convertToBlob()).arrayBuffer())); S.close(); return 1;
            """.replace("KEY", notes["item"]).replace("OUT", os.environ["YIDU_SHOT"]))
        # several files, one goes wrong half-way: none of them stays
        before = sorted(i["key"] for i in z.call("GET", f"/readin/translations?key={notes['item']}")[1]["items"])
        z.eval("""
          const A = Zotero.Attachments; const real = A.importFromFile; let n = 0;
          A.importFromFile = function (...args) { n += 1; if (n === 2) { A.importFromFile = real; throw new Error("disk full"); } return real.apply(this, args); }; return 1;
        """)
        status, body = z.call("POST", "/readin/attach", {"parentKey": notes["item"], "files": two})
        after = sorted(i["key"] for i in z.call("GET", f"/readin/translations?key={notes['item']}")[1]["items"])
        check("the second of two files fails: the first isn't left behind, so saving again makes no doubles", status == 500 and before == after, (status, body, before, after))
        z.eval("const S = Zotero.__readinYidu.saved; S.close(); S.waiting = []; return 1")
        newer = after
        status, body = z.call("POST", "/readin/open", {"key": newer[0] if newer else ""})
        check("open in Zotero's reader", status == 200 and body.get("ok") is True, (status, body))

        print("menu and reader button")
        found = z.eval("""
          const listeners = Zotero.Reader._registeredListeners.filter((l) => l.pluginID === "yidu@readin.cc");
          return listeners.map((l) => l.type);
        """)
        check("reader toolbar button registered", found == ["renderToolbar"], found)
        check("right-click menu registered", z.ping.get("menu") is True, z.ping)
        # v0.5.1: also run for real (Zotero 9 too): the menu Zotero builds, and the button in an open PDF
        pdf_item = z.eval(f"""
          const parent = new Zotero.Item('journalArticle'); parent.setField('title', 'menu test'); await parent.saveTx();
          const att = await Zotero.Attachments.importFromFile({{ file: {json.dumps(str(sorted(TEST_PDFS.glob("*.pdf"))[0]))}, parentItemID: parent.id }});
          return [parent.id, att.id];""")
        menu_js = """
          const win = Zotero.getMainWindow();
          await win.ZoteroPane.selectItem(%d);
          await win.ZoteroPane.buildItemContextMenu();
          const popup = win.document.getElementById('zotero-itemmenu');
          popup.dispatchEvent(new win.Event('popupshowing'));
          await Zotero.Promise.delay(300);
          return [...popup.querySelectorAll('menuitem.zotero-custom-menu-item, menuitem.readin-yidu-menu')].filter((m) => !m.hidden).map((m) => m.getAttribute('label'));
        """ % pdf_item[0]
        shown = z.eval(menu_js)
        check("right-click a paper with a PDF: one 在 ReadIN 打开", shown == ["在 ReadIN 打开"], shown)
        z.eval("""
          const { AddonManager } = ChromeUtils.importESModule("resource://gre/modules/AddonManager.sys.mjs");
          const addon = await AddonManager.getAddonByID("yidu@readin.cc");
          await addon.disable(); await Zotero.Promise.delay(500); await addon.enable(); await Zotero.Promise.delay(1500);
        """)
        shown = z.eval(menu_js)
        check("plugin restarted (like after an update): still just one, no leftover copy", shown == ["在 ReadIN 打开"], shown)
        # v0.8.1: the menu in Zotero's language: Traditional Chinese (Taiwan wording), Japanese, English
        labels = z.eval("""const Y = Zotero.__readinYidu;
          return ["zh-CN", "zh-TW", "zh-HK", "ja", "ja-JP", "ko", "ko-KR", "en-US", "fr-FR"].map((l) => Y.t("open", l));""")
        check("menu words by Zotero's language (Korean since 0.12.1)", labels == ["在 ReadIN 打开", "在 ReadIN 中開啟", "在 ReadIN 中開啟", "ReadIN で開く", "ReadIN で開く", "ReadIN에서 열기", "ReadIN에서 열기", "Open in ReadIN", "Open in ReadIN"], labels)
        for locale, want in [("zh-TW", "在 ReadIN 中開啟"), ("ja", "ReadIN で開く"), ("en-US", "Open in ReadIN")]:
            shown = z.eval("const saved = Zotero.locale; Zotero.locale = %s; try {%s} finally { Zotero.locale = saved; }" % (json.dumps(locale), menu_js))
            check(f"right-click in a {locale} Zotero: {want}", shown == [want], shown)
        button = z.eval("""
          const reader = await Zotero.Reader.open(%d);
          for (let i = 0; i < 60; i++) {
            const b = reader?._iframeWindow?.document?.querySelector('.readin-yidu-open');
            if (b) { const text = [b.textContent, b.title]; reader.close?.(); return text; }
            await Zotero.Promise.delay(250);
          }
          return null;
        """ % pdf_item[1])
        check("open the PDF: ReadIN button in the reader toolbar", button == ["ReadIN", "在 ReadIN 打开"], button)

        print("web snapshots (v0.7.0)")
        snap = z.eval("""
          const html = '<!DOCTYPE html><html><head><meta charset="utf-8"><title>Snapshot Test</title></head><body><article><h1>Snapshot Test</h1><p>' + 'Reading on the web. '.repeat(40) + '</p></article></body></html>';
          const path = PathUtils.join(PathUtils.tempDir, 'readin-snapshot-test.html');
          await IOUtils.writeUTF8(path, html);
          const parent = new Zotero.Item('webpage'); parent.setField('title', 'A Saved Web Page'); await parent.saveTx();
          const att = await Zotero.Attachments.importFromFile({ file: path, parentItemID: parent.id, contentType: 'text/html' });
          return [parent.key, att.key, parent.id];""")
        status, body = z.call("GET", f"/readin/item?key={snap[0]}")
        check("paper with only a web snapshot: no pdf, the snapshot instead", status == 200 and body["pdf"] is None and (body.get("snapshot") or {}).get("key") == snap[1], body)
        check("the paper lists its snapshot", [x["key"] for x in body["item"].get("snapshots", [])] == [snap[1]], body["item"])
        status, body = z.call("GET", f"/readin/item?key={snap[1]}")
        check("asking for the snapshot itself: that snapshot, under its paper", body["pdf"] is None and body["snapshot"]["key"] == snap[1] and body["item"]["key"] == snap[0], body)
        status, body = z.call("GET", f"/readin/file?key={snap[1]}")
        check("snapshot file: its HTML", status == 200 and b"Snapshot Test" in unb64(body["base64url"]), (status, body.get("filename") if isinstance(body, dict) else body))
        status, body = z.call("GET", f"/readin/annotations?key={snap[1]}")
        check("snapshot annotations: an empty list, not an error", status == 200 and body["annotations"] == [], (status, body))
        status, body = z.call("GET", f"/readin/item?key={notes['item']}")
        check("paper with a PDF: still a PDF, no snapshot", body.get("pdf") and body["pdf"]["key"] in [x["key"] for x in body["item"]["pdfs"]] and body.get("snapshot") is None, body)
        shown = z.eval(menu_js.replace(f"selectItem({pdf_item[0]})", f"selectItem({snap[2]})"))
        check("right-click a paper with only a snapshot: 在 ReadIN 打开", shown == ["在 ReadIN 打开"], shown)

        print("EPUB books (v0.13.0)")
        import tempfile
        import zipfile
        epub_path = Path(tempfile.gettempdir()) / "readin-epub-test.epub"
        if True:
            with zipfile.ZipFile(epub_path, "w") as zf:
                zf.writestr(zipfile.ZipInfo("mimetype"), "application/epub+zip")
                zf.writestr("META-INF/container.xml", '<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
                zf.writestr("OEBPS/content.opf", '<?xml version="1.0"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="id">readin-epub-test</dc:identifier><dc:title>EPUB Test Book</dc:title><dc:language>en</dc:language></metadata><manifest><item id="c1" href="c1.xhtml" media-type="application/xhtml+xml"/></manifest><spine><itemref idref="c1"/></spine></package>')
                zf.writestr("OEBPS/c1.xhtml", '<?xml version="1.0"?><html xmlns="http://www.w3.org/1999/xhtml"><head><title>Chapter 1</title></head><body><h1>Chapter 1</h1><p>' + "Reading a book in ReadIN. " * 30 + '</p></body></html>')
        book = z.eval("""
          const parent = new Zotero.Item('book'); parent.setField('title', 'An EPUB Book'); await parent.saveTx();
          const att = await Zotero.Attachments.importFromFile({ file: %s, parentItemID: parent.id, contentType: 'application/epub+zip' });
          const alone = await Zotero.Attachments.importFromFile({ file: %s, contentType: 'application/epub+zip' });
          return [parent.key, att.key, parent.id, alone.key];""" % (json.dumps(str(epub_path)), json.dumps(str(epub_path))))
        status, body = z.call("GET", f"/readin/item?key={book[0]}")
        check("paper with only an EPUB: no pdf, the epub instead (no snapshot)", status == 200 and body["pdf"] is None and (body.get("epub") or {}).get("key") == book[1] and body.get("snapshot") is None, body)
        check("the paper lists its EPUB", [x["key"] for x in body["item"].get("epubs", [])] == [book[1]], body["item"])
        status, body = z.call("GET", f"/readin/item?key={book[1]}")
        check("asking for the EPUB itself: that EPUB, under its paper", body["pdf"] is None and body["epub"]["key"] == book[1] and body["item"]["key"] == book[0], body)
        status, body = z.call("GET", f"/readin/file?key={book[1]}")
        check("EPUB file: the zip (starts with PK, says application/epub+zip)", status == 200 and unb64(body["base64url"])[:2] == b"PK" and b"application/epub+zip" in unb64(body["base64url"])[:80], (status, body.get("filename") if isinstance(body, dict) else body))
        status, body = z.call("GET", f"/readin/annotations?key={book[1]}")
        check("EPUB annotations: an empty list, not an error", status == 200 and body["annotations"] == [], (status, body))
        status, body = z.call("GET", "/readin/items")
        listed = {x["key"]: x for x in body["items"]}
        check("the item list shows the EPUB book and a standalone EPUB", book[0] in listed and listed[book[0]]["epubs"] and book[3] in listed and listed[book[3]]["epubs"][0]["key"] == book[3], [k for k in listed][:20])
        status, body = z.call("GET", f"/readin/item?key={notes['item']}")
        check("paper with a PDF: still the PDF, no epub", body.get("pdf") and body.get("epub") is None, body)
        shown = z.eval(menu_js.replace(f"selectItem({pdf_item[0]})", f"selectItem({book[2]})"))
        check("right-click a paper with only an EPUB: 在 ReadIN 打开", shown == ["在 ReadIN 打开"], shown)

        print("a linked file whose path this computer can't read (v0.15.1)")
        before = z.call("GET", "/readin/items")[1]["items"]
        odd = z.eval(r"""
          const lib = Zotero.Libraries.userLibraryID; const out = [];
          for (const [title, path] of [["A Windows path", "D:\\论文\\某篇.pdf"], ["A network drive", "\\\\nas\\papers\\x.pdf"], ["A bare path", "papers/y.pdf"]]) {
            const paper = new Zotero.Item("journalArticle"); paper.libraryID = lib; paper.setField("title", title); await paper.saveTx();
            const att = new Zotero.Item("attachment"); att.libraryID = lib; att.parentID = paper.id; att.attachmentLinkMode = Zotero.Attachments.LINK_MODE_LINKED_FILE;
            att.attachmentContentType = "application/pdf"; att.setField("title", "PDF"); att.attachmentPath = path; await att.saveTx();
            let throws = false; try { att.attachmentFilename; } catch (e) { throws = true; }
            out.push([paper.key, att.key, throws]);
          }
          return out;""")
        check("Zotero itself throws for these file names", all(row[2] for row in odd), odd)
        status, body = z.call("GET", "/readin/items")
        listed = {x["key"]: x for x in body.get("items", [])}
        check("the list still has every paper, the odd ones too", status == 200 and len(listed) == len(before) + 3 and "skipped" not in body, (status, len(before), len(listed), body.get("error")))
        check("their file names come from the end of the path", [listed[row[0]]["pdfs"][0]["filename"] for row in odd if row[0] in listed] == ["某篇.pdf", "x.pdf", "y.pdf"], [listed.get(row[0], {}).get("pdfs") for row in odd])
        status, body = z.call("GET", f"/readin/item?key={odd[0][1]}")
        check("one of them asked for by itself: answered, not an error", status == 200 and body["pdf"]["filename"] == "某篇.pdf", (status, body))
        status, body = z.call("GET", f"/readin/file?key={odd[0][1]}")
        check("its PDF: 404, not on this computer", status == 404 and "not on this computer" in body.get("error", ""), (status, body))
        z.eval(f"""const b = Zotero.__readinYidu.bridge; Zotero.__describe = b.describe;
          b.describe = function (item) {{ if (item.key === "{odd[1][0]}") throw new Error("broken on purpose"); return Zotero.__describe.call(this, item); }}; return true;""")
        status, body = z.call("GET", "/readin/items")
        keys = [x["key"] for x in body.get("items", [])]
        check("a paper that can't be described is left out, the others stay, and the answer says so", status == 200 and len(keys) == len(before) + 2 and odd[1][0] not in keys and body.get("skipped") == 1, (status, len(keys), body.get("skipped"), body.get("error")))
        z.eval("Zotero.__readinYidu.bridge.describe = Zotero.__describe; delete Zotero.__describe; return true;")
        z.eval(f"""for (const key of {json.dumps([row[0] for row in odd])}) await Zotero.Items.getByLibraryAndKey(Zotero.Libraries.userLibraryID, key).eraseTx(); return true;""")

        print("rename a paper from ReadIN (v0.8.0)")
        plain = seeded["A Paper Without Its PDF"]
        z.eval(f'''const item = Zotero.Items.getByLibraryAndKey(Zotero.Libraries.userLibraryID, "{plain['item']}");
          item.setCreators([...item.getCreators(), {{ firstName: "Eve", lastName: "Editor", creatorType: "editor" }}]); await item.saveTx(); return true;''')
        fields = lambda key: z.eval(f'''const item = Zotero.Items.getByLibraryAndKey(Zotero.Libraries.userLibraryID, "{key}");
          return {{ title: item.getField("title"), date: item.getField("date"), journal: item.getField("publicationTitle"),
            creators: item.getCreatorsJSON().map((c) => [c.creatorType, c.firstName || "", c.lastName || c.name || ""]) }};''')
        status, body = z.call("POST", "/readin/item/update", {"key": plain["item"], "title": "  A Paper  With a Better Title "})
        got = fields(plain["item"])
        check("title only: written (spaces tidied), nothing else touched", status == 200 and body.get("changed") is True and got["title"] == "A Paper With a Better Title"
              and got["date"] == "2020" and got["journal"] == "Nowhere Journal" and got["creators"] == [["author", "Dan", "Lee"], ["editor", "Eve", "Editor"]], (status, body, got))
        check("answers the item like /readin/items (with its CSL)", body.get("item", {}).get("csl", {}).get("title") == "A Paper With a Better Title", body)
        status, body = z.call("POST", "/readin/item/update", {"key": plain["item"], "creators": [{"firstName": "Dana", "lastName": "Lee"}, {"name": "Reading Lab"}], "date": "2021"})
        got = fields(plain["item"])
        check("authors and year: authors replaced, the editor stays", status == 200 and got["creators"] == [["author", "Dana", "Lee"], ["author", "", "Reading Lab"], ["editor", "Eve", "Editor"]]
              and got["date"] == "2021" and got["title"] == "A Paper With a Better Title", got)
        status, body = z.call("POST", "/readin/item/update", {"key": plain["item"], "title": "A Paper With a Better Title"})
        check("same title again: nothing to save", status == 200 and body.get("changed") is False, body)
        status, body = z.call("POST", "/readin/item/update", {"key": plain["item"], "title": "   "})
        check("empty title refused", status == 400, (status, body))
        status, body = z.call("POST", "/readin/item/update", {"key": "ZZZZ2345", "title": "x"})
        check("unknown item: 404", status == 404, (status, body))
        loose = seeded["standalone"]
        status, body = z.call("POST", "/readin/item/update", {"key": loose["item"], "title": "A Loose PDF Renamed", "date": "1999"})
        title = z.eval(f'return Zotero.Items.getByLibraryAndKey(Zotero.Libraries.userLibraryID, "{loose["item"]}").getField("title")')
        check("a PDF without a parent: just its title", status == 200 and title == "A Loose PDF Renamed", (status, body, title))
        status, _ = z.call("POST", "/readin/item/update", {"key": plain["item"], "title": "Hacked"}, origin="https://evil.example.org")
        check("other website can't rename", status == 403 and fields(plain["item"])["title"] == "A Paper With a Better Title", status)

        print("adding a paper found from a reference (v0.9.0)")
        csl = {"type": "article-journal", "title": "Deep learning", "container-title": "Nature", "author": [{"family": "LeCun", "given": "Yann"}, {"family": "Bengio", "given": "Yoshua"}],
               "issued": {"date-parts": [[2015]]}}
        z.eval("Zotero.__readinYidu.lastFind = null; return true;")
        status, body = z.call("POST", "/readin/add", {"doi": "10.1038/nature14539", "csl": csl, "near": plain["item"]})
        new_key = body.get("key", "")
        added = z.eval(f'''const item = Zotero.Items.getByLibraryAndKey(Zotero.Libraries.userLibraryID, "{new_key}");
          return item ? {{ title: item.getField("title"), doi: item.getField("DOI"), journal: item.getField("publicationTitle"), date: item.getField("date"),
            authors: item.getCreatorsJSON().map((c) => c.lastName), collections: item.getCollections().map((id) => Zotero.Collections.get(id).key),
            type: Zotero.ItemTypes.getName(item.itemTypeID) }} : null;''') if new_key else None
        check("new paper made from what ReadIN found (title, journal, year, authors, DOI)", status == 200 and body.get("exists") is False and added
              and added["title"] == "Deep learning" and added["doi"] == "10.1038/nature14539" and added["journal"] == "Nature" and added["date"] == "2015"
              and added["authors"] == ["LeCun", "Bengio"] and added["type"] == "journalArticle", (status, body, added))
        check("put in the same collection as the paper being read", body.get("collection") is True and added and added["collections"] == [plain["collection"]], (body, added, plain["collection"]))
        check("Zotero is asked to find its PDF", z.eval("return Zotero.__readinYidu.lastFind") == new_key, z.eval("return Zotero.__readinYidu.lastFind"))
        status, body = z.call("POST", "/readin/add", {"doi": "https://doi.org/10.1038/NATURE14539", "csl": csl})
        check("same DOI again (other case, as a link): already there, nothing added", status == 200 and body.get("exists") is True and body.get("key") == new_key, body)
        status, body = z.call("POST", "/readin/add", {"doi": "10.5555/no-near-123", "csl": {"title": "A Paper Without a Home"}, "near": "ZZZZ2345"})
        home = z.eval(f'return Zotero.Items.getByLibraryAndKey(Zotero.Libraries.userLibraryID, "{body.get("key", "")}")?.getCollections().length ?? -1')
        check("unknown paper being read: added, just not in a collection", status == 200 and body.get("collection") is False and home == 0, (status, body, home))
        status, body = z.call("POST", "/readin/add", {"doi": "not a doi", "csl": csl})
        check("bad DOI refused", status == 400, (status, body))
        status, body = z.call("POST", "/readin/add", {"doi": "10.5555/untitled-1", "csl": {"title": "  "}})
        check("no title refused", status == 400, (status, body))
        status, _ = z.call("POST", "/readin/add", {"doi": "10.5555/evil-1", "csl": {"title": "Spam"}}, origin="https://evil.example.org")
        check("other website can't add", status == 403, status)

        print("adding a paper into the collection chosen in ReadIN (v0.22.0)")
        cols = {c["name"]: c for c in z.call("GET", "/readin/collections")[1]["collections"]}
        kid = z.eval(f"""const c = new Zotero.Collection({{ name: "里层 · a < b", libraryID: Zotero.Libraries.userLibraryID }}); c.parentKey = "{plain["collection"]}"; await c.saveTx(); return c.key;""")
        other = next(c["key"] for c in cols.values() if c["key"] != plain["collection"])
        where = lambda key: sorted(z.eval(f"""const item = Zotero.Items.getByLibraryAndKey(Zotero.Libraries.userLibraryID, "{key}"); return item.getCollections().map((id) => Zotero.Collections.get(id).key);"""))
        size = lambda: z.eval("const s = new Zotero.Search(); s.libraryID = Zotero.Libraries.userLibraryID; s.addCondition('itemType', 'isNot', 'annotation'); return (await s.search()).length;")
        status, body = z.call("POST", "/readin/add", {"doi": "10.5555/into.1", "csl": {"title": "Put Where I Said"}, "near": plain["item"], "into": kid})
        chosen_key = body.get("key", "")
        check("a new paper goes into the chosen one (a collection inside another), not next to the paper being read", status == 200 and body.get("exists") is False
              and body.get("collection") is True and body.get("collectionName") == "里层 · a < b" and where(chosen_key) == [kid], (status, body, chosen_key and where(chosen_key), kid))
        before = size()
        stamp = lambda key: z.eval(f"""const i = Zotero.Items.getByLibraryAndKey(Zotero.Libraries.userLibraryID, "{key}"); return [i.dateModified, i.getField("title"), i.getAttachments().length];""")
        was = stamp(chosen_key)
        status, body = z.call("POST", "/readin/add", {"doi": "10.5555/INTO.1", "csl": {"title": "Another Title"}, "into": other})
        check("already in Zotero: put in the chosen one too, still in the old one, not added twice, the item itself unchanged", status == 200 and body.get("exists") is True and body.get("put") is True
              and body.get("collectionName") and where(chosen_key) == sorted([kid, other]) and size() == before and stamp(chosen_key) == was, (status, body, where(chosen_key), was, stamp(chosen_key)))
        status, body = z.call("POST", "/readin/add", {"doi": "10.5555/into.1", "csl": {"title": "x"}, "into": other})
        check("already in that one: nothing to do, and it says so", status == 200 and body.get("exists") is True and body.get("put") is False and where(chosen_key) == sorted([kid, other]), (status, body))
        status, body = z.call("POST", "/readin/add", {"doi": "10.5555/into.1", "csl": {"title": "x"}, "near": plain["item"]})
        check("already in Zotero and nothing chosen: left where it is, as before", status == 200 and body.get("exists") is True and "put" not in body and where(chosen_key) == sorted([kid, other]), (status, body))
        status, body = z.call("POST", "/readin/add", {"doi": "10.5555/into.2", "csl": {"title": "Next To It"}, "near": plain["item"]})
        check("nothing chosen: next to the paper being read as before, and now it says which collection", status == 200 and where(body["key"]) == [plain["collection"]]
              and cols.get(body.get("collectionName"), {}).get("key") == plain["collection"], (status, body))
        before = size()
        for bad in ("ZZZZ2345", "' OR 1=1", 7):
            status, body = z.call("POST", "/readin/add", {"doi": "10.5555/into.3", "csl": {"title": "Nowhere"}, "into": bad})
            check(f"a collection that isn't there ({bad!r}): refused, nothing written", status == 404 and "collection" in body.get("error", "") and size() == before, (status, body))
        z.eval(f"""const c = Zotero.Collections.getByLibraryAndKey(Zotero.Libraries.userLibraryID, "{kid}"); c.deleted = true; await c.saveTx(); return true;""")
        status, body = z.call("POST", "/readin/add", {"doi": "10.5555/into.4", "csl": {"title": "In the Bin"}, "into": kid})
        check("a collection in Zotero's trash: refused, nothing written", status == 404 and size() == before, (status, body))
        listed = [c["key"] for c in z.call("GET", "/readin/collections")[1]["collections"]]
        check("and ReadIN isn't offered it", kid not in listed, listed)

        print("adding a paper with the PDF ReadIN already has (v0.15.0)")
        pdf_bytes = (TEST_PDFS / "长文档测试-20页.pdf").read_bytes()
        other_bytes = (TEST_PDFS / "中文测试-城市绿地.pdf").read_bytes()
        b64 = lambda raw: base64.urlsafe_b64encode(raw).decode().rstrip("=")
        # the pane that says which collection is selected: a stand-in, so the test doesn't depend on the window
        z.eval(f"""Zotero.__pane = Zotero.getActiveZoteroPane;
          Zotero.__picked = [];
          Zotero.__selected = Zotero.Collections.getByLibraryAndKey(Zotero.Libraries.userLibraryID, "{plain["collection"]}");
          Zotero.getActiveZoteroPane = () => ({{ getSelectedCollection: () => {{ if (Zotero.__selected === "many") throw new Error("several"); return Zotero.__selected; }},
            selectItem: async (id) => {{ Zotero.__picked.push(Zotero.Items.get(id).key); }} }});
          Zotero.__readinYidu.lastFind = null; return true;""")

        def look(key):
            return z.eval(f"""const item = Zotero.Items.getByLibraryAndKey(Zotero.Libraries.userLibraryID, "{key}");
              if (!item) return null;
              const atts = Zotero.Items.get(item.getAttachments());
              const out = [];
              for (const a of atts) {{ const path = await a.getFilePathAsync(); out.push({{ key: a.key, title: a.getField("title"), name: a.attachmentFilename, type: a.attachmentContentType, size: (await IOUtils.stat(path)).size, tags: a.getTags().map((t) => t.tag) }}); }}
              return {{ title: item.getField("title"), doi: item.getField("DOI"), journal: item.getField("publicationTitle"), date: item.getField("date"), url: item.getField("url"),
                creators: item.getCreatorsJSON(), collections: item.getCollections().map((id) => Zotero.Collections.get(id).key), atts: out }};""")

        count = lambda: z.eval("const s = new Zotero.Search(); s.libraryID = Zotero.Libraries.userLibraryID; s.addCondition('itemType', 'isNot', 'annotation'); return (await s.search()).length;")
        web = {"type": "article-journal", "title": "Reading on the Web", "container-title": "Journal of Browsers", "URL": "https://example.org/a", "author": [{"family": "Okada", "given": "Mei"}],
               "issued": {"date-parts": [[2024]]}}
        status, body = z.call("POST", "/readin/add", {"doi": "10.5555/web.1", "csl": web, "selected": True, "file": {"name": "Reading on the Web.pdf", "base64url": b64(pdf_bytes)}})
        web_key, web_pdf = body.get("key", ""), body.get("pdf", "")
        got = look(web_key)
        check("item and PDF both saved", status == 200 and body.get("exists") is False and body.get("added") is True and body.get("same") is True and got and got["title"] == "Reading on the Web"
              and got["doi"] == "10.5555/web.1" and got["url"] == "https://example.org/a" and [a["key"] for a in got["atts"]] == [web_pdf] and got["atts"][0]["size"] == len(pdf_bytes), (status, body, got))
        check("the PDF is titled and named like Zotero does it, no ReadIN tag", got["atts"][0]["title"] == "PDF" and got["atts"][0]["type"] == "application/pdf"
              and "Okada" in got["atts"][0]["name"] and "2024" in got["atts"][0]["name"] and got["atts"][0]["tags"] == [], got["atts"])
        check("in the collection selected in Zotero, and says its name", got["collections"] == [plain["collection"]] and body.get("collection") is True and body.get("collectionName") in ("论文", "方法"), (body, got["collections"]))
        check("Zotero isn't asked to find a PDF (we have it)", z.eval("return Zotero.__readinYidu.lastFind") is None)
        status, listed = z.call("GET", "/readin/item?key=" + web_pdf)
        check("it opens like any other paper (/readin/item by its PDF)", status == 200 and listed.get("pdf", {}).get("key") == web_pdf, (status, listed))
        before = count()
        status, body = z.call("POST", "/readin/add", {"doi": "10.5555/WEB.1", "csl": web, "selected": True, "file": {"name": "x.pdf", "base64url": b64(pdf_bytes)}})
        check("the same paper again: nothing added, says it is the same file", status == 200 and body.get("exists") is True and body.get("same") is True and body.get("pdf") == web_pdf and body.get("added") is False and count() == before, (status, body))
        status, body = z.call("POST", "/readin/add", {"doi": "10.5555/web.1", "csl": web, "file": {"name": "x.pdf", "base64url": b64(other_bytes)}})
        check("another version of its PDF: Zotero's own PDF is left alone", status == 200 and body.get("exists") is True and body.get("same") is False and body.get("pdf") == web_pdf and count() == before, (status, body))
        bare = next(i for i in z.eval("return Zotero.Items.getAll(Zotero.Libraries.userLibraryID, true).then((all) => all.filter((i) => i.isRegularItem() && i.getField('DOI') === '10.5555/no-near-123').map((i) => i.key))"))
        status, body = z.call("POST", "/readin/add", {"doi": "10.5555/no-near-123", "csl": {"title": "Something Else"}, "selected": True, "file": {"name": "x.pdf", "base64url": b64(other_bytes)}})
        got = look(bare)
        check("already there without a PDF: the PDF is added, the item isn't changed or moved", status == 200 and body.get("exists") is True and body.get("added") is True and body.get("key") == bare and got["title"] == "A Paper Without a Home"
              and got["collections"] == [] and [a["key"] for a in got["atts"]] == [body.get("pdf")], (status, body, got))
        zh = {"type": "article-journal", "title": "数字人文视角下的古籍整理与利用", "container-title": "图书情报工作", "author": [{"family": "李", "given": "明"}], "issued": {"date-parts": [[2022]]}}
        z.eval("Zotero.__selected = 'many'; return true;")
        status, body = z.call("POST", "/readin/add", {"csl": zh, "selected": True, "file": {"name": "古籍.pdf", "base64url": b64(other_bytes)}})
        zh_key = body.get("key", "")
        got = look(zh_key)
        check("no DOI (a Chinese journal): saved with title, author, journal; several collections selected -> My Library", status == 200 and body.get("exists") is False and got and got["title"] == zh["title"] and got["journal"] == "图书情报工作"
              and got["doi"] == "" and got["creators"][0]["lastName"] == "李" and got["collections"] == [] and body.get("collection") is False and body.get("collectionName") == "" and len(got["atts"]) == 1, (status, body, got))
        before = count()
        status, body = z.call("POST", "/readin/add", {"csl": {**zh, "title": "数字人文视角下的古籍整理与利用 "}, "file": {"name": "古籍.pdf", "base64url": b64(other_bytes)}})
        check("no DOI, same title, author and year: already there", status == 200 and body.get("exists") is True and body.get("key") == zh_key and body.get("same") is True and count() == before, (status, body))
        status, body = z.call("POST", "/readin/add", {"csl": {**zh, "issued": {"date-parts": [[2019]]}}, "file": {"name": "古籍.pdf", "base64url": b64(other_bytes)}})
        check("same title, another year: another paper", status == 200 and body.get("exists") is False and body.get("key") != zh_key, (status, body))
        status, body = z.call("POST", "/readin/add", {"doi": "10.5555/zh.1", "csl": {**zh, "DOI": "10.5555/zh.1"}, "file": {"name": "古籍.pdf", "base64url": b64(other_bytes)}})
        check("we know its DOI, Zotero's copy has none: same paper, not added twice", status == 200 and body.get("exists") is True and body.get("key") == zh_key, (status, body))
        status, body = z.call("POST", "/readin/add", {"doi": "10.5555/other.9", "csl": {**web, "DOI": "10.5555/other.9"}, "file": {"name": "x.pdf", "base64url": b64(pdf_bytes)}})
        check("same title but both have a DOI and they differ: another paper", status == 200 and body.get("exists") is False, (status, body))
        # Every Zotero on this Mac shares this folder: another test running now, or one that was stopped halfway, may have files there
        TEMP = "const out = []; for (const c of await IOUtils.getChildren(Zotero.getTempDirectory().path)) if (/readin-/.test(c)) out.push(c); return out;"
        others = z.eval(TEMP)
        before = count()
        status, body = z.call("POST", "/readin/add", {"csl": zh, "file": {"name": "x.pdf", "base64url": b64(b"<html>Please sign in</html>")}})
        check("not a PDF: refused, nothing written", status == 400 and count() == before, (status, body))
        status, body = z.call("POST", "/readin/add", {"csl": {}, "file": {"name": "x.pdf", "base64url": b64(pdf_bytes)}})
        check("no DOI and no title: refused", status == 400 and count() == before, (status, body))
        z.eval("Zotero.__import = Zotero.Attachments.importFromFile; Zotero.Attachments.importFromFile = async () => { throw new Error('disk full'); }; return true;")
        status, body = z.call("POST", "/readin/add", {"doi": "10.5555/disk.1", "csl": {"title": "The Disk Was Full"}, "file": {"name": "x.pdf", "base64url": b64(pdf_bytes)}})
        check("the PDF can't be written: no item left behind without it", status >= 400 and count() == before, (status, body, before, count()))
        z.eval("Zotero.Attachments.importFromFile = Zotero.__import; return true;")
        left = [f for f in z.eval(TEMP) if f not in others]
        check("no temporary files left", left == [], left)
        two = z.eval("""const add = () => Zotero.__readinYidu.bridge.oneAtATime(() => Zotero.__readinYidu.bridge.addPaper({ doi: "10.5555/twice.1", csl: { title: "Added From Two Tabs" } }));
          const [a, b] = await Promise.all([add(), add()]); return [a.key === b.key, a.exists, b.exists];""")
        check("two tabs adding it at the same moment: one item", two == [True, False, True], two)
        status, body = z.call("POST", "/readin/open", {"key": web_key})
        check("show in Zotero: an item is selected in the library", status == 200 and z.eval("return Zotero.__picked") == [web_key], (status, body))
        z.eval("Zotero.getActiveZoteroPane = Zotero.__pane; return true;")

        print("a highlight that runs onto the next page (v0.15.0)")
        lines = [[60, 60, 300, 72], [60, 46, 300, 58]]
        over = [[60, 700, 200, 712]]
        status, body = z.call("POST", "/readin/annotations/save", {"attachmentKey": web_pdf, "annotation": {"type": "highlight", "text": "across two pages", "color": "#ffd400", "pageIndex": 0, "rects": lines, "nextPageRects": over, "top": 700}})
        cross = body.get("key", "")
        place = lambda key: next((a["position"] for a in z.call("GET", "/readin/annotations?key=" + web_pdf)[1]["annotations"] if a["key"] == key), None)
        check("drawn on both pages (nextPageRects, like Zotero's own)", status == 200 and place(cross) == {"pageIndex": 0, "rects": lines, "nextPageRects": over}, (status, body, place(cross)))
        z.call("POST", "/readin/annotations/save", {"attachmentKey": web_pdf, "annotation": {"key": cross, "type": "highlight", "text": "across two pages", "comment": "hm", "color": "#5fb236", "pageIndex": 0, "rects": lines}})
        check("an older ReadIN changes its color: the second half stays", place(cross).get("nextPageRects") == over, place(cross))
        z.call("POST", "/readin/annotations/save", {"attachmentKey": web_pdf, "annotation": {"key": cross, "type": "highlight", "text": "one page", "color": "#5fb236", "pageIndex": 0, "rects": lines, "nextPageRects": []}})
        check("shortened to one page: the second half goes", "nextPageRects" not in place(cross), place(cross))
        status, _ = z.call("POST", "/readin/annotations/save", {"attachmentKey": web_pdf, "annotation": {"type": "highlight", "text": "x", "pageIndex": 0, "rects": lines, "nextPageRects": [["a", 1, 2, 3]]}})
        check("bad second half refused", status == 400, status)

        print("turning the plugin off removes the doors")
        z.eval("""
          const { AddonManager } = ChromeUtils.importESModule("resource://gre/modules/AddonManager.sys.mjs");
          const addon = await AddonManager.getAddonByID("yidu@readin.cc");
          await addon.disable();
        """)
        status, _ = z.call("GET", "/readin/ping")
        check("after disabling: 404", status == 404, status)
        gone = z.eval('return Zotero.Reader._registeredListeners.filter((l) => l.pluginID === "yidu@readin.cc").length')
        check("after disabling: reader button gone", gone == 0, gone)

    print("never connected, in mainland China's time zone: open the mainland version (v0.1.2)")
    with TestZotero(port=PORT + 10, tz="Asia/Shanghai") as cn:
        check("Asia/Shanghai: default is the mainland site", cn.ping["site"] == "https://cn-beta.anqapdf.app", cn.ping)
        check("another Zotero has another mark", re.fullmatch(r"[A-Za-z0-9]{24}", cn.ping.get("mark", "")) and cn.ping["mark"] != mark, cn.ping)
        cn.call("POST", "/readin/hello", {})
        status, body = cn.call("GET", "/readin/ping")
        check("Asia/Shanghai: after connecting from the international site, open that one", body["site"] == "https://beta.anqapdf.app", body)

    print(f"\n{'all passed' if not failures else str(len(failures)) + ' failed'} in {time.time() - started:.0f} s")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
