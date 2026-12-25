/* global Zotero, ReadINYidu:writable */
// Shared settings and helpers. The bridge (bridge.js) and the menus (ui.js) hang off this object.

ReadINYidu = {
  id: null,
  version: null,
  rootURI: null,

  PREF: "extensions.readin-yidu.",

  // Only ReadIN's own pages may talk to the plugin. Every other website is refused.
  ORIGINS: [
    "https://beta.anqapdf.app",
    "https://cn-beta.anqapdf.app",
    // v0.11.2: ReadIN's new addresses (they open on launch day; the old ones above stay forever)
    "https://app.readin.cc",
    "https://cnapp.readin.cc",
    // v0.17.0: the international version at an address that loads fast in South Korea
    "https://kr.readin.cc",
    "https://anqapdf.app",
    "https://readin.cc",
    "https://www.readin.cc",
  ],
  DEFAULT_SITE: "https://beta.anqapdf.app",
  CN_SITE: "https://cn-beta.anqapdf.app",
  KR_SITE: "https://kr.readin.cc",
  // Time zones in mainland China: before the first connection, open the mainland version there
  // (the international version's AI can't be reached from mainland China).
  CN_ZONES: ["Asia/Shanghai", "Asia/Chongqing", "Asia/Chungking", "Asia/Harbin", "Asia/Urumqi", "Asia/Kashgar", "PRC"],
  // v0.17.0: the same for South Korea, where this address opens faster.
  KR_ZONES: ["Asia/Seoul", "ROK"],

  // Words Zotero shows (the right-click menu, the reader button's tooltip), in Zotero's own language.
  // v0.8.1: Traditional Chinese (Taiwan wording) and Japanese too; ReadIN v0.274 has interfaces in both and names the menu the same way.
  // v0.12.1: Korean too (ReadIN v0.501 has a Korean interface and calls it the same: ReadIN에서 열기).
  TRANSLATION_TAG: "ReadIN 译文", // the tag on translated PDFs ReadIN saves back (same as ReadINBridge.TAG)
  STRINGS: {
    open: { zh: "在 ReadIN 打开", tw: "在 ReadIN 中開啟", ja: "ReadIN で開く", ko: "ReadIN에서 열기", en: "Open in ReadIN" },
    // v0.16.0: the note in the corner after ReadIN saved translated PDFs (saved.js)
    name: { zh: "ReadIN 译读", tw: "ReadIN 译读", ja: "ReadIN", ko: "ReadIN", en: "ReadIN" },
    savedUnder: {
      zh: "{kind}存好了，在「{paper}」下面",
      tw: "{kind}存好了，在「{paper}」下面",
      ja: "「{paper}」の下に保存しました：{kind}",
      ko: "“{paper}” 아래에 저장했습니다: {kind}",
      en: "Saved under “{paper}”: {kind}",
    },
    // a PDF that isn't under a paper in Zotero: the translation goes next to it
    savedBeside: {
      zh: "{kind}存好了，在「{paper}」旁边",
      tw: "{kind}存好了，在「{paper}」旁邊",
      ja: "「{paper}」の隣に保存しました：{kind}",
      ko: "“{paper}” 옆에 저장했습니다: {kind}",
      en: "Saved next to “{paper}”: {kind}",
    },
    // v0.21.0: our column with the time read in ReadIN (reading.js)
    readingTime: { zh: "ReadIN 时长", tw: "ReadIN 時長", ja: "ReadIN 読書時間", ko: "ReadIN 읽은 시간", en: "ReadIN Time" },
    hours: { zh: "{n} 小时", tw: "{n} 小時", ja: "{n}時間", ko: "{n}시간", en: "{n} h" },
    minutes: { zh: "{n} 分钟", tw: "{n} 分鐘", ja: "{n}分", ko: "{n}분", en: "{n} min" },
    underMinute: { zh: "不到 1 分钟", tw: "不到 1 分鐘", ja: "1分未満", ko: "1분 미만", en: "< 1 min" },
    translatedPdf: { zh: "译文 PDF", tw: "譯文 PDF", ja: "訳文 PDF", ko: "번역 PDF", en: "translated PDF" },
  },

  // v0.4.0: "Open in ReadIN" opens the browser you actually use ReadIN in, not just the computer's default browser
  // (the default one may be another browser that has none of your ReadIN settings and notes).
  // ReadIN tells us which browser it runs in through /readin/hello, and only when it is set up there (bridge.js).
  // mac: the app's bundle id for `open -b`; exe: the program name Windows lists under "App Paths";
  // scheme: a URL scheme Windows hands to that browser (Edge registers microsoft-edge:).
  BROWSERS: {
    edge: { mac: "com.microsoft.edgemac", exe: "msedge.exe", scheme: "microsoft-edge" },
    chrome: { mac: "com.google.Chrome", exe: "chrome.exe" },
    firefox: { mac: "org.mozilla.firefox", exe: "firefox.exe" },
    safari: { mac: "com.apple.Safari" },
    brave: { mac: "com.brave.Browser", exe: "brave.exe" },
    opera: { mac: "com.operasoftware.Opera", exe: "opera.exe" },
    vivaldi: { mac: "com.vivaldi.Vivaldi", exe: "vivaldi.exe" },
    arc: { mac: "company.thebrowser.Browser" },
  },

  startup(info) {
    Object.assign(this, info);
    this.bridge.start();
    this.ui.start();
    this.updater.start();
    this.reading.start().catch((e) => Zotero.logError(e)); // v0.21.0
    // Test profiles only (dev/zotero_kit.py sets testHooks; nobody else does): let the tests reach this object
    if (this.pref("testHooks", false) === true) Zotero.__readinYidu = this;
    Zotero.debug(`ReadIN 译读 ${this.version} started`);
  },

  shutdown() {
    if (Zotero.__readinYidu === this) delete Zotero.__readinYidu;
    this.stopWaiting();
    this.updater.stop();
    this.reading.stop();
    this.ui.stop();
    this.saved.stop();
    this.bridge.stop();
  },

  pref(name, fallback) {
    const value = Zotero.Prefs.get(this.PREF + name, true);
    return value === undefined ? fallback : value;
  },

  setPref(name, value) {
    Zotero.Prefs.set(this.PREF + name, value, true);
  },

  // v0.18.1: a random mark for this copy of Zotero, made up the first time it is asked for. It says nothing about the computer, the
  // person or the library. ReadIN shows it when someone starts the free trial, so one Zotero gets one trial (the plugin README says so).
  mark() {
    let mark = String(this.pref("mark", ""));
    if (!/^[A-Za-z0-9]{24}$/.test(mark)) {
      mark = Zotero.Utilities.randomString(24);
      this.setPref("mark", mark);
    }
    return mark;
  },

  // Extra origins exist only for automated tests (set in the test profile, never by the plugin).
  allowedOrigins() {
    const extra = String(this.pref("testOrigins", ""))
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    return [...this.ORIGINS, ...extra];
  },

  // Which ReadIN to open: the one that last connected (international or mainland), else by time zone.
  site() {
    const site = this.pref("site", "");
    return this.allowedOrigins().includes(site) && site.startsWith("http") ? site : this.defaultSite();
  },

  // Never connected yet: the mainland version in mainland China's time zones; the international one's Korean address in
  // South Korea's time zone or in a Korean Zotero; the international one elsewhere.
  defaultSite(zone = null) {
    let tz = zone;
    if (tz === null) {
      try {
        tz = Intl.DateTimeFormat().resolvedOptions().timeZone || "";
      } catch (e) {
        tz = "";
      }
    }
    if (this.CN_ZONES.includes(tz)) return this.CN_SITE;
    return this.KR_ZONES.includes(tz) || this.lang() === "ko" ? this.KR_SITE : this.DEFAULT_SITE;
  },

  // Zotero's language → zh / tw / ja / ko / en. Traditional Chinese: zh-TW (Zotero's own), also zh-HK, zh-MO, zh-Hant.
  lang(locale = Zotero.locale) {
    const code = String(locale || "").toLowerCase().replace(/_/g, "-");
    if (/^zh-(tw|hk|mo|hant)\b/.test(code)) return "tw";
    if (code.startsWith("zh")) return "zh";
    if (code.startsWith("ja")) return "ja";
    if (code.startsWith("ko")) return "ko";
    return "en";
  },

  t(key, locale) {
    const s = this.STRINGS[key];
    return s[this.lang(locale)] ?? s.en;
  },

  libraryID() {
    return Zotero.Libraries.userLibraryID;
  },

  item(key) {
    const item = Zotero.Items.getByLibraryAndKey(this.libraryID(), String(key || ""));
    if (!item || item.deleted) throw new Error("not found: " + key);
    return item;
  },

  // v0.15.1: Zotero's attachmentFilename throws for a linked file whose path this computer can't read (D:\papers\x.pdf or
  // \\nas\x.pdf on a Mac, a bare papers/x.pdf), as happens in a library synced from another computer. One such attachment made
  // the whole list of papers fail. Take the last part of the path instead.
  fileName(att) {
    try {
      return att.attachmentFilename;
    } catch (e) {
      return String(att.attachmentPath || "").split(/[/\\]/).pop();
    }
  },

  isPDF(item) {
    return item.isAttachment() && item.attachmentContentType === "application/pdf";
  },

  // v0.11.1: translated PDFs ReadIN saved back (tagged "ReadIN 译文") come after the paper's own PDFs. Zotero sorts attachments by
  // title, so "BERT …（中文译文）" was listed before "Full Text PDF" and Open in ReadIN opened the translation (its "original" is Chinese).
  isTranslation(item) {
    return item.hasTag(this.TRANSLATION_TAG);
  },

  pdfsOf(item) {
    return this.sortedPdfs(item).map((p) => p.att);
  },

  // v0.13.2 (ReadIN requirement 924): an item holding both the article and its supporting information (SI) opened the SI whenever
  // Zotero listed the SI first (attachments are sorted by title), and the article couldn't be opened from the item at all.
  // Now the article comes first: PDFs whose title or file name looks like supplementary material go after it, translations last,
  // and within each group the order is Zotero's own for a double-click (Item.getBestAttachments: the PDF saved from the item's
  // URL first, then the oldest), so an SI with a meaningless name added after the article still comes second.
  // Answers [{ att, si }]; si is only worked out when there are two or more PDFs (a lone PDF is the paper).
  sortedPdfs(item) {
    if (this.isPDF(item)) return [{ att: item, si: false }];
    if (!item.isRegularItem()) return [];
    const pdfs = Zotero.Items.get(item.getAttachments()).filter((a) => !a.deleted && this.isPDF(a));
    if (pdfs.length < 2) return pdfs.map((att) => ({ att, si: false }));
    const ctx = this.supplementContext(item);
    const list = pdfs.map((att) => ({ att, translation: this.isTranslation(att), si: false }));
    for (const p of list) p.si = !p.translation && this.looksSupplement(`${p.att.getField("title")} | ${this.fileName(p.att)}`, ctx);
    const rank = (p) => (p.translation ? 2 : p.si ? 1 : 0);
    const url = String(item.getField("url") || "");
    const fromUrl = (p) => (url && p.att.getField("url") === url ? 0 : 1);
    const added = (p) => String(p.att.dateAdded || "");
    return list
      .sort((a, b) => rank(a) - rank(b) || fromUrl(a) - fromUrl(b) || (added(a) < added(b) ? -1 : added(a) > added(b) ? 1 : 0))
      .map(({ att, si }) => ({ att, si }));
  },

  // Words that mark a PDF as supplementary material (the same list as ReadIN's src/zotero.js SUPPLEMENT_WORDS; keep them alike):
  // Supporting Information, Supplementary / Supplemental, Suppl, SI / ESI (ACS "…_si_001.pdf", RSC), Springer "MOESM1_ESM",
  // Elsevier / Cell "mmc1", PNAS "sapp", Science "…_SM", Wiley "sup-0001", bioRxiv "media-1", Appendix, Additional file,
  // Extended Data, "Table S1", peer review files and reporting summaries, and the same in Chinese, Japanese and Korean.
  SUPPLEMENT: /supporting[\s_.-]*info(?:rmation)?|(?<![a-z])(?:supplement(?:ary|al)|supplements?(?![a-z]))|(?<![a-z])supp(?:l|s|mat|info)?(?![a-z])|(?<![a-z0-9])e?si(?![a-z])|moesm\d*|(?<![a-z])esm(?![a-z])|(?<![a-z])mmc\d+|(?<![a-z])sapp(?![a-z])|[_-]sm(?![a-z])|(?<![a-z])appendi(?:x|ces)(?![a-z])|additional[\s_.-]*files?|extended[\s_.-]*data|(?<![a-z])media-\d+(?=\.pdf$|$|\s*\|)|(?<![a-z])sup[-_]?\d|(?<![a-z])(?:data|tables?|fig(?:ure)?s?|movies?|videos?|text)[\s_.-]*s\d|peer[\s_.-]*review[\s_.-]*file|reporting[\s_.-]*summary|补充材料|补充信息|补充资料|支持信息|支撑信息|辅助材料|附件|附录|補充材料|補充資料|補充資訊|支援資訊|附錄|補足資料|補足情報|付録|보충\s*자료|부록/gi,

  // The paper's own title and its authors' names: a word found there doesn't make a PDF supplementary
  // ("Dietary supplements and …" renamed by Zotero, an author called Si, "Si3N4 waveguides").
  supplementContext(paper) {
    const norm = (s) => String(s || "").normalize("NFKC").toLowerCase();
    const title = norm(paper.getField("title"));
    const names = norm(paper.getCreators().map((c) => `${c.firstName || ""} ${c.lastName || ""}`).join(" "));
    return { words: new Set(`${title} ${names}`.split(/[^\p{L}]+/u).filter(Boolean)), plain: title.replace(/[^\p{L}\p{N}]+/gu, "") };
  },

  looksSupplement(text, ctx) {
    for (const m of String(text || "").normalize("NFKC").matchAll(this.SUPPLEMENT)) {
      const key = m[0].toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "");
      const inTitle = ctx.words.has(key) || ((key.length >= 6 || /[^\x00-\x7f]/.test(key)) && ctx.plain.includes(key));
      if (!inTitle) return true;
    }
    return false;
  },

  // v0.7.0: web snapshots (a saved web page, text/html, stored in Zotero; not a plain link to a URL)
  isSnapshot(item) {
    return item.isAttachment() && item.attachmentContentType === "text/html" && item.attachmentLinkMode !== Zotero.Attachments.LINK_MODE_LINKED_URL;
  },

  snapshotsOf(item) {
    if (this.isSnapshot(item)) return [item];
    if (!item.isRegularItem()) return [];
    return Zotero.Items.get(item.getAttachments()).filter((a) => !a.deleted && this.isSnapshot(a));
  },

  // v0.13.0: EPUB books (ReadIN reads them as e-books; notes go into the "ReadIN 笔记" note, like web snapshots)
  isEPUB(item) {
    return item.isAttachment() && item.attachmentContentType === "application/epub+zip" && item.attachmentLinkMode !== Zotero.Attachments.LINK_MODE_LINKED_URL;
  },

  epubsOf(item) {
    if (this.isEPUB(item)) return [item];
    if (!item.isRegularItem()) return [];
    return Zotero.Items.get(item.getAttachments()).filter((a) => !a.deleted && this.isEPUB(a));
  },

  // What "Open in ReadIN" opens for this item: its PDF, or else its EPUB (v0.13.0), or else its web snapshot (v0.7.0)
  readable(item) {
    return this.pdfsOf(item)[0] || this.epubsOf(item)[0] || this.snapshotsOf(item)[0] || null;
  },

  // v0.20.0 (ReadIN requirement 1233): the page a PDF is open at in Zotero, counted from 1; 0 when it isn't open (or isn't a PDF).
  // Zotero also remembers the page of papers closed long ago, which is often the last page of the references, so only a PDF
  // that is open now counts. from: what was clicked, the reader itself or its tab's id (the same PDF can be open twice, at
  // different pages). The reader knows the page right away; what Zotero has stored is a moment behind, and is only used for a tab
  // it reopened from last time and hasn't loaded yet.
  openPage(att, from = null) {
    try {
      if (!att || !this.isPDF(att)) return 0;
      const readers = (Zotero.Reader._readers || []).filter((r) => r.itemID === att.id && !r._isTabClosed);
      const reader = readers.find((r) => r === from || (from && r.tabID === from)) || readers[0];
      let index = reader?._internalReader?._state?.primaryViewStats?.pageIndex;
      if (!Number.isInteger(index)) index = reader || this.hasTab(att) ? att.getAttachmentLastPageIndex() : null;
      return Number.isInteger(index) && index >= 0 ? index + 1 : 0;
    } catch (e) {
      Zotero.logError(e); // the page is only a nicety: open the paper all the same
      return 0;
    }
  },

  hasTab(att) {
    return (Zotero.getMainWindows?.() || []).some((win) => win.Zotero_Tabs?._tabs?.some((tab) => tab.data?.itemID === att.id));
  },

  // The page ReadIN should start this PDF at, when "Open in ReadIN" was clicked just now while it was open in Zotero (0: say nothing).
  // It travels in the answer to /readin/item, not in the address: a ReadIN page from before this version doesn't know an address
  // with a page in it and would open nothing.
  asked: null,
  ASKED_FOR: 10 * 60 * 1000,
  askedPage(key) {
    const { asked } = this;
    return asked && asked.key === key && Date.now() - asked.at < this.ASKED_FOR ? asked.page : 0;
  },

  // Returns "edge", "chrome", …, "default", or "app:edge" / "app:chrome" when it opened in the installed app (v0.18.0).
  async openInReadIN(attachmentKey, { page = 0 } = {}) {
    const url = `${this.site()}/#zotero=${encodeURIComponent(attachmentKey)}`;
    this.asked = page > 1 ? { key: attachmentKey, page, at: Date.now() } : null;
    this.stopWaiting();
    const app = await this.launchApp(url).catch((e) => {
      Zotero.debug(`ReadIN 译读: couldn't open the installed app (${e}), using the browser`);
      return "";
    });
    if (!app) return this.launch(url);
    this.waitForApp(attachmentKey, url);
    this.lastLaunch = { how: `app:${app}`, url };
    return this.lastLaunch.how;
  },

  // v0.18.0 (ReadIN requirement 1110): ReadIN can be installed as an app from Chrome or Edge (a window of its own, with the same
  // books and notes as in that browser). A web address handed to the browser always opens in a tab, installed or not. The app's own
  // shortcut menu starts the browser with --app-id and the page to open, and that does open in the app's window, so we do the same.
  // Only when ReadIN last said it was running as the app (bridge.js, /readin/hello), and the app really is there: for an app id it
  // doesn't know, the browser opens nothing at all and doesn't say so.
  // data: where the browser keeps its profiles, inside Application Support (Mac) or the local AppData folder (Windows).
  APPS: {
    chrome: { mac: ["Google", "Chrome"], win: ["Google", "Chrome", "User Data"] },
    edge: { mac: ["Microsoft Edge"], win: ["Microsoft", "Edge", "User Data"] },
  },
  APP_WAIT: 15 * 1000,
  APP_REST: 7 * 24 * 60 * 60 * 1000,

  // Opens the page in the installed app: "chrome" / "edge", or "" when it isn't to be used (then the browser, as always).
  async launchApp(url) {
    const name = this.pref("app", "");
    if (!this.APPS[name] || name !== this.pref("browser", "")) return "";
    // It didn't answer last time (waitForApp): leave it for a week rather than make every click wait
    if (Date.now() - Number(this.pref("appFailed", "0")) < this.APP_REST) return "";
    const id = this.appId(this.site());
    const profile = await this.appProfile(name, id);
    if (!profile) return "";
    const args = [`--profile-directory=${profile}`, `--app-id=${id}`, `--app-launch-url-for-shortcuts-menu-item=${url}`];
    const b = this.BROWSERS[name];
    if (Zotero.isMac) {
      // -n: `open` passes the arguments on only to a program it starts; that one hands them to the browser already running and quits
      await Zotero.Utilities.Internal.exec("/usr/bin/open", ["-n", "-b", b.mac, "--args", ...args]);
      return name;
    }
    const program = Zotero.isWin && this.windowsProgram(b.exe);
    if (!program) return "";
    Zotero.Utilities.Internal.exec(program, args).catch((e) => Zotero.debug(`ReadIN 译读: ${program} ${e}`));
    return name;
  },

  // Chrome's and Edge's id for an installed web app: SHA-256 of its start page's address, twice, the first 16 bytes written with
  // the letters a–p instead of 0–f. ReadIN's start page is the site's front page.
  appId(site) {
    const Ci = Components.interfaces;
    const sha = (bytes) => {
      const h = Components.classes["@mozilla.org/security/hash;1"].createInstance(Ci.nsICryptoHash);
      h.init(Ci.nsICryptoHash.SHA256);
      h.update(bytes, bytes.length);
      return Array.from(h.finish(false), (c) => c.charCodeAt(0));
    };
    const address = Array.from(`${site}/`, (c) => c.charCodeAt(0));
    return sha(sha(address)).slice(0, 16).map((b) => String.fromCharCode(97 + (b >> 4), 97 + (b & 15))).join("");
  },

  browserData(name) {
    const folder = (key) => Services.dirsvc.get(key, Components.interfaces.nsIFile).path;
    if (Zotero.isMac) return PathUtils.join(folder("Home"), "Library", "Application Support", ...this.APPS[name].mac);
    if (Zotero.isWin) return PathUtils.join(folder("LocalAppData"), ...this.APPS[name].win);
    return "";
  },

  // Which of the browser's profiles has the app: its folder name ("Default", "Profile 1"), "" if none. The browser keeps a folder
  // named after the app's id in the profile the app is installed in. We only look whether that folder is there; nothing is read.
  // Installed in several profiles: the one used last.
  async appProfile(name, id) {
    const root = this.browserData(name);
    const found = [];
    for (const dir of root ? await IOUtils.getChildren(root).catch(() => []) : []) {
      const profile = PathUtils.filename(dir);
      if (!/^(Default|Profile \d+)$/.test(profile)) continue;
      if (!(await IOUtils.exists(PathUtils.join(dir, "Web Applications", "Manifest Resources", id)))) continue;
      const used = await IOUtils.stat(PathUtils.join(dir, "Preferences")).then((s) => s.lastModified, () => 0);
      found.push({ profile, used });
    }
    return found.sort((a, b) => b.used - a.used)[0]?.profile ?? "";
  },

  // The app was opened; ReadIN asks for the paper within a second or two (bridge.js calls appAnswered). If it never does, open the
  // paper in the browser after all, so the click isn't lost.
  waitForApp(key, url) {
    const { setTimeout, clearTimeout } = ChromeUtils.importESModule("resource://gre/modules/Timer.sys.mjs");
    const timer = setTimeout(() => {
      this.waiting = null;
      this.setPref("appFailed", String(Date.now())); // a string: Zotero keeps numbers as 32-bit integers
      Zotero.debug("ReadIN 译读: the installed app didn't ask for the paper, using the browser");
      this.launch(url).catch((e) => Zotero.logError(e));
    }, this.APP_WAIT);
    this.waiting = { key, stop: () => clearTimeout(timer) };
  },

  stopWaiting() {
    this.waiting?.stop();
    this.waiting = null;
  },

  appAnswered(key) {
    if (this.waiting?.key !== key) return;
    this.stopWaiting();
    this.setPref("appFailed", "0"); // it works (again)
  },

  // Open a ReadIN page in the browser ReadIN last said it is set up in; if that fails (or we don't know yet), the default
  // browser as before. Returns "edge", "chrome", … or "default" (the tests look at lastLaunch).
  async launch(url) {
    let name = this.pref("browser", "");
    // v0.11.0: not known yet (ReadIN hasn't said where it's set up) → on a Mac whose default browser is Safari, try Chrome first
    if (!name) name = await this.firstBrowser().catch(() => "");
    let how = "default";
    if (this.BROWSERS[name]) {
      try {
        if (await this.launchIn(name, url)) how = name;
      } catch (e) {
        Zotero.debug(`ReadIN 译读: couldn't open ${name} (${e}), using the default browser`);
      }
    }
    if (how === "default") Zotero.launchURL(url);
    this.lastLaunch = { how, url };
    return how;
  },

  // v0.11.0 (ReadIN requirement 455): Safari on a Mac can't reach Zotero (it blocks a web page from talking to this computer)
  // and keeps notes only inside the browser, so ReadIN works best in Chrome. The first time — before ReadIN has told us which
  // browser it's set up in — a Mac whose default browser is Safari opens Chrome instead, if Chrome is installed (if not, `open -b`
  // fails and launch() falls back to the default browser). A Mac whose default is Edge, Firefox, Arc…, and every Windows computer
  // (Edge users stay in Edge) keep the default browser. Once ReadIN reports the browser it's set up in, that one always wins.
  async firstBrowser() {
    if (!Zotero.isMac) return "";
    const id = await this.macDefaultBrowser().catch(() => "");
    return id === "com.apple.safari" ? "chrome" : "";
  },

  // The Mac's default browser for https links, as a lower-case bundle id ("com.apple.safari", "com.google.chrome"…); "" if unsure.
  // macOS keeps it in LaunchServices' list of handlers; no entry for https means it was never changed, i.e. Safari.
  async macDefaultBrowser() {
    const home = Services.dirsvc.get("Home", Components.interfaces.nsIFile).path;
    const plist = PathUtils.join(home, "Library", "Preferences", "com.apple.LaunchServices", "com.apple.launchservices.secure.plist");
    if (!(await IOUtils.exists(plist))) return "com.apple.safari";
    const out = PathUtils.join(PathUtils.tempDir, `readin-yidu-handlers-${Date.now()}.xml`);
    try {
      await Zotero.Utilities.Internal.exec("/usr/bin/plutil", ["-convert", "xml1", "-o", out, plist]);
      const xml = await IOUtils.readUTF8(out);
      // Keys in a plist dict are sorted, so a handler's own LSHandlerRoleAll is the last one before its LSHandlerURLScheme
      // (an LSHandlerPreferredVersions dict before it has an LSHandlerRoleAll too, holding a version number like "7922.138")
      for (const block of xml.split("<dict>")) {
        const at = block.search(/<key>LSHandlerURLScheme<\/key>\s*<string>https<\/string>/i);
        if (at < 0) continue;
        const roles = [...block.slice(0, at).matchAll(/<key>LSHandlerRoleAll<\/key>\s*<string>([^<]+)<\/string>/gi)];
        const id = roles.length ? roles[roles.length - 1][1].trim().toLowerCase() : "";
        if (/^[a-z][\w-]*(\.[\w-]+)+$/.test(id)) return id;
      }
      return "com.apple.safari";
    } finally {
      IOUtils.remove(out, { ignoreAbsent: true }).catch(() => {});
    }
  },

  async launchIn(name, url) {
    const b = this.BROWSERS[name];
    if (Zotero.isMac && b.mac) {
      // `open -b` exits with an error when that browser isn't installed → the default browser instead
      await Zotero.Utilities.Internal.exec("/usr/bin/open", ["-b", b.mac, url]);
      return true;
    }
    if (Zotero.isWin) {
      if (b.scheme) {
        try {
          Zotero.launchURL(`${b.scheme}:${url}`);
          return true;
        } catch (e) {
          // no handler for that scheme: try the program itself
        }
      }
      const program = b.exe && this.windowsProgram(b.exe);
      if (!program) return false;
      // Don't wait: a browser that wasn't open yet keeps running. exec() throws right away if the file can't run.
      Zotero.Utilities.Internal.exec(program, [url]).catch((e) => Zotero.debug(`ReadIN 译读: ${program} ${e}`));
      return true;
    }
    return false;
  },

  // Where Windows says a browser is installed (HKCU first, then HKLM, "App Paths"); null if it isn't.
  windowsProgram(exe) {
    const Ci = Components.interfaces;
    for (const root of [Ci.nsIWindowsRegKey.ROOT_KEY_CURRENT_USER, Ci.nsIWindowsRegKey.ROOT_KEY_LOCAL_MACHINE]) {
      const key = Components.classes["@mozilla.org/windows-registry-key;1"].createInstance(Ci.nsIWindowsRegKey);
      try {
        key.open(root, `SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\App Paths\\${exe}`, Ci.nsIWindowsRegKey.ACCESS_READ);
        const path = key.readStringValue("").replace(/^"(.*)"$/, "$1");
        if (path) return path;
      } catch (e) {
        // not installed for this user / on this computer
      } finally {
        try {
          key.close();
        } catch (e) {
          // wasn't open
        }
      }
    }
    return null;
  },
};
