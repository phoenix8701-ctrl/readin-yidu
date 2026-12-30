/* global Zotero, IOUtils, ChromeUtils, ReadINYidu */
// The bridge: a few doors on Zotero's own local server (port 23119 by default) so ReadIN's web page
// can list papers, fetch a PDF, and write highlights and notes back as native Zotero items.
//
// Rules the browser imposes (checked on Zotero 10 + Chrome 157, 2026-11-16):
// - Zotero blocks browser requests unless the endpoint sets allowRequestsFromUnsafeWebContent;
//   we then check the Origin header ourselves and only answer ReadIN's own pages.
// - Zotero answers OPTIONS without CORS headers, so ReadIN only sends "simple" requests:
//   GET, or POST with a plain-text body that holds JSON (no Content-Type header, no preflight).
// - Zotero's server can only send text, so PDF bytes travel as base64url.

ReadINYidu.bridge = {
  API: 19, // 2 (v0.2.0): translated PDFs saved back as attachments; 3 (v0.3.0): ReadIN can ask for an update (/readin/update);
  // 4 (v0.4.0): /readin/hello remembers the browser ReadIN is set up in, and "Open in ReadIN" opens that browser;
  // 5 (v0.5.0): notes with live Zotero citations (/readin/notes/save takes { doc }), a note the user edited is left alone
  // (sig), /readin/notes/remove, and a highlight saved again without a page label keeps the one it has;
  // 6 (v0.6.0): ReadIN also shows Zotero's image (box) and text annotations and saves its edits to them;
  // 7 (v0.7.0): web snapshots: /readin/item says { snapshot } when there's no PDF (or the snapshot itself was asked for),
  // /readin/file sends the snapshot's HTML, /readin/annotations answers [] for it (ReadIN's notes go into the "ReadIN 笔记" note);
  // 8 (v0.8.0): /readin/item/update writes a renamed title (and fixed authors or year) back to the Zotero item
  // 9 (v0.9.0): /readin/add adds a paper found from a reference in ReadIN (by DOI, with the CSL ReadIN found) and finds its PDF
  // 10 (v0.10.0): a paper is described with { journalTags }: the journal tags Ethereal Style already shows in Zotero (IF, SCI Q1, 中科院 1区…)
  // 11 (v0.12.0): /readin/annotations/save takes ink (a drawing made with ReadIN's pen: { paths, width }, PDF points)
  // 12 (v0.13.0): EPUB books: a paper is described with { epubs }, /readin/items also lists standalone EPUBs, /readin/item says { epub }
  // when there's no PDF (or the EPUB itself was asked for), /readin/file sends the EPUB, /readin/annotations answers [] for it
  // (ReadIN's notes go into the "ReadIN 笔记" note, like web snapshots)
  // 13 (v0.15.0): /readin/add also takes the PDF ReadIN already has ({ file }), papers without a DOI, and { selected: true } (the collection
  // selected in Zotero); /readin/open also shows an item in the library; /readin/annotations/save takes { nextPageRects } (a highlight that
  // runs onto the next page is drawn on both pages)
  // 14 (v0.19.0): a highlight in a { doc } note can carry { quote } (ReadIN's translation, written between the quotation marks in place
  // of the paper's own words) or { under } (the translation on a line of its own below them)
  // 15 (v0.20.0): /readin/item says { page } when "Open in ReadIN" was just clicked on a PDF open in Zotero: the page it is open at
  // 16 (v0.21.0): /readin/reading takes how long papers were read in ReadIN (reading.js); ping says { reading, style } (Ethereal Style is there)
  // 17 (v0.22.0): /readin/add takes { into }: the key of the collection chosen in ReadIN
  // 18 (v0.23.0): /readin/parent makes the item a loose PDF is missing, /readin/parent/undo takes it back; ping says { trMark } (the sign
  // the "Translate for Zotero" plugin puts around its translations), and a note with a translation in it doesn't repeat that one
  // 19 (v0.24.0): /readin/files says which PDFs aren't on this computer and why, /readin/files/fetch has Zotero download one (files.js)
  TAG: "ReadIN 译文",
  paths: [],

  start() {
    const Y = ReadINYidu;
    this.patchZotero7();
    const get = (path, fn) => this.add(path, "GET", (req) => fn(req.searchParams, req));
    const post = (path, fn) => this.add(path, "POST", (req) => fn(this.json(req), req));

    get("/readin/ping", () => ({
      ok: true, plugin: "readin-yidu", version: Y.version, api: this.API, zotero: Zotero.version, site: Y.site(),
      menu: Y.ui.hasMenu(), update: true, browser: Y.pref("browser", ""), home: true,
      mark: Y.mark(),
      reading: true, style: Boolean(Y.reading.styleStorage()),
      trMark: this.translatorMark(),
    }));
    // ReadIN says hello when it connects, so "Open in ReadIN" opens the same ReadIN (international or mainland).
    // v0.4.0: and in the same browser. ReadIN sends { browser, ready }: ready is true only when ReadIN is set up in that browser
    // (its own AI access or an account), so a browser Zotero merely opened once doesn't take over. A set-up browser
    // we can't open by name ("other") means: use the default browser.
    // v0.11.2 (ping says home: true): ReadIN also says { home }. When it moves to its new address, a person who lands on the new,
    // still empty page must not make "Open in ReadIN" go there from now on (their books and notes are still at the old address).
    // So home: false leaves the remembered site alone; ReadIN says home: true once that page holds their things. Older ReadIN
    // pages don't send home: they keep the old rule (the page that says hello is the one to open).
    post("/readin/hello", (body, req) => {
      if (/^https:\/\//.test(req.headers.origin) && !(body && body.home === false)) Y.setPref("site", req.headers.origin);
      if (body && body.ready === true && typeof body.browser === "string") {
        Y.setPref("browser", Y.BROWSERS[body.browser] ? body.browser : "default");
      }
      // v0.18.0: { app } says whether ReadIN is running as the installed app (a window of its own) or in a tab. Whichever it was last,
      // in the browser we open, is where "Open in ReadIN" goes. Not sent (an older ReadIN): leave what we know alone.
      if (body && typeof body.app === "boolean" && body.home !== false && body.browser === Y.pref("browser", "")) {
        Y.setPref("app", body.app && Y.APPS[body.browser] ? body.browser : "");
      }
      // appFailed: the app was opened from here and never asked for the paper, so the browser was used (yidu.js, waitForApp)
      return { ok: true, site: Y.site(), browser: Y.pref("browser", ""), app: Y.pref("app", ""), appFailed: Y.pref("appFailed", "0") !== "0" };
    });
    get("/readin/collections", () => ({ collections: this.collections() }));
    get("/readin/items", (q) => this.items(q.get("collection"), q.get("keys")));
    get("/readin/item", (q) => {
      Y.appAnswered(q.get("key")); // the first thing ReadIN asks when it opens a paper
      const info = this.itemInfo(q.get("key"));
      const page = Y.askedPage(info.pdf?.key);
      return page ? { ...info, page } : info;
    });
    post("/readin/item/update", (body) => this.updateItem(body));
    get("/readin/file", (q) => this.file(q.get("key")));
    // v0.24.0: which of these PDFs aren't on this computer, and having Zotero download one of them
    post("/readin/files", (body) => Y.files.missing(body));
    post("/readin/files/fetch", (body) => Y.files.fetch(body));
    get("/readin/annotations", (q) => this.annotations(q.get("key")));
    post("/readin/annotations/save", (body) => this.saveAnnotation(body));
    post("/readin/annotations/delete", (body) => this.deleteAnnotations(body));
    post("/readin/notes/save", (body) => this.saveNote(body));
    post("/readin/notes/remove", (body) => this.removeNote(body));
    // v0.23.0: a PDF with no item above it can't have notes; the person asked ReadIN to make that item (or to take it back)
    post("/readin/parent", (body) => this.oneAtATime(() => this.makeParent(body)));
    post("/readin/parent/undo", (body) => this.oneAtATime(() => this.undoParent(body)));
    // v0.2.0: ReadIN's translated PDF goes back under the same paper
    get("/readin/translations", (q) => this.translations(q.get("key")));
    post("/readin/attach", (body) => this.attach(body));
    post("/readin/open", (body) => this.open(body));
    // v0.21.0: how long papers were read in ReadIN (only when its switch is on)
    post("/readin/reading", (body) => Y.reading.save(body));
    // v0.3.0: ReadIN found the plugin too old → update now through Zotero's add-on manager (updater.js)
    post("/readin/update", () => Y.updater.check({ manual: true }));
    // v0.9.0: a paper found from a reference in ReadIN goes into Zotero
    post("/readin/add", (body) => this.oneAtATime(() => this.addPaper(body)));
  },

  stop() {
    for (const path of this.paths) delete Zotero.Server.Endpoints[path];
    this.paths = [];
    this.unpatchZotero7();
  },

  // v0.14.0: Zotero 7. Its local server has no allowRequestsFromUnsafeWebContent (Zotero 8 added it): every browser request
  // to our doors got "403 Request not allowed". Zotero 7 lets a request through when it says Zotero-Allowed-Request, but
  // a web page can't add that header without a preflight Zotero doesn't answer. So on Zotero 7 only, and only for our own
  // doors, we say it for the request before Zotero checks: the same opt-in Zotero 8+ gives us. Our own check stays as it is
  // (respond(): only ReadIN's own pages get an answer), so other web pages are still turned away.
  // v0.17.1: up to Zotero 7.0.15 the server's class was called DataListener; 7.0.16 rewrote it as RequestHandler. Looking only for
  // the new name, the plugin left 7.0.0–7.0.15 alone, and ReadIN could never connect there (a Windows user on 7.0.3, 12-20).
  patchZotero7() {
    const proto = (Zotero.Server.RequestHandler || Zotero.Server.DataListener)?.prototype;
    const original = proto?._processEndpoint;
    if (typeof original !== "function" || String(original).includes("allowRequestsFromUnsafeWebContent")) return; // Zotero 8+
    const wrapper = function (...args) {
      if (wrapper.active && this.endpoint?.prototype?.readinYidu === true && this.headers) {
        this.headers["zotero-allowed-request"] = "1";
      }
      return original.apply(this, args);
    };
    wrapper.active = true;
    proto._processEndpoint = wrapper;
    this.patch = { proto, original, wrapper };
  },

  unpatchZotero7() {
    if (!this.patch) return;
    const { proto, original, wrapper } = this.patch;
    wrapper.active = false; // if another plugin wrapped it after us, ours just passes requests on from now on
    if (proto._processEndpoint === wrapper) proto._processEndpoint = original;
    this.patch = null;
  },

  add(path, method, handler) {
    const bridge = this;
    const Endpoint = function () {};
    Endpoint.prototype = {
      readinYidu: true, // Zotero 7 (patchZotero7)
      supportedMethods: [method],
      supportedDataTypes: "*",
      allowRequestsFromUnsafeWebContent: true,
      // One parameter: Zotero passes { method, pathname, searchParams, headers, data } and sends what we return.
      init: async function (req) {
        return bridge.respond(bridge.lowerCaseHeaders(req), handler);
      },
    };
    Zotero.Server.Endpoints[path] = Endpoint;
    this.paths.push(path);
  },

  // v0.17.1: Zotero 7.0.15 and older hand over the header names as the browser wrote them ("Origin"); later ones answer to any case.
  lowerCaseHeaders(req) {
    if (Zotero.Server.RequestHandler) return req;
    const headers = {};
    for (const [name, value] of Object.entries(req.headers || {})) headers[name.toLowerCase()] = value;
    return { ...req, headers };
  },

  async respond(req, handler) {
    const headers = { "Content-Type": "application/json; charset=utf-8" };
    const origin = req.headers.origin;
    if (!origin || !ReadINYidu.allowedOrigins().includes(origin)) {
      return [403, headers, JSON.stringify({ error: "origin not allowed" })];
    }
    headers["Access-Control-Allow-Origin"] = origin;
    headers["Vary"] = "Origin";
    try {
      return [200, headers, JSON.stringify(await handler(req))];
    } catch (e) {
      const status = e.status || (/^not found/.test(e.message) ? 404 : 500);
      if (status === 500) Zotero.logError(e);
      return [status, headers, JSON.stringify({ error: e.message })];
    }
  },

  // text/plain bodies arrive already decoded from UTF-8.
  json(req) {
    if (typeof req.data !== "string") return req.data || {};
    try {
      return JSON.parse(req.data);
    } catch (e) {
      throw this.bad("body is not JSON");
    }
  },

  bad(message) {
    const e = new Error(message);
    e.status = 400;
    return e;
  },

  collections() {
    return Zotero.Collections.getByLibrary(ReadINYidu.libraryID(), true).map((c) => ({
      key: c.key, name: c.name, parentKey: c.parentKey || null,
    }));
  },

  describe(item) {
    const Y = ReadINYidu;
    return {
      key: item.key,
      title: item.getDisplayTitle(),
      csl: Zotero.Utilities.Item.itemToCSLJSON(item),
      collections: item.getCollections().map((id) => Zotero.Collections.get(id).key),
      dateModified: Zotero.Date.sqlToISO8601(item.dateModified),
      dateAdded: Zotero.Date.sqlToISO8601(item.dateAdded), // v0.13.1: ReadIN's shelf can sort by when a paper was added (Zotero's "Date Added")
      // translation: a translated PDF ReadIN saved back (v0.11.1; listed after the paper's own PDFs)
      // si (v0.13.2, always true or false): looks like supplementary material, listed after the article; ReadIN takes a boolean
      // here to mean this plugin already put the article first
      pdfs: Y.sortedPdfs(item).map(({ att: a, si }) => ({ key: a.key, filename: ReadINYidu.fileName(a), linkMode: a.attachmentLinkMode, si, ...(Y.isTranslation(a) ? { translation: true } : {}) })),
      snapshots: Y.snapshotsOf(item).map((a) => ({ key: a.key, filename: ReadINYidu.fileName(a) })),
      epubs: Y.epubsOf(item).map((a) => ({ key: a.key, filename: ReadINYidu.fileName(a) })), // v0.13.0
      ...this.styleTags(item),
    };
  },

  // v0.10.0: journal tags (impact factor, JCR and CAS quartiles) are paid data, looked up with the user's own easyScholar key by
  // other plugins. Ethereal Style (Zotero.ZoteroStyle) keeps them to itself (not in Extra), so we ask it for what its
  // "publicationTags" column shows - the same call its users put in Better Notes templates:
  // Zotero.ZoteroStyle.api.renderCell(item, "publicationTags").childNodes, one node per tag.
  // Answers { journalTags: ["SCI Q1", "IF 11.9", ...] } or {} (no Ethereal Style, no journal, nothing found, or it threw).
  // Tags belong to a journal, so they are remembered per journal for this Zotero session; an empty answer (Ethereal Style may
  // still be looking it up) is asked again after STYLE_RETRY. Only papers with a PDF are asked: ReadIN only lists those.
  STYLE_RETRY: 10 * 60 * 1000,
  styleCache: new Map(),
  styleTags(item) {
    const api = Zotero.ZoteroStyle?.api;
    if (typeof api?.renderCell !== "function" || !item.isRegularItem() || !ReadINYidu.pdfsOf(item).length) return {};
    let journal = "";
    try {
      journal = String(item.getField("publicationTitle") || "").trim();
    } catch {}
    if (!journal) return {};
    const saved = this.styleCache.get(journal);
    if (saved && (saved.tags.length || Date.now() - saved.at < this.STYLE_RETRY)) {
      return saved.tags.length ? { journalTags: saved.tags } : {};
    }
    let tags = [];
    try {
      const cell = api.renderCell(item, "publicationTags");
      if (cell && typeof cell.then !== "function" && cell.childNodes) {
        tags = Array.from(cell.childNodes, (node) => String(node.textContent || "").replace(/[\s\u3164\u00a0]+/g, " ").trim())
          .filter(Boolean).map((text) => text.slice(0, 32)).slice(0, 8);
      }
    } catch {
      tags = [];
    }
    this.styleCache.set(journal, { tags, at: Date.now() });
    return tags.length ? { journalTags: tags } : {};
  },

  async items(collectionKey, keys) {
    const Y = ReadINYidu;
    let items;
    if (keys) {
      items = keys.split(",").map((k) => Y.item(k.trim()));
    } else if (collectionKey) {
      const collection = Zotero.Collections.getByLibraryAndKey(Y.libraryID(), collectionKey);
      if (!collection) throw new Error("not found: " + collectionKey);
      items = collection.getChildItems(false, false);
    } else {
      items = await Zotero.Items.getAll(Y.libraryID(), true, false);
    }
    // Standalone PDFs (no parent item) count as papers too; so do standalone EPUBs (v0.13.0).
    items = items.filter((i) => i.isRegularItem() || ((Y.isPDF(i) || Y.isEPUB(i)) && i.isTopLevelItem()));
    // v0.15.1: a paper Zotero can't describe is left out instead of failing the whole list; "skipped" says how many
    const out = [];
    let skipped = 0;
    for (const item of items) {
      try {
        out.push(this.describe(item));
      } catch (e) {
        skipped++;
        Zotero.logError(e);
      }
    }
    return { items: out, ...(skipped ? { skipped } : {}) };
  },

  // key may be a paper, one of its PDFs, (v0.13.0) one of its EPUBs or (v0.7.0) one of its web snapshots. "pdf" is the PDF to open;
  // "epub" is the EPUB, sent when there is no PDF or the EPUB itself was asked for; "snapshot" the web snapshot, sent when there is
  // neither (or the snapshot itself was asked for). Only one of the three is set.
  itemInfo(key) {
    const Y = ReadINYidu;
    const item = Y.item(key);
    const paper = (Y.isPDF(item) || Y.isEPUB(item) || Y.isSnapshot(item)) && item.parentItem ? item.parentItem : item;
    const asked = Y.isPDF(item) || Y.isEPUB(item) || Y.isSnapshot(item);
    const pdf = Y.isPDF(item) ? item : asked ? null : Y.pdfsOf(paper)[0] || null;
    const epub = Y.isEPUB(item) ? item : asked || pdf ? null : Y.epubsOf(paper)[0] || null;
    const snapshot = Y.isSnapshot(item) ? item : asked || pdf || epub ? null : Y.snapshotsOf(paper)[0] || null;
    return {
      item: this.describe(paper),
      pdf: pdf && { key: pdf.key, filename: ReadINYidu.fileName(pdf) },
      epub: epub && { key: epub.key, filename: ReadINYidu.fileName(epub) },
      snapshot: snapshot && { key: snapshot.key, filename: ReadINYidu.fileName(snapshot) },
    };
  },

  // v0.8.0: the user renamed a paper in ReadIN (or fixed its authors or year in ReadIN's "reference" window).
  // Only the fields sent are written: { key, title?, creators?: [{ firstName, lastName } | { name }], date? }.
  // creators replaces only the item's main creators (authors for most types); editors, translators and the rest stay.
  // A loose PDF (no parent item) only has a title. Answers the item the way /readin/items describes it.
  async updateItem({ key, title, creators, date } = {}) {
    const item = ReadINYidu.item(key);
    const regular = item.isRegularItem();
    if (!regular && !item.isAttachment()) throw this.bad("not a paper");
    let changed = false;
    if (title !== undefined) {
      const text = String(title).replace(/\s+/g, " ").trim();
      if (!text) throw this.bad("title is empty");
      // Some types call their title something else (a case's "caseName", a law's "nameOfAct")
      const titleID = Zotero.ItemFields.getID("title");
      const field = Zotero.ItemFields.isValidForType(titleID, item.itemTypeID)
        ? "title"
        : Zotero.ItemFields.getFieldIDFromTypeAndBase(item.itemTypeID, "title") || "title";
      if (item.getField(field) !== text) {
        item.setField(field, text);
        changed = true;
      }
    }
    if (regular && Array.isArray(creators)) {
      const main = Zotero.CreatorTypes.getPrimaryIDForType(item.itemTypeID);
      const named = creators
        .map((c) => (c && c.name
          ? { name: String(c.name).trim(), fieldMode: 1, creatorTypeID: main }
          : { firstName: String((c && c.firstName) || "").trim(), lastName: String((c && c.lastName) || "").trim(), fieldMode: 0, creatorTypeID: main }))
        .filter((c) => c.name || c.lastName || c.firstName);
      const others = item.getCreators().filter((c) => c.creatorTypeID !== main);
      item.setCreators([...named, ...others]);
      changed = true;
    }
    if (regular && date !== undefined) {
      const text = String(date).trim();
      if (item.getField("date") !== text) {
        item.setField("date", text);
        changed = true;
      }
    }
    if (changed) await item.saveTx();
    return { ok: true, changed, item: this.describe(item) };
  },

  // v0.9.0: ReadIN's reference card ("Look it up") found a paper the user is reading about, and they asked to add it to Zotero.
  // { doi, csl, near }: a paper with this DOI already in the library is answered { exists: true } and nothing is added;
  // otherwise a new item is made from the CSL ReadIN found (Crossref / OpenAlex), put in the collections of the paper being read
  // (near, its Zotero key), and Zotero's own "Find Available PDF" runs in the background with the user's library access.
  // v0.15.0, for papers opened with ReadIN's browser extension: { file: { name, base64url } } is the PDF ReadIN already has, saved under
  // the item instead of looking for one online; a DOI is then optional (a paper without one is matched by title, year and first author);
  // { selected: true } puts a new item in the collection selected in Zotero, like Zotero's own browser connector.
  // A paper that is already there is never moved or changed; it only gets the PDF when it has none. The answer says which PDF is the
  // paper's ({ pdf }) and whether it is the very file that was sent ({ same }).
  async addPaper({ doi, csl, near, into, selected, file } = {}) {
    const Y = ReadINYidu;
    const raw = String(doi || "").trim().replace(/^https?:\/\/(dx\.)?doi\.org\//i, "").replace(/^doi:\s*/i, "");
    const clean = /^10\.\d{4,9}\/\S+$/.test(raw) ? raw : "";
    const bytes = file ? this.pdfBytes(file) : null; // check it before anything is written
    if (!clean && !bytes) throw this.bad("bad doi");
    const meta = csl && typeof csl === "object" ? csl : {};
    const libraryID = Y.libraryID();
    const chosen = into ? this.collectionToAddTo(libraryID, into) : null; // gone since ReadIN read the list: say so, write nothing
    const found = (clean && await this.findByDoi(libraryID, clean)) || (bytes && await this.findByTitle(libraryID, meta, clean)) || null;
    if (found) {
      const answer = { ok: true, exists: true, key: found.key, title: found.getDisplayTitle() };
      if (chosen) Object.assign(answer, await this.alsoPutIn(found, chosen));
      if (!bytes) return answer;
      const own = Y.pdfsOf(found).filter((a) => !Y.isTranslation(a));
      if (!own.length) {
        const att = await this.importPdf(found, bytes, file.name);
        return { ...answer, pdf: att.key, added: true, same: true };
      }
      const same = await this.sameFile(own, bytes);
      return { ...answer, pdf: (same || own[0]).key, added: false, same: Boolean(same) };
    }
    if (!String(meta.title || "").trim()) throw this.bad("no title");
    const item = new Zotero.Item();
    item.libraryID = libraryID;
    const data = { type: "article-journal", ...meta };
    delete data.DOI;
    Zotero.Utilities.Item.itemFromCSLJSON(item, clean ? { ...data, DOI: clean } : data);
    let collections = [];
    let collectionName = "";
    if (chosen) {
      collections = [chosen.id];
    } else if (near) {
      try {
        const paper = Y.item(String(near));
        const top = paper.isAttachment() && paper.parentItem ? paper.parentItem : paper;
        collections = top.getCollections();
      } catch (e) {
        collections = [];
      }
    } else if (selected) {
      const open = this.selectedCollection(libraryID);
      if (open) collections = [open.id];
    }
    if (collections.length) {
      item.setCollections(collections);
      // v0.22.0: always say where it went (it used to be only for { selected }); in several collections, the first one
      collectionName = Zotero.Collections.get(collections[0])?.name || "";
    }
    await item.saveTx();
    const answer = { ok: true, exists: false, key: item.key, title: item.getDisplayTitle(), collection: collections.length > 0, collectionName };
    if (!bytes) {
      this.findPdf(item);
      return answer;
    }
    try {
      const att = await this.importPdf(item, bytes, file.name);
      return { ...answer, pdf: att.key, added: true, same: true };
    } catch (e) {
      await item.eraseTx(); // no half-saved paper: ReadIN tries again later and would find an item without its PDF
      throw e;
    }
  },

  // v0.22.0: the collection chosen in ReadIN
  collectionToAddTo(libraryID, key) {
    const found = Zotero.Collections.getByLibraryAndKey(libraryID, String(key));
    if (found && !found.deleted) return found;
    const e = new Error("no such collection");
    e.status = 404;
    throw e;
  },

  // A paper Zotero already has is put in the chosen collection as well. It stays in the ones it was in; nothing else about it changes
  async alsoPutIn(item, collection) {
    const put = !collection.hasItem(item.id);
    if (put) {
      await Zotero.DB.executeTransaction(() => collection.addItem(item.id));
    }
    return { put, collection: true, collectionName: collection.name };
  },

  // v0.23.0: Zotero keeps notes under a paper's item, never under a PDF. A PDF dragged into Zotero that it couldn't recognize has no item,
  // so ReadIN had nowhere to put its notes. This is what Zotero's own "Create Parent Item" does (zoteroPane.js, createEmptyParent), with
  // the title and authors ReadIN knows: { pdf, csl }. Only when the person said yes in ReadIN. The PDF keeps its key, title, file name,
  // tags and highlights; its collections move up to the item, because Zotero files items, not the PDFs under them.
  // Already under an item (made in Zotero in the meantime): that item is the answer, with { existed: true }, and nothing is written.
  async makeParent({ pdf, csl } = {}) {
    const Y = ReadINYidu;
    const att = Y.item(pdf);
    if (!Y.isPDF(att)) throw this.bad("not a PDF attachment");
    if (att.parentItem) return { ok: true, existed: true, item: this.describe(att.parentItem) };
    const meta = csl && typeof csl === "object" ? csl : {};
    const name = Y.fileName(att);
    const title = String(meta.title || "").trim() || String(att.getField("title") || "").trim() || name;
    const parent = new Zotero.Item();
    parent.libraryID = att.libraryID;
    // Nothing but a title: "Document", as Zotero does. The title then is mostly the file's name, so its ending goes
    const known = Boolean(meta.author?.length || meta.DOI || meta["container-title"] || meta.publisher);
    const data = { ...meta, type: known ? meta.type || "article-journal" : "document", title: known ? title : title.replace(/\.pdf$/i, "") };
    Zotero.Utilities.Item.itemFromCSLJSON(parent, data);
    const collections = att.getCollections();
    if (collections.length) parent.setCollections(collections);
    await Zotero.DB.executeTransaction(async () => {
      att.parentID = await parent.save();
      await att.save();
    });
    return { ok: true, existed: false, item: this.describe(parent) };
  },

  // The PDF goes back to where it was, the item and the notes ReadIN wrote under it go to Zotero's trash. Only while nothing else has been
  // put under the item: { undone: false } then, and nothing changes. notes: the keys of the notes ReadIN wrote there.
  async undoParent({ pdf, item, notes } = {}) {
    const Y = ReadINYidu;
    const att = Y.item(pdf);
    const parent = att.parentItem;
    if (!Y.isPDF(att) || !parent || parent.key !== String(item || "")) return { undone: false };
    const ours = new Set(Array.isArray(notes) ? notes.map(String) : []);
    const live = (ids) => ids.map((id) => Zotero.Items.get(id)).filter((i) => i && !i.deleted);
    if (live(parent.getAttachments()).some((a) => a.id !== att.id) || live(parent.getNotes()).some((n) => !ours.has(n.key))) return { undone: false };
    const collections = parent.getCollections();
    await Zotero.DB.executeTransaction(async () => {
      att.parentItemID = null;
      att.setCollections(collections);
      await att.save();
    });
    await Zotero.Items.trashTx([parent.id]);
    return { undone: true };
  },

  // Two ReadIN tabs adding the same paper at once would both find nothing and add it twice: one after the other
  oneAtATime(work) {
    const run = (this.lastAdd || Promise.resolve()).then(work, work);
    this.lastAdd = run.catch(() => {});
    return run;
  },

  // The collection selected in Zotero's window, when it belongs to My Library (a group library, a saved search, several
  // collections at once or no window at all: none, so the paper just goes to My Library)
  selectedCollection(libraryID) {
    try {
      const chosen = Zotero.getActiveZoteroPane()?.getSelectedCollection();
      return chosen && chosen.libraryID === libraryID && !chosen.deleted ? chosen : null;
    } catch (e) {
      return null;
    }
  },

  pdfBytes(file) {
    if (typeof file.base64url !== "string" || !file.base64url) throw this.bad("file has no data");
    const bytes = new Uint8Array(ChromeUtils.base64URLDecode(file.base64url, { padding: "ignore" }));
    if (bytes.length < 5 || String.fromCharCode(...bytes.subarray(0, 5)) !== "%PDF-") throw this.bad("not a PDF");
    return bytes;
  },

  // Write the bytes to a temporary file named name, give its path to use(), and clean up
  async withTempPdf(bytes, name, use) {
    const safe = String(name || "ReadIN.pdf").replace(/[\\/:*?"<>|\u0000-\u001f]/g, "_").slice(0, 150);
    const dir = PathUtils.join(Zotero.getTempDirectory().path, "readin-" + Zotero.Utilities.randomString(8));
    await IOUtils.makeDirectory(dir);
    const path = PathUtils.join(dir, safe.toLowerCase().endsWith(".pdf") ? safe : safe + ".pdf");
    try {
      await IOUtils.write(path, bytes);
      return await use(path, safe);
    } finally {
      await IOUtils.remove(dir, { recursive: true, ignoreAbsent: true });
    }
  },

  // The paper's own PDF under its item, titled and (unless the user turned that off in Zotero) named the way Zotero does it
  importPdf(item, bytes, name) {
    return this.withTempPdf(bytes, name, (path) => {
      const options = { file: path, contentType: "application/pdf", title: "PDF", parentItemID: item.id };
      try {
        if (Zotero.Attachments.shouldAutoRenameFile(false, item.libraryID)) options.fileBaseName = Zotero.Attachments.getFileBaseNameFromItem(item);
      } catch (e) {
        Zotero.logError(e); // keep the name ReadIN gave it
      }
      return Zotero.Attachments.importFromFile(options);
    });
  },

  // Which of these attachments is exactly this file
  async sameFile(atts, bytes) {
    for (const att of atts) {
      try {
        const path = await att.getFilePathAsync();
        if (!path || (await IOUtils.stat(path)).size !== bytes.length) continue;
        const theirs = await IOUtils.read(path);
        if (theirs.every((b, i) => b === bytes[i])) return att;
      } catch (e) {
        Zotero.logError(e);
      }
    }
    return null;
  },

  // A paper without a DOI (many Chinese and Japanese journals): the same title, and nothing that says it is another paper
  // (another DOI, another year, another first author). Only titles of some length, so "Editorial" doesn't match every editorial.
  async findByTitle(libraryID, csl, doi) {
    const plain = (text) => String(text || "").replace(/<[^>]+>/g, "").normalize("NFKC").toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "");
    const title = plain(csl.title);
    if (title.length < (/[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]/.test(title) ? 6 : 15)) return null;
    const year = String(csl.issued?.["date-parts"]?.[0]?.[0] || "");
    const first = plain(csl.author?.[0]?.family || csl.author?.[0]?.literal);
    const s = new Zotero.Search();
    s.libraryID = libraryID;
    // the longest word (or, in Chinese and Japanese, the first few characters in a row): punctuation and spaces may differ
    const word = String(csl.title).replace(/<[^>]+>/g, " ").split(/[^\p{L}\p{N}]+/u).sort((a, b) => b.length - a.length)[0];
    s.addCondition("title", "contains", word.slice(0, 12));
    const items = await Zotero.Items.getAsync(await s.search());
    return items.find((i) => {
      if (!i.isRegularItem() || i.deleted || plain(i.getField("title")) !== title) return false;
      const theirDoi = String(i.getField("DOI") || "").trim();
      if (doi && theirDoi && theirDoi.toLowerCase() !== doi.toLowerCase()) return false;
      const theirYear = (String(i.getField("date", true) || "").match(/^\d{4}/) || [""])[0].replace("0000", "");
      if (year && theirYear && theirYear !== year) return false;
      const c = i.getCreators()[0];
      const theirs = c ? plain(c.lastName) : "";
      return !first || !theirs || theirs.startsWith(first) || first.startsWith(theirs);
    }) || null;
  },

  // DOIs are case-insensitive: search loosely, then compare in lower case
  async findByDoi(libraryID, doi) {
    const s = new Zotero.Search();
    s.libraryID = libraryID;
    s.addCondition("DOI", "contains", doi);
    const items = await Zotero.Items.getAsync(await s.search());
    const want = doi.toLowerCase();
    return items.find((i) => i.isRegularItem() && !i.deleted && String(i.getField("DOI") || "").trim().toLowerCase() === want) || null;
  },

  // Zotero's "Find Available PDF" (Zotero 7+: addAvailableFile; older: addAvailablePDF). Tests turn it off (no network).
  findPdf(item) {
    const Y = ReadINYidu;
    if (!Y.pref("findPdf", true)) {
      if (Y.pref("testHooks", false)) Y.lastFind = item.key;
      return;
    }
    const A = Zotero.Attachments;
    const run = A.addAvailableFile || A.addAvailablePDF;
    if (run) Promise.resolve(run.call(A, item)).catch((e) => Zotero.logError(e));
  },

  async file(key) {
    const att = ReadINYidu.item(key);
    if (!ReadINYidu.isPDF(att) && !ReadINYidu.isSnapshot(att) && !ReadINYidu.isEPUB(att)) throw this.bad("not a PDF, EPUB or web snapshot attachment");
    const path = await att.getFilePathAsync();
    if (!path) {
      const e = new Error("file not on this computer");
      e.status = 404;
      throw e;
    }
    const bytes = await IOUtils.read(path);
    return { key, filename: ReadINYidu.fileName(att), size: bytes.length, base64url: ChromeUtils.base64URLEncode(bytes, { pad: false }) };
  },

  async annotations(key) {
    const att = ReadINYidu.item(key);
    // v0.7.0 / v0.13.0: ReadIN doesn't read snapshot or EPUB annotations yet (its notes go into the "ReadIN 笔记" note)
    if (ReadINYidu.isSnapshot(att) || ReadINYidu.isEPUB(att)) return { annotations: [] };
    if (!ReadINYidu.isPDF(att)) throw this.bad("not a PDF attachment");
    const list = [];
    for (const a of att.getAnnotations()) list.push(await Zotero.Annotations.toJSON(a));
    return { annotations: list };
  },

  sortIndex(pageIndex, offset, top) {
    const pad = (n, width) => String(Math.max(0, Math.round(Number(n) || 0))).padStart(width, "0");
    return `${pad(pageIndex, 5)}|${pad(offset, 6)}|${pad(top, 5)}`;
  },

  async saveAnnotation({ attachmentKey, annotation: a }) {
    const Y = ReadINYidu;
    const att = Y.item(attachmentKey);
    if (!Y.isPDF(att)) throw this.bad("not a PDF attachment");
    // v0.6.0: image (a box drawn around a formula or a figure) and text (words typed on the page) too.
    // v0.12.0: ink too (drawn with ReadIN's pen, e.g. circling a node on a figure): paths are [[x1, y1, x2, y2, ...], ...] in PDF points.
    if (!a || !["highlight", "underline", "note", "image", "text", "ink"].includes(a.type)) throw this.bad("type must be highlight, underline, note, image, text or ink");
    const pageIndex = Number(a.pageIndex);
    if (!Number.isInteger(pageIndex) || pageIndex < 0) throw this.bad("bad pageIndex");
    const ink = a.type === "ink";
    const rects = a.rects;
    if (!ink && (!Array.isArray(rects) || !rects.length || !rects.every((r) => Array.isArray(r) && r.length === 4 && r.every(Number.isFinite)))) {
      throw this.bad("rects must be [[x1, y1, x2, y2], ...]");
    }
    // v0.15.0: a highlight that runs onto the next page: the lines there, like Zotero's own reader keeps them
    const spans = a.type === "highlight" || a.type === "underline";
    let nextPageRects = spans ? a.nextPageRects : null;
    if (nextPageRects && (!Array.isArray(nextPageRects) || !nextPageRects.every((r) => Array.isArray(r) && r.length === 4 && r.every(Number.isFinite)))) {
      throw this.bad("nextPageRects must be [[x1, y1, x2, y2], ...]");
    }
    const paths = ink ? a.paths : null;
    if (ink && (!Array.isArray(paths) || !paths.length || paths.length > 500
      || !paths.every((p) => Array.isArray(p) && p.length >= 4 && p.length % 2 === 0 && p.length <= 20000 && p.every(Number.isFinite)))) {
      throw this.bad("paths must be [[x1, y1, x2, y2, ...], ...]");
    }
    const width = ink ? Number(a.width) : 0;
    if (ink && !(width > 0 && width < 100)) throw this.bad("bad width");
    let existing = null;
    if (a.key) {
      try {
        Zotero.DataObjectUtilities.checkKey(a.key);
      } catch (e) {
        throw this.bad("bad key");
      }
      existing = Zotero.Items.getByLibraryAndKey(Y.libraryID(), a.key);
      if (existing) {
        if (!existing.isAnnotation() || existing.parentItemID !== att.id) throw this.bad("key belongs to something else");
        if (existing.annotationIsExternal) throw this.bad("annotation lives in the PDF file and is read-only");
        if (existing.deleted) {
          existing.deleted = false;
        }
        // Not mentioned (an older ReadIN): a highlight drawn across two pages in Zotero keeps its second half when its color or
        // comment changes. [] takes it away.
        if (spans && nextPageRects === undefined) nextPageRects = this.keptNextPageRects(existing, pageIndex);
      }
    }
    // v0.4.1: Zotero replaces an annotation's tags with the ones we pass. ReadIN doesn't send tags yet, so editing a highlight
    // in ReadIN (a thought, a color) used to wipe the tags added in Zotero. Keep them unless ReadIN sends its own list.
    const tags = Array.isArray(a.tags)
      ? a.tags.map((t) => String(t).trim()).filter(Boolean).map((name) => ({ name }))
      : existing
        ? existing.getTags().map((t) => ({ name: t.tag }))
        : [];
    const item = await Zotero.Annotations.saveFromJSON(att, {
      key: a.key || Zotero.DataObjectUtilities.generateKey(),
      type: a.type,
      text: String(a.text || ""),
      comment: String(a.comment || ""),
      color: /^#[0-9a-f]{6}$/i.test(a.color) ? a.color : "#ffd400",
      // v0.5.0: ReadIN sends the page number printed on the paper for its own highlights. Without one (a highlight made
      // in Zotero), keep the label Zotero gave it instead of falling back to the PDF page number.
      pageLabel: String(a.pageLabel || (existing && existing.annotationPageLabel) || pageIndex + 1),
      sortIndex: this.sortIndex(pageIndex, a.offset, a.top),
      position: a.type === "text"
        ? { pageIndex, rects, fontSize: Number(a.fontSize) > 0 ? Number(a.fontSize) : 14, rotation: Number(a.rotation) || 0 }
        : ink
          ? { pageIndex, width, paths }
          : nextPageRects && nextPageRects.length
            ? { pageIndex, rects, nextPageRects }
            : { pageIndex, rects },
      tags,
    });
    return { key: item.key, dateModified: Zotero.Date.sqlToISO8601(item.dateModified) };
  },

  keptNextPageRects(existing, pageIndex) {
    try {
      const position = JSON.parse(existing.annotationPosition);
      return position.pageIndex === pageIndex ? position.nextPageRects : null;
    } catch (e) {
      return null;
    }
  },

  // Deleted highlights go to Zotero's trash, so a mistake can be undone there.
  async deleteAnnotations({ attachmentKey, keys }) {
    const Y = ReadINYidu;
    const att = Y.item(attachmentKey);
    if (!Array.isArray(keys)) throw this.bad("keys must be a list");
    const ids = [];
    const trashed = [];
    for (const key of keys) {
      const a = Zotero.Items.getByLibraryAndKey(Y.libraryID(), key);
      if (!a || !a.isAnnotation() || a.parentItemID !== att.id || a.deleted || a.annotationIsExternal) continue;
      ids.push(a.id);
      trashed.push(key);
    }
    if (ids.length) await Zotero.Items.trashTx(ids);
    return { trashed };
  },

  // The paper a translated PDF belongs under: the regular item, or a standalone PDF itself.
  paperOf(key) {
    const Y = ReadINYidu;
    const item = Y.item(key);
    return Y.isPDF(item) && item.parentItem ? item.parentItem : item;
  },

  // Translated PDFs ReadIN saved earlier (tagged "ReadIN 译文"), newest first.
  translationsUnder(paper) {
    const ids = paper.isRegularItem() ? paper.getAttachments() : [];
    return ids
      .map((id) => Zotero.Items.get(id))
      .filter((a) => a && !a.deleted && a.hasTag(this.TAG))
      .sort((a, b) => (b.dateAdded > a.dateAdded ? 1 : -1));
  },

  translations(key) {
    const items = this.translationsUnder(this.paperOf(key)).map((a) => ({
      key: a.key, title: a.getField("title"), filename: ReadINYidu.fileName(a), dateAdded: Zotero.Date.sqlToISO8601(a.dateAdded),
    }));
    return { items };
  },

  // files: [{ name, title, base64url }]; replace: keys of earlier translations to move to the trash.
  async attach({ parentKey, files, replace }) {
    const Y = ReadINYidu;
    const paper = this.paperOf(parentKey);
    if (!Array.isArray(files) || !files.length || files.length > 4) throw this.bad("files must be a list of 1-4");
    const added = [];
    const saved = [];
    try {
      for (const f of files) {
        if (!f) throw this.bad("file has no data");
        const bytes = this.pdfBytes(f);
        await this.withTempPdf(bytes, f.name, async (path, name) => {
          const options = { file: path, contentType: "application/pdf", title: String(f.title || name).slice(0, 300) };
          if (paper.isRegularItem()) {
            options.parentItemID = paper.id;
          } else {
            options.libraryID = Y.libraryID();
            options.collections = paper.getCollections();
          }
          const att = await Zotero.Attachments.importFromFile(options);
          saved.push(att);
          att.addTag(this.TAG);
          await att.saveTx();
          added.push({ key: att.key, title: att.getField("title"), filename: ReadINYidu.fileName(att) });
        });
      }
    } catch (e) {
      // v0.16.0: all or none. ReadIN offers "Save again" after an error, and the ones already in would be there twice.
      for (const att of saved) await att.eraseTx().catch((err) => Zotero.logError(err));
      throw e;
    }
    // Only earlier ReadIN translations under this paper may be replaced; they go to Zotero's trash.
    const mine = new Map(this.translationsUnder(paper).map((a) => [a.key, a]));
    const ids = (Array.isArray(replace) ? replace : []).map((k) => mine.get(k)).filter((a) => a && !added.some((x) => x.key === a.key)).map((a) => a.id);
    if (ids.length) await Zotero.Items.trashTx(ids);
    Y.saved.note(paper, added); // v0.16.0: say so in Zotero too
    return { items: added, trashed: ids.length };
  },

  // Open an attachment in Zotero's own reader and bring Zotero to the front.
  // v0.15.0: a paper (not its PDF) is selected in the library instead ("Show in Zotero" after ReadIN added it).
  async open({ key }) {
    const att = ReadINYidu.item(key);
    if (att.isRegularItem()) {
      await Zotero.getActiveZoteroPane()?.selectItem(att.id);
    } else {
      if (!ReadINYidu.isPDF(att)) throw this.bad("not a PDF attachment");
      await Zotero.Reader.open(att.id);
    }
    try {
      Zotero.getMainWindow()?.focus();
    } catch (e) {
      // no window (headless test Zotero)
    }
    return { ok: true };
  },

  // ReadIN's notes under the paper: "ReadIN 笔记" (the reader's own notes) and "ReadIN AI 整理".
  // v0.5.0: ReadIN may send { doc } instead of html; we build the note the way Zotero builds "Add Note from Annotations",
  // so highlights link to their place in the PDF and every citation is a real Zotero citation (Word's Add Note keeps them live).
  // sig: the text of the note as we last wrote it (see noteSig). If the note no longer matches, the user edited it in Zotero:
  // it's theirs now, so we leave it alone and write a fresh note (reply carries kept: the key of the one we left).
  async saveNote({ parentKey, noteKey, html, doc, sig }) {
    const Y = ReadINYidu;
    const parent = Y.item(parentKey);
    if (!parent.isRegularItem()) throw this.bad("notes go under a paper, not an attachment");
    if (doc && typeof doc === "object") html = await this.noteFromDoc(parent, doc);
    if (typeof html !== "string" || !html.trim()) throw this.bad("html is empty");
    let note = this.ourNote(parent, noteKey);
    let kept = null;
    if (note && typeof sig === "string" && sig && this.noteSig(note.getNote()) !== sig) {
      kept = note.key;
      note = null;
    }
    // If the user deleted or moved our note, start a new one instead of resurrecting it.
    if (!note) {
      note = new Zotero.Item("note");
      note.libraryID = parent.libraryID;
      note.parentID = parent.id;
    }
    note.setNote(html);
    await note.saveTx();
    return { key: note.key, sig: this.noteSig(note.getNote()), ...(kept ? { kept } : {}) };
  },

  // A note ReadIN no longer needs (e.g. the AI note after all AI summaries were deleted): to the trash, unless the user edited it.
  async removeNote({ parentKey, noteKey, sig }) {
    const parent = ReadINYidu.item(parentKey);
    const note = this.ourNote(parent, noteKey);
    if (!note || (typeof sig === "string" && sig && this.noteSig(note.getNote()) !== sig)) return { trashed: false };
    await Zotero.Items.trashTx([note.id]);
    return { trashed: true };
  },

  ourNote(parent, noteKey) {
    const note = noteKey ? Zotero.Items.getByLibraryAndKey(parent.libraryID, noteKey) : null;
    return note && note.isNote() && !note.deleted && note.parentItemID === parent.id ? note : null;
  },

  // What the user would notice changing: the words of the note. Markup and the text of citations don't count
  // (Zotero's note editor rewrites both when it opens a note, and refreshes citations when the paper's details change).
  noteSig(html) {
    const text = String(html || "")
      .replace(/<span class="citation-item">[\s\S]*?<\/span>/g, "")
      .replace(/<span class="citation"[^>]*>[^<]*<\/span>/g, "")
      .replace(/<[^>]+>/g, " ")
      .replace(/&nbsp;/g, " ").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&amp;/g, "&")
      .replace(/\s+/g, " ")
      .trim();
    let hash = 0x811c9dc5; // FNV-1a
    for (let i = 0; i < text.length; i++) {
      hash ^= text.charCodeAt(i);
      hash = Math.imul(hash, 0x01000193) >>> 0;
    }
    return `${text.length}-${hash.toString(16)}`;
  },

  // doc: { title, link: { href, text }, attachmentKey, sections: [{ heading, items }] }
  // items: { kind: "highlight", annotation, text, comment, page, label } | { kind: "note", text, page } | { kind: "insight", question, text }
  // label: words after the quote, e.g. "（译文）" for a highlight on ReadIN's translation (so it never passes for the paper's own words)
  // v0.19.0: a highlight can also have quote (the translation instead of the paper's own words; still linked to the spot in the PDF)
  // or under (the translation in grey below the quote, and the person's own thought below that). Without either, nothing changes.
  // A highlight whose Zotero annotation exists is written by Zotero's own serializer (the user's note template, a link to
  // the spot in the PDF, the annotation's page label); others get the same kind of citation with the page ReadIN sends.
  async noteFromDoc(parent, doc) {
    const U = Zotero.EditorInstanceUtilities;
    const text = (s) => U._transformTextToHTML(String(s == null ? "" : s).trim());
    const attr = (s) => String(s).replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
    const uris = [Zotero.URI.getItemURI(parent)];
    const itemData = Zotero.Utilities.Item.itemToCSLJSON(parent);
    const cite = (locator) => {
      const item = { uris };
      if (locator) item.locator = String(locator);
      const citation = { citationItems: [item], properties: {} };
      const formatted = U.formatCitation({ citationItems: [{ ...item, itemData }], properties: {} });
      return `<span class="citation" data-citation="${encodeURIComponent(JSON.stringify(citation))}">${formatted}</span>`;
    };
    // Zotero's notes have no smaller type, so the translation is told apart from the person's own words by its colour
    const grey = (s) => `<span style="color: #777777">${text(s)}</span>`;
    const plainTemplate = this.PLAIN_TEMPLATE.test(String(Zotero.Prefs.get("annotations.noteTemplates.highlight") || ""));
    let att = null;
    try {
      att = doc.attachmentKey ? ReadINYidu.item(doc.attachmentKey) : null;
    } catch (e) {
      att = null;
    }
    let html = `<h1>${text(doc.title || "ReadIN")}</h1>\n`;
    if (doc.link && /^https:\/\//.test(doc.link.href || "")) {
      html += `<p><a href="${attr(doc.link.href)}">${text(doc.link.text || doc.link.href)}</a></p>\n`;
    }
    for (const section of Array.isArray(doc.sections) ? doc.sections : []) {
      const items = (Array.isArray(section.items) ? section.items : []).filter((it) => it && String(it.text || "").trim());
      if (!items.length) continue;
      html += `<h2>${text(section.heading)}</h2>\n`;
      for (const it of items) {
        if (it.kind === "highlight") {
          const a = this.liveAnnotation(att, it.annotation);
          const quote = String(it.quote || "").trim();
          const under = String(it.under || "").trim();
          if (a) {
            const json = await Zotero.Annotations.toJSON(a);
            json.attachmentItemID = att.id;
            json.id = a.key;
            if (quote) json.text = quote;
            if (quote || under) json.comment = this.ownWords(json.comment);
            const said = under && plainTemplate ? json.comment : "";
            if (said) json.comment = "";
            const written = U.serializeAnnotations([json], true).html;
            html += (under ? this.addUnder(written, grey(under), said ? text(said) : "", plainTemplate) : written) + "\n";
          } else {
            const own = quote || under ? this.ownWords(it.comment) : it.comment;
            const comment = own ? text(own) : "";
            const line = `<p>${text(`“${quote || String(it.text).trim()}”`)}${it.label ? text(it.label) : ""} ${cite(it.page)}`;
            html += under ? `${line}<br>${grey(under)}${comment ? `<br>${comment}` : ""}</p>\n` : `${line}${comment ? ` ${comment}` : ""}</p>\n`;
          }
        } else if (it.kind === "insight") {
          if (it.question) html += `<p><strong>${text(it.question)}</strong></p>\n`;
          html += `<p>${text(it.text)} ${cite(null)}</p>\n`;
        } else {
          html += `<p>${text(it.text)} ${cite(it.page)}</p>\n`;
        }
      }
    }
    return `<div data-citation-items="${encodeURIComponent(JSON.stringify([{ uris, itemData }]))}" data-schema-version="9">${html}</div>`;
  },

  // v0.23.0: the "Translate for Zotero" plugin writes its translation into a highlight's comment, on a line of its own between two signs
  // (🔤 unless changed in its settings; "" there means no sign, so it can't be told apart). A note that already has a translation of that
  // highlight would say it twice. The plugin may be on another computer only: without its setting, its usual sign counts.
  translatorMark() {
    const mark = Zotero.Prefs.get("ZoteroPDFTranslate.splitChar");
    return typeof mark === "string" ? mark.trim() : "🔤";
  },

  // A comment without that plugin's translation: what the person wrote themselves. The plugin always gives it a line of its own; its usual
  // sign counts anywhere (someone may have typed right behind it), one the person chose, maybe a plain "-", only there.
  ownWords(comment) {
    const said = String(comment || "");
    const mark = this.translatorMark();
    if (!mark || !said.includes(mark)) return said;
    const sign = mark.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    const pair = `${sign}[\\s\\S]*?${sign}`;
    const parts = said.split(new RegExp(mark === "🔤" ? pair : `(?:^|\\n)[ \\t]*${pair}[ \\t]*(?=\\n|$)`));
    return parts.length > 1 ? parts.map((part) => part.trim()).filter(Boolean).join("\n") : said;
  },

  // Zotero's own template for a highlight: quote, citation and comment in one paragraph.
  PLAIN_TEMPLATE: /^\s*<p>\s*\{\{\s*highlight\s*\}\}\s*\{\{\s*citation\s*\}\}\s*\{\{\s*comment\s*\}\}\s*<\/p>\s*$/,

  // The translation goes on the line below the quote, the person's thought on the line below that, all in one paragraph.
  // Someone who changed Zotero's template keeps their layout: the translation then gets a paragraph of its own after it.
  addUnder(written, translation, thought, plain) {
    const end = plain ? written.lastIndexOf("</p>") : -1;
    if (end < 0) return `${written}\n<p>${translation}</p>${thought ? `\n<p>${thought}</p>` : ""}`;
    return `${written.slice(0, end)}<br>${translation}${thought ? `<br>${thought}` : ""}${written.slice(end)}`;
  },

  // The Zotero highlight ReadIN's highlight was saved as (only a live one on this PDF).
  liveAnnotation(att, key) {
    if (!att || typeof key !== "string" || !key) return null;
    const a = Zotero.Items.getByLibraryAndKey(att.libraryID, key);
    return a && a.isAnnotation() && a.parentItemID === att.id && !a.deleted && ["highlight", "underline"].includes(a.annotationType) ? a : null;
  },
};
