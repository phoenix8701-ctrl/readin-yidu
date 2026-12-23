/* global Zotero, ReadINYidu, Services, ChromeUtils */
// v0.16.0 (ReadIN requirement 979): a short note in the corner of Zotero when ReadIN has put translated PDFs under a paper.
// People click "Save to Zotero" in ReadIN and go to Zotero to look for the file, so this is where they need to hear it's there.
// Zotero is in front → say it now. It isn't → say it when they come to Zotero, otherwise it would be gone before they see it.

ReadINYidu.saved = {
  SHOW_MS: 8000, // gone by itself after this (the mouse on it keeps it, a click closes it: Zotero's own little window does that)
  SETTLE_MS: 500, // after coming to Zotero: let the window finish coming up first
  MAX: 4, // papers named in one note
  waiting: [], // [{ id, text }] not said yet
  watching: new Set(),
  timer: null,
  window: null, // Zotero.ProgressWindow on screen
  shown: [], // what the last note said (tests read it)

  // files: [{ title }] as ReadIN named them. One call from ReadIN = one line, however many files.
  note(paper, files) {
    try {
      this.waiting = this.waiting.filter((w) => w.id !== paper.id);
      this.waiting.push({ id: paper.id, text: this.text(paper, files) });
      this.waiting = this.waiting.slice(-this.MAX);
      if (this.inFront()) this.show();
      else this.watch();
    } catch (e) {
      Zotero.logError(e); // the files are saved; not being able to say so must not turn that into an error
    }
  },

  // ReadIN ends the name with which kind it is: "…（中英对照）", "… (bilingual)"
  kind(title) {
    return /[（(]([^（）()]{1,40})[)）]\s*$/.exec(String(title || ""))?.[1].trim() || "";
  },

  text(paper, files, locale) {
    const Y = ReadINYidu;
    const kinds = [...new Set(files.map((f) => this.kind(f.title)))];
    const what = kinds.length && kinds.every(Boolean) ? kinds.join(/^(zh|tw|ja)$/.test(Y.lang(locale)) ? "、" : ", ") : Y.t("translatedPdf", locale);
    const title = String(paper.getField("title") || "").replace(/<\/?(?:i|b|sub|sup|sc|span)\b[^>]*>/gi, "").replace(/\s+/g, " ").trim();
    return Y.t(paper.isRegularItem() ? "savedUnder" : "savedBeside", locale).replace("{kind}", () => what).replace("{paper}", () => this.short(title));
  },

  // Long titles are cut at a word; a Chinese, Japanese or Korean character is as wide as two Latin ones
  short(title, width = 48) {
    let used = 0;
    let cut = 0;
    const chars = [...title];
    for (const c of chars) {
      used += c.codePointAt(0) > 0x2e7f ? 2 : 1;
      if (used > width) return chars.slice(0, cut).join("").replace(/\s+\S{0,12}$/, "").trim() + "…";
      cut += 1;
    }
    return title;
  },

  // Is the person in Zotero right now (any Zotero window)?
  inFront() {
    return Boolean(Services.focus.activeWindow);
  },

  watch() {
    for (const win of Zotero.getMainWindows?.() || []) this.addToWindow(win);
  },

  // Also called for main windows opened later (bootstrap.js): on a Mac every window may be closed while ReadIN is saving
  addToWindow(win) {
    if (!this.waiting.length || this.watching.has(win)) return;
    this.watching.add(win);
    win.addEventListener("activate", this.onActivate, true);
    if (this.inFront()) this.soon();
  },

  removeFromWindow(win) {
    if (!this.watching.delete(win)) return;
    try {
      win.removeEventListener("activate", this.onActivate, true);
    } catch (e) {
      // the window is gone
    }
  },

  onActivate() {
    ReadINYidu?.saved.soon();
  },

  // v0.19.1: a timer that belongs to no window. Zotero 11 can have several main windows: a timer set in one and cleared in another
  // stayed on, and the clearing could have stopped a timer of Zotero's own there (each window counts its timers from 1).
  soon() {
    const { setTimeout, clearTimeout } = ChromeUtils.importESModule("resource://gre/modules/Timer.sys.mjs");
    clearTimeout(this.timer);
    this.timer = setTimeout(() => {
      try {
        if (this.waiting.length && this.inFront()) this.show();
      } catch (e) {
        Zotero.logError(e);
      }
    }, this.SETTLE_MS);
  },

  show() {
    const before = Services.focus.activeWindow;
    const lines = this.waiting.map((w) => w.text);
    this.waiting = [];
    for (const win of [...this.watching]) this.removeFromWindow(win);
    this.close();
    const pw = new Zotero.ProgressWindow({ closeOnClick: true });
    this.window = pw;
    this.shown = lines;
    pw.changeHeadline(ReadINYidu.t("name"));
    for (const line of lines) new pw.ItemProgress("attachmentPDF", line).setProgress(100);
    pw.show();
    pw.startCloseTimer(this.SHOW_MS);
    // Someone may be typing in Zotero: if the little window took the keyboard, give it straight back
    before?.setTimeout(() => {
      const now = Services.focus.activeWindow;
      if (now && now !== before && now.document?.documentElement?.id === "zotero-progress") before.focus();
    }, 60);
  },

  close() {
    try {
      this.window?.close();
    } catch (e) {
      // already closed by itself
    }
    this.window = null;
  },

  stop() {
    ChromeUtils.importESModule("resource://gre/modules/Timer.sys.mjs").clearTimeout(this.timer);
    for (const win of [...this.watching]) this.removeFromWindow(win);
    this.waiting = [];
    this.close();
  },
};
