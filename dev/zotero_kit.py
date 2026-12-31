"""A throwaway Zotero for tests.

Starts Zotero with its own profile, its own data folder and its own port (no window), installs
ReadIN 译读 plus the test kit, and never touches the Zotero you use every day: it runs a copy of it (see own_copy).

    with TestZotero() as z:
        z.call("GET", "/readin/ping")
        z.eval("return Zotero.version")
"""

import json
import os
import plistlib
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TESTKIT = REPO / "dev" / "testkit"
TEST_PDFS = REPO / "dev" / "test-pdfs"
ORIGIN = "https://beta.anqapdf.app"
PATIENCE = int(os.environ.get("YIDU_WAIT") or 60)  # seconds; a very busy Mac needs longer (YIDU_WAIT=240)
PORT = int(os.environ.get("YIDU_PORT") or 23139)  # never 23119; tests that need another one count on from here, so two can run at once

COPIES = Path.home() / "Library" / "Caches" / "readin-test-zotero"


def own_copy(app):
    """The Zotero in /Applications -> a copy only tests use; any other path stays as it is.

    2026-12-31: the everyday Zotero had an update waiting for its next start. A test started the same program, picked that
    update up, and the updater stood ready to replace the app while the person had it open. Zotero keeps its updates by where
    it is installed, so a copy never sees them. One copy per version (an instant clone on APFS).

    macOS lists every app it has started, whatever its folder is called, and could then open zotero:// links and .ris files
    with the copy. So the copy says it opens nothing, has a name of its own, and leaves out the Safari extensions."""
    app = Path(app)
    if not app.resolve().is_relative_to("/Applications"):
        return app

    def version():
        info = app / "Contents" / "Info.plist"
        return f"{plistlib.loads(info.read_bytes())['CFBundleVersion']}-{int(info.stat().st_mtime)}"

    name = version()
    copy = COPIES / name
    if not copy.exists():
        COPIES.mkdir(parents=True, exist_ok=True)
        fresh = Path(tempfile.mkdtemp(prefix="making-", dir=COPIES))
        try:
            if subprocess.run(["cp", "-c", "-R", str(app), str(fresh / "zotero")], capture_output=True).returncode:
                shutil.rmtree(fresh / "zotero", ignore_errors=True)  # not APFS: a plain copy
                subprocess.run(["cp", "-R", str(app), str(fresh / "zotero")], check=True, capture_output=True)
            contents = fresh / "zotero" / "Contents"
            info = plistlib.loads((contents / "Info.plist").read_bytes())
            for key in ("CFBundleURLTypes", "CFBundleDocumentTypes", "UTImportedTypeDeclarations", "UTExportedTypeDeclarations"):
                info.pop(key, None)
            info["CFBundleIdentifier"] = "cc.readin.test-zotero"
            (contents / "Info.plist").write_bytes(plistlib.dumps(info))
            shutil.rmtree(contents / "PlugIns", ignore_errors=True)
            # macOS won't run a program whose Info.plist changed after it was signed: sign the copy again, for this computer only
            subprocess.run(["codesign", "--force", "--sign", "-", str(fresh / "zotero")], check=True, capture_output=True)
            if version() != name:
                raise RuntimeError("Zotero was being updated while the tests copied it; run the test again")
            try:
                (fresh / "zotero").rename(copy)
            except OSError:
                if not copy.exists():  # another test made the same copy a moment earlier: use that one
                    raise
        finally:
            shutil.rmtree(fresh, ignore_errors=True)
        for old in COPIES.iterdir():  # copies of earlier versions (and half-made ones), unless a test still runs one
            if old != copy and time.time() - old.stat().st_mtime > 86400 and subprocess.run(["pgrep", "-f", str(old)], capture_output=True).returncode:
                shutil.rmtree(old, ignore_errors=True)
    return copy


class TestZotero:
    def __init__(self, port=PORT, app=None, test_origins="", tz=None, xpi=None, prefs=None,
                 home=None, plugin_runs=True):
        # YIDU_ZOTERO_APP=/path/to/Zotero.app runs the tests on another Zotero (e.g. a copy of Zotero 9, v0.5.1)
        app = app or os.environ.get("YIDU_ZOTERO_APP") or "/Applications/Zotero.app"
        self.port = port
        self.xpi = xpi  # install this .xpi instead of the source folder (test_update.py builds small ones)
        self.extra_prefs = prefs or {}
        self.home = Path(home) if home else None  # keep the profile and data here between runs (test_upgrade.py: the same person, a newer Zotero)
        self.plugin_runs = plugin_runs  # False: don't wait for the plugin, it may be turned off (test_upgrade.py)
        self.tz = tz  # e.g. "Asia/Shanghai": start the test Zotero in another time zone
        self.binary = str(own_copy(app) / "Contents" / "MacOS" / "zotero")
        self.test_origins = test_origins
        self.base = f"http://127.0.0.1:{port}"
        self.proc = None

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, *exc):
        self.stop()

    def start(self):
        """Start it and wait until it answers. When it doesn't, close it again and show the end of its log:
        a Zotero left behind keeps the port and blocks the next test."""
        try:
            self._start()
        except BaseException as error:
            log = getattr(self, "tmp", None) and self.tmp / "zotero.log"
            tail = log.read_text(errors="replace").splitlines()[-12:] if log and log.exists() else []
            self.stop()
            if isinstance(error, RuntimeError):
                raise RuntimeError("\n  ".join([str(error), *tail])) from None
            raise

    def _start(self):
        self.tmp = self.home or Path(tempfile.mkdtemp(prefix="yidu-zotero-"))
        profile, data = self.tmp / "profile", self.tmp / "data"
        again = profile.exists()  # a second run in the same home: what is installed stays as Zotero left it
        (profile / "extensions").mkdir(parents=True, exist_ok=True)
        data.mkdir(exist_ok=True)
        # YIDU_XPI=dist/readin-yidu-x.y.z.xpi tests the packaged file instead of the source folder.
        if again:
            pass
        elif self.xpi:
            shutil.copy(self.xpi, profile / "extensions" / "yidu@readin.cc.xpi")
        elif os.environ.get("YIDU_XPI"):
            shutil.copy(REPO / os.environ["YIDU_XPI"], profile / "extensions" / "yidu@readin.cc.xpi")
        else:
            (profile / "extensions" / "yidu@readin.cc").write_text(str(REPO))
        (profile / "extensions" / "yidu-testkit@readin.cc").write_text(str(TESTKIT))
        prefs = {
            "extensions.zotero.dataDir": str(data),
            "extensions.zotero.useDataDir": True,
            "extensions.zotero.httpServer.port": self.port,
            "extensions.zotero.sync.autoSync": False,
            "extensions.zotero.automaticScraperUpdates": False,
            "extensions.zotero.firstRun2": False,
            "app.update.auto": False,
            "app.update.enabled": False,
            "extensions.autoDisableScopes": 0,
            "extensions.enabledScopes": 15,
            "xpinstall.signatures.required": False,
            "extensions.readin-yidu.testOrigins": self.test_origins,
            # Lets the tests reach the plugin object (Zotero.__readinYidu), e.g. to fake opening a browser (v0.4.0)
            "extensions.readin-yidu.testHooks": True,
            # The plugin checks readin.cc for a newer version when Zotero starts; not in tests (test_update.py turns it on).
            "extensions.readin-yidu.checkOnStart": False,
            # "Add to Zotero" (v0.9.0) would ask Zotero to find the PDF online; not in tests (the plugin notes the item instead)
            "extensions.readin-yidu.findPdf": False,
            # A new Zotero puts its Word / LibreOffice plugin into the real Word of this computer. A test must not (7.0.3 tried to
            # replace the newer one, macOS refused, and the error box blocked every window the tests open; v0.17.1)
            "extensions.zoteroMacWordIntegration.skipInstallation": True,
            "extensions.zoteroOpenOfficeIntegration.skipInstallation": True,
            **self.extra_prefs,
        }
        (profile / "user.js").write_text(
            "".join(f"user_pref({json.dumps(k)}, {json.dumps(v)});\n" for k, v in prefs.items())
        )
        env = dict(os.environ, MOZ_HEADLESS="1", **({"TZ": self.tz} if self.tz else {}))
        self.log = open(self.tmp / "zotero.log", "w")
        self.proc = subprocess.Popen(
            [self.binary, "-no-remote", "-profile", str(profile), "-ZoteroDebugText"],
            env=env, stdout=self.log, stderr=subprocess.STDOUT,
        )
        deadline = time.time() + PATIENCE
        while time.time() < deadline:
            try:
                if not self.plugin_runs:
                    self.eval("return 1;")
                    self.ping = None
                    self.wait_for_list()
                    return
                status, body = self.call("GET", "/readin/ping")
                if status == 200:
                    self.ping = body
                    self.wait_for_list()
                    return
            except (OSError, RuntimeError, ValueError):
                pass
            if self.proc.poll() is not None:
                raise RuntimeError("test Zotero quit")
            time.sleep(0.5)
        raise RuntimeError(f"test Zotero did not answer within {PATIENCE} s")

    def wait_for_list(self):
        """Wait until the main window has drawn its list of papers. On Zotero 7, moving a note to the trash or opening a PDF before
        that can wait forever, also without our plugin (8 of 25 fresh starts of 7.0.32 on a busy Mac; never once the list is there)."""
        self.eval("""for (let i = 0; i < 200 && !Zotero.getMainWindow()?.ZoteroPane?.itemsView?.tree; i++) await Zotero.Promise.delay(100);
          return true;""")

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        if getattr(self, "log", None):
            self.log.close()
        if getattr(self, "tmp", None) and not self.home and not os.environ.get("KEEP_TEST_ZOTERO"):
            shutil.rmtree(self.tmp, ignore_errors=True)

    def call(self, method, path, body=None, origin=ORIGIN, headers=None):
        """Talk to the plugin the way a web page would: GET, or POST with a plain-text JSON body."""
        data = None if body is None else (body if isinstance(body, (bytes, str)) else json.dumps(body, ensure_ascii=False))
        if isinstance(data, str):
            data = data.encode("utf-8")
        req = urllib.request.Request(self.base + path, data=data, method=method)
        if origin:
            req.add_header("Origin", origin)
        if data is not None:
            req.add_header("Content-Type", "text/plain;charset=UTF-8")
        for k, v in (headers or {}).items():
            req.add_header(k, v)
        try:
            with urllib.request.urlopen(req, timeout=max(30, PATIENCE // 2)) as r:
                raw, status, self.last_headers = r.read(), r.status, dict(r.headers)
        except urllib.error.HTTPError as e:
            raw, status, self.last_headers = e.read(), e.code, dict(e.headers)
        text = raw.decode("utf-8") if raw else ""
        try:
            return status, json.loads(text) if text else None
        except ValueError:
            return status, text

    def eval(self, js):
        """Run JavaScript inside the test Zotero (test kit only)."""
        req = urllib.request.Request(self.base + "/readin-test/eval", data=js.encode("utf-8"), method="POST")
        req.add_header("Content-Type", "text/plain;charset=UTF-8")
        try:
            with urllib.request.urlopen(req, timeout=PATIENCE) as r:
                result = json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            result = json.loads(e.read().decode("utf-8"))
        if "error" in result:
            raise RuntimeError(result["error"])
        return result["value"]

    def seed(self):
        """Two collections, three papers with PDFs, one paper without a PDF, one standalone PDF."""
        papers = [
            ("Notes on Reading: How Annotation Shapes Memory", "2021", "Journal of Reading Research",
             [["Alice", "Smith"], ["Bo", "Chen"]], "English test - Notes on Reading.pdf", "论文"),
            ("城市绿地与居民健康的关系", "2023", "城市规划学刊", [["伟", "王"]], "中文测试-城市绿地.pdf", "论文"),
            ("A Twenty-Page Study of Long Documents", "2019", "Document Studies",
             [["Carol", "Jones"]], "长文档测试-20页.pdf", "方法"),
            ("A Paper Without Its PDF", "2020", "Nowhere Journal", [["Dan", "Lee"]], None, "方法"),
        ]
        js = """
        const libraryID = Zotero.Libraries.userLibraryID;
        const cols = {};
        for (const name of ["论文", "方法"]) {
          const c = new Zotero.Collection(); c.libraryID = libraryID; c.name = name; await c.saveTx(); cols[name] = c;
        }
        const out = [];
        for (const [title, year, journal, authors, file, col] of PAPERS) {
          const item = new Zotero.Item("journalArticle");
          item.libraryID = libraryID;
          item.setField("title", title); item.setField("date", year); item.setField("publicationTitle", journal);
          item.setCreators(authors.map((n) => ({ firstName: n[0], lastName: n[1], creatorType: "author" })));
          item.setCollections([cols[col].id]);
          await item.saveTx();
          let att = null;
          if (file) att = await Zotero.Attachments.importFromFile({ file: DIR + "/" + file, parentItemID: item.id });
          out.push({ title, item: item.key, pdf: att && att.key, collection: cols[col].key });
        }
        const loose = await Zotero.Attachments.importFromFile({ file: DIR + "/带目录测试.pdf", libraryID });
        out.push({ title: "standalone", item: loose.key, pdf: loose.key, collection: null });
        return out;
        """.replace("PAPERS", json.dumps(papers, ensure_ascii=False)).replace("DIR", json.dumps(str(TEST_PDFS)))
        return self.eval(js)
