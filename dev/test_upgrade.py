"""A person with ReadIN 译读 upgrades Zotero (e.g. 10 -> 11): is the plugin still on afterwards? (about 1.5 minutes)

Zotero turns a plugin off when the newest version it allows (strict_max_version) is older than Zotero itself. It keeps that number in
the profile and raises it from the update file (update.json), so what matters is what the update file said, and when Zotero read it.

    OLD_ZOTERO=/Applications/Zotero.app NEW_ZOTERO=/path/to/Zotero.app python3 dev/test_upgrade.py [some.xpi] [update.json]

some.xpi: the copy the person has (default: built from this folder); update.json: what readin.cc answers (default: from this folder).
It fails when the plugin is still off after Zotero's own daily look for updates, or doesn't answer.
"""

import json
import os
import sys
import tempfile
import threading
import time
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from zotero_kit import REPO, TestZotero  # noqa: E402

PLUGIN_ID = "yidu@readin.cc"
OLD, NEW = os.environ.get("OLD_ZOTERO", "/Applications/Zotero.app"), os.environ["NEW_ZOTERO"]
STATE = f"""const {{ AddonManager }} = ChromeUtils.importESModule("resource://gre/modules/AddonManager.sys.mjs");
  const a = await AddonManager.getAddonByID("{PLUGIN_ID}");
  return a && {{ zotero: Zotero.version, version: a.version, active: a.isActive, compatible: a.isCompatible, userDisabled: a.userDisabled }};"""
CHECK = f"""const {{ AddonManager }} = ChromeUtils.importESModule("resource://gre/modules/AddonManager.sys.mjs");
  const a = await AddonManager.getAddonByID("{PLUGIN_ID}");
  return await new Promise((done) => {{ let found = "";
    a.findUpdates({{ onUpdateAvailable: (_a, i) => {{ found = i.version; }}, onUpdateFinished: (_a, e) => done({{ found, error: e }}) }},
      AddonManager.UPDATE_WHEN_PERIODIC_UPDATE); }});"""


# What Zotero does by itself once a day, for every plugin, also the ones that are off: look, and put a newer one in
DAILY = f"""const {{ AddonManager, AddonManagerPrivate }} = ChromeUtils.importESModule("resource://gre/modules/AddonManager.sys.mjs");
  await AddonManagerPrivate.backgroundUpdateCheck();
  const a = await AddonManager.getAddonByID("{PLUGIN_ID}");
  return {{ version: a.version, active: a.isActive, compatible: a.isCompatible }};"""


def serve(update_json):
    """The update file, and the plugin files it names when they are in dist/."""
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.endswith(".xpi"):
                body = (REPO / "dist" / self.path.split("/")[-1]).read_bytes()
            else:
                body = json.dumps(update_json).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    here = f"http://127.0.0.1:{httpd.server_address[1]}"
    for u in update_json["addons"][PLUGIN_ID]["updates"]:
        name = u["update_link"].split("/")[-1]
        if (REPO / "dist" / name).exists():
            u["update_link"] = f"{here}/{name}"
    return f"{here}/update.json"


def pointed_at(xpi, url, out):
    """The same plugin file, asking our little server for updates."""
    with zipfile.ZipFile(xpi) as a, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as b:
        for name in a.namelist():
            data = a.read(name)
            if name == "manifest.json":
                m = json.loads(data)
                m["applications"]["zotero"]["update_url"] = url
                data = json.dumps(m, indent=2).encode()
            b.writestr(name, data)
    return out


def allowed(home):
    """The newest Zotero the profile says the plugin is for."""
    for a in json.loads((home / "profile" / "extensions.json").read_text())["addons"]:
        if a["id"] == PLUGIN_ID:
            return a["targetApplications"][0]["maxVersion"]
    return None


def main():
    started = time.time()
    version = json.loads((REPO / "manifest.json").read_text())["version"]
    xpi = sys.argv[1] if len(sys.argv) > 1 else REPO / "dist" / f"readin-yidu-{version}.xpi"
    update = json.loads(Path(sys.argv[2] if len(sys.argv) > 2 else REPO / "dist" / "update.json").read_text())
    tmp = Path(tempfile.mkdtemp(prefix="yidu-upgrade-"))
    mine = pointed_at(xpi, serve(update), tmp / "mine.xpi")
    # A day hasn't passed since Zotero last looked for plugin updates, as for most people the moment they upgrade
    prefs = {"extensions.checkUpdateSecurity": False, "app.update.lastUpdateTime.addon-background-update-timer": int(time.time())}
    bad = []
    for name, looked in (("the update file was read before the upgrade", True), ("it wasn't", False)):
        home = tmp / ("looked" if looked else "not")
        print(f"- {name}", flush=True)
        with TestZotero(port=23143, app=OLD, xpi=mine, prefs=prefs, home=home) as z:
            if looked:
                print("    old Zotero looks for updates:", z.eval(CHECK), flush=True)
            print("    old:", z.eval(STATE), flush=True)
            time.sleep(1)
        print("    profile says up to:", allowed(home), flush=True)
        with TestZotero(port=23143, app=NEW, prefs=prefs, home=home, plugin_runs=False) as z:
            before = z.eval(STATE)
            print("    new, right after the upgrade:", before, flush=True)
            if not before["active"]:
                print("    new Zotero's daily look:", z.eval(DAILY), flush=True)
                time.sleep(3)
                after = z.eval(STATE)
                print("    then:", after, flush=True)
                if not after["active"]:
                    bad.append(name)
            try:
                ping = z.call("GET", "/readin/ping")[0]
            except OSError as e:
                ping = e
            print("    ping:", ping, flush=True)
            if ping != 200:
                bad.append(f"{name}: ping")
    print(f"{'FAILED: ' + ', '.join(bad) if bad else 'all passed'} in {time.time() - started:.0f} s")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
