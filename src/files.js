/* global Zotero, ReadINYidu, IOUtils */
// v0.24.0 (ReadIN requirement 1546): which papers have no file on this computer, why, and having Zotero download one.
//
// Zotero can keep files "as needed": the item is here, the PDF is still in the cloud until someone double-clicks it. ReadIN only
// found out when a paper was opened, and then had to send people to Zotero. This does what that double-click does
// (ZoteroPane.viewAttachment): Zotero.Sync.Runner.downloadFile, with Zotero's own account and settings. Nothing else is synced.

ReadINYidu.files = {
  AT_ONCE: 40,
  running: new Map(), // attachment key -> the download going on, so asking twice doesn't download twice

  readable(att) {
    const Y = ReadINYidu;
    return Y.isPDF(att) || Y.isEPUB(att) || Y.isSnapshot(att);
  },

  // Why a file that isn't here isn't: "cloud" (Zotero can download it), "linked" (a file kept somewhere else on the disk, which Zotero
  // never uploads), "nosync" (file syncing is off, or no account) or "gone" (never uploaded from here: there is nothing to download)
  why(att) {
    if (!att.isStoredFileAttachment()) return "linked";
    const local = Zotero.Sync.Storage.Local;
    // Never uploaded: Zotero still wants to upload it and has no record of a copy in the cloud
    if (att.attachmentSyncState === local.SYNC_STATE_TO_UPLOAD && !att.attachmentSyncedHash) return "gone";
    return local.getEnabledForLibrary(att.libraryID) ? "cloud" : "nosync";
  },

  // { keys }: the PDFs (EPUBs, snapshots) ReadIN lists. Answers only the ones that aren't here: { missing: [{ key, why }], checked }.
  // sizes: true (ReadIN requirement 1547, before a whole collection goes to the cloud) adds how many bytes the others take: { sizes: { key: bytes } }
  async missing({ keys, sizes = false } = {}) {
    const Y = ReadINYidu;
    if (!Array.isArray(keys) || !keys.length) throw Y.bridge.bad("no keys");
    const missing = [];
    const bytes = {};
    let checked = 0;
    for (let i = 0; i < keys.length; i += this.AT_ONCE) {
      await Promise.all(keys.slice(i, i + this.AT_ONCE).map(async (key) => {
        try {
          const att = Y.item(String(key));
          if (!this.readable(att)) return;
          const path = await att.getFilePathAsync();
          if (!path) missing.push({ key: att.key, why: this.why(att) });
          else if (sizes) bytes[att.key] = (await IOUtils.stat(path)).size;
          checked++;
        } catch (e) {
          if (!/^not found/.test(e.message)) Zotero.logError(e); // deleted since ReadIN read the list
        }
      }));
    }
    return { missing, checked, ...(sizes ? { sizes: bytes } : {}) };
  },

  // { key }: have Zotero download this one. { ok: true } once the file is here; otherwise { ok: false, why }: the four above, or
  // "offline", "account" (Zotero isn't signed in), "webdav" (its WebDAV hasn't been verified), "notthere" (not in the cloud after all)
  // or "failed" with { message }
  async fetch({ key } = {}) {
    const Y = ReadINYidu;
    const att = Y.item(String(key || ""));
    if (!this.readable(att)) throw Y.bridge.bad("not a PDF, EPUB or web snapshot attachment");
    if (await att.getFilePathAsync()) return { ok: true, already: true };
    const why = this.why(att);
    if (why !== "cloud") return { ok: false, why };
    if (!this.running.has(att.key)) this.running.set(att.key, this.download(att).finally(() => this.running.delete(att.key)));
    return this.running.get(att.key);
  },

  async download(att) {
    if (Zotero.HTTP.browserIsOffline()) return { ok: false, why: "offline" };
    if (!(await Zotero.Sync.Data.Local.getAPIKey())) return { ok: false, why: "account" };
    let result = null;
    try {
      result = await Zotero.Sync.Runner.downloadFile(att);
    } catch (e) {
      Zotero.logError(e);
      return { ok: false, why: "failed", message: String((e && e.message) || e).slice(0, 300) };
    }
    if (await att.getFilePathAsync()) {
      Zotero.Notifier.trigger("redraw", "item", []); // the attachment icon in Zotero's list, as Zotero does itself
      return { ok: true };
    }
    // downloadFile answers false without trying when WebDAV hasn't been verified in this copy of Zotero
    const webdav = !result && Zotero.Sync.Storage.Local.getModeForLibrary(att.libraryID) === "webdav";
    return { ok: false, why: webdav ? "webdav" : "notthere" };
  },
};
