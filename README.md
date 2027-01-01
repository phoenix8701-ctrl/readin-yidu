# ReadIN 译读

[![Zotero Plugins grade](https://zoteroplugins.org/badge/readin-yidu.svg)](https://zoteroplugins.org/p/readin-yidu)

**English:** ReadIN for Zotero — read your Zotero papers in ReadIN (side-by-side translation, AI that explains the paper), and your highlights and notes come back to Zotero. [Read in English ↓](#english)

**日本語：** Zotero の英語論文を ReadIN で全文翻訳・対訳表示。[日本語の説明 ↓](#日本語)　**한국어:** Zotero의 영어 논문을 ReadIN에서 번역·대역으로 읽기. [한국어 설명 ↓](#한국어)

在 Zotero 里点一下，用 ReadIN 读论文：整页中英对照、AI 讲清这篇说了什么；读完的高亮和笔记自动回到 Zotero。

> **内测中，点这个链接就能用 AI**：[领内测资格](https://beta.anqapdf.app/#ref=cze3sewgik)。不用注册、不用填东西，打开 ReadIN 就自动配好（每月名额有限，领完了下个月再来）。
> **在中国大陆？** 用大陆版：[领大陆版内测资格](https://cn-beta.anqapdf.app/#invite=CN-T294-ZYYF-E8P6&from=zotero)（AI 在大陆能直接用）。
> 读论文、高亮、笔记回到 Zotero 不用领也能用。

![演示：Zotero 里打开 → 整页中英对照 → 在译文上划线，原文跟着划 →「我不想读」→ 高亮回到 Zotero](docs/demo.gif)

## 为什么用它

- **整页中英对照**：不用一句一句选。整页翻好，原文和译文对着读；在译文上划一句，原文里对应的那句也一起划上。
- **「我不想读，告诉我说了啥」**：一句话让 AI 讲清这篇论文说了什么，摘出关键观点，点一下跳回原文那一句。
- **不用自己弄 API 密钥**：不用自己去申请 AI 的 API 密钥，也不用填设置。内测期间点上面的链接就行，正式版登录就能用。
- **导出思维导图**：AI 把你的高亮和想法整理成一张思维导图，能折叠、能「遮住回想」，发给别人双击就能打开。
- **随时问 AI**：选中任何一句都能问，讲术语、拆长句、问这一段在全文里起什么作用。ReadIN 在电脑和 iPad 上都能用。
- **文献不搬家**：Zotero 照旧管文献和引用。在 ReadIN 画的高亮、写的想法变成 Zotero 自己的批注；AI 整理的笔记存成论文下面的一条笔记。
- **译文存回 Zotero**：翻译过的论文一键导出成译文 PDF（版式和原文一样，图表公式都不动），也可以要中英对照 PDF，存成这篇论文下面的附件，在 Zotero 里就能读、能批注。

## 三步装好

1. **下载插件**：[点这里下载](https://readin.cc/yidu/readin-yidu.xpi)，电脑的「下载」文件夹里会多一个 `readin-yidu.xpi` 文件。在中国大陆从[这里下载](https://cn-beta.anqapdf.app/yidu/readin-yidu.xpi)更快。
2. **拖进 Zotero**：打开 Zotero，点菜单「工具 → 插件」，把刚下载的文件拖进弹出来的窗口。列表里出现「ReadIN 译读」，就装好了。
   找不到「工具」？Mac 上它在屏幕最顶上那一排菜单里；Windows 上在 Zotero 窗口的顶上。
   拖不进去（鼠标变成 🚫）？在那个窗口右上角点齿轮 ⚙，选「从文件安装插件…」（英文界面叫 Install Plugin From File…），再选刚下载的文件。
3. **打开 ReadIN**：用 Chrome 或 Edge 点[打开 ReadIN（AI 已配好）](https://beta.anqapdf.app/#ref=cze3sewgik)；在中国大陆点[打开大陆版](https://cn-beta.anqapdf.app/#invite=CN-T294-ZYYF-E8P6&from=zotero)。点最上面的「连接 Zotero」；Chrome 问能不能访问本机网络，点「允许」。
   Mac 上的 Safari 连不了 Zotero（Safari 不让网页连电脑上的 Zotero），请用 Chrome 或 Edge。
   以前用过 ReadIN？右上角选「文献」，书架上点「连接 Zotero」。

**装好以后，两种方法都能打开一篇论文：**

- 在文库里**右键**一篇论文，选「在 ReadIN 打开」（繁体中文的 Zotero 里叫「在 ReadIN 中開啟」，日语的叫「ReadIN で開く」，韩语的叫「ReadIN에서 열기」，英文的叫「Open in ReadIN」）；
- 已经在 Zotero 里看这篇论文了？直接点顶栏右边的「**ReadIN**」。在 Zotero 10、11 里，右键它的标签也行（插件 0.20 起）。

**从正在看的那一页接着读（插件 0.20 起）：** PDF 正开在 Zotero 里，在 ReadIN 里又没读过的，打开就在 Zotero 里看的那一页；想从头读，点底下的「从第 1 页开始」。在 ReadIN 里读过的，照旧回到上次读到的地方。（要 ReadIN v1.107 以上）

**网页快照也行（插件 0.7 起）：** 没有 PDF、只存了网页快照的条目（比如用浏览器扩展翻好再存进 Zotero 的网页），一样右键「在 ReadIN 打开」，或者打开快照点顶栏的「ReadIN」。ReadIN 把它整理成干净的正文，左边是大纲，扩展翻好的中文照样显示；高亮和想法写进这篇下面的「ReadIN 笔记」。

**EPUB 电子书也行（插件 0.13 起）：** 只存了 EPUB 的条目，ReadIN 的书架「文献」看法里也列出来（带「EPUB」小标签），右键「在 ReadIN 打开」或在 Zotero 的 EPUB 阅读器顶栏点「ReadIN」，照电子书读（翻译、高亮、想法、问 AI 都照常）；高亮和想法写进这本书下面的「ReadIN 笔记」。

**笔记里写译文（插件 0.19 起）：** 在 ReadIN 的设置 →「Zotero 与文献」打开「高亮和想法也写成 Zotero 笔记」，论文下面会有一条「ReadIN 笔记」。它里面写原文、译文，还是两样都要，可以自己选；点一下照样跳到 PDF 上那一处。

**阅读时长也进 Zotero（插件 0.21 起）：** 在 ReadIN 的设置 →「Zotero 与文献」打开「阅读时长也记进 Zotero」，在 ReadIN 里读了多久会自动记过来：Zotero 里多一列「ReadIN 时长」（在列名上点右键勾上），能按时长排；Zotero 10 起，自带的「最后阅读时间」也跟着更新；装了 Ethereal Style 的，会按页加进它的阅读时间。默认不开。时长只存在你自己的 Zotero 里，不写进「其他」栏。

**加论文时自己选分类（插件 0.22 起，要 ReadIN 的新版）：** 在 ReadIN 里点「加进 Zotero」旁边的「▾」，选一个 Zotero 分类，论文直接放进去。Zotero 里已经有的，也会放进这个分类，原来在的分类不动。直接点「加进 Zotero」还是老样子，跟着正在读的那篇走。

**单独的 PDF 也能写笔记（插件 0.23 起，要 ReadIN 的新版）：** Zotero 不让笔记挂在 PDF 下面。没有论文条目的 PDF，ReadIN 会先问你，再建一个条目（和 Zotero 自己的「创建上级条目」一样），把 PDF 和「ReadIN 笔记」都放在它下面；点「撤销」就放回原处。Translate for Zotero 写在高亮里的译文，写进笔记时也不会重复一遍。

**PDF 还在云端，也能直接打开（插件 0.24 起，要 ReadIN 的新版）：** Zotero 可以设成「用到时才下载文件」：条目在，PDF 还没下到这台电脑上。以前要先回 Zotero 双击一次；现在在 ReadIN 里点开，Zotero 会自己把它下载好（和你在 Zotero 里双击一样，用的是你自己的 Zotero 账户）。书架上也会写明哪几篇现在打不开、为什么。链接到别处的文件、没开文件同步的，Zotero 下载不了，会照实说。

**改论文名（插件 0.8 起）：** Zotero 认出来的论文名不准时，在 ReadIN 书架「文献」看法里鼠标停在那一行、点标题旁的「✎」改，Zotero 里那一条跟着改（「书目」窗口里改作者、年份也一样，只写改了的那几项）。

读的时候 Zotero 要开着。

## 要知道的

- **两边都要开着**：ReadIN 和 Zotero 在你自己的电脑上直接连，不经过网络，所以要同时开着、在同一台电脑上。Zotero 里新画的高亮、框选（框公式、图表的方框）、便签、文本框、手绘，下次在 ReadIN 打开这篇时带过来（框选、便签、文本框在 ReadIN 里改了也会存回 Zotero，插件 0.6 起）。
- **用哪个浏览器打开**：插件会记住你平时用 ReadIN 的浏览器（在那里配好了 ReadIN、连过 Zotero 的那个），「在 ReadIN 打开」就用它打开，不是电脑的默认浏览器（0.4 起；Windows、Mac 上的 Edge、Chrome、Firefox、Safari 等）。还没记住、或者打不开那个浏览器时，用电脑的默认浏览器。
- **装成了应用**：在 Chrome 或 Edge 里把 ReadIN 装成了应用的，上次是在应用里用的，「在 ReadIN 打开」就直接进应用；后来又在浏览器标签页里用了，就换回标签页（0.18 起，要 ReadIN v0.999.18 以上）。插件会看一眼浏览器的资料文件夹里有没有 ReadIN 这个应用，只看有没有，不读里面的内容。应用 15 秒没反应，就改用浏览器打开。
- **支持**：Zotero 7、8、9、10、11；电脑上的 Chrome 或 Edge（Safari 用不了）。国际版的 AI 在中国大陆、香港、澳门用不了，在这些地方请用大陆版（插件在大陆的时区会默认打开大陆版）。
- **更新**：插件会自己更新：Zotero 每次打开时看一下有没有新版，有就装好，不用重启。想马上更新：Zotero 里「工具 → 插件」，点右上角的齿轮 →「检查更新」。ReadIN 发现插件太旧时，也会提醒你、能直接点「现在更新」（0.3 起）。
- **隐私**：插件只回答 ReadIN 自己的网页，别的网站一律拒绝。它唯一连互联网的是检查新版：Zotero 打开时去 readin.cc 看一下有没有新版插件（和 Zotero 平时检查插件更新一样，不带你的文献和笔记）。代码开源、不混淆、没有统计。插件里有一串随机编号（0.18.1 起，第一次用时自己生成，和你的电脑、文献、身份都没有关系），只在你领取 ReadIN 免费试用时用来认「这个 Zotero 领过没有」。用 AI 功能时，你要翻译或提问的文字会经过 ReadIN 的服务发给 AI。
- **收费**：插件免费。ReadIN 正式版有免费额度，用得多可以升级。

## 想聊聊

用着有问题、有想法，都可以找我：

- 微信：扫下面的二维码
- 邮箱：Phoenix@anqalabs.org

<img src="docs/wechat-qr.jpg" alt="微信二维码" width="200">

ReadIN 里左下角的「吐槽一下」也能直接写给我，我在后台看得到、会回复。

> 这个插件和 Zotero 官方没有关系。Zotero 是 Corporation for Digital Scholarship 的注册商标。

---

## English

**Read your Zotero papers in ReadIN: full-page side-by-side translation, AI that tells you what a paper says, and your highlights and notes flow back into Zotero.**

> **In beta — one click to try the AI features**: [get beta access](https://beta.anqapdf.app/#ref=cze3sewgik). No sign-up: ReadIN opens with AI ready (limited places each month). Reading, highlighting and syncing back to Zotero work without it.

- **Full-page side-by-side translation**: no selecting sentence by sentence. Highlight a sentence in the translation and the matching sentence in the original is highlighted too.
- **"I don't want to read it, tell me what it says"**: AI explains the paper and pulls out key points; click one to jump to the sentence.
- **No API keys to set up**: no AI API keys to get, no settings. Use the link above during the beta; sign in once it launches.
- **Mind map export**: AI turns your highlights and thoughts into a foldable mind map you can share.
- **Ask AI anywhere**: select any sentence and ask. ReadIN works on desktop and iPad.
- **Your library stays in Zotero**: highlights and notes become native Zotero annotations and a child note.
- **Translated PDF back into Zotero**: export a translated paper as a PDF with the original layout (figures and formulas untouched), or a side-by-side PDF, saved as an attachment under the same paper.

**Set up in three steps**:

1. [Download the plugin](https://readin.cc/yidu/readin-yidu.xpi). A file called `readin-yidu.xpi` lands in your Downloads folder.
2. Open Zotero, choose Tools → Plugins from the menu, and drag the file into the window. When "ReadIN 译读" shows up in the list, it's installed. If it won't drop (you see a 🚫), click the gear ⚙ at the top right of that window, choose Install Plugin From File…, and pick the file you downloaded.
3. In Chrome or Edge, [open ReadIN with AI ready](https://beta.anqapdf.app/#ref=cze3sewgik). Click "Connect Zotero" at the top; when Chrome asks about your local network, click Allow. Safari on the Mac can't connect to Zotero (it doesn't let websites reach Zotero on your computer), so please use Chrome or Edge.

Then open a paper either way: right-click it in your library and choose "Open in ReadIN" (「ReadIN で開く」 in Japanese Zotero, 「ReadIN에서 열기」 in Korean, 「在 ReadIN 中開啟」 in Traditional Chinese), or, if you're already reading it in Zotero, click "ReadIN" at the right of the toolbar. EPUB books work too (plugin 0.13+): they open in ReadIN as e-books, and your highlights and thoughts go into the "ReadIN 笔记" note under the book. Web snapshots work too (plugin 0.7+): items with only a saved web page open in ReadIN as clean text with an outline; highlights and thoughts go into the item's "ReadIN 笔记" note. The "ReadIN 笔记" note can have the original text, the translation or both (plugin 0.19+: ReadIN Settings → "Zotero & papers"); a click still takes you to the spot in the PDF. Renaming a paper in ReadIN (plugin 0.8+: the ✎ next to its title in Library › Papers) renames it in Zotero too. In mainland China, use the [China version](https://cn-beta.anqapdf.app/#invite=CN-T294-ZYYF-E8P6&from=zotero) (its AI works in mainland China) and [download the plugin here](https://cn-beta.anqapdf.app/yidu/readin-yidu.xpi).

**Contact**: Phoenix@anqalabs.org, or "Feedback" at the bottom left of ReadIN.

**Privacy**: the plugin itself goes online for one thing only, its own updates: each time Zotero starts, and when you click "Update now" in ReadIN, it asks readin.cc whether there is a newer version and installs it if there is. Nothing about your papers or notes is sent. It can also ask Zotero to download a file: when you ask ReadIN for a paper whose PDF isn't on this computer yet, or when you add a paper to Zotero from ReadIN and Zotero looks for an available PDF. Zotero does those downloads itself, with your own Zotero settings. The plugin answers only ReadIN's own pages on your computer. Open source (AGPL-3.0), no obfuscation, no tracking. It keeps one random number (since 0.18.1, made up on first use, unrelated to your computer, library or identity), used only when you start ReadIN's free trial, to tell whether this Zotero has already had one.

> This plugin is not affiliated with or endorsed by Zotero. Zotero is a registered trademark of the Corporation for Digital Scholarship.

---

## 日本語

**Zotero の英語論文を ReadIN で読む：論文をまるごと翻訳して原文と左右に並べる対訳表示、AI による論文の要点と質問への回答、ハイライトとメモは Zotero に自動で戻ります。**

- **全文翻訳・対訳**：一文ずつ選ぶ必要はありません。ページ全体を翻訳し、図・表・数式は元の位置のまま。訳文でハイライトすると原文の同じ文にもハイライトが付きます。
- **論文の要点**：AI が論文の問い・方法・結論をまとめ、ページ番号から原文の該当箇所へ移動できます。
- **AI に質問**：わからない文を選んでそのまま質問。用語の説明、長い文の分解、段落の役割もわかります。
- **API キーは不要**：設定なしで使えます。
- **文献は Zotero のまま**：ReadIN で付けたハイライトとメモは Zotero の注釈になり、AI のまとめは子ノートとして保存されます。翻訳した論文は対訳 PDF として添付ファイルに保存できます。

**3 ステップで導入**：[プラグインをダウンロード](https://readin.cc/yidu/readin-yidu.xpi) → Zotero の「ツール → プラグイン」にファイルをドラッグ → Chrome か Edge で [ReadIN を開く](https://beta.anqapdf.app/#lang=ja) →「Zotero に接続」。ライブラリで論文を右クリックして「ReadIN で開く」を選ぶか、Zotero で論文を開いているときはツールバーの「ReadIN」をクリックします。

キーワード：翻訳、対訳、英語論文、論文翻訳、全文翻訳、PDF 翻訳、論文の要約、AI リーダー

---

## 한국어

**Zotero의 영어 논문을 ReadIN에서 읽기: 논문 전체를 번역해 원문과 나란히 보는 대역 보기, AI 핵심 요약과 질문, 하이라이트와 메모는 Zotero로 자동 저장.**

- **전체 번역·대역**: 문장을 하나씩 선택할 필요 없이 페이지 전체를 번역해요. 그림·표·수식은 제자리에 그대로. 번역문에 하이라이트하면 원문의 같은 문장에도 표시돼요.
- **핵심 요약**: AI가 연구 질문·방법·결론을 정리하고, 쪽 번호를 누르면 원문으로 이동해요.
- **AI에게 질문**: 이해가 안 되는 문장을 선택해 바로 질문하세요. 용어 설명, 긴 문장 분석, 문단의 역할까지.
- **API 키 필요 없음**: 설정 없이 바로 써요.
- **문헌은 Zotero 그대로**: ReadIN에서 남긴 하이라이트와 메모는 Zotero 주석이 되고, AI 정리는 하위 노트로 저장돼요. 번역한 논문은 대역 PDF로 첨부할 수 있어요.

**3단계 설치**: [플러그인 다운로드](https://readin.cc/yidu/readin-yidu.xpi) → Zotero ‘도구 → 플러그인’ 창에 파일 끌어다 놓기 → Chrome이나 Edge에서 [ReadIN 열기](https://kr.readin.cc/#lang=ko) → ‘Zotero 연결’. 라이브러리에서 논문을 우클릭해 ‘ReadIN에서 열기’를 고르거나, Zotero에서 논문을 보고 있다면 툴바의 ‘ReadIN’을 누르세요.

키워드: 번역, 논문 번역, 대역, 영어 논문, PDF 번역, 논문 요약, AI 리더

---

## 开发

- `src/bridge.js`：本机入口（列分类和论文、拿 PDF、读写高亮、写笔记）。
- `src/ui.js`：右键菜单和阅读器按钮。
- `python3 dev/test_bridge.py`：在一个隔开的测试用文献库里跑全部测试（不碰你平时用的那个）。
- 所有测试开的都是**复制出来的 Zotero**（`~/Library/Caches/readin-test-zotero/`，每个版本一份，Zotero 升级后自己换），不是「应用程序」里那个：不会碰到它等着装的更新，也不会让 `zotero://` 链接开错。`python3 dev/test_kit.py` 查这一条（约 40 秒）。
- `python3 dev/test_toolbar_button.py`：阅读器顶栏的「ReadIN」按钮（插件启动前已经开着的 PDF、Zotero 重开时恢复的标签页，前面有个启动慢的插件 `dev/slow-plugin`；约 25 秒）。`dev/test_update.py`：插件自己更新。
- `python3 dev/test_page.py`：从 Zotero 里看的那一页接着读、标签右键菜单（约 20 秒）。
- `python3 dev/test_reading.py`：阅读时长记进 Zotero（最后阅读时间、「ReadIN 时长」一列、Ethereal Style；Ethereal Style 用一个照它写法做的替身，约 20 秒）。
- `python3 dev/test_windows.py`：Zotero 11 的多个主窗口和文献库标签页（要 Zotero 11 以上，约 1 分钟）。
- `NEW_ZOTERO=…/Zotero.app python3 dev/test_upgrade.py`：装着插件的人升级 Zotero 以后，插件还开不开着。Zotero 出新的大版本时先跑它。
- `python3 build.py`：打包成 `dist/readin-yidu-x.y.z.xpi` 和 `dist/update.json`。

本机入口的规则（2026-11-16 在 Zotero 10 + Chrome 157 上确认）：
- 入口设 `allowRequestsFromUnsafeWebContent`，自己检查 `Origin`，只回答 ReadIN 的网址。
- Zotero 7 还没有 `allowRequestsFromUnsafeWebContent`（Zotero 8 才加），网页来的请求一律回 403。插件在 Zotero 7 上只给自己的入口在 Zotero 检查前标上 `Zotero-Allowed-Request`（等于新版的那个开关），照旧自己检查 `Origin`；右键菜单 Zotero 7 没有 `MenuManager`，改成在主窗口的条目右键菜单最后加一行。
- Zotero 7.0.15 及以前，本机服务的类叫 `DataListener`（7.0.16 重写成 `RequestHandler`），请求头的名字也是浏览器原来的大小写；插件两种都认（0.17.1）。改本机入口时，Zotero 7.0.3、7.0.32、最新版各测一遍（`YIDU_ZOTERO_APP=…/Zotero.app`）。
- Zotero 11（底子换成 Firefox 153）上本机入口没有变，照旧能用。能开好几个主窗口，窗口里也可以没有文献库：别假设 `ZoteroPane.itemsView` 一直在，定时器别挂在某个窗口上。
- **Zotero 出新的大版本时**：正式版会停用 `strict_max_version` 不够高的插件。在新版上测过以后，把 `manifest.json` 的 `strict_max_version` 和官网的 `yidu/update.json` 一起改（`build.py` 会写进去）。`update.json` 里写着哪一版，Zotero 就只给装着那一版的人放宽；装着更旧的，等 Zotero 每天那次检查（或插件自己开机时那次）把新版装上，关着的也会自己打开（0.19.0 → 0.19.1 真的升级试过）。
- Zotero 对 `OPTIONS` 预检不回 CORS 头，所以只用不需要预检的请求：GET，和不设类型的 POST（正文是 JSON 文字）。
- Zotero 的本机服务只能回文字，PDF 用 base64url 传。
- Chrome 从网站访问本机要用户允许一次（本机网络权限）。
- Safari 不让 https 网页连 `http://127.0.0.1`（当成混合内容，请求根本发不出去；2026-11-24 在 Safari 27.2 上确认），所以 Safari 连不上，ReadIN 里请人换 Chrome 或 Edge。

## 许可证

AGPL-3.0。插件免费、开源；插件里没有任何密钥，也不做收费判断。
