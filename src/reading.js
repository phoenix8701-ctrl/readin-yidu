/* global Zotero, IOUtils, PathUtils, ReadINYidu */
// v0.21.0: how long you read a paper in ReadIN, in Zotero too. ReadIN sends it only when its switch "Reading time in Zotero too"
// is on (off unless you turn it on). Three places, each on its own; one that can't be written is skipped:
//
// 1. Zotero's own "Last Read" (Zotero 10 and later): the date on the PDF, so the paper is also in "Recently Read". Only ever moved later.
// 2. A column of ours, "ReadIN 时长" (right-click the column titles to show it). Zotero has no field for reading time. The numbers are kept
//    in one small file next to Zotero's data (readin-reading-time.json), never in Extra, which goes along into citations.
//    The column is there once ReadIN has sent something.
// 3. Ethereal Style (Zotero.ZoteroStyle): the coloured bar behind the title and its "Reading Time" column, one number per page.
//    It counts only what you read in Zotero's own reader, so ReadIN's seconds are added to its own:
//      storage.get(paper, "readingTime") = { page: how many pages, data: { "0": seconds, … } } (pages from 0).
//    What we added is kept beside it, in the same note, under a key of our own ("readinTime"): { from: { PDF key: { page: seconds } },
//    seen: { page: what the page stood at right after we wrote } }. So the same reading is never added twice, also when it is sent again
//    or from another computer (that note syncs).
//    While a paper is open in Zotero, Ethereal Style keeps its numbers in memory and writes them back every 10 seconds: what we added
//    meanwhile is lost. When a page stands lower than we left it, what is missing (never more than we added) is added again,
//    the next time ReadIN sends something and each time Zotero starts.
ReadINYidu.reading = {
  FILE: "readin-reading-time.json",
  COLUMN: "readinTime",
  STYLE_KEY: "readinTime",
  data: null, // { paper key: { PDF key: { s: seconds, at: when last read (seconds since 1970) } } }
  column: null,
  busy: Promise.resolve(),

  async start() {
    this.stopped = false;
    await this.load();
    if (this.stopped) return;
    this.showColumn();
    // Ethereal Style starts at about the same time as we do: give it a minute, then look whether something of ours went missing
    const { setTimeout, clearTimeout } = ChromeUtils.importESModule("resource://gre/modules/Timer.sys.mjs");
    const timer = setTimeout(() => this.next(() => this.healAll()), 60 * 1000);
    this.cancel = () => clearTimeout(timer);
  },

  stop() {
    this.stopped = true;
    this.cancel?.();
    if (this.column) {
      try {
        Zotero.ItemTreeManager.unregisterColumn(this.column);
      } catch (e) {
        Zotero.logError(e);
      }
    }
    this.column = null;
  },

  // One at a time: two calls that read the same numbers would each add to them
  next(fn) {
    const run = this.busy.then(fn, fn);
    this.busy = run.catch((e) => Zotero.logError(e));
    return run;
  },

  path() {
    return PathUtils.join(Zotero.DataDirectory.dir, this.FILE);
  },

  async load() {
    if (this.data) return;
    try {
      const saved = JSON.parse(await Zotero.File.getContentsAsync(this.path()));
      this.data = saved && typeof saved.papers === "object" && saved.papers ? saved.papers : {};
    } catch (e) {
      this.data = {}; // not there yet, or unreadable: ReadIN sends everything again when the switch is turned on
    }
  },

  // { papers: [{ key, seconds, last, pageCount, pages: { "1": seconds, … } }] }. key: the PDF (or EPUB, web snapshot) read in ReadIN;
  // seconds and pages are totals so far, not what was added; last in ms; pages from 1, only for PDFs.
  // Answers { saved, style, missing }: missing are keys not in this Zotero; style is true when Ethereal Style took the pages.
  save(body) {
    const papers = Array.isArray(body?.papers) ? body.papers : null;
    if (!papers) throw ReadINYidu.bridge.bad("papers is missing");
    return this.next(async () => {
      await this.load();
      const out = { saved: 0, style: false, missing: [] };
      let changed = false;
      for (const one of papers.slice(0, 2000)) {
        let item;
        try {
          item = ReadINYidu.item(one?.key);
        } catch (e) {
          out.missing.push(String(one?.key ?? ""));
          continue;
        }
        const paper = item.isRegularItem() ? item : item.parentItem || item;
        const seconds = this.whole(one.seconds);
        const at = Math.floor(this.whole(one.last) / 1000);
        const files = (this.data[paper.key] ??= {});
        const had = files[item.key] || { s: 0, at: 0 };
        if (seconds > had.s || at > had.at) {
          files[item.key] = { s: Math.max(seconds, had.s), at: Math.max(at, had.at) };
          changed = true;
        }
        await this.lastRead(item, at).catch((e) => Zotero.logError(e));
        if (one.pages && ReadINYidu.isPDF(item) && item.parentItem) {
          const took = await this.style(paper, item.key, one.pages, this.whole(one.pageCount)).catch((e) => (Zotero.logError(e), false));
          out.style = out.style || took;
        }
        out.saved++;
      }
      if (changed) {
        // written beside it first, then swapped in: a crash halfway doesn't leave half a file
        await IOUtils.writeUTF8(this.path(), JSON.stringify({ v: 1, papers: this.data }), { tmpPath: `${this.path()}.tmp` });
        this.showColumn();
      }
      return out;
    });
  },

  whole(value) {
    const n = Math.floor(Number(value));
    return Number.isFinite(n) && n > 0 ? n : 0;
  },

  // ---- 1. Zotero's own "Last Read" ----
  async lastRead(att, at) {
    if (!at || !att.isAttachment() || !("attachmentLastRead" in Zotero.Item.prototype)) return;
    if (at > Math.floor(Date.now() / 1000) + 60 || at <= (att.attachmentLastRead || 0)) return;
    att.attachmentLastRead = at;
    await att.saveTx({ skipDateModifiedUpdate: true, skipSelect: true });
  },

  // ---- 2. our column ----
  secondsOf(item) {
    const files = this.data?.[item.key];
    if (!files || item.libraryID !== ReadINYidu.libraryID()) return 0;
    return Object.values(files).reduce((sum, f) => sum + (f.s || 0), 0);
  },

  time(seconds) {
    const minutes = Math.floor(seconds / 60);
    const h = Math.floor(minutes / 60);
    const m = minutes % 60;
    const word = (key) => ReadINYidu.t(key);
    if (!minutes) return word("underMinute");
    return [h ? word("hours").replace("{n}", h) : "", m ? word("minutes").replace("{n}", m) : ""].filter(Boolean).join(" ");
  },

  showColumn() {
    const manager = Zotero.ItemTreeManager;
    if (this.stopped || typeof manager?.registerColumn !== "function" || !Object.keys(this.data || {}).length) return;
    if (this.column) {
      manager.refreshColumns?.();
      return;
    }
    const key = manager.registerColumn({
      dataKey: this.COLUMN,
      label: ReadINYidu.t("readingTime"),
      pluginID: ReadINYidu.id,
      width: "130",
      // Zotero sorts by this text: the same number of digits for everyone, so 9 minutes comes before 40
      dataProvider: (item) => {
        const seconds = item.isRegularItem() || item.isAttachment() ? this.secondsOf(item) : 0;
        return seconds ? String(seconds).padStart(9, "0") : "";
      },
      renderCell: (index, data, column, isFirst, doc) => {
        const cell = (doc || Zotero.getMainWindow().document).createElement("span");
        cell.className = `cell ${column.className || ""}`;
        cell.textContent = data ? this.time(Number(data)) : "";
        return cell;
      },
    });
    this.column = key || null;
  },

  // ---- 3. Ethereal Style ----
  styleStorage() {
    const storage = Zotero.ZoteroStyle?.api?.storage;
    return typeof storage?.get === "function" && typeof storage?.set === "function" ? storage : null;
  },

  numbers(value) {
    const out = {};
    for (const [page, seconds] of Object.entries(value && typeof value === "object" ? value : {})) {
      const n = Number(seconds);
      if (/^(0|[1-9]\d*)$/.test(page) && Number.isFinite(n) && n > 0) out[page] = n;
    }
    return out;
  },

  // What of ours is no longer there, page by page. Nothing at all left: you cleared this paper in Ethereal Style; leave it cleared.
  lost(now, ours) {
    const out = {};
    if (!Object.keys(now).length) return out;
    for (const [page, left] of Object.entries(this.numbers(ours.seen))) {
      const gone = left - (now[page] || 0);
      const added = Object.values(ours.from || {}).reduce((sum, pages) => sum + (this.numbers(pages)[page] || 0), 0);
      if (gone > 0 && added > 0) out[page] = Math.min(gone, added);
    }
    return out;
  },

  // pages: { "1": seconds } from ReadIN, or null (only put back what went missing). True when Ethereal Style has them.
  async style(paper, file, pages, pageCount) {
    const storage = this.styleStorage();
    if (!storage) return false;
    const record = (await storage.get(paper, "readingTime")) || {};
    const now = this.numbers(record.data);
    const ours = (await storage.get(paper, this.STYLE_KEY)) || {};
    const from = {};
    for (const [key, value] of Object.entries(ours.from || {})) from[key] = this.numbers(value);
    const add = this.lost(now, { ...ours, from });
    for (const [page, seconds] of Object.entries(this.numbers(pages))) {
      if (page === "0" || (pageCount && Number(page) > pageCount)) continue;
      const at = String(Number(page) - 1); // Ethereal Style counts pages from 0
      const more = Math.floor(seconds) - (from[file]?.[at] || 0);
      if (more <= 0) continue;
      add[at] = (add[at] || 0) + more;
      (from[file] ??= {})[at] = Math.floor(seconds);
    }
    if (!Object.keys(add).length) return true;
    const data = { ...now };
    for (const [page, seconds] of Object.entries(add)) data[page] = (data[page] || 0) + seconds;
    await storage.set(paper, "readingTime", { ...record, page: record.page || pageCount || 0, data });
    // "Record reading progress" turned off in Ethereal Style: it takes nothing and says nothing. Look, and don't count it as written.
    const kept = this.numbers(((await storage.get(paper, "readingTime")) || {}).data);
    if (Object.keys(add).some((page) => (kept[page] || 0) < data[page])) return false;
    const seen = {};
    for (const value of Object.values(from)) for (const page of Object.keys(value)) seen[page] = data[page] || 0;
    await storage.set(paper, this.STYLE_KEY, { v: 1, from, seen });
    this.redraw(paper);
    return true;
  },

  async healAll() {
    if (this.stopped || !this.styleStorage()) return;
    for (const key of Object.keys(this.data || {})) {
      const paper = Zotero.Items.getByLibraryAndKey(ReadINYidu.libraryID(), key);
      if (!paper || paper.deleted || !paper.isRegularItem()) continue;
      await this.style(paper, "", null, 0).catch((e) => Zotero.logError(e));
    }
  },

  redraw(paper) {
    try {
      Zotero.Notifier.trigger("redraw", "item", [paper.id], {});
    } catch (e) {
      Zotero.logError(e);
    }
  },
};
