# 更新记录

## Tests only · 2026-12-31 · Tests run a copy of Zotero

Nothing in the plugin changed. The everyday Zotero had an update waiting for its next start; a test started the same app, picked the update up,
and Zotero's updater stood ready to replace the app while it was open. It was stopped in time.

- `dev/zotero_kit.py` now runs a copy (`~/Library/Caches/readin-test-zotero/`, one per version, made in about a second). Its updates are kept
  apart, and it tells macOS that it opens nothing, so `zotero://` links and `.ris` files still go to the everyday Zotero.
  A Zotero given by path (`YIDU_ZOTERO_APP`, outside `/Applications`) is used as it is.
- A test Zotero that doesn't answer in time is closed again, and the end of its log is shown. It used to stay behind and block the next test.
- `dev/test_kit.py` checks both.

## 0.24.0 · 2026-12-30 · Which PDFs aren't on this computer, and downloading one

With Zotero set to download files as needed, a paper can be in the library while its PDF is still in the cloud. ReadIN only found out when the
paper was opened, and then sent people to Zotero to double-click it. Someone with a collection of such papers asked to see them all at once.

- `POST /readin/files` takes the keys of the PDFs ReadIN lists and answers only the ones that aren't on this computer, each with why: `cloud`
  (Zotero can download it), `linked` (a file kept elsewhere on the disk, which Zotero never uploads), `nosync` (file syncing is off, or no
  account) or `gone` (never uploaded from here). The list of papers itself is unchanged, and as fast as before.
  With `sizes: true` it also says how many bytes the ones that are here take, so ReadIN can tell how much a whole collection is before copying it.
- `POST /readin/files/fetch` has Zotero download one of them: the same call as a double-click in Zotero, with its own account and settings.
  Asked twice at once, it downloads once. When it can't, the answer says why (also `offline`, `account`, `webdav`, `notthere`, `failed`).
- Local API 19. No new permissions. The plugin itself sends nothing anywhere; the download is Zotero's own.
- Tested on a Mac with Zotero 10.0.11: `dev/test_files.py` (new; the cloud is a stand-in), `dev/test_bridge.py`, `dev/test_reading.py`.
  A real download from a real Zotero account hasn't been tried, and Zotero 7, 8, 9, 11 and Windows weren't run.

## 0.23.0 · 2026-12-28 · An item for a loose PDF, and no translation written twice

Someone who highlights a lot asked for all of it in one Zotero note, original and translation together. ReadIN could already do that, but not for
a PDF that stands alone in Zotero: a note can't go under a PDF. And with Translate for Zotero the same translation came out twice.

- `POST /readin/parent`: ReadIN asks first, then this makes an item for a PDF that has none, as Zotero's own "Create Parent Item" does. The title
  and authors are what ReadIN knows about the paper, or else the file name. The PDF goes under it and hands it its collections. The PDF's key,
  title, file name, tags and highlights stay as they are. If it has an item by now, that one is returned and nothing is written.
- `POST /readin/parent/undo` puts the PDF back where it was and moves the item, with the notes ReadIN wrote, to Zotero's trash. If anything else
  is under the item by then, nothing happens and the answer says so.
- "ReadIN notes" with a translation in it (0.19.0): a translation that Translate for Zotero wrote into the highlight's comment (between two 🔤,
  or the sign chosen in its settings) is no longer repeated below. Your own words in the comment stay. The highlight itself isn't touched,
  and a note with only the paper's words is the same as before, letter for letter.
- Local API 18; `/readin/ping` says `trMark`, the sign Translate for Zotero uses. No new permissions, nothing sent anywhere else.
- Tested on a Mac with Zotero 7.0.3, 7.0.32 and 10.0.11 (`dev/test_parent.py`, `dev/test_bridge.py`), and `dev/test_reading.py` on the last two
  (on 7.0.3 the "ReadIN Time" column still doesn't show up, as before). Zotero 11 wasn't run. Translate for Zotero itself wasn't installed: its comments
  were written by hand, after its source.

## 0.22.0 · 2026-12-26 · Choose the collection when you add a paper from ReadIN

"Add to Zotero" in ReadIN always followed the paper being read. Someone writing a review asked to say where each new paper goes.

- `/readin/add` takes `into`: the key of the collection chosen in ReadIN. A new paper goes there and nowhere else. A paper Zotero already
  has is put there as well: it stays in the collections it was in, isn't added twice, and nothing else about it changes.
- The collection was deleted, or is in Zotero's trash, since ReadIN read the list: 404, nothing is written.
- Without `into` everything is as before. The answer now always says which collection the paper went to (`collectionName`).
- Local API 17. No new permissions, nothing sent anywhere else.
- Tested on a Mac with Zotero 7.0.3, 7.0.32, 10.0.11 and 11.0 (`dev/test_bridge.py`), and `dev/test_reading.py` on the last three.
  Zotero 8, 9 and Windows weren't run.
- Known, not from this version: on Zotero 7.0.3 the "ReadIN Time" column of 0.21.0 doesn't show up (7.0.32 is fine).

## 0.21.0 · 2026-12-25 · Reading time from ReadIN, in Zotero too

What you read in ReadIN never counted in Zotero: Ethereal Style and the like only time Zotero's own reader. Someone who reads in ReadIN
asked for it back ("it feels like getting somewhere").

- ReadIN can now hand over how long you read each paper (its switch "Reading time in Zotero too", off unless you turn it on; ReadIN v1.165
  and later). It goes to three places; one that can't be written is skipped:
  - Zotero's own "Last Read" date (Zotero 10 and later), so the paper is in "Recently Read" too. Only ever moved later.
  - A column of ours, "ReadIN Time". Right-click the column titles in Zotero to show it. It sorts by time. It's there once ReadIN has sent
    something. The numbers are in one small file in Zotero's data folder (`readin-reading-time.json`), never in Extra.
  - Ethereal Style, if you have it: ReadIN's seconds are added page by page to its own, so its coloured bar and "Reading Time" include them.
    What we added is kept in the same note, so the same reading is never added twice, also on a second computer. If Ethereal Style writes
    back older numbers from memory (it does while the paper is open in Zotero), what went missing is added again the next time ReadIN sends
    something, and when Zotero starts. Turned off "record reading progress" there, or cleared a paper: left alone.
- Local API 16: `POST /readin/reading`; `/readin/ping` says `reading: true` and `style` (Ethereal Style is there). No new permissions,
  and the plugin sends nothing anywhere else. Date Modified of your papers stays as it was.
- Tested on a Mac with Zotero 11.0, 10.0.10 and 7.0.32 (`dev/test_reading.py` and the earlier tests), and by hand with the real Ethereal
  Style 6.1.14 on Zotero 10 and 11: the coloured bar shows it; Ethereal Style does write its older numbers back while the paper is open in
  Zotero, and what went missing comes back afterwards, not twice.

## 0.20.0 · 2026-12-24 · Read on from the page you were on

You have a PDF open at page 7 in Zotero and click "Open in ReadIN": ReadIN used to start at page 1.

- The plugin now remembers which page that PDF is open at when you click (the button in the reader, a right-click on the tab or on the
  paper) and tells ReadIN when it asks for the paper. ReadIN follows only for a paper it hasn't read yet (ReadIN v1.107 and later);
  a paper you have read there opens where you left off, as before.
- Only when the PDF is open in Zotero at that moment. Zotero also remembers the page of papers closed long ago, often the last page of the
  references; that isn't passed on.
- Right-click a tab in Zotero: "Open in ReadIN" is there too (PDF, EPUB and web snapshot tabs). Tested on Zotero 10 and 11. Zotero 7 has no
  way for a plugin to add to that menu, so nothing changes there.
- Local API 15: `/readin/item` can carry `page` (counted from 1; left out on page 1), for 10 minutes after the click. The address the browser
  opens is the same as before, so an older ReadIN page simply ignores it. No new permissions, nothing sent anywhere else.
- Tested on Zotero 10.0.10 and 11.0 (Mac): the new `dev/test_page.py` and all the earlier tests. Zotero 7 to 9 and Windows weren't run.

## 0.19.1 · 2026-12-24 · Zotero 11

Zotero 11 came out on December 21. It allows several main windows and library tabs, and moves from Firefox 140 to Firefox 153 underneath.

- The plugin now says it works with Zotero 11. Zotero turns off a plugin that doesn't say so.
- The update file on readin.cc now names the newest Zotero too. It used to leave that out, which Zotero reads as "any version" and says
  it will stop accepting.
- The timer behind the "saved" note in the corner no longer belongs to one window. With two windows open, it could be set in one and
  cleared in the other.
- On Zotero 11 the plugin loads its own files the way Zotero asks plugins to from now on; the old way still works there but will be switched
  off. Zotero 7 to 10 keep the old way.
- Nothing changes in how the plugin works. Same local API (14), no new permissions.
- Upgraded a test Zotero 10.0.10 with the plugin to 11.0. With 0.19.0, the plugin stayed on if Zotero had looked for updates since it was
  installed, and was off otherwise, until Zotero's own daily look. From now on, whoever is still on 0.19.0 gets 0.19.1 from that look, and
  it turns itself on.
- Tested on Zotero 11.0 (Mac): all 236 checks of the local API, the reader's button, real clicks in the note, installing and updating, and
  two new tests: several windows and library tabs (`dev/test_windows.py`), and upgrading Zotero (`dev/test_upgrade.py`). On 10.0.10 again:
  the same tests, except the one for several windows. Zotero 7 to 9 weren't run again: how the plugin loads there hasn't changed.
- Tests only: Zotero 11 goes to the open tab when you ask for the same PDF in a window of its own, opens notes in main windows, and lost
  `windowUtils.sendMouseEvent`; the reader and note tests now know. `YIDU_PORT` moves every port a test uses, so two versions of Zotero can be
  tested at once.

## 0.19.0 · 2026-12-23 · Notes can have the translation

A ReadIN user (12-23) reads papers in English and wanted the translation in the "ReadIN 笔记" note, but the note only had the English.

- When ReadIN writes that note, a highlight can now have ReadIN's translation: in place of the paper's own words (`quote`), or on a line
  of its own below them, in grey, with your own thought on the line after that (`under`). You choose in ReadIN (the ReadIN release that follows this one).
- Either way the highlight stays linked to its spot in the PDF, with the same live citation and page number.
- Without either, the note is letter for letter what it was, so nothing changes until you choose it in ReadIN.
- If you changed Zotero's own template for highlights, your layout is kept, and the translation gets a paragraph of its own after it.
- Zotero's notes have no smaller type, so grey is what tells the translation from your own words.
- Local API 14 (`quote` and `under` on highlights in `/readin/notes/save`). Older ReadIN pages never send them; an older plugin ignores
  them and writes the paper's own words. No new permissions.
- Tested on Zotero 7.0.3, 7.0.32 and 10.0.10: all 236 checks of the local API, and real clicks on the highlights in the note, which show
  the right spot in the PDF each time. Also with ReadIN itself on all three, and with ReadIN and the older plugins 0.17.1 and 0.18.1.
- The tests now wait until Zotero has drawn its list of papers. On Zotero 7, moving a note to the trash before that can wait forever;
  Zotero does it without any plugin too (8 of 25 fresh starts of 7.0.32 on a busy Mac, never once the list was there).

## 0.18.1 · 2026-12-22 · "Open in ReadIN" opens the installed app

A ReadIN user (12-21) had installed ReadIN as an app from the browser, but "Open in ReadIN" still opened a browser tab. A web address
handed to a browser always opens in a tab, whether or not the site is installed as an app, and no browser setting changes that.

- When you last used ReadIN as the installed app (Chrome or Edge, Windows or Mac), "Open in ReadIN" now opens the paper in the app.
  Use ReadIN in a browser tab again, and it goes back to opening a tab. Nothing changes if you never installed the app.
- How: the browser is started with the app's id and the paper's address, as the app's own shortcut menu does. ReadIN's page says
  whether it is running as the app (needs ReadIN v0.999.18 or later).
- Before that, the plugin looks whether a folder with the app's id is in the browser's profile folder, to see that the app is still
  installed and in which profile. It only looks whether the folder is there and when the profile was last used; nothing in it is read,
  and nothing is sent anywhere.
- If the app doesn't ask for the paper within 15 seconds, the paper opens in the browser as before, and the app is left alone for a
  week.
- A random mark for the free trial: `/readin/ping` also answers `mark`, 24 random letters and digits made up the first time ReadIN
  asks and kept in this Zotero's preferences. It says nothing about the computer, the library or the person. ReadIN shows it only
  when someone starts a trial, so that one Zotero gets one. Only ReadIN's own pages can read it, like everything else the plugin
  answers. Older ReadIN pages ignore it.
- Same local API (13), no new permissions.
- Tested on a Mac with a real Chrome app window (open, and with Chrome closed), and by the person who asked, on Windows. 0.18.0 was
  that person's try-out copy (without the mark) and was never offered to anyone else.

## 0.17.1 · 2026-12-20 · Connects on Zotero 7.0.0–7.0.15 too

A ReadIN user on Windows (12-20, Zotero 7.0.3): the plugin was installed and switched on, Zotero was open, and ReadIN kept saying
it wasn't connected.

- 0.14.0 added Zotero 7, but was only tried on 7.0.32. Up to 7.0.15 Zotero's local server was a different piece of code (its class
  is called `DataListener`; 7.0.16 rewrote it as `RequestHandler`). The plugin looked only for the new name, so on the older ones
  every request from ReadIN's page still got "403 Request not allowed". Now it finds either.
- Those versions also hand over the request's header names as the browser wrote them (`Origin`), so the plugin would have turned
  ReadIN away next. It now reads them in any case.
- Who may connect is unchanged: only ReadIN's own pages get an answer, every other website is refused.
- Same local API (13), no new permissions. Nothing changes on Zotero 7.0.16 and later.
- Tested on a Mac with Zotero 7.0.3 and 10.0.10 (all four plugin test groups on both). Not tested on Windows.

## 0.17.0 · 2026-12-20 · South Korea: "Open in ReadIN" opens an address that loads fast there

ReadIN opens faster in South Korea: the international version now also has an address of its own there, kr.readin.cc.

- Never connected yet, and the computer is in South Korea's time zone or Zotero is in Korean: "Open in ReadIN" opens kr.readin.cc.
- Connected before: nothing changes. ReadIN keeps books and notes in the browser per address, so the plugin keeps opening the address
  that last connected, wherever the computer is.
- The plugin answers kr.readin.cc the way it answers ReadIN's other addresses. Every other website is still refused.
- The Korean section of the README links to kr.readin.cc.
- Same local API (13), no new permissions.

## 0.16.0 · 2026-12-16 · Zotero says so when a translation has been saved

A ReadIN user on Windows (12-16, ReadIN requirement 979) kept getting stuck saving the side-by-side PDF back: they clicked "Save to
Zotero", went to Zotero to look, and found nothing. ReadIN stopped working while its page was hidden (fixed in ReadIN itself the same
day); this is the other half: hearing about it in the place where people go to look.

- When ReadIN has put translated PDFs under a paper, a small note appears in the corner of Zotero for 8 seconds:
  「中英对照存好了，在「…」下面」. It uses Zotero's own little window (`Zotero.ProgressWindow`), in Zotero's language (Chinese, Traditional
  Chinese, Japanese, Korean, English). One save = one line, however many files.
- Not looking at Zotero at that moment? The note waits and appears when you come to Zotero. Up to four papers in one note.
- It never takes the keyboard from what you are typing, and if it can't be shown, the save itself is unaffected.
- Saving several files at once is now all or none: if one can't be saved, the ones already in are taken back, so ReadIN's
  "Save again" doesn't leave doubles.
- Same local API (13), no new permissions.
- Tested on Zotero 10.0.10. Not tested on Zotero 7, 8 and 9 this time (no Zotero functions newer than Zotero 7 are used).

## 0.15.1 · 2026-12-16 · One odd file path no longer hides every paper

A ReadIN user on a Mac (12-16): Zotero connected every time, but none of their papers showed up in ReadIN.

- Zotero can't give the file name of a linked file whose path this computer can't read: a Windows path (`D:\papers\x.pdf`) or a
  network drive on a Mac, or a path without a folder in front. That happens in a library synced from another computer. One such
  attachment made `/readin/items` fail, so ReadIN listed no papers at all, and opening that paper failed too.
- Now the name is taken from the end of the path. The paper is listed like the others; opening it says the PDF isn't on this computer.
- If a paper still can't be read for some other reason, only that one is left out, and the answer says how many (`skipped`).
- Same local API (13), no new permissions.

## 0.15.0 · 2026-12-15 · Papers opened from the web go into Zotero with their PDF; highlights across two pages

A ReadIN user on Xiaohongshu (ReadIN requirements 951, 952): papers opened with ReadIN's browser extension should end up in Zotero
the way Zotero's own connector does it, and a highlight that runs onto the next page should be there on both pages.

- `/readin/add` also takes the PDF ReadIN already has (`{ file: { name, base64url } }`), so a new item comes with its PDF.
  It goes into the collection selected in Zotero (`{ selected: true }`), or the library itself when nothing is selected.
- No doubles: the paper is looked up by DOI, or by title, year and first author when there is no DOI. Already there without a PDF →
  the PDF is added to that item. Already there with the same PDF → nothing changes. There with another PDF → left alone; the answer
  says which PDF it has. If the PDF can't be added to a new item, the new item is taken back.
- Adding runs one paper at a time, so two ReadIN tabs can't add the same paper twice.
- Highlights and underlines that run onto the next page: the second half (`nextPageRects`, Zotero's own way) is written and read.
- `/readin/open` also accepts a regular item: it is shown in the library.
- Local API 13; no new permissions. Older ReadIN pages keep working as before.
- Tested on Zotero 10.0.10 and, the day after the release, on Zotero 7.0.32: all plugin tests pass on both, plus ReadIN's seven
  Zotero groups on 7.0.32. Not tested on Zotero 8 and 9 this time (no new Zotero functions are used).

## 0.14.0 · 2026-12-14 · Works on Zotero 7 too

Some ReadIN users are still on Zotero 7 (a Windows · Edge user on 12-14), and the plugin wouldn't install there: its minimum was
Zotero 9. Now it installs and works on Zotero 7, 8, 9 and 10.

- Minimum version 7.0 (the update file follows, so Zotero 7 users also get later versions by themselves).
- Right-click menu: Zotero 7 has no `Zotero.MenuManager` (Zotero 8 added it). There the plugin adds its own 「在 ReadIN 打开」 line at
  the end of the item menu of each main window (with a separator), shown only when one paper with a PDF, web snapshot or EPUB is
  picked, in Zotero's language, and takes it away when the plugin stops or updates. Zotero 8+ keeps using MenuManager.
- The local doors: Zotero 7's server has no `allowRequestsFromUnsafeWebContent` (Zotero 8 added it) and answered every request from
  ReadIN's page with "403 Request not allowed". On Zotero 7 only, and only for the plugin's own doors, the plugin marks the request
  `Zotero-Allowed-Request` just before Zotero checks it: the same opt-in Zotero 8+ gives. The plugin's own check is unchanged (only
  ReadIN's own pages get an answer), so other web pages are still turned away. Zotero 8+ is not touched (the plugin sees that its
  server already knows the opt-in). Undone when the plugin stops.
- Same local API (12), no new permissions; nothing changes on Zotero 8–10.
- Tested on Zotero 7.0.32 (the last Zotero 7) and Zotero 10.0.10: all plugin tests pass on both (local doors 166, Zotero's reader
  toolbar button 9, updating itself 13, the remembered ReadIN address 10), plus ReadIN's two groups from Chrome on Zotero 7.
  The test helper plugins also install on Zotero 7 now; the menu test also looks for the Zotero 7 line.

## 0.13.2 · 2026-12-14 · An item with both the article and its supporting information opens the article

A mainland ReadIN user (ReadIN requirement 924): "when an item has the article and its SI and the SI comes first, ReadIN only ever
opens the SI, never the article." Zotero sorts attachments by title, and the plugin took the first PDF, so a file named
"Supporting Information.pdf" or "ja2c01234_si_001.pdf" won over the article.

- An item's PDFs are now ordered article → supporting information → ReadIN translations. Inside each group the order follows
  Zotero's own double-click choice (the PDF whose URL matches the item's URL first, then the one added earliest).
- Supporting information is recognized by its title or file name: Supporting Information, Supplementary, SI / ESI, Springer
  `MOESM…_ESM`, Elsevier `mmc1`, PNAS `sapp`, Science `_SM`, Wiley `sup-0001`, bioRxiv `media-1`, Appendix, Additional file,
  Extended Data, Table S1 / Fig. S2, Peer Review File, Reporting Summary, and the Chinese, Japanese and Korean words for them.
  Words from the paper's own title or author names don't count ("Dietary Supplements", an author named Si, Si3N4).
- Each PDF in a paper's description carries `si: true / false`, so ReadIN can tell. Right-clicking the SI attachment itself and
  choosing 「在 ReadIN 打开」 still opens the SI. Same local API (12), no new permissions.
- Tests: eight more against a throwaway Zotero (Zotero's raw order puts the SI first → the item opens the article; asking for the SI
  opens the SI; the oldest PDF first; the URL-matched PDF first; title and author words ignored; 22 file names).

## 0.13.1 · 2026-12-12 · ReadIN's shelf can sort papers by Zotero's "Date Added"

ReadIN's shelf gets a "Date added" sort (ReadIN requirement 854: new papers first). For papers from Zotero it uses the same date as
Zotero's "Date Added" column, so the order matches Zotero.

- A paper is described with `dateAdded` (ISO 8601, like `dateModified`). Nothing else changed: same local API (12), no new permissions.
- Older ReadIN ignores it; until the plugin has updated (it updates itself), ReadIN sorts Zotero papers by their date modified.
- Tests: one more (a paper says when it was added).

## 0.13.0 · 2026-12-06 · EPUB books in Zotero open in ReadIN

A mainland ReadIN user asked (ReadIN requirement 678): "can it sync EPUB books from Zotero too? Right now it only recognizes PDFs."
Items whose only file is an EPUB now show up on ReadIN's shelf and open there as e-books (translation, highlights, thoughts and Ask AI
as usual); ReadIN writes the highlights and thoughts into the "ReadIN 笔记" note under the book, the same way it does for web snapshots
(plugin 0.7). Zotero's own EPUB annotations aren't read or written yet.

- A paper is described with `epubs` ([{ key, filename }]); `/readin/items` also lists standalone EPUBs (no parent item).
- `/readin/item` says `{ epub }` when there's no PDF (or the EPUB itself was asked for); a paper with a PDF still opens the PDF.
- `/readin/file` sends the EPUB; `/readin/annotations` answers an empty list for it.
- Right-click an item with only an EPUB → 「在 ReadIN 打开」; the "ReadIN" button also shows in Zotero's EPUB reader.
- The local API version is now 12. Older ReadIN ignores `epubs`; ReadIN v0.580 lists EPUBs once the plugin has updated (it updates itself).
- Tests: eight more against a throwaway Zotero (paper with only an EPUB, the EPUB itself, its file, its empty annotations, the item list
  with a standalone EPUB, a paper with a PDF still opens the PDF, the right-click menu).

## 0.12.1 · 2026-12-02 · Korean right-click menu; Japanese and Korean keywords in the description

- The right-click menu and the reader toolbar button follow Zotero's language in Korean too: 「ReadIN에서 열기」 (before, Korean Zotero
  showed "Open in ReadIN"). ReadIN v0.501 has a Korean interface and names it the same way.
- The plugin's description (what Zotero's add-on list and the Add-on Market show) is in English, Chinese, Japanese and Korean, so people
  searching 翻訳 / 対訳 / 英語論文 or 번역 / 논문 / 대역 find it. The README has short Japanese and Korean sections.
- Nothing else changed: same local API (11), no new permissions.

## 0.12.0 · 2026-12-02 · Drawings made with ReadIN's pen go back to Zotero as ink annotations

ReadIN v0.485 adds a pen to literature mode (ReadIN requirement 590: a mainland Zotero user wanted to circle the important nodes on a
figure, not just mark text). A drawing made on a paper opened from Zotero is now saved in Zotero as a real ink annotation, so it shows
in Zotero's PDF reader and annotation sidebar like one drawn there; a thought written on it becomes its comment, and its color and tags
come along. Changing the color or comment in Zotero, or erasing strokes with Zotero's eraser, comes back to ReadIN next time.

- `/readin/annotations/save` takes `type: "ink"` with `paths` ([[x1, y1, x2, y2, ...], ...] in PDF points, at least two points each)
  and `width` (PDF points). Broken strokes and a missing width are refused. Ink drawn in Zotero itself is still read-only in ReadIN.
- The local API version is now 11. ReadIN keeps drawings to itself until the plugin has updated (it updates itself), then sends them.
- Tests: three more (save an ink annotation and read it back with its strokes, width, comment, color and tags; refuse a broken stroke;
  refuse a missing width), against a throwaway Zotero.

## 0.11.2 · 2026-12-02 · ReadIN's new addresses (app.readin.cc, cnapp.readin.cc); Open in ReadIN stays where your books and notes are

On launch day ReadIN moves to app.readin.cc (international) and cnapp.readin.cc (mainland); beta.anqapdf.app and cn-beta.anqapdf.app
stay forever. A person's books and notes live in their browser, separately for each address, so the plugin must never start opening a
new, still empty page:
- the plugin now answers the two new addresses too (look-alike addresses are still refused);
- /readin/hello takes `home`: with `home: false` (ReadIN on the new address before anything has moved there) the remembered site stays
  as it is; with `home: true` (after the one-tap move, or once that page holds their things) the new address takes over. ReadIN pages
  that don't send `home` keep the old rule, so nothing changes for anyone today. /readin/ping says `home: true`.
- Test: dev/test_home.py (about 2 seconds).

## 0.11.1 · 2026-11-30 · Open in ReadIN opens the paper's own PDF, not a translation ReadIN saved back

Zotero sorts a paper's attachments by title, so a translated PDF ReadIN saved back ("BERT …（中文译文）", tagged "ReadIN 译文") could be
listed before the paper's own PDF ("Full Text PDF"). Right-click Open in ReadIN on the paper, and ReadIN's Zotero shelf, then opened the
translation, and ReadIN's Original view showed Chinese (that file is Chinese). Translated PDFs now come after the paper's own PDFs, and
/readin/items and /readin/item mark them with `translation: true`. Opening a translated PDF itself (selecting it and Open in ReadIN) still
opens that one. Test: dev/test_bridge.py.

## v0.11.0（2026-11-30）

- **第一次「在 ReadIN 打开」：Mac 上默认浏览器是 Safari 的，改用 Chrome 打开。** Mac 上的 Safari 不让网页连本机的 Zotero，笔记也只能存在浏览器里，
  ReadIN 在 Chrome 里最好用（ReadIN 需求表 455）。只在插件还不知道 ReadIN 配在哪个浏览器时这样做；没装 Chrome 就照旧用 Safari。
  - Mac 上默认浏览器是 Edge、Firefox、Arc……的，照旧用默认浏览器；Windows 一律照旧（用 Edge 的还是 Edge）。
  - ReadIN 告诉过插件它配在哪个浏览器（v0.4.0 起的老办法），就一直用那个，包括特意在 Safari 里用的。
  - 默认浏览器从 macOS 的 LaunchServices 设置里读（`plutil` 转一下再找 https 的那一项；没有这一项就是没改过，也就是 Safari）。读不出来就照旧。
- 测试多七项：Mac 默认 Safari 时用 Chrome、没装 Chrome 照旧、默认 Edge 照旧、读不出默认浏览器照旧、Windows 照旧、特意配在 Safari 的还是 Safari、真读一次这台 Mac 的默认浏览器。

## v0.10.0（2026-11-29）

- **期刊标签：Ethereal Style 显示的，ReadIN 里也看得到。** 很多人用 Ethereal Style 在 Zotero 里看影响因子、SCI 分区、中科院分区（「期刊标签」那一列），
  它把这些存在自己那里，不写进「其他」，ReadIN 以前读不到。现在插件交论文信息给 ReadIN 时，顺便问 Ethereal Style 这一列显示的是什么
  （和它的用户在 Better Notes 模板里用的 `Zotero.ZoteroStyle.api.renderCell(item, "publicationTags")` 一样），原样带过去；ReadIN v0.311 起在书架「文献」列表里期刊名下面显示。
  - 不要密钥、不联网、不经过我们的服务器：只是问本机的 Ethereal Style。没装它、它出错，就什么都不带，别的照常。
  - 标签是期刊的，所以按期刊记住（这次 Zotero 打开期间），同一本只问一次；问到空的（它可能还在查）10 分钟后再问；只问有 PDF 的论文。
- 本机入口的接口版本升到 10：论文的描述里多一个 `journalTags`（字符串数组，最多 8 个）。
- 测试多七项（用一个假的 Ethereal Style）：原样带过来、去掉垫的空格和空的、它出错时这一篇没有但列表照常、没 PDF 的不问、同一本期刊只问一次、`/readin/item` 也带。

## v0.9.0（2026-11-28）

- **在 ReadIN 里查到的参考文献，一键加进 Zotero。** ReadIN v0.292 起，读论文时鼠标停在引用上，卡片里点「查一下」，
  能看到这篇的标题、期刊、年份、摘要；连着 Zotero 时多一个「加进 Zotero」：
  - 按 ReadIN 查到的书目（Crossref、OpenAlex）建一条，放进正在读的这篇所在的分类，方便「套娃」一层层往下追；
  - 加好以后让 Zotero 自己「查找可用的 PDF」，用的是你学校的权限，找到了挂在这一条下面；
  - Zotero 里已经有这个 DOI 的（不分大小写）就不再加，告诉 ReadIN「已经有了」。
- 本机入口的接口版本升到 9：新入口 `/readin/add`（`{ doi, csl, near }`，回 `{ key, exists, collection }`）。
- 测试多八项：新建的条目（标题、期刊、年份、作者、DOI、类型）、放进同一个分类、让 Zotero 找 PDF、同一个 DOI 不重复加、
  正在读的那篇找不到时照样加（不放分类）、坏 DOI 和没标题拒绝、别的网站不能加。测试里不真去网上找 PDF（`findPdf` 设成关）。

## v0.8.2（2026-11-28）

- **Zotero 阅读器顶栏的「ReadIN」按钮不会再时有时无了。** 用户说：右上角的 ReadIN 按钮有时候不见，只能右键「在 ReadIN 打开」。
  原因：Zotero 只在画 PDF 阅读器顶栏的那一刻问插件要按钮，而它启动插件是一个接一个、等前一个启动完的。
  装了别的插件、而且有启动慢的排在前面时，Zotero 重新打开时恢复的那篇 PDF 已经画好顶栏，这个插件才启动，所以那篇没有按钮
  （之后新打开的 PDF 有；右键菜单是点的时候才生成，一直能用）。
  现在插件一启动（包括自己更新以后），就给已经开着的 PDF（标签页和单独的窗口）补上按钮；插件停下时把自己加的按钮拿掉，更新后不会出现两个。
  别的都没变，本机入口的接口版本还是 8。
- 新测试 `dev/test_toolbar_button.py`（约 25 秒，测试 Zotero 端口 23209）：插件启动前开着的 PDF 有一个按钮、单独窗口也有、
  关掉插件按钮跟着没了、再开两次还是一个、补上的按钮能打开这篇；一个启动要 8 秒的测试插件（`dev/slow-plugin`，只给测试用）排在前面时，
  Zotero 重开恢复的 PDF 有按钮。用旧的 0.8.1 跑，恢复的那篇正好没有按钮（测试抓得到这个问题）。

## v0.8.1（2026-11-28）

- **右键菜单也有繁体中文、日语了。** ReadIN v0.274 起界面有繁體中文和日本語，插件的菜单跟着 Zotero 自己的语言走：
  繁体中文的 Zotero（台湾、香港）显示「在 ReadIN 中開啟」，日语的 Zotero 显示「ReadIN で開く」；简体中文照旧「在 ReadIN 打开」，别的语言照旧「Open in ReadIN」。
  PDF 阅读器顶栏「ReadIN」按钮的提示也一样。以前繁体 Zotero 里显示的是简体字，日语 Zotero 里显示的是英文。功能没变，本机入口的接口版本还是 8。
- 测试多四项：按 Zotero 的语言选字（zh-CN、zh-TW、zh-HK、ja、ja-JP、en-US、fr-FR），繁体、日语、英文 Zotero 里真的右键看菜单。

## v0.8.0（2026-11-25）

- **在 ReadIN 里改论文名，Zotero 里也跟着改。** 用户说：Zotero 认出来的论文名有时不准，想在 ReadIN 里改，「能不能同步到 Zotero？还是只能回 Zotero 去改？」
  现在 ReadIN（v0.224 起）书架「文献」看法里，鼠标停在一行上点标题旁的「✎」就能改；「书目」窗口里改作者、年份也一样。
  插件把改的那几项写进 Zotero 那一条，别的不动：只改标题就只写标题；改作者只换掉作者，编辑、译者这些留着。Zotero 没开时 ReadIN 先记着，下次连上再写。
- 本机入口的接口版本升到 8：新入口 `/readin/item/update`（`{ key, title?, creators?, date? }`，回改好的条目）；
  有的类型标题叫别的名字（案例的 caseName、法规的 nameOfAct），按 Zotero 的对应关系写；没有上级条目的 PDF 只能改标题。
- 测试多八项：只改标题、改作者和年份（编辑留着）、一样的不再存、空标题拒绝、找不到的条目、单独的 PDF、别的网站不能改。

## v0.7.0（2026-11-25）

- **网页快照也能在 ReadIN 打开了。** 用户用浏览器扩展把网页翻好、存成 Zotero 的网页快照，以前只能在 Zotero 里读。现在：
  右键只有网页快照的条目（或者快照本身）点「在 ReadIN 打开」，打开快照时 Zotero 阅读器顶栏也有「ReadIN」按钮。
  ReadIN（v0.219 起）把快照整理成干净的正文（去掉菜单、广告、按钮），一路往下读、能放大字、左边是按网页标题出的大纲，能高亮、写想法、问 AI、译（译文能放在每段下面）；
  扩展已经翻好的中文照样显示。高亮和想法写进论文下面的「ReadIN 笔记」（先不做成快照上的注释）。有 PDF 的条目照旧打开 PDF。
- 本机入口的接口版本升到 7：`/readin/item` 没有 PDF（或者问的就是快照）时带 `snapshot`，`/readin/items` 每篇带 `snapshots`；
  `/readin/file` 也能拿快照的网页；`/readin/annotations` 对快照回空的。
- 测试多七项：只有快照的条目、问快照本身、拿快照文件、快照的注释、有 PDF 的照旧、右键菜单；自己更新的测试改成跟着接口版本走。

## v0.6.0（2026-11-24）

- **Zotero 里的框选、便签、文本框也能在 ReadIN 里改了。** 用户说：公式和图表用高亮批注很难看，一般用框线（框选）来批注，可是只有高亮同步到了 ReadIN。
  ReadIN v0.190 起把框选画成方框、便签和文本框变成随想、手绘照原样画；在 ReadIN 里改了框选的想法、颜色、标签，改了便签、文本框的字，
  插件把改动存回 Zotero 那一条（以前只认高亮、下划线、便签）。删掉照旧进 Zotero 的回收站。手绘还是只能在 Zotero 里改。
- 本机入口的接口版本升到 6；文本框存的时候带上字号。
- 测试多五项：建框选、改它的想法和颜色（标签留着）、建文本框（字号留着）、两样都删进回收站。

## v0.5.1（2026-11-23）

- **也支持 Zotero 9 了**（以前只让 Zotero 10 装）。有些用户还在用 Zotero 9：插件文件里的最低版本从 10.0 改成 9.0，功能没变。
  Zotero 9 和 10 用的是同一个 Firefox 140 底子，插件用到的功能 Zotero 9 都有；Zotero 10 对本机入口更严，插件本来就按更严的规矩做。
- 在 Zotero 9.0.6（9 的最后一版）上把全部测试跑了一遍，都通过：本机入口 96 项、自己更新，还有 ReadIN 那边从 Chrome 连插件的两组（打开、带进来、送回去、存译文）。
- 测试新加三项（Zotero 9、10 都跑）：右键一篇有 PDF 的论文，菜单里只有一个「在 ReadIN 打开」；插件关掉再打开（自己更新时就是这样）以后还是一个，不会多出一个旧的；打开 PDF，阅读器顶栏有「ReadIN」按钮。
- 测试能换 Zotero：`YIDU_ZOTERO_APP=/某处/Zotero.app python3 dev/test_bridge.py`。
- 还没试 Zotero 8（右键菜单用的接口 Zotero 8 才有，Zotero 7 装不了）。

## v0.5.0（2026-11-22）

- **「ReadIN 笔记」变成 Zotero 自己认得的格式，插进 Word 引用是活的。** ReadIN（v0.161 起）把笔记一条条交给插件，插件照 Zotero「通过注释添加笔记」的做法生成：
  每条高亮连着它在 Zotero 里的那条注释（笔记里点一下就跳回 PDF 那一处，用的是你在 Zotero 里设的笔记模板），后面跟真的 Zotero 引用（带论文上印的页码）；
  随想带它那页的引用，「我的理解」带这篇论文的引用。在 Word 的 Zotero 那一栏点「Add Note」插进论文，每个引用都是活的（参考文献自动生成，换格式跟着变）。
  译文上画的、没对上原文的高亮，引号后面标「（译文）」，不会被当成论文的原话。
- **你在 Zotero 里改过的笔记不会被盖掉。** 插件记着每条笔记上次写进去的样子（只看文字，Zotero 编辑器自己改的排版、刷新的引用文字不算）；
  对不上就说明你改过：那条留给你，另写一条新的，告诉 ReadIN（它会说一声）。
- 新入口 `/readin/notes/remove`：ReadIN 不再需要的笔记（比如 AI 整理都删了）进回收站，你改过的不动。
- **页码**：ReadIN 送来论文上印的页码就用它；没送（Zotero 里画的高亮被 ReadIN 再存一次）就保留原来的页码，不再退回成 PDF 的第几页。
- 接口版本 5。旧版 ReadIN 照旧送一整条 html，照旧收。
- 测试：`dev/test_bridge.py` 加了「带引用的笔记」一节（16 项）：页码、笔记格式、高亮连着注释、每个引用指向这篇论文和页码、
  用 Zotero 自己「Word 插入笔记」那段代码数出活的引用、转义、译文标记、Zotero 改排版不算改过、你改过就另写一条、回收站、旧格式照旧。

## v0.4.1（2026-11-22）

- **修好：在 ReadIN 里改过的高亮，Zotero 里给它加的标签会被清空。** Zotero 保存注释时会用送来的标签整个替换原来的，ReadIN 以前不送标签，
  所以在 ReadIN 里写想法、换颜色以后，这条注释在 Zotero 里的标签就没了。现在 ReadIN 没送标签时，插件保留原来的标签；
  ReadIN 送了自己的标签（下一版的跨文献标签会送）就按它的来。
- 测试：`dev/test_bridge.py` 加了两条（不送标签时保留、送了就换）。

## v0.4.0（2026-11-22）

- **用你平时用 ReadIN 的浏览器打开**：有用户反馈，在 Edge 里装好、连好了 ReadIN，可在 Zotero 里点「在 ReadIN 打开」，打开的却是电脑的默认浏览器（联想浏览器）：
  那里没有他的邀请码和笔记，也连不上 Zotero。以前插件只会用 Zotero 的「打开网址」，总是默认浏览器。现在：
  - ReadIN 连 Zotero 时告诉插件它在哪个浏览器、在那里配好了没有（`/readin/hello` 带 `{ browser, ready }`）；插件只记配好了的那个，
    所以 Zotero 临时打开过一次的浏览器不会顶掉它。配好了、但插件叫不出名字的浏览器（联想、QQ、360……）记成「用默认浏览器」。
  - 「在 ReadIN 打开」和阅读器顶栏的「ReadIN」按钮用记住的浏览器打开：Mac 上用 `open -b`（Edge、Chrome、Firefox、Safari、Brave、Opera、Vivaldi、Arc），
    Windows 上 Edge 用 `microsoft-edge:`，别的从注册表的 App Paths 找到程序再打开。没装、打不开时退回默认浏览器，和以前一样。
  - 接口版本 4；`/readin/ping` 多了 `browser`。配合 ReadIN v0.155（它在还没用过 ReadIN 的浏览器里从 Zotero 打开又连不上时，会说清楚原因、给「复制链接」）。
- 测试：`dev/test_bridge.py` 加了「用哪个浏览器打开」（打开浏览器的动作换成假的，不会真的打开）：没配好的不记、记住 Edge、Mac 用 open -b、没装退回默认、
  Windows 走 microsoft-edge: 或 App Paths、找不到退回默认、叫不出名字的用默认。测试用的 Zotero 多了一个只在测试里打开的入口（testHooks）。

## v0.3.0（2026-11-21）

- **更新更省事**：以前 ReadIN 说插件太旧时，要重新下载插件、拖进 Zotero；Zotero 自己大约一天才检查一次新版。现在：
  - Zotero 每次打开时，插件自己看一下 readin.cc 有没有新版（打开 20 秒后），有就装好，不用重启 Zotero。在「工具 → 插件」里关掉了这个插件的自动更新，就不看。
  - ReadIN 发现插件太旧时，能直接点「现在更新」：插件马上装好新版，ReadIN 接着做刚才的事（新的本机入口 `/readin/update`，接口版本 3）。
  - 用的都是 Zotero 自己的插件管理（和「工具 → 插件 → 齿轮 → 检查更新」一样），更新文件照旧是 readin.cc/yidu/update.json。
- 说明页：加了「更新」一条；「隐私」照实写：插件唯一连互联网的是检查新版（不带你的文献和笔记）。
- 测试：新的 `dev/test_update.py`（隔开的测试用 Zotero，本机的假更新地址）：ReadIN 叫它更新，当场从 0.0.1 换成 0.0.2、不用重启，入口照常能用；
  别的网站不能叫它更新；Zotero 打开时自己更新；关了自动更新就不动，但「现在更新」照样行；连不上更新地址说「失败」不说「已是最新」。全部通过（16 秒）。
  配合 ReadIN v0.144。

## v0.2.0（2026-11-20）

- **译文存回 Zotero**：在 ReadIN 里翻译过的论文，点「存回 Zotero」，导出成译文 PDF（中文写在原来英文的位置，图、表、公式、页码都不动；英文从 PDF 里去掉了，拖选、搜索只碰到中文），可选中英对照 PDF（原文一页、译文一页）；存成这篇论文下面的附件，带「ReadIN 译文」标签，在 Zotero 里就能读、能批注。再存一次可以替换上次的（旧的进回收站）或者另存一份。
- 插件新的本机入口：列出以前存的译文、存附件、在 Zotero 的阅读器里打开；接口版本 2。配合 ReadIN v0.136。
- 测试：加了存附件、替换、只认 PDF、在阅读器里打开，全部通过。

## v0.1.2（2026-11-18）

- 说明页（11-19）：「三步开始」改成更直白的「三步装好」：下载按钮直接下到插件文件（readin.cc），不用再去 Releases 找；第三步点链接打开 ReadIN、AI 已配好，再点「连接 Zotero」；写明两种打开方法（右键、PDF 阅读器顶栏的 ReadIN）。插件本身没变。
- 说明页：加了大陆版的入口（领大陆版内测资格，AI 用 DeepSeek）和国内下载插件的地址（大陆版网站）。
- 在中国大陆时区（上海、乌鲁木齐等）的电脑上，还没从 ReadIN 连过时，「在 ReadIN 打开」打开大陆版（cn-beta.anqapdf.app）；国际版的 AI 在大陆连不上。从哪个版本点过「连接 Zotero」，以后照旧打开那个版本。

## v0.1.1（2026-11-17）

- 说明页重写：中文在前；内测中，点链接就能领内测资格；亮点、三步开始、要知道的、想聊聊（微信二维码、邮箱）。
- 只写支持 Zotero 10：Zotero 8、9 没实测过，先不让装（插件文件里的最低版本从 8.0 改成 10.0）。功能没变。

## v0.1.0（2026-11-16）

- 第一版：本机入口（列分类和论文、按论文或 PDF 找、拿 PDF、读写高亮、高亮放进回收站、写笔记），只回答 ReadIN 自己的网址。
- 右键菜单和 PDF 阅读器顶栏的「在 ReadIN 打开」；ReadIN 连接时记住是国际版还是大陆版，打开同一个。
- 配合 ReadIN v0.109（文献模式书架上的「连接 Zotero」）。只在 Zotero 10 上测过，Zotero 8、9 还没试。
- 测试：隔开的测试用 Zotero（另一套数据、另一个端口、不显示窗口），51 项全部通过；打包后的 .xpi 也测过。
