"""Papers whose PDF isn't on this computer (v0.24.0, ReadIN requirement 1546): which ones, why, and having Zotero download one.
A throwaway Zotero on a port of its own, with a stand-in for Zotero's cloud (no account, no network); about 15 seconds.

    python3 dev/test_files.py        YIDU_ZOTERO_APP=/path/to/Zotero.app python3 dev/test_files.py
"""

import json
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from zotero_kit import PORT, TestZotero  # noqa: E402

failures = []


def check(name, ok, detail=""):
    print(("  ok   " if ok else "  FAIL ") + name + ("" if ok else f"  -> {detail}"))
    if not ok:
        failures.append(name)


started = time.time()
with TestZotero(port=PORT + 431) as z:
    print(f"test Zotero {z.ping['zotero']}, plugin {z.ping['version']}")
    if z.ping["version"] != json.loads((Path(__file__).resolve().parent.parent / "manifest.json").read_text())["version"]:
        sys.exit("another test Zotero answers on this port: nothing was tested")
    check("ping says API 19 or later", z.ping["api"] >= 19, z.ping)
    seeded = {row["title"]: row for row in z.seed()}
    pdfs = {title: row["pdf"] for title, row in seeded.items() if row["pdf"]}
    notes, green, long_doc = (pdfs[t] for t in ("Notes on Reading: How Annotation Shapes Memory", "城市绿地与居民健康的关系", "A Twenty-Page Study of Long Documents"))

    def ask(keys):
        status, body = z.call("POST", "/readin/files", {"keys": keys})
        return status, {m["key"]: m["why"] for m in (body or {}).get("missing", [])}, body

    def fetch(key):
        return z.call("POST", "/readin/files/fetch", {"key": key})

    status, missing, body = ask(list(pdfs.values()))
    check("everything is here: nothing missing", status == 200 and missing == {} and body["checked"] == len(pdfs), body)

    # Take two files away, as on a computer that keeps files "as needed"; remember what was in them
    z.eval(f"""
      Zotero.__saved = {{}};
      for (const key of {json.dumps([notes, green])}) {{
        const att = Zotero.Items.getByLibraryAndKey(Zotero.Libraries.userLibraryID, key);
        const path = await att.getFilePathAsync();
        Zotero.__saved[key] = {{ path, bytes: await IOUtils.read(path) }};
        await IOUtils.remove(path);
      }}
      return true;""")
    status, missing, body = ask(list(pdfs.values()))
    check("never uploaded from here: gone, not 'in the cloud'", missing == {notes: "gone", green: "gone"}, body)
    z.eval(f"""
      const L = Zotero.Sync.Storage.Local;
      for (const key of {json.dumps([notes, green])}) {{
        const att = Zotero.Items.getByLibraryAndKey(Zotero.Libraries.userLibraryID, key);
        att.attachmentSyncState = L.SYNC_STATE_TO_DOWNLOAD;
        await att.saveTx({{ skipAll: true }});
      }}
      return true;""")
    status, missing, body = ask([notes])
    check("in the cloud, but this Zotero has no account: nosync", missing == {notes: "nosync"}, body)
    check("...asked to download it: the same reason", fetch(notes)[1] == {"ok": False, "why": "nosync"}, fetch(notes))

    # An account, and a stand-in for the download itself
    z.eval("""
      Zotero.__real = { user: Zotero.Users.getCurrentUserID, key: Zotero.Sync.Data.Local.getAPIKey, down: Zotero.Sync.Runner.downloadFile, offline: Zotero.HTTP.browserIsOffline };
      Zotero.Users.getCurrentUserID = () => 1;
      Zotero.Prefs.set("sync.storage.enabled", true);
      Zotero.HTTP.browserIsOffline = () => false;
      Zotero.Sync.Data.Local.getAPIKey = async () => Zotero.__apiKey;
      Zotero.__apiKey = ""; Zotero.__asked = []; Zotero.__how = "ok";
      Zotero.Sync.Runner.downloadFile = async (att) => {
        Zotero.__asked.push(att.key);
        await Zotero.Promise.delay(400);
        if (Zotero.__how === "throw") throw new Error("You have reached your quota");
        if (Zotero.__how === "nothing") return new Zotero.Sync.Storage.Result();
        if (Zotero.__how === "false") return false;
        const { path, bytes } = Zotero.__saved[att.key];
        await IOUtils.write(path, bytes);
        return new Zotero.Sync.Storage.Result({ localChanges: true });
      };
      return true;""")
    status, missing, body = ask([notes, green, long_doc, "ZZZZZZZZ"])
    check("in the cloud; an unknown key doesn't break the list", status == 200 and missing == {notes: "cloud", green: "cloud"} and body["checked"] == 3, body)
    check("Zotero isn't signed in: account", fetch(notes)[1] == {"ok": False, "why": "account"})
    z.eval('Zotero.__apiKey = "test"; return true;')
    for how, why in (("nothing", "notthere"), ("throw", "failed"), ("false", "notthere")):
        z.eval(f'Zotero.__how = "{how}"; return true;')
        status, body = fetch(notes)
        check(f"download came to nothing ({how}): {why}", status == 200 and body["ok"] is False and body["why"] == why, body)
        if how == "throw":
            check("...with Zotero's own reason", "quota" in body.get("message", ""), body)
    z.eval('Zotero.Prefs.set("sync.storage.protocol", "webdav"); return true;')
    check("WebDAV not verified: webdav", fetch(notes)[1]["why"] == "webdav")
    z.eval('Zotero.Prefs.set("sync.storage.protocol", "zotero"); Zotero.HTTP.browserIsOffline = () => true; return true;')
    check("no network: offline", fetch(notes)[1]["why"] == "offline")
    z.eval('Zotero.HTTP.browserIsOffline = () => false; Zotero.__how = "ok"; Zotero.__asked = []; return true;')

    answers = []
    both = [threading.Thread(target=lambda: answers.append(fetch(notes))) for _ in range(2)]
    [t.start() for t in both], [t.join() for t in both]
    check("asked twice at once: both say it's here, downloaded once", [a[1].get("ok") for a in answers] == [True, True] and z.eval("return Zotero.__asked;") == [notes], (answers, z.eval("return Zotero.__asked;")))
    status, body = z.call("GET", "/readin/file?key=" + notes)
    check("the PDF can be read now", status == 200 and body["size"] > 500, status)
    check("asked again: already here", fetch(notes)[1] == {"ok": True, "already": True})
    status, missing, body = ask(list(pdfs.values()))
    check("only the other one is still missing", missing == {green: "cloud"}, body)
    check("no sizes unless asked for", "sizes" not in body, body)
    sized = z.call("POST", "/readin/files", {"keys": list(pdfs.values()), "sizes": True})[1]
    real = z.eval(f"""
      const out = {{}};
      for (const key of {json.dumps([k for k in pdfs.values() if k != green])}) {{
        const att = Zotero.Items.getByLibraryAndKey(Zotero.Libraries.userLibraryID, key);
        out[key] = (await IOUtils.stat(await att.getFilePathAsync())).size;
      }}
      return out;""")
    check("asked for sizes: bytes of the ones that are here, none for the missing one", sized["sizes"] == real and sized["missing"] == [{"key": green, "why": "cloud"}], sized)

    # A file kept somewhere else on the disk (ZotMoov, Zotfile): Zotero never uploads it
    linked = z.eval(f"""
      const dir = PathUtils.join(Zotero.getTempDirectory().path, "elsewhere");
      await IOUtils.makeDirectory(dir, {{ ignoreExisting: true }});
      const file = PathUtils.join(dir, "linked.pdf");
      await IOUtils.write(file, Zotero.__saved["{notes}"].bytes);
      const paper = Zotero.Items.getByLibraryAndKey(Zotero.Libraries.userLibraryID, "{seeded['A Paper Without Its PDF']['item']}");
      const att = await Zotero.Attachments.linkFromFile({{ file, parentItemID: paper.id }});
      Zotero.__file = file;
      return att.key;""")
    check("a linked file that is here: nothing missing", ask([linked])[1] == {})
    z.eval("await IOUtils.remove(Zotero.__file); return true;")
    check("...gone from its place: linked", ask([linked])[1] == {linked: "linked"})
    z.eval("Zotero.__asked = []; return true;")
    check("...asked to download it: linked, and Zotero isn't asked", fetch(linked)[1] == {"ok": False, "why": "linked"} and z.eval("return Zotero.__asked;") == [])

    check("no keys: 400", z.call("POST", "/readin/files", {})[0] == 400)
    check("not an attachment: 400", fetch(seeded["城市绿地与居民健康的关系"]["item"])[0] == 400)
    check("unknown key: 404", fetch("ZZZZZZZZ")[0] == 404)
    check("another web page: turned away", z.call("POST", "/readin/files", {"keys": [notes]}, origin="https://example.com")[0] == 403)
    check("the list of papers is as before (no new fields)", all(set(p) <= {"key", "filename", "linkMode", "si", "translation"} for row in z.call("GET", "/readin/items")[1]["items"] for p in row["pdfs"]))
    began = time.time()
    status, _, body = ask([notes, green, long_doc] * 700)
    check(f"2,100 papers: {time.time() - began:.1f} s", status == 200 and time.time() - began < 5, body.get("checked"))
    began = time.time()
    status, body = z.call("POST", "/readin/files", {"keys": [notes, green, long_doc] * 100, "sizes": True})
    check(f"300 papers with sizes: {time.time() - began:.1f} s", status == 200 and time.time() - began < 5, body.get("checked"))

print(f"\n{'all passed' if not failures else str(len(failures)) + ' failed'} in {time.time() - started:.0f} s")
sys.exit(1 if failures else 0)
