/* global Zotero, Services */
// ReadIN 译读 — entry points Zotero calls when the plugin starts and stops.
var ReadINYidu;

function install() {}
function uninstall() {}

async function startup({ id, version, rootURI }) {
  await Zotero.initializationPromise;
  for (const file of ["yidu.js", "bridge.js", "ui.js", "saved.js", "reading.js", "files.js", "updater.js"]) {
    // v0.19.1: Zotero 11 (Firefox 153) will stop loading scripts from inside a plugin's file without allowUnsafeURL.
    // Zotero 7 to 10 keep the call they have always had.
    if (parseInt(Zotero.version) >= 11) Services.scriptloader.loadSubScriptWithOptions(rootURI + "src/" + file, { allowUnsafeURL: true });
    else Services.scriptloader.loadSubScript(rootURI + "src/" + file);
  }
  ReadINYidu.startup({ id, version, rootURI });
}

function shutdown() {
  if (ReadINYidu) ReadINYidu.shutdown();
  ReadINYidu = undefined;
}

// Zotero 7 only: put "Open in ReadIN" in the item menu of a main window (Zotero 8+ uses MenuManager: these do nothing there).
function onMainWindowLoad({ window }) {
  ReadINYidu?.ui?.addToWindow(window);
  ReadINYidu?.saved?.addToWindow(window); // v0.16.0: "saved" not said yet (see saved.js)
}
function onMainWindowUnload({ window }) {
  ReadINYidu?.ui?.removeFromWindow(window);
  ReadINYidu?.saved?.removeFromWindow(window);
}
