"""v0.11.2: ReadIN's new addresses and "home", against a throwaway Zotero (about 30 seconds).

On launch day ReadIN moves from beta.anqapdf.app / cn-beta.anqapdf.app to app.readin.cc / cnapp.readin.cc; the old
addresses stay. People's books and notes live in their browser, per address. So:
- the plugin answers the new addresses too;
- "Open in ReadIN" keeps opening the address a person actually uses: a new, still empty page says hello with home: false and
  the remembered site stays; once that page holds their things (or after the one-tap move) it says home: true and takes over;
- older ReadIN pages, which don't send home, keep the old rule.

v0.17.0: the Korean address kr.readin.cc. Never connected, in South Korea's time zone or in a Korean Zotero: open that one.
Connected before: whatever was connected stays, wherever the computer is.

    python3 dev/test_home.py
"""

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from zotero_kit import PORT, TestZotero  # noqa: E402

OLD, OLD_CN = "https://beta.anqapdf.app", "https://cn-beta.anqapdf.app"
NEW, NEW_CN = "https://app.readin.cc", "https://cnapp.readin.cc"
KR = "https://kr.readin.cc"
failures = []


def check(name, ok, detail=""):
    print(("  ok   " if ok else "  FAIL ") + name + ("" if ok else f"  -> {detail}"))
    if not ok:
        failures.append(name)


def site(z):
    return z.call("GET", "/readin/ping")[1].get("site")


def main():
    started = time.time()
    with TestZotero() as z:
        print(f"test Zotero {z.ping['zotero']}, plugin {z.ping['version']}")
        status, body = z.call("GET", "/readin/ping")
        check("ping says the plugin understands home", status == 200 and body.get("home") is True, body)
        for origin in [NEW, NEW_CN]:
            status, body = z.call("GET", "/readin/ping", origin=origin)
            check(f"the new address {origin} gets an answer (CORS)", status == 200 and z.last_headers.get("Access-Control-Allow-Origin") == origin, [status, z.last_headers])
        status, _ = z.call("GET", "/readin/ping", origin="https://app.readin.cc.evil.example")
        check("a look-alike address is still refused", status == 403, status)

        print("which ReadIN Open in ReadIN opens")
        z.call("POST", "/readin/hello", {"browser": "chrome", "ready": True}, origin=OLD)
        check("an older ReadIN page (no home) is remembered, as before", site(z) == OLD, site(z))
        z.call("POST", "/readin/hello", {"browser": "chrome", "ready": False, "home": False}, origin=NEW)
        check("the new, still empty page (home: false) does not take over: Open in ReadIN keeps opening the old address", site(z) == OLD, site(z))
        z.call("POST", "/readin/hello", {"browser": "chrome", "ready": True, "home": True}, origin=NEW)
        check("after the move (home: true) the new address takes over", site(z) == NEW, site(z))
        z.call("POST", "/readin/hello", {"browser": "chrome", "ready": True, "home": False}, origin=OLD)
        check("the old page after the move (home: false) leaves it on the new address", site(z) == NEW, site(z))
        z.call("POST", "/readin/hello", {"home": True}, origin=OLD_CN)
        z.call("POST", "/readin/hello", {"home": False}, origin=NEW_CN)
        check("the mainland version works the same way", site(z) == OLD_CN, site(z))
        z.call("POST", "/readin/hello", {"home": True}, origin=NEW_CN)
        check("…and moves to cnapp.readin.cc on home: true", site(z) == NEW_CN, site(z))

        print("the Korean address (v0.17.0): which one before the first connection")
        status, body = z.call("GET", "/readin/ping", origin=KR)
        check(f"{KR} gets an answer (CORS)", status == 200 and z.last_headers.get("Access-Control-Allow-Origin") == KR, [status, z.last_headers])
        status, _ = z.call("GET", "/readin/ping", origin="https://kr.readin.cc.evil.example")
        check("a look-alike of it is refused", status == 403, status)
        default = lambda locale, zone: z.eval("const saved = Zotero.locale; Zotero.locale = %s; try { return Zotero.__readinYidu.defaultSite(%s); } finally { Zotero.locale = saved; }" % (json.dumps(locale), json.dumps(zone)))
        for locale, zone, want in [("en-US", "Asia/Seoul", KR), ("ko-KR", "America/New_York", KR), ("en-US", "America/New_York", OLD), ("ja-JP", "Asia/Tokyo", OLD),
                                   ("zh-TW", "Asia/Taipei", OLD), ("zh-CN", "Asia/Shanghai", OLD_CN), ("ko-KR", "Asia/Shanghai", OLD_CN)]:
            got = default(locale, zone)
            check(f"{locale} Zotero in {zone}: {want}", got == want, got)
        z.call("POST", "/readin/hello", {"browser": "chrome", "ready": True, "home": True}, origin=KR)
        check("a paper opened from the Korean address: that one is remembered", site(z) == KR, site(z))

    with TestZotero(port=PORT + 10, tz="Asia/Seoul") as z:
        check("a computer in South Korea, never connected: the Korean address", site(z) == KR, site(z))
        z.call("POST", "/readin/hello", {"browser": "chrome", "ready": True, "home": True}, origin=OLD)
        check("a computer in South Korea that uses the usual address: it stays (their books are there)", site(z) == OLD, site(z))
    print(f"\n{'all passed' if not failures else 'FAILED: ' + ', '.join(failures)} ({time.time() - started:.0f} s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
