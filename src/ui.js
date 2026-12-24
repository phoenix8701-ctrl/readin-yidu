/* global Zotero, ReadINYidu */
// "Open in ReadIN": right-click menu on a paper, a button in the reader's toolbar (PDF; v0.7.0 web snapshots too; v0.13.0 EPUB books too),
// and the right-click menu of a tab (v0.20.0; Zotero 8 and later).

ReadINYidu.ui = {
  menuID: null,
  tabMenuID: null,
  toolbarHandler: null,
  BUTTON: "readin-yidu-open",

  start() {
    const Y = ReadINYidu;
    // v0.14.0: Zotero 7 has no MenuManager (Zotero 8 added it): there we put our own line in each main window's item menu.
    try {
      if (!Zotero.MenuManager) {
        this.windowMenus = new Map();
        for (const win of Zotero.getMainWindows?.() || []) this.addToWindow(win);
      } else {
        this.menuID = Zotero.MenuManager.registerMenu({
          menuID: "readin-yidu-open",
          pluginID: Y.id,
          target: "main/library/item",
          menus: [{
            menuType: "menuitem",
            onShowing: (event, context) => {
              context.menuElem.setAttribute("label", Y.t("open"));
              const items = context.items || [];
              context.setVisible(items.length === 1 && Boolean(Y.readable(items[0])));
            },
            onCommand: (event, context) => {
              this.open(Y.readable(context.items[0]));
            },
          }],
        });
      }
    } catch (e) {
      Zotero.logError(e);
    }
    // v0.20.0: on a tab too. Zotero 7 builds that menu anew each time and has no door for plugins there: it goes without.
    try {
      if (Zotero.MenuManager) {
        this.tabMenuID = Zotero.MenuManager.registerMenu({
          menuID: "readin-yidu-open-tab",
          pluginID: Y.id,
          target: "main/tab",
          menus: [{
            menuType: "menuitem",
            onShowing: (event, context) => {
              context.menuElem.setAttribute("label", Y.t("open"));
              context.setVisible(Boolean(this.inTab(context)));
            },
            onCommand: (event, context) => this.open(this.inTab(context), context.tabID),
          }],
        });
      }
    } catch (e) {
      Zotero.logError(e);
    }

    this.toolbarHandler = (event) => this.renderToolbar(event);
    Zotero.Reader.registerEventListener("renderToolbar", this.toolbarHandler, Y.id);
    // v0.8.2: Zotero only asks for toolbar buttons at the moment it draws a reader's toolbar. Zotero starts plugins
    // one after another, so with slow plugins before this one, the PDF Zotero reopens from last time is drawn
    // before we are listening, and it had no ReadIN button (right-click still worked). Add it to readers already open.
    for (const reader of this.openReaders()) {
      try {
        this.addToOpenReader(reader);
      } catch (e) {
        Zotero.logError(e);
      }
    }
  },

  stop() {
    if (this.menuID) Zotero.MenuManager.unregisterMenu(this.menuID);
    if (this.tabMenuID) Zotero.MenuManager.unregisterMenu(this.tabMenuID);
    for (const win of [...(this.windowMenus?.keys() || [])]) this.removeFromWindow(win);
    if (this.toolbarHandler) Zotero.Reader.unregisterEventListener("renderToolbar", this.toolbarHandler);
    this.menuID = null;
    this.tabMenuID = null;
    this.windowMenus = null;
    this.toolbarHandler = null;
    // Take our buttons off the readers still open (an update starts the new copy right away, and it adds its own).
    for (const reader of this.openReaders()) {
      try {
        for (const button of this.doc(reader)?.querySelectorAll(`.${this.BUTTON}`) || []) {
          const section = button.parentElement;
          button.remove();
          if (section?.classList.contains("section") && !section.childElementCount) section.remove();
        }
      } catch (e) {
        Zotero.logError(e);
      }
    }
  },

  // Open this PDF (EPUB, web snapshot) in ReadIN, at the page it is open at in Zotero (v0.20.0; ReadIN follows only the first time).
  // from: the reader or the id of the tab that was clicked.
  open(att, from = null) {
    const Y = ReadINYidu;
    if (att) Y.openInReadIN(att.key, { page: Y.openPage(att, from) }).catch((e) => Zotero.logError(e));
  },

  // What a tab shows, if ReadIN can read it. A library tab has no item (Zotero 10 hands over [false]), a note tab has a note.
  inTab(context) {
    const item = context.items?.[0];
    return item ? ReadINYidu.readable(item) : null;
  },

  hasMenu() {
    return Boolean(this.menuID || this.windowMenus?.size);
  },

  // Zotero 7 (v0.14.0): "Open in ReadIN" at the end of the item menu of one main window, shown like Zotero 8+ shows it
  // (one paper picked that has a PDF, web snapshot or EPUB). bootstrap.js calls this for windows opened later.
  addToWindow(win) {
    const Y = ReadINYidu;
    if (!this.windowMenus || this.windowMenus.has(win)) return;
    const doc = win?.document;
    const popup = doc?.getElementById("zotero-itemmenu");
    if (!popup || !doc.createXULElement) return;
    const separator = doc.createXULElement("menuseparator");
    separator.className = "readin-yidu-menu-separator";
    const item = doc.createXULElement("menuitem");
    item.className = "readin-yidu-menu";
    item.setAttribute("label", Y.t("open"));
    const selected = () => win.ZoteroPane?.getSelectedItems?.() || [];
    item.addEventListener("command", () => {
      this.open(Y.readable(selected()[0]));
    });
    const onShowing = (event) => {
      if (event.target !== popup) return; // a submenu opening
      try {
        const items = selected();
        const show = items.length === 1 && Boolean(Y.readable(items[0]));
        item.setAttribute("label", Y.t("open"));
        item.hidden = !show;
        separator.hidden = !show;
      } catch (e) {
        Zotero.logError(e);
        item.hidden = separator.hidden = true;
      }
    };
    popup.addEventListener("popupshowing", onShowing);
    popup.append(separator, item);
    this.windowMenus.set(win, () => {
      popup.removeEventListener("popupshowing", onShowing);
      separator.remove();
      item.remove();
    });
  },

  removeFromWindow(win) {
    const remove = this.windowMenus?.get(win);
    if (!remove) return;
    this.windowMenus.delete(win);
    try {
      remove();
    } catch (e) {
      Zotero.logError(e);
    }
  },

  // Readers open right now, in tabs and in their own windows (a tab Zotero hasn't loaded yet has none: it is drawn,
  // and asks for buttons, when it is first shown).
  openReaders() {
    return Array.isArray(Zotero.Reader._readers) ? [...Zotero.Reader._readers] : [];
  },

  doc(reader) {
    return reader?._iframeWindow?.document || null;
  },

  // The same place Zotero puts it: a section in the toolbar's custom sections (right side, before Appearance).
  addToOpenReader(reader) {
    const doc = this.doc(reader);
    if (!this.wanted(reader) || !doc || doc.querySelector(`.${this.BUTTON}`)) return false;
    const sections = doc.querySelector(".toolbar .custom-sections");
    if (!sections) return false; // still loading: Zotero draws the toolbar soon and asks us then
    const section = doc.createElement("div");
    section.className = "section";
    section.append(this.button(reader, doc));
    sections.append(section);
    return true;
  },

  wanted(reader) {
    return reader.type === "pdf" || reader.type === "snapshot" || reader.type === "epub"; // EPUB: v0.13.0
  },

  button(reader, doc) {
    const Y = ReadINYidu;
    const button = doc.createElement("button");
    button.className = `toolbar-button ${this.BUTTON}`;
    button.title = Y.t("open");
    button.textContent = "ReadIN";
    button.style.cssText = "width:auto;padding:0 8px;font-weight:600;font-size:12px;";
    button.addEventListener("click", () => {
      this.open(Zotero.Items.get(reader.itemID), reader);
    });
    return button;
  },

  renderToolbar({ reader, doc, append }) {
    if (!this.wanted(reader)) return;
    append(this.button(reader, doc));
  },
};
