# Changelog

All notable changes to `scitex-live-paper` are documented in this file.

The format roughly follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
SemVer applies *across releases*; pre-1.0 minor bumps may include
breaking changes for consumers that pin only on `==<major>` but
will not break **the documented public surface** without a note here.

The documented public surface is everything importable from
`scitex_live_paper` (the top-level package), the CLI
(`render` / `serve` / `info` / `validate`), and the Django mount
URL patterns / `bundle-info` JSON shape. Internal modules
(`_django` internals, `_renderer` internals, `_types` internals)
may change without a changelog entry.

## [Unreleased]

## [0.7.0] - 2027-01-02

### Added

- Hover over a marked number or citation in the PDF, or move to it with Tab, to see a short preview of its source. Move onto the preview to keep it open. Click or tap to open the full details.

### Documentation

- The README shows how to open the bundled MNIST example in the local viewer and explains which optional installs enable PDF and statistics previews.

## [0.6.3] - 2027-01-02

### Fixed

- Invited guests can follow a published result, such as a table of counts, through public steps to a claim. Private inputs stay hidden, and a claim with a private path that bypasses the published result stays inaccessible.
- The evidence panel shows when a published result was checked at the time of recording and part of its evidence is private. The panel distinguishes that recorded check from a current check.

## [0.6.2] - 2027-01-02

### Fixed

- Invited guests can read claims and open published results such as count tables when private records are used only to produce those results. The evidence graph marks each restricted step as unavailable to guests and hides its file details and links.
- When a claim cites a readable copy in the article bundle, guests can read the claim and open that copy. Links to a restricted original project file stay hidden.

## [0.6.1] - 2027-01-02

### Changed

- Requires SciTeX SDK 0.5.44 or later.

### Fixed

- Invited guests can open the article PDF, charts, and count tables that the host registers for guest access.
- The hosted reader checks project file permissions before showing claim values, previews, search results, or downloads. Evidence from members-only files stays hidden from guests, including when the host has already loaded it.

## [0.6.0] - 2027-01-01

### Added

- Preview project results, settings, and AI reviews with `serve BUNDLE --project-root DIR`.

### Changed

- Install `scitex-live-paper[pdf]` to enable coverage scans and inline PDF evidence previews.

### Fixed

- AI review and evidence pages can display panels from the same site in frames.
- On phones, the paper uses the full available width while the page list is closed. Open it with the Pages & bookmarks button above the paper. On wider screens, the page list stays at the side.

## [0.5.80] - 2026-12-25

### Fixed

- Sentences name a file recorded outside the project without its content tag (`endpoint.json`, not `endpoint.json [4f4314c2]`), say equal names once with their count (`endpoint.json (5 files)`), and count the distinct names in "and N more".

## [0.5.79] - 2026-12-25

### Added

- `outside_not_published: <reason>` in `.scitex/live-paper/config.yaml`: the author's reason for files outside the project, shown on every number that rests on them.
- A number whose cited result file was read again and agrees says so, also where the files behind that file are not here. Its state stays "as of the record".

### Fixed

- The advice to add files is no longer given when every number not checked rests on files the author keeps back.

## [0.5.78] - 2026-12-25

### Fixed
- A compressed table or text (`x.csv.gz`) opens with its first rows. It showed only its type and size.
- One word for one thing: the graph behind a number is the "claim graph" everywhere (it was also called "minimal graph").
- A number printed on several pages: its panel names every page ("Main text, pages 1, 8"). It named the first place only, also when a later one was pressed.

## [0.5.77] - 2026-12-25

### Changed

- A program behind a number is shown whole (up to 200,000 characters; before, its first 16,000): the line that made
  the number may stand at its end.

### Fixed

- A number that is printed in several places: choosing its claim in the pane moved the paper to the first place, away
  from the one that was pressed. While one of its marks is on view, the page stays.
- One-file viewer on a phone: the folded list of pages kept its two tabs on the screen, over the line that says when
  the evidence was recorded. Folded, it is one button beside the paper.

## [0.5.76] - 2026-12-25

### Changed

- The check levels a server does not offer (running a step again, rebuilding it) read "(coming soon)";
  they read "(premium)", which nobody could buy.
- The quick-start skill uses a neutral example address.

## [0.5.75] - 2026-12-25

### Fixed

- **Who reads the HTML manuscript stays in it.** A click on a file of the evidence path, or on a claim in the list,
  went back to the PDF. The number is marked in the HTML; the PDF opens only for another claim that the HTML
  does not print.
- File names in the evidence pane are written in the font of the text around them.
- **A press on a number opens that number, also where the lines are close.** On a narrow page the press areas of
  two lines overlapped, and the middle of a number could open the number of the next line. An area now ends
  at the middle of the space between two neighbours.
- **A number inside a marked sentence can be opened.** The mark of the sentence could lie over it, also on a
  wide screen; a click on the number opened the sentence.

## [0.5.74] - 2026-12-25

### Added

- **A page for AI review records.** Records in `<project>/.scitex/live-paper/reviews/` are shown on a page of their own,
  each marked as written by an AI on behalf of the authors, not by an outside person. A project
  without records shows no page.

### Fixed

- A project whose own settings file is nested too deeply to be read is shown without these settings;
  its page failed.

## [0.5.73] - 2026-12-25

### Added

- **Numbers behind a step declared by hand** (`declared_exception` in the evidence report) are a
  group of their own, with the reason; they are never shown as supported by the evidence.
- **Files the author keeps out of the published project**: `not_published`, a list of `{path, reason}` in
  `<project>/.scitex/live-paper/config.yaml`. A number that rests on such a file reads "as of the record",
  with the reason, and the line above all claims counts these numbers. A listed file that is
  there is compared as any other.

### Fixed

- **An open file preview stays inside the panel.** A long path or a wide file made the whole panel wider than
  its pane, so the verdict and the chain were cut at the right edge. The path wraps, the file scrolls in its own box.

## [0.5.72] - 2026-12-25

### Fixed

- **A step without a file stands in the chain without a mark** and says that the record names
  no file for it; it read "as of the record". Its name is shown whole: "a = (b - c) / d" was
  cut at the slash.
- **The preview of a file looks where the live check looks**: in the paper's own bundle first,
  then in the project. An article with copies of its sources said "The file was not found" of a
  copy that was there, right beside its green tick.
- The chip that counts the changed numbers is red, as their marks and the banner are; it was amber.

## [0.5.71] - 2026-12-25

### Added
- The extra `stats` (`pip install scitex-live-paper[stats]`, also in `all`) brings SciTeX
  Stats 1.4.2, with which a file of test results is shown as a table of tests.
- **The evidence bundle (.zip) opens by double-click.** It now holds `index.html`, the reader
  with the paper in it, beside the files for verification. Before, it held only those files,
  and nothing in it could be read without another program.
- `present` per claim, `files` (each file's own state) and `pending` in `api/live-status`;
  `?full=1` reads every file again and trusts no remembered hash (the re-check button asks so),
  at most once in 15 seconds.
- Large files are read in the background, in pieces: the reader opens at once and says
  "Checking…", which is not green. Limits, as Django settings:
  `SCITEX_LIVE_PAPER_MAX_CHECK_FILE_BYTES` (256 MiB) and
  `SCITEX_LIVE_PAPER_MAX_CHECK_TOTAL_BYTES` (1 GiB for one paper).
- Evidence report: the optional top-level `checked_at`, the moment the provider compared the
  files with their record.
- A number that rests on the paper's own copy of a source says so in its pane when the
  project's file has been updated since.

### Changed
- `chain` in `api/live-status` is `"broken"` only for a file that was read and differs, or a
  value that no longer agrees. A missing file is `source_missing` as before, but proves nothing
  and breaks no chain.

### Fixed
- On Python 3.10 comments, the names of downloads and the self-proof failed: they used a name
  that came with Python 3.11.
- **A number is "unchanged since the record" only when every file on its path is.** The live
  check read the cited file alone: with the table behind a result changed, every number
  stayed green; with the result changed, the banner said so while the selected number's pane
  and the ticks of its chain stayed green. Every script, input and output the evidence report
  names for a number is now read again, and the server says ONE present state per number
  (`present` in `api/live-status`). The banner (which names the changed files), the counts, the
  tabs, the rows, the marks on the PDF, the pane, the ticks of the chain, the HTML view, the
  large graph page and `review.txt` all show that state, and the browser computes none.
- **Never green by absence.** A file that is missing, too large, not readable, outside the
  project or recorded without a hash is "not checked", with the reason, in grey. So is a number
  whose path the report does not name, a paper without a report, and one whose report belongs to
  another version. A copy without its files says "As of the record of <day>". Papers made without
  this record are therefore no longer green: build them again, or add the files. Red is only a
  file that was read and differs.
- Files the record itself marks as outside the project leave the number "as of the record of
  <day>", in grey, with that reason; a file inside the project that differs still makes it red.
- A step of the graph without the field `script` names no file, so it does not change the
  colour; the sentence says that its program was not checked. A step whose `script` names no
  file is a run with an unknown script, and stays "not checked".
- A site of files and an offline copy say that they show the day of the record, and their
  "supported" is grey.

## [0.5.70] - 2026-12-25

### Added

- **From a number to the page of the app where it was made.** A claim in `claims.json` may
  name it: `"source_page": {"url": "/apps/seri/runs/4f/?answer=q1:up", "label": "..."}`.
  The pane of the chosen number then has one link beside the evidence, in a new tab, with
  the app's name under it and the remark that the page is not part of the check. The field
  is optional. Only a page of an app on the same site is linked; any other address drops
  the field with one line in the log, never the claim. A reader served alone, an export and
  an offline copy have no such link.

### Fixed

- **What the server says when something cannot be shown is in the reader's language.** A
  Japanese page said "No evidence graph for this claim." and a dozen such sentences in
  English.

## [0.5.69] - 2026-12-25

### Fixed

- **A paper without a registered number no longer looks checked.** The line above the
  paper says that no number is connected to data yet; the check's button, level and time
  are left out; the evidence .zip is offered only when it holds evidence; and the claims
  pane says how the author connects a number.
- The choice of a check reads as a choice ("Check by: Comparing with the source"), not
  as a result ("Source match").
- Times are shown in the reader's own time zone: in the reader, its comments, the lookups
  of references, the date of the paper's version and the exported site. Without a script
  the exported site names the zone of a time ("2026-12-24 15:12 UTC").
- **Headline, counters and badge of the live check say the same.** They could disagree
  for a paper whose numbers were registered but never checked, or failed when it was
  made. A row shows one badge, and a source outside the paper's folder is no longer
  called "cites no file".
- A paper without a registered number offers an "HTML view", not "HTML with claims".
- The three panes reach the bottom of the window where the reader stands alone. A strip
  of 65 px stayed empty.
- Where SciTeX Stats 1.4.0 is missing, the log says once what is therefore not shown.
- Dark theme: a page that is dark in the PDF itself is shown as it is. It was turned
  light, and a white figure on it black.
- **The summary of the check claims no more than its weakest member.** A figure or number
  the provider supports at its first level only (the file is the recorded one) was counted
  as checked against its source, so "All 3 claims checked against their sources" could be
  untrue. It is now counted apart: the source is unchanged, the number was not compared.
- The HTML view says which parts of the paper it leaves out (parts without a registered
  number), and that the PDF has the whole text. A part is headed by its name, not by its
  path.
- A figure's panel names the program that made it as "code:" and the picture as
  "source:". "code:" led to the picture.
- Readers no longer see inner notation: a figure's page is headed by the figure's name
  instead of `\ref{...}`, and the place in a source reads "/n_rows" or "row 2, column gdp",
  on the pages and in `review.txt`. The JSON answers are unchanged.

## [0.5.68] - 2026-12-24

### Added

- **The Key names the credit's short address** (`github.com/…`) in small text beside
  it, when the bundle carries one, so it can be read on a screenshot or in print.

### Fixed

- **Numbers that are not in the paper no longer count as checked.** A claim registry
  keeps every number a project registered; the reader counted them all ("2 numbers, all
  checked") and named the line each was once registered at, also after the author had
  removed them. Each claim is now looked up in the paper: its place in the main or
  supplementary PDF, or its mark in the LaTeX the paper was compiled from. One that is
  gone is listed apart, without a place, and is in no count; where the paper cannot be
  read the reader says so. `api/claims` and the web API give `in_text` (true, false, or
  null for "not known"); `claim_count` of the web API and of `info` counts the claims in
  this version, with `claims_not_in_text` beside it.
- **The coverage check reads the abstract of a dark PDF.** The page background was taken
  for the frame of the marks' legend, so everything on that page was skipped.
- The coverage check leaves out section numbers set apart from their titles, and the page
  numbers of a paper too short for them to recur.
- **The reader says when the live check gave no answer.** The states then shown are
  those of the time of writing, or of the last check that answered; a line at the top
  of the claims says which. It goes away with the next check that answers (#347).
- "Calculation traces" opens the records as readable text, not as raw JSON.
- Dark theme: the marked numbers are readable. A tint lay over digits of the same colour.
- An entry of the reference list has the same light tint as every other mark.
- Dark theme: the card on a claim's graph page no longer shows the value nearly white on
  white.
- "All 3 claims checked", not "All 3 numbers": figures are counted too.
- The coverage line says what it does not look for: numbers written as words.
- The black box below the reader is gone. It was the canvas pdf.js measures text with.

## [0.5.67] - 2026-12-24

### Fixed

- PDFs are read one at a time in a process (`scitex_sdk.turns`). PyMuPDF does not
  support threads, and a site answers its readers in threads of one process. This is a
  precaution: no crash was seen.
  The coverage check takes a few pages per turn, so a long paper does not keep
  others waiting. Who waits longer than 10 seconds reads that other PDFs are being
  read and can try again (503).

### Changed

- Needs scitex-sdk 0.5.38 (`scitex_sdk.turns`).

## [0.5.66] - 2026-12-24

### Fixed

- **Nothing covers the text around a chosen number.** The dark hint said "Rests on 1
  claim" of a number that rests on its own source file, in English, cut off, and it
  stayed over the HTML view. The evidence pane says all of it, so a number has no hint,
  and neither has a chosen or tapped sentence. A mouse over a sentence that rests on
  other numbers still gets one: whole, in the page's language, clear of the sentence.
  `api/claim-supports` lists only claims that rest on other claims or citations; a file
  is a `file`, also an output.
- **The number that was chosen can be read.** Its frame stands around it; the stronger
  tint and the bar over its digits are gone. The paper's own links have a thin line
  instead of a blue block.
- **The Japanese reader is in Japanese.** The page list ("1 ページ"), comments, the
  right-click menu, search, downloads, figure and citation details, every label a
  screen reader speaks, the HTML view and the large evidence graph. What the paper, its
  files and the evidence provider say stays in their words.
- **A paper without a version shows no version line** in the header, above the paper, in
  the evidence pane or in the page title. `<meta name="scitex-paper-version">` still says
  "version unknown" for programs that cite or compare.
- **The HTML view shows a figure shipped under its source file's name.** It said that the
  image is not shipped when the caption file had another name.
- **What a sentence rests on is shown once, each with its own state.** In the evidence
  pane every supporting number took the sentence's state: one that holds was marked ✗
  under a failed sentence, and one that fails ✓ under a supported one.
- "Next needing inspection" and its warning sign are left out where nothing needs it.

## [0.5.65] - 2026-12-24

### Added

- `scitex_live_paper.bundle.load(path, inside=project)`: a host that serves
  its users' projects names the project, and the bundle's files are read inside
  it. A member that is not a regular file of the project is a
  `BundleOutsideProjectError` (a `BundleError`), answered with 403.
- `render_viewer(..., copy=...)`: how the bundle's own files are copied into
  the rendered page.

### Changed

- **Comments and the event log ask for write access to the paper's project** in
  a host, and for room in its storage; the event log also asks for the page's
  CSRF token, as comments did. A reader without write access still reads both
  the paper and its comments. Under `scitex-live-paper serve` nothing changes.
- **A host names the project of a paper.** In a Django host that is not the
  local server, `BundleContext.resource_root` (for a directory source) or
  `bundle.load(path, inside=project)` is required; a paper without it is
  refused. The local server, the command line and plain Python programs need
  nothing. The project's own folder may be reached through a link.
- Needs scitex-sdk 0.5.34 (`scitex_sdk.files_below`).

### Fixed

- **The bundle's files are read and written inside the project**: comments, the
  event log, the registry of bundles (`.scitex/live-paper/bundles.json`), the
  PDFs, the figures and the downloads. A registered bundle whose path is not
  inside the project is left out.
- The link of the re-review badge opens a page of this site or an http(s)
  address; any other `log_url` shows no link.
- **A selected sentence stays readable.** Its tint and frame added up to a dark
  block where its lines overlap; both are lighter now.
- **On a phone the paper's version no longer runs under the header's button.**
  The reader's header leaves it out there, and also where the paper has no
  version tag: the line above the paper and the evidence pane say so already.

## [0.5.64] - 2026-12-23

### Fixed

- **A number whose source has changed is no longer counted as verified.** The
  counts in All claims, the claim-type tabs, the claim rows and the marks in
  the PDF kept the states the paper was made with, beside a banner saying that
  the evidence chain is broken. They now follow the live check: a changed or
  missing source counts under its own state, "Source changed" (元資料が変わった),
  shown only while a claim is in it; a number that differs from its source
  counts as failed; one whose source was looked at and settled nothing counts
  as suspect, and so does a sentence resting on a changed or failed number,
  directly or through others. A stored failure stays one. A source out of reach here, or a claim citing no file, keeps its
  stored state.

## [0.5.63] - 2026-12-23

### Added

- **A version can have a readable name.** A `paper-version/2` record takes an optional `name`, for example "2027年1月号 伊東市 v1" for the tag `2027-01-city-222089-v1`. It is shown in the tag's place while the paper is exactly on that tag, never with changes or uncommitted edits. The tag stays the identity: it is in the tooltip of the version line, in `<meta name="scitex-paper-version">` and in the names of downloaded files, and the bundle-info JSON gives `label`, `tag` and `name`. A name that is not one line of at most 80 characters is ignored.

### Fixed

- **Labels in the static graph page are text.** A label could carry HTML and load a picture from elsewhere. The reader already drew its graphs this way.

## [0.5.62] - 2026-12-23

### Fixed

- **The static claims page prints a claim's words as text.** They went into the page unescaped, so markup in a claim's value, file or session was run by the browser, and a plain "p<0.05" could swallow what followed. The other pages were not affected.
- **The badge of a claim speaks the reader's language.** In a Japanese reader inside an English page the list said "Source match"; a row that was not in the page yet took the language of the page around it.

## [0.5.61] - 2026-12-23

### Fixed

- **The line above the manuscript names the same version as the header.** It still took the host's record of the whole project, although the article states its own version. So did `paper_version` in `bundle-info`: it now holds the record the page shows, and is still `null` when neither the host nor the bundle states one in full.
- **A version is no stage.** A `state.yaml` that holds only a `paper_version:` no longer makes the page say "Preprint · Not peer-reviewed".
- **One theme in the claims pane.** In a page that has none of the shared colour tokens, such as a reader embedded in another app, the tabs, the search field and the rows fell back to light colours inside a dark pane, and the PDF / HTML tabs could hardly be read. They follow the reader's theme now. The time of the last check and the source version are grey, not the amber of a warning, and all three tabs stay in view in a narrow pane.

## [0.5.60] - 2026-12-23

### Added

- **A bundle can state its own version.** A full `paper_version:` record in `state.yaml` now names the version on every page, also when the host hands over a record of the whole project: the line stands beside this bundle's PDF. What only the host knows stays: a newer version is still announced (also when only the host's tag list shows it) as long as the host's tags include the stated one, and the detail line says when the project has changed since, or that the version is the author's own statement. The short `version` field stays behind the host's record, as before.

### Fixed

- **The unit tests no longer reach a real evidence store.** On a machine with scitex-clew installed,
  the re-check tests asked Clew instead of their own provider, and Clew looks for the store of that
  machine. They select their provider by name now, and all unit tests get a store address that does
  not exist.

## [0.5.59] - 2026-12-23

### Changed

- **The depth of a check has a name, not a number.** Levels 1 to 4 read 記録一致 / Record match, 元資料一致 / Source match, 再計算一致 / Re-run match and 隔離環境一致 / Clean-room match on the chip, in the selected claim's verdict line and in the re-check menu. The API keeps the numbers.
- **Calmer marks.** A value, sentence or citation whose check passed is a light tint without an underline, so the text reads as printed. States that need a look (suspect, failed, exception) keep the underline.

### Added

- **Japanese tables in the source preview.** `.csv`, `.tsv` and `.txt` files in Shift_JIS (cp932) or EUC-JP, as Japanese authorities publish them, are shown instead of refused, with the encoding named (`encoding` in the preview). Every attempt is strict: a file that cannot be read for sure is still refused, and nothing is replaced.
- **A paper read without its source files says so.** When the sources are neither shipped nor reachable, the re-check line and the claim chips say "Not re-checked here" in grey instead of "Not checkable", which stood beside "Verified" and read as a doubt. A sentence or table that rests on other claims says "No file to re-check". `api/live-status` adds `"checked": "unavailable"` or `"no_file"` to those claims; `status` stays `unchecked`.
- **One Japanese text per word.** "Not supported" had two; a claim in the evidence chain is 数値・文, because a claim may be a sentence.
- **The whole pane of a selected claim in Japanese.** On a Japanese page the kinds in the evidence chain, the rows under the details, the position in the list and the failure words follow the reader's language too. The provider's own sentences stay as it writes them.
- **A passed check says how far it reaches.** Under the verdict of a supported claim the selected claim's pane adds: "Checked up to this value. What the sentence concludes is up to the authors." (figures and sentences have their own wording; Japanese too). Not shown for a claim that did not pass, for a citation, or where the pane already says "Author interpretation".
- **A cited PDF page opens beside the claim.** The evidence preview renders the whole page named by the claim's locator (`{"page": n}`, 1-based; `scitex_live_paper.evidence.preview.preview_file(..., page=n)`) and states "Page n / N". For a page that is an image, the viewer says that the file is unchanged and that the number must be compared by eye. No region is marked. PDFs up to 16 MiB.
- **Honest verdicts on the claim chips.** When the evidence provider gives a claim a `verification` block (scitex-clew's verification levels: `verdict` verified / unverifiable / contradicted, `achieved_level` 1 link, 2 value re-read, 3 re-run, 4 container rebuild, `reason` / `label` in en and ja), the review packet carries it (packet schema 1.5.0, `evidence._packet.verification_block`) and the chip reads it: 確認済み（レベル N） / Verified (level N), つながりを確認できません / Link not provable -- shown neutral (dashed amber outline), never as a pass and never as wrong, its title saying 結果が誤りとは限りません -- and 食い違いあり / Does not match. The selected claim's pane adds the verdict sentence. Without a block the contract `state` is shown as before.
- **The paper's source version in its header.** A bundle's `source-version.json` (scitex-clew: the commit the sources were at) is read by `bundle-info` (`source_version`, `evidence.source_version.read_source_version`; http(s) links only) and shown above the paper: 「この記事は 2026-12-17 版（コミット abc1234、…）の資料から作成」 with links to the commit and its history.
- **The 再確認 button asks for a level.** A level selector beside it: levels 1 and 2 by default; 3 (re-run) and 4 (rebuild) are shown as premium and disabled unless the host enables them (`BundleContext.live_check_levels`, `bundle-info.live_check_levels`). The check sends `level=N` to `api/live-status` (which answers the granted `level`, never above the host's levels) and to the provider's `live_url`.

### Fixed

- **A long list of changed sources no longer pushes the paper off the screen.** The red list names how many claims it holds and scrolls in its own box above the paper.
- **Marked numbers are readable.** The green tint over a number the PDF already prints in green hid the digits; the tint is now faint, without a frame, and the underline carries the state.
- **The PDF's size is no longer cut off** at the lower edge of the download button: it stands beside the icon.
- **Sentences are no longer marked as verified.** A sentence whose evidence is verified is marked grey on the page, as in the writer's PDF; green is for what was compared with its source. The Key says so.
- **The PDF with highlights has its highlights.** The download dropped every mark; it now carries them in the reader's colours.
- **The header names the commit a bundle records.** Without a host record or a `state.yaml` version, the version comes from the bundle's `source-version.json` instead of reading "version unknown".
- **The selected claim's verdict is readable again.** The provider's verification sentence used the class of the list's status chip, whose grid place pushed the other lines into a column one letter wide and stretched a coloured block over the pane. It is now a line of text in the verdict's colour.
- **The selected claim's pane, the document switch and the page list follow the reader's language.** These still showed English words to a Japanese reader.

### Changed

- **"Checked against its source" only where the number was compared.** `api/live-status` gives each verified claim `checked`: `"value"` when the provider's report compared the number with its source, `"source"` when only the file is known to be unchanged. The line in the claims pane and the claim chips say which: 「2件は元資料が変わっていないことだけを確認（数値は照合していません）」 instead of 「2件の数値をすべて元資料で確認済み」. A claim the report calls `not_checkable` is now `unchecked`; it was `verified` whenever its file was unchanged. Claims that could not be checked are counted in the line. A live report without an evidence graph for the claim (`no_evidence_graph`), or with an unknown state, no longer counts as compared either: `"source"` when it says the file is the same, else `unchecked`.
- **The reader speaks the shell's language (Japanese in plain words).** The page passes Django's active language to the SDK shell (`shell_lang`; it was always `en`) and puts it on `#live-paper-root` (`lang`), so the reader follows the language the visitor chose even inside a host page. With Japanese active, the pane tabs (選んだ数値 / すべての数値 / コメント), the claim summary (`14件`, 確認済み・未確認・不一致・対象外), the Key, the claim kinds, the search box, the evidence verdicts (根拠あり・根拠と食い違い・確かめられない), the registry statuses, the coverage line (登録もれの確認), the toolbar's downloads and the selected claim's pane read in Japanese (`static/live_paper/js/i18n.js`, templates mark their words with `data-lp-t*`). The server-composed version and stage lines are worded there too (`_django/_ja.py`): "Work in progress (no version tag)" reads 作成中の版（版番号はまだありません）. English is unchanged.
- **Coverage marks stay off the paper until asked for.** The dashed amber boxes of unregistered items are drawn only while the coverage list is open (or after a finding is chosen): a paper whose numbers are all claims still has table headers, units and dates the scan lists, and boxing them all at first sight read as an error. The coverage line still counts them.

## [0.5.58] - 2026-12-17

### Added

- **The host chooses when the reader re-checks its sources.** New `BundleContext.live_check_triggers`: any of `"open"`, `"visible"`, `"focus"`, `"button"` (`"manual"` is the same) and `"interval:<sec>"` (5 s .. 1 day). The default is open + visible + focus + button: there is **no fixed 30 s poll** any more (an interval is opt-in). With `"button"` the claims pane has a 再確認 / Re-check button and shows when the sources were last checked. `bundle-info` carries the canonical list (`scitex_live_paper.evidence.live_check.normalize_triggers`). Re-hashing stays gated on each file's size and mtime (unchanged files are not read again), so the checks are cheap.
- **Apps hand bundles to Live Paper instead of writing into its folders.** New `scitex_live_paper.register_bundle(project_root, bundle_dir, *, app, label=None, live_url=None, rebuild_url=None)` (plus `registered_bundles`, `unregister_bundle`, `RegisteredBundle`): the bundle stays where the app built it and Live Paper records it in its own project state (`.scitex/live-paper/bundles.json`, written atomically). `project_bundle_dir` opens the most recent registered bundle first.
- **The open reader follows its sources live.** New `api/live-status` (`scitex-live-paper.live-status/v1`, `scitex_live_paper.evidence.live_check.check_claims`) re-hashes every claim's cited `source_file` now (SHA-256; clew's 32-character form accepted as a prefix) and answers per claim `verified` / `source_changed` / `source_missing` / `value_mismatch` (the provider's evidence report says `not_supported` while the file is unchanged) / `unchecked`. When the host gives `resource_root`, a claim's `project_source` is hashed too: a newer project file is reported as an `update` ("new numbers are available"), never written into this paper. The reader checks on its triggers (see `live_check_triggers` above), re-drawing only when the answer's `digest` changes: a banner above the paper (broken chain red, update amber, all checked green) and a chip on each claim row, in English and Japanese. New `BundleContext.rebuild_url`: when set, the update banner has a "Rebuild" button that POSTs `{claim_ids, sources}` there; the host builds a new version. A provider's live report (`evidence-report.live.json` in the bundle: the evidence-report contract with `"live": true` and a per-claim `update` of old/new hash and value), when present, decides each claim whose shipped copy is intact -- a re-read value that differs is `value_mismatch` with both numbers, and the "new numbers" banner shows old → new values; new `BundleContext.live_url` (GET) lets the reader have the provider rewrite it before each check. Files are read through the descriptor-rooted `ResourceReader`; digests are kept per worker until a file changes.

### Deprecated

- **`.scitex/writer/live-paper/bundle`** (the shared folder Writer and SERI published into; hosts opened it first since the 2026-12-16 hot patch) is still found, ahead of the other locations, but warns `DeprecationWarning`: call `register_bundle` instead.

## [0.5.57] - 2026-12-16

### Fixed

- **Drop-down menus close when you click or tap anywhere else, or press Escape.** The Download ▾ menu and the version list stayed open until their own button was pressed again. Every reader menu (`<details data-lp-menu>`, `menus.js`) now closes on a press outside it -- including on the PDF pages, in the claims pane, and inside an embedded frame, whose presses never reach the page (seen as the window losing focus) -- on Escape (focus returns to the menu's button), and when focus tabs out; opening one closes the others. A press inside the menu keeps it open.
- **A source preview with no known language shows no "undefined" label in a host page.** Its `<code>` had no class, so a host's auto-highlighter (the hub's code-block script) guessed one and labelled the block `undefined`. It is now marked `nohighlight`; previews with a language are unchanged.

## [0.5.56] - 2026-12-16

### Fixed

- **The downloaded one-file HTML is exactly the file built, with no host chrome in it.** It was a plain HTML response, so a host's HTML-rewriting middleware (the hub appends its site dock before `</body>`) added ~8 KB of hub markup to the offline file -- and the size shown in the menu was the file's before that. `single-file.html` is now streamed (like `bundle.zip`), which such middleware leaves alone; the size shown equals the bytes downloaded.

## [0.5.55] - 2026-12-16

### Fixed

- **The one-file HTML's size is the downloaded file's, byte for byte.** `api/download-sizes?generated=1` built the one-file reader from its own request, whose path and query differ from the download's; the reader's links follow the request, so on the hub the size shown could be a few KB off the file then downloaded (23,248,147 vs 23,256,581 bytes). The generated downloads are now sized by their own endpoints with the very request the download sends (`single-file.html?measure=1`, `bundle.zip?measure=1`; the flag is taken off the query before anything reads it); `api/download-sizes` gives the PDF sizes only.

## [0.5.54] - 2026-12-15

### Added

- **Each download shows its size.** The download button shows the paper PDF's size (the file's, exact), the highlighted-PDF exports show "≈" the PDF's size (they are made in the browser from it), and when the menu is first opened the one-file HTML with claims and the evidence bundle are built -- or taken from the snapshot cache, where the download then finds them -- and their exact sizes replace "calculating…" (the menu stays usable meanwhile). Sizes read like "2.1 MB". New endpoint `api/download-sizes` (`generated=1` sizes the generated files; access is the reader's own); the evidence bundle is now cached like the one-file reader (`bundle_zip_bytes`, `single_file_bytes`). No size is shown rather than a wrong one.

## [0.5.53] - 2026-12-15

### Added

- **A download button in the reader's toolbar.** The button downloads the paper PDF; its menu offers "HTML with claims (offline, one file)" (the one-file reader, with the supplementary PDF when the paper has one) and "Evidence bundle (.zip)" for verifiers (the PDFs and their sidecars, `claims.json`, the evidence report and the figures under one folder; new endpoint `bundle.zip`, the same members as the REST `format=bundle` download), then the marked-up PDF exports. Every download is named `<project>_<date>_<commit>.<ext>` from the paper's version as the reader shows it (`wip` and the day of the download without a recorded commit). The one-file reader is rendered once per paper version and evidence and then served from a small disk cache (`_snapshot_cache.py`). Access is the reader's own: whoever can view the paper can download it.
- **The claims pane's width can be dragged, and is remembered.** On a wide reader (page rail | paper | claims) the pane's inner edge is a handle: drag it (or focus it and use the arrow keys) to make the pane wider or narrower, the paper taking the rest; a double click (or Home) returns to the default. The width is kept in this browser (`livePaper.claimsWidth`); the paper always keeps at least 40% of the width. The edge's button folds the pane to its strip at the right edge, which the strip's tab (or C) brings back; the edge stays put while the pane's list scrolls. On a phone the pane stays the evidence drawer.

## [0.5.52] - 2026-12-15

### Fixed

- **A wheel or touchpad scroll anywhere over the reader scrolls the paper.** Since the reader fills the window (0.5.49) the page itself does not scroll, so a scroll with the pointer over the reader's own chrome (the app header, the toolbar row, the margins and gaps around the paper) did nothing. Such a scroll now goes to the paper (`wheel-to-paper.js`); a scroll over the paper, the page rail or the evidence pane, or over anything that scrolls itself, is theirs, and a pinch (Ctrl / Cmd + wheel) still zooms. The listeners are passive, so scrolling never waits on the page. Browser tests: wheel notches and touchpad-style small deltas move the paper at 390x844, 1280x800 and 1920x1080, for a one-PDF and a two-PDF paper, and from the header, the toolbar and the edge below the paper.

## [0.5.51] - 2026-12-15

### Changed

- **The Main / Supplementary switch takes no height from the paper.** In the hub reader it sat in its own row above the paper (35 px). On a wide reader it now sits in the toolbar's row after the PDF / HTML tabs; on a narrow one it floats over the paper's top-left corner, as the full-screen button floats over the top-right, and stays there while a phone hides the toolbar to scroll. A paper with a supplement gets the same height as one without.

## [0.5.50] - 2026-12-15

### Fixed

- **The one-file reader fits a phone.** The static viewer (and the one-file export, and the hub's one-file download), its index and its claims page had no viewport declaration, so a phone laid them out as a 980 px desktop page shrunk to fit: the paper was a stamp under the open claims pane and page rail. They now declare `width=device-width`, so the narrow-screen layout applies (claims pane and rail closed at first, the page across the screen).

## [0.5.49] - 2026-12-15

### Fixed

- **A phone at the end of the paper no longer flickers its header.** Scrolled to the very end, hiding the host's chrome made the paper taller, the browser pulled the scroll position back, and the reader took that as a scroll up and showed the chrome again, without end (the paper and its controls kept moving). A scroll position pulled back to the end is no longer read as the reader scrolling up. And a tap on a control at the top edge of the screen (the Main / Supplementary switch, with the chrome hidden) is that control's tap: it no longer brings the chrome back first and moves the control from under the finger, which made the switch untappable on a phone once the paper was scrolled.
- **The paper fills the window.** The hub reader ended above the host's floating dock and kept wide margins, so on a 1280x800 window the paper pane took 541 px of the 690 px below the header (78%), less on a shorter laptop window. The reader now runs to the bottom of the window on every screen (as it already did on a phone): the dock floats over it and the paper and evidence pane pad their ends by the dock's height (`--lp-host-cover`) so every line still scrolls clear, and the reader's top and bottom edges are 8 px and 4 px. Only the paper pane scrolls; the page itself does not.
- **The Main / Supplementary switch stays in view.** It sat above the first page and scrolled away with the paper. In the hub reader it now sits above the paper's scroll box, a fixed row of the paper's column (so a drag on the paper in pan mode no longer takes its taps either); in the static viewer and the one-file export it is sticky at the top of the window, and only its buttons take clicks, so the page under its strip stays usable.

## [0.5.48] - 2026-12-15

### Added

- **A supplementary PDF beside the manuscript.** A bundle may carry `supplementary.pdf` with its own `supplementary.pdf-anchors.json` and `supplementary.pdf-citation-verification.json` (scitex-writer's names and anchors schema). The loader places each claim printed in the supplement (`Claim.extras["supplementary_anchor"]`; `extras["anchor"]` stays the manuscript's, so readers that know only `anchor` are unchanged) and exposes `Bundle.supplementary_path`, `supplementary_anchors`, `supplementary_noclaim`, `documents` and `document_path()`. `api/pdf?doc_type=supplementary` serves it (404 when absent); `bundle-info` and `api/claims` list `documents`. The hub reader shows a Main / Supplementary switch above the paper: each document carries the marks of the claims printed in it, choosing a claim (list, link, coverage finding) opens the document and page it is printed in, and the claim pane says where ("Printed in: Supplementary, page 2"); page notes record the document they were written on (`target.document`). Citation verdicts from both PDFs are merged per BibTeX key, so a reference cited in both counts once. The coverage scan reads both PDFs, each against the claims' places in that PDF, and every finding names its `document`. The static viewer and the one-file export (`--single-file-viewer`, the hub's download) carry both PDFs with the same switch. `validate` checks the supplement's sidecars and reports supplement sidecars without a supplement. The manuscript's citation report is also read under the writer's name `manuscript.pdf-citation-verification.json` (then the legacy `citation-verification.json`). The REST claim rows add `document`; bundle archives include the PDFs' sidecars and the supplement. Bundles without a supplement load and render as before.

### Fixed

- **A jump to a mark on page 1 lands on page 1.** The paged reader passed its page-layout hook on to each one-page renderer, which numbers its page 1, so page N's surface was filed as page 1 and a jump to a page-1 mark could scroll to the last page rendered. The slot alone reports a page's layout now.

## [0.5.47] - 2026-12-15

### Fixed

- **A figure claim reads as its figure, not its `\ref`.** On the annotated paper page and in the static viewer (and both one-file exports, and the hub's one-file download), a figure claim's panel title, claims list entry and graph page headline read `\ref{fig:<name>}`. They now read "Figure N", the name the manuscript's own references give it (the writer's figure numbering, or the figure environment's order), with its caption quoted under Details; without readable manuscript text, the label made readable ("Figure (overview)"), never raw TeX; the viewer without an evidence report (claims.json fields only) shows it that way too. `claims_data(review, figures)` adds `figure: {label, name, number?, caption?}`; `PaperArtifacts.figures`, `EvidencePages.figures` and `render_viewer(..., figures=...)` carry it (`_figure_claims.figure_texts` / `figure_name`).
- **Boxed and listed manuscript text reads without TeX.** The annotated page showed `\small`, `\textquotesingle`, `\textasciicircum`, `-{}-` and `\allowbreak` raw inside a boxed environment, and hid the box's title and every description label. Font-size and font-family switches and line-break hints print nothing (and take the spaces after them, as TeX does), the `\text<symbol>` commands print their characters, `{}` prints nothing (`-{}-` reads `--`), `\-` and `\@` print nothing, a box's `title={...}` option is shown as its heading, and `\item[label]` shows its label in bold. The vocabulary moved to `_renderer/_latex_vocabulary.py`.
- **Stack badges never cover labels.** In the claim panel's evidence graph the "+n" badge of stacked sibling files kept its full size at the box's top left while the drawing shrank, so it covered the boxes' titles. The badge is now centred on the box's top edge and sized in the drawing's units (at most 11px), and the reader's own layout leaves room for it above the title, so it never reaches a label at any zoom; an open stack's "−" sits after its title.

### Added

- **The one-file viewer lists the paper's citations.** As in the hub reader, the static viewer's claims pane (and `--single-file-viewer`, and the hub's one-file download) says "N claims · K citations" and switches between the claims and the citations: each citation claim (`claims.json` `citations`) with its key, state, reference, the reason for its state and its DOI link. The citation-claim reader moved to `_renderer/_citations.py` (`citation_claims`), shared by `api/claims` and the viewer.

- **Every surface names the paper's own version.** A reviewer who read an older draft can say which one they read: the hub reader, the static viewer, the annotated paper page, the claims/index/graph pages and both one-file exports (`render --single-file`, `--single-file-viewer`, the hub's one-file download) show the paper's version beside the project name in the SDK header's project slot (quiet secondary text; the header row itself is the SDK's), at the top of the evidence/claims panel, in `<title>` (static pages) and in `<meta name="scitex-paper-version">`, so a screenshot or a printed page names it. The line reads `<tag or short commit> · <YYYY-MM-DD>`: `v1.2.0 · 2026-12-01` on a tag, `draft a1b2c3d · 2026-12-14` on an untagged commit, `draft a1b2c3d (uncommitted edits) · ...` for a dirty tree. Where it comes from, most specific first: the host's record (`BundleContext.paper_version`, from the project's repository), a `paper_version:` record in the bundle's `state.yaml`, the bundle's existing `state.yaml` `version` (with `built_at` as its date). With none of these the surfaces say `version unknown`; nothing is invented. The contract becomes `paper-version/2`: optional `commit`, `date`, `dirty` and `latest` (`{"label", "url"}`); `paper-version/1` records are still read. When the host says a newer version exists than the one shown, the hub reader says "Older version; latest is X", linked when the host gives the URL. `render_site(..., paper_version=...)` takes a host record. `state.yaml` parsing moved to `_bundle_state.py`.


## [0.5.46] - 2026-12-15

### Changed

- **A citation vouched for by hand is a declared exception.** Citation claims (from the evidence provider's registry) and the PDF's `citation-verification.json` gain the status `exception`: a reference an author vouches for by hand because no lookup finds it, shown with its reason in the exception colour and counted apart from verified ones. Replaces counting such a reference as verified (`match: manual` with `status: verified`, 0.5.45).


## [0.5.45] - 2026-12-14

### Added

- **Citations verified by hand.** `citation-verification.json` accepts `"match": "manual"` with `"status": "verified"`: a reference no metadata source lists (a proceedings paper without a DOI) that the author checked by hand, as the bib entry's `manually_verified` note says. The reader counts it as verified and shows the note as the reason.

### Fixed

- The viewer's claims list showed a figure claim's stated text as raw LaTeX (`\ref{fig:01_concept}`); the list now shows plain text (command arguments kept, commands and braces dropped, `\_` as `_`).
- The viewer's pages & bookmarks rail and claims pane covered the ends of the header row (the project label read "citex-on-tsubame"); the panes now start below the header row (the header itself stays the SDK's).

## [0.5.44] - 2026-12-14

### Fixed

- **The reader shows a real manuscript's macros as the PDF prints them** (found on a single-file export of a TSUBAME paper). `\clewval{id}` (an evidence provider's value marker) shows its value like `\vclaim`; an id written with TeX-escaped underscores (`served\_ready\_min\_s`) matches its claim; a claim used on several lines or in another file is marked at every use (one `#claim-<id>` anchor, at the first use); `\clewmark{id}{text}`, `\noclaim{text}`, `\footnote{text}` and `\plannedexperiment{title}{text}` show their text; `\vspace`/`\hspace{...}` and the caption chip `\clewfig{id}` print nothing; `\url`, `\mathrm` render. Claim marks moved to `_renderer/_claim_marks.py`.
- **Figures in the static render.** `render` (and `--single-file`) never passed the bundle's `figz/` figures to the paper page, so no figure thumbnail appeared although the hub showed them.

- **Sentence claims read as sentences.** The annotated manuscript printed scitex-writer's `\sclaim{id}{supports}{sentence}` verbatim. The opening and the brace closing the sentence (found by brace matching, also over several lines and around nested claims) are now source-only syntax; a registered sentence claim is marked at its opening, and the claims inside keep their own marks.
- **A claim whose recorded line went stale is marked where its macro is.** Text edited after the evidence was built (a line added above) shifted `\vclaim{id}` while the report kept the old line number, so the claim was stacked as a mark at the start of an unrelated line and its macro showed raw. When the recorded line lacks the macro but exactly one line of the file holds it, that line is used. Verdicts are unchanged.
- **The static header icon.** The SDK header stylesheet names its icon relative to the SDK tree (`../../img/...`); copied flat into `assets/`, that path left the site. The files a copied stylesheet references are now copied to `assets/sdk-files/` and the references rewritten.

- The static export (`scitex-live-paper render`) was described as opening from `file://`, but its viewer, claims and graph pages load ES-module scripts, which browsers refuse on `file://` pages, so they stayed blank with no explanation. Opened from disk, these pages now show how to serve the folder (`python3 -m http.server`) and which URL to open; over HTTP nothing changes. The notice is revealed by an external classic script (`assets/file-url-notice.js`, also allowed by the hub's asset route), never an inline script, so a strict Content-Security-Policy still holds. The CLI help no longer claims `file://` support.

### Added

- **Search inside the PDF.** In the reader, Ctrl+K (and Ctrl+F while the paper has focus) opens a search box over the paper. It reads each page's text once (pdf.js), counts every match across pages ("3 / 17"), highlights them on the pages and scrolls to them; Enter / Shift+Enter (or the arrows) for the next / previous match, Esc to close. The browser's own Ctrl+F only searched the page around the paper (`_django/static/live_paper/js/pdf-search.js`, `css/pdf-search.css`; `viewer-entry.js` rebuilt).
- **The viewer's claims pane is open from the start**, as in the hub reader: every claim, grouped by state (needing inspection first), beside the pages; a claim opens its evidence, "← All claims" goes back; closing leaves a "Claims" tab at the right edge. Narrow screens keep the paper first. The evidence panel and list moved to `assets/viewer-evidence-panel.js` (viewer.js stays small).

- **Pages & bookmarks rail in the viewer.** The static viewer (and its one-file export) gets the hub reader's left rail: a thumbnail per page (drawn as it scrolls into view, the page in view marked) and the PDF's bookmarks (its outline, nested; a bookmark scrolls to its page and position). It collapses with its toggle or Esc and starts collapsed on narrow screens (`assets/viewer-nav.js`, a classic script, so it also runs on file://).
- **The viewer's claim panel is the web reader's evidence panel.** With an evidence report, `render` (and the hub's one-file download) gives the PDF viewer the review packet and the shared panel (`paper-panel.js` + `graph-figure.js`, styles in the new shared `claim-panel.css`): a click on a claim anchor shows the claim's state, stated vs source value, where the evidence broke and its minimal evidence graph, with previous/next in page order, as on the annotated paper page and the hub reader. Without evidence, the claim fields from `claims.json` as before. The one-file viewer drops the "Full graph" link (graph pages are not packed; the panel shows the graph).

- **Download the reader as one file from the hub.** The reader's download menu offers "One-file reader (.html, opens offline)": the same PDF reader with every claim anchor and its claim panel, with PDF.js, its worker, the PDF and the claims embedded (`pack_viewer`), as ONE file that opens by double-click, offline. Endpoint `single-file.html` beside `paper.html`; the bundle is read through the same request authorization as `api/pdf`; served `private, no-store` as an attachment named `<project>-live-paper.html`.

- `render --single-file FILE` (and `scitex_live_paper._renderer.single_file.pack_page`): the annotated manuscript page as ONE html file with its styles, scripts, images and claim data inlined. It opens by double-click from disk (file://), offline and without a server, so a Live Paper can be mailed or archived as a single file. Links to per-claim graph pages become in-page claim anchors (the panel already shows the graph); links to pages that are not packed lose their href.

- `render --single-file-viewer FILE` (and `scitex_live_paper._renderer.single_file.pack_viewer`): the PDF viewer page as ONE html file that opens by double-click from disk (file://), offline. Opt-in, because it is large (the PDF plus about a third for base64, plus about 2 MB for PDF.js and its worker). The manuscript PDF, `claims.json`, the anchors map, PDF.js and its worker travel in base64 blocks that a small classic script turns into `blob:` URLs before the viewer starts, so `viewer.js` loads unchanged. `--single-file` keeps packing the annotated manuscript page.
- The viewer page has a claim panel: clicking a claim anchor opens it beside the pages with the claim's status, value, context and source (file, session, hash); the close button or Esc closes it. Before, the click dispatched `live-paper:claim` with nothing on the page listening.

## [0.5.43] - 2026-12-13

### Added

- **The paper's version from its repository's tags.** A host that keeps the paper in a repository describes where it stands, like `git describe --tags` (contract `paper-version/1`, `BundleContext.paper_version`, `scitex_live_paper.PaperVersion`). The reader's one version line, the same on desktop and phone, reads `v1.2.0` on a tag, `v1.2.0 + 3 changes (work in progress)` after it, and `Work in progress (no version tag)` when nothing is tagged. Any tag name is shown exactly as written (`v1.2.3-alpha`, `v1.2.9a`, `submitted`); nothing is parsed or interpreted. With tags, the line opens the paper's snapshot history: every tag with its date, newest first in tag-date order, each just one snapshot (a published version is one tag among others). `bundle-info` carries the same record with its `label`. Live Paper never reads a repository; without a record the bundle's `state.yaml` notice stays.

## [0.5.42] - 2026-12-13

### Added

- **Immersive reading on a phone.** Scrolling the paper down hides the host's header, dock and launcher, the app header, the reader's status row and its page rail; the paper refits to the freed height (at least 90% of the screen, also in a 580 px in-app browser). Scrolling up, reaching the top, or a tap at the top edge of the screen brings them back. The full-screen view asks for the same. Live Paper only sets `data-stx-immersive` on `<html>` (the SDK's immersive contract, `docs/ui/immersive-contract.md`); the host and the SDK hide their own chrome (hub `host-immersive.css`, scitex-sdk `app-header.css`). Desktop is unchanged.

## [0.5.41] - 2026-12-13

### Added

- **One tap to read full screen on a phone.** A small button at the paper's top-right corner (touch screens only) opens the full-screen view, which now covers the host's header and floating dock and drops the reader's own status row; where the browser lets a page do it (not iPhone Safari or in-app browsers), it hides the browser's bars too. The paper then takes at least 90% of the screen, also in a short in-app browser (580 px). A second tap, Back or Esc returns. Desktop is unchanged.
- **The claims pane folds to the right edge.** C, the small handle on the pane's edge, or "Hide claims pane" in the right-click menu folds it to a slim "Claims" tab; the paper takes the freed width. The choice is remembered in this browser; choosing a claim on the paper unfolds it for that claim. Wide readers only (a phone's pane is the evidence drawer).

### Changed

- **Only a stated stage reaches the reader.** The stage notice ("Work in progress · Not peer-reviewed") and the "Preprint" mark on the pages show only when the bundle states its stage in `state.yaml`; a bundle that states nothing used to get the default stage's page mark. `bundle-info`'s `paper_state` gains `stage_stated`.

## [0.5.40] - 2026-12-13

### Added

- **A sentence shows what it rests on.** Hover a sentence claim, or tap it on a phone, and a line runs from it to each value, statistic, figure or table it rests on. Each support glows in its own state's colour, a failing support's line is red, and a short note names what fails. A support on a page out of view is a "p. N" marker at the edge of the paper; it jumps there. Citations and files a sentence rests on are named in the note. Nothing on the page moves: the lines are one layer over the paper.
- **Evidence-report contract 1.6.0** (scitex-clew 0.56): a claim's graph may carry the claims it rests on as `claim` nodes, joined by `supports` edges, each node with its own `state`. The schema is vendored verbatim, an unknown node state is refused, and `api/claim-supports` lists each claim's direct supports from the report.

## [0.5.39] - 2026-12-13

### Changed

- **On a phone the reader keeps only a thin edge around the paper.** 4 px above its toolbar and none below (the paper already pads itself clear of a floating dock); a touch screen only, so a narrow desktop window keeps its margins. With the hub's header still three rows tall on an iPhone 13, the paper now takes two thirds of the screen once the hub stops reserving a band for its dock on this page (it no longer needs to: the reader clears the dock and the launcher itself).

## [0.5.38] - 2026-12-13

### Changed

- **On a phone the paper takes the screen.** It runs on under a host's floating dock (the hub's) instead of stopping above it; the dock's height is measured and kept as padding, so the last line of the paper, or of the claim sheet open below it, still scrolls clear. On an iPhone 13 with the hub's header and dock the paper now gets at least 65% of the visible height.
- **A phone turned sideways fits the page to the width.** It is wide enough for the desktop layout, but a whole page in its short pane was a stamp (119 px wide); a touch screen under 500 px tall now fits the width. A desktop keeps the whole page in a short pane.

## [0.5.37] - 2026-12-13

### Changed

- **The PDF pane gives the paper its full height.** The coverage check left the space above the paper for the claims pane: under "All claims" it reads "Coverage check · No unregistered items detected", or the number of findings, which open into a list. Choosing a finding shows its place in the paper (on a phone the pane closes first).
- **No toolbar buttons over the paper.** Colour theme, download (plain, with highlights, with highlights and the selected graph), copy link and the repository link are in the paper's right-click menu, each action with its shortcut: Full screen (F), Open in new window (Shift + F), Zoom in (Ctrl + +), Zoom out (Ctrl + −), Fit page (Ctrl + 0), Fit width (W). A long press opens the same menu on a phone. What the hidden controls report (preparing, copied, an export error) shows as a short note; when the clipboard refuses, the link to copy still shows. Ctrl + + / − / 0 go to the paper unless another control has focus.

### Added

- **Fit width.** W, or "Fit width" in the menu, fits the page to the pane's width; Ctrl + 0 or "Fit page" returns to one whole page, the default. Each fit follows the pane as it resizes.
- **Open in a new window.** Shift + F, or the menu, opens the reader in a new tab with the paper full screen and its claim marks (`?lp_view=full`). Esc leaves full screen.

## [0.5.36] - 2026-12-12

### Fixed

- **The full graph page shows the claim's value as the reader's pane does.** It takes the bundle's own claim, as the manuscript states it (e.g. `0.62`), instead of the evidence report's unrounded recorded value (`0.6246690245170765`).
- **A graph wider than its view hints at what lies beyond.** The view opens on the claim. When more of the graph is left (or right) of the view, that edge fades softly; a few pixels of margin do not count. A graph that fits by width at legible text shows whole, with no fade. No buttons.
- The host-dock measurement moved from `graph-controls.js` to its own module, `host-cover.js`, which the reader and the graph page share.

## [0.5.35] - 2026-12-12

### Fixed

- **Without a provider drawing, files still group as before.** The evidence chain and the graph drawn from data share one rule (`groupSiblings` in `graph-layout.js`). Sibling files group by folder ("scripts/_runner/*.py (11)"). When that still leaves more than eight entries, single files of one name merge under their common folder ("…/overhead/**/result.json (708)"). The old view grouped them the same way through the provider's stacks. Before, a data-only report listed 744 separate `result.json` rows.

## [0.5.34] - 2026-12-12

### Added

- **Evidence-report contract 1.5.0: graphs written once, drawn by the reader.**
  - A report may carry a top-level `graphs` map. A claim's `graph` then names one by `ref` and adds only its own nodes and edges (its claim node and the edges into it). `validate_report` resolves the references, so every consumer reads the same inline graph as before. 1.4 reports are read unchanged.
  - A graph that comes as data only (no `rendering`) is drawn in the browser by `graph-layout.js`, on the full graph page and in the static paper's claim popups. It uses a small, dependency-free layered layout read left to right toward the claim. Sibling files that share a folder, an extension and their neighbours are one stacked box with its "+n" badge. Text is 11–12 px, kept at 10 px or more by the legibility floor. The provider's drawing (`rendering`) is still shown when present.
  - The reader no longer asks an installed `graph-render` adapter to draw on each request; `claim_drawing(..., on_demand=True)` still does.

## [0.5.33] - 2026-12-12

### Fixed

- **A claim printed in more than one place is marked at every place.**
  - The writer's anchors file points a claim's `page`/`bbox` at its first appearance and lists the later ones under `occurrences`; a value printed in the text and again in a table may list only its second place there.
  - The anchors reader used to drop an `occurrences` list of one, and the reader drew only the first place. Now every place gets a mark: the same claim, the same state colour, and selecting any of them selects all.
  - The PDF download with highlights marks every place too.
  - The coverage check counts every place as registered, so repeated table cells are no longer reported, and neither are the tables they made look unregistered.
- **A coverage table box fits its table.** The dashed box of a table with unregistered values is the union of the table's cells; PyMuPDF's own table box could reach past the table's right edge and over its caption.

## [0.5.32] - 2026-12-12

### Fixed

- **The full evidence graph works on a phone.** The graph page opens with
  the claim's node in view, scrolled there when the drawing is wider than the
  screen. A stacked box's "+n" badge sits inside the box at its left, so the
  screen edge never cuts it. The page also leaves room for a host's dock
  fixed over the bottom of the window, as the reader does: the same
  measurement, shared from `graph-controls.js`, re-measured when the dock
  mounts or changes size.

## [0.5.31] - 2026-12-12

### Fixed

- **A group row in the evidence chain shows that it opens.** It carries a
  small chevron that turns when the row is open (a glyph, not a button).
  A long absolute folder shows only its last three parts
  ("…/units/full-0/*.json (708)"); hovering shows the whole path.
- **The full evidence graph is legible.** The graph page reads the drawing's
  smallest text from its SVG: `font-size`, or the glyph scale of text set as
  outlines, as matplotlib (so figrecipe) writes it. It shows the drawing at
  least at the size where that text is 10 px. This enlarges the drawing past
  its own size when needed, at most 3×, and the graph scrolls in its own
  viewport. Before, a stacked box's member lines were about 5 px at fit.

## [0.5.30] - 2026-12-12

### Performance

- **The coverage check is scanned once per version.** `api/claim-coverage`
  keeps its result in the host's Django cache under a digest of everything
  the scan reads (the PDF, every claim's printed boxes and type, citation
  keys, the legend, not-a-claim regions, and the versions of this package and
  PyMuPDF), so a repeat load is a cache read and any change scans again.
- **The scan itself is faster, with the same findings.** It looks for tables
  only on pages where a table can change the result: a page with a number no
  claim covers, or with a table caption. Table detection is the scan's
  dearest step when PyMuPDF's optional layout model is installed. On a
  synthetic 902-claim, 46-page bundle the first scan fell from 4.4 s to
  0.9 s; on a real 42-page manuscript it fell from 6.2 s to 3.8 s, and both
  gave identical findings.
- **The reader page no longer parses the evidence report.** It decides
  whether to offer the HTML view from the bundle's own claim list. The
  report is read when a claim's evidence is first opened, and its review
  packet is built once and reused for every claim until the report file
  changes. Before, every claim opened copied, validated and indexed the
  whole report. On a synthetic 43 MiB report the reader page fell from
  2.0 s to 0.04 s, and opening a claim fell from about 1.7 s each time to
  0.01 s after the first.

## [0.5.29] - 2026-12-12

### Changed

- **The claim pane lists the evidence chain as text.** The pane no longer
  squeezes the provider's drawing into its narrow column; it shows the
  claim, then the output it comes from, the run that wrote it and that run's
  inputs, one row each at the page's text size, nested from the claim back,
  each with its state (✓ verified, ✗ failed, ⚠ missing). Sibling files the
  provider stacked, or three or more inputs sharing a folder and an extension,
  are one row ("config/*.yaml (2)") that opens on a click, tap, Enter or
  Space and closes again (also on Esc); the right-click menu opens or closes
  them all. `api/dag` returns the claim's nodes and edges as `chain` for it.
  "Open full evidence graph" still opens the drawing, with Ctrl + / − / 0,
  Ctrl + wheel, pinch and pan.

## [0.5.28] - 2026-12-12

### Fixed

- **A hub's dock no longer covers the paper.** The dock on SciTeX Cloud
  floats 10 px above the bottom edge, so the earlier check (one line at the
  very bottom) missed it. The reader now searches the bottom 120 px of the
  window across its width for the host's fixed elements, uses their actual
  bounding boxes, watches them for size changes (a minimized dock that
  expands) and measures again when the host adds to the page.
- **A large claim graph is legible in the pane.** A provider drawing is never
  fitted below the scale at which its labels are 10 px tall (read from its
  node boxes); a graph larger than the pane scrolls inside it and opens with
  the claim at the pane's right edge, what it rests on beside it.

## [0.5.27] - 2026-12-12

### Added

- **Stacked boxes open in place.** When the evidence provider draws sibling
  files as one box ("data/raw/*.csv (12)", `rendering.stacks` in contract
  1.4.0), the box carries a "+12" mark. Clicking or tapping it, or Enter /
  Space when it has focus, lists its files over the box: one node per file
  with its path and a short hash, each opening the same details as any other
  node. Clicking again (or Esc) closes it. The graph's right-click menu adds
  "Expand all stacks" and "Collapse all". Open stacks stay open while the
  reader is open, also when the claim is shown again. All of it happens in
  the page, with no request to the server; graphs without stacks are
  unchanged. `claim_drawing()` passes the stacks on (`stacks`, and per member
  `stack`, `text` and `hash`).

### Fixed

- **A host's dock no longer covers the paper.** The reader ends above what
  the host page fixes over the bottom of the window (a dock, a chat button),
  measured again once the host has mounted it, and the PDF refits when the
  height a page may take changes, so a whole page stays in view; a small gap
  shows where the page ends.
- **A claim's title is its value.** The selected claim reads as its value and
  where it appears ("51/51 — abstract.tex, line 10"); what the claim is
  follows on at most two lines, without the leading `[...]` tags a
  registration may carry (also in the claim list); the full text is in
  Details.
- **A tall graph stays legible.** A graph is never fitted below 3/4 of its
  drawn size; one too tall for its capped pane scrolls inside it instead of
  shrinking to an unreadable column.

## [0.5.26] - 2026-12-12

### Changed

- **A whole page at once.** On a desktop the PDF opens at the zoom where one
  complete page is in view (in the reader and in full screen) instead of the
  full width, which made a reader scroll inside every page; Ctrl + 0 returns
  there. A phone keeps the full width, which in portrait already shows a page.
- **No zoom or enlarge buttons.** Ctrl (or Cmd) + + / − / 0 zoom the pane that
  has focus (the PDF or a graph) without zooming the browser page; Ctrl +
  wheel and a pinch zoom too. Full screen is F or the PDF's right-click menu
  (a long press on a phone); F, Esc, that menu or Back leave it. A graph's
  zoom, fit and SVG / PNG download moved into its right-click menu, which
  lists the shortcuts.
- **A claim reads as a few sentences.** The selected claim, the paper page's
  evidence panel and the claim graph page show the value and where it
  appears, the verdict as one sentence ("✗ Not supported: Recorded source
  value differs"), the source file by name (full path on hover), where the
  evidence broke and the graph. Stated vs source, locators, provider codes,
  checks, provenance and the run and file list are in one collapsed
  "Details". No `|code|` fragments in prose; the graph page's producer footer
  and "pruned graph · drawn by" line are gone from view.
- **The graph fits its pane.** A claim graph opens no wider than its pane or
  its drawing and no taller than the pane's height limit; zoom starts there.

### Fixed

- **A size limit is said plainly.** A paper resource over its size limit is
  refused with a JSON 413 carrying `code: "too_large"`, `limit_bytes` and
  `size_bytes`. The reader shows one short line in the pane that asked, such
  as "This paper's evidence data is too large to show (limit 64 MB, this file
  80 MB)." (in Japanese when the page's language is Japanese), instead of
  "dag request failed: 413". A proxy's 502/503/504 without JSON reads as "The
  server is busy" with a Try again button.

## [0.5.25] - 2026-12-12

### Added

- **Enlarge the PDF.** A toolbar button beside the theme and download icons
  makes the reader fill the screen with the paper alone, on the page it was
  showing. Inside, zoom with the − / + / fit-width buttons, Ctrl + wheel (or a
  trackpad pinch) or a two-finger pinch on a phone. Claim marks stay
  clickable: a selected claim brings its evidence beside the paper (below it
  on a phone). Esc, the × button or the browser's Back button returns to the
  reader on the same page; the first Esc closes a shown claim.

### Fixed

- **A paper with many drawn claim graphs opens.** A provider that pre-draws
  its claim graphs writes a few hundred kB of SVG per claim, so a paper with
  81 claims had a 25 MB evidence report. That exceeded the 16 MiB default
  report limit, and `review.json`, `claim.json`, the graph pages and the
  selected claim's graph (`api/dag`) all answered 413. The default
  `SCITEX_LIVE_PAPER_MAX_REPORT_BYTES` is now 64 MiB, a worker parses an
  unchanged report once instead of on every request, and `review.json`
  leaves the drawings out (each claim's drawing is still served with that
  claim), so loading the reader no longer downloads every drawing.
- **The coverage scan skips more of what is not a result.** The confidence
  level of an interval (`95% CI`), superscripts (footnote markers and
  exponents), the affiliation block above the abstract, and a word-count
  line (`6 figures, 4 tables and 4,321 words`) are no longer reported.
- **The coverage scan reads the back matter.** The bibliography used to run
  to the last page, so the tables and figure legends after it were never
  scanned. It now ends at the next heading.

## [0.5.24] - 2026-12-12

### Added

- **Text the author marks as not a claim is not flagged.** Some numbers are
  not results and no rule can tell them apart from one: a level name, a
  postcode, a statistic quoted from the literature. scitex-writer's
  `\noclaim{...}` records where such text is printed as the anchors file's
  optional `noclaim` list of `{page, bbox}` regions (the writer also marks
  its own word-count line and author block). `read_pdf_sidecar()` returns
  them, `Bundle.pdf_noclaim` carries them, and `scan_coverage(...,
  noclaim=...)` skips any finding inside a region; the coverage endpoint
  passes them. `pdf_anchor_issues()` names a malformed region (#226).

## [0.5.23] - 2026-12-12

### Fixed

- **JPEG figures are shown.** A bundle carries the file a figure claim
  verifies, so a figure saved as JPEG is shipped as `figz/<figure_id>.jpg`
  (scitex-clew's `export-live-paper` does this). The figure port, the inline
  thumbnails and `validate` accepted only `.svg` and `.png`, so the reader
  said "Figure unavailable" and `validate` failed the bundle. They now accept
  `.jpg` and `.jpeg` too (SVG is still preferred, then PNG). A figure claim
  whose blob is in any other format still fails `validate`.

## [0.5.22] - 2026-12-12

### Added

- **The reader marks numbers, figures, tables and citations that no claim
  covers.** `scitex_live_paper.coverage.scan_coverage` reads the bundle's
  PDF and returns candidates with a dashed amber mark; `/api/claim-coverage`
  serves it for the authorized manuscript. The findings are layout
  candidates, kept apart from claims and verification (#214).

### Fixed

- **The coverage scan reports values, not the page's labels.** Line numbers,
  page numbers and running headers, the provenance legend and its credit
  line, linked cross-references, citations, URLs and DOIs, code, section,
  list and equation numbers, "Section 3.1" style cross-references, dates,
  version strings and identifiers such as E2-1 are no longer reported. A
  registered value is covered at every place the writer recorded it
  printed (the anchor reader keeps `occurrences`). On a 42-page manuscript
  the scan went from 963 items to 28 (#220).

### Changed

- The verification summary, the claim key and the theme control moved into
  the Claims panel and the toolbar; the toolbar controls are aligned and the
  Selected claim pane has no Close button (#215-#219).

## [0.5.21] - 2026-12-09

### Added

- A mounted Live Paper figure can open its project's working recipe via the
  host's Open with registry when the claim includes `recipe_path`.

### Fixed

- Live Paper uses the theme of the project the reader is viewing.

## [0.5.20] - 2026-12-07

### Fixed

- **`validate` flags a figure claim whose image is not in `figz/`.** Each
  claim with a `figure_id` needs `figz/<figure_id>.svg` or `.png` (a regular
  file, not a link), else the reader shows "Figure unavailable". A bundle
  that copies the manuscript's renamed media files instead of naming the
  blobs by `figure_id` now fails validation instead of shipping.
- **The `scitex-live-paper` command returns `validate`'s exit code.** The
  console entry dropped the issue count and exited 0, so a Makefile step
  running `validate` never failed.

## [0.5.19] - 2026-12-07

### Changed

- **Figure and table claims are marked by a bar on their left, not a
  frame.** The reader draws a status-coloured bar on the figure's left, at
  the anchors' `bar_x` (where scitex-writer 2.51.11 and later draws its own
  bar in the PDF, just left of the text column), else a little left of the
  figure. The figure stays the click area; selected or hovered, the bar
  thickens and the figure takes a light tint. The Key shows the bar, and a
  downloaded PDF with marks draws the bar too.

### Added

- `bar_x` (optional, within pdf-anchors v1): read from an anchor and passed
  on with the claim's anchor; a value that is not a finite number is dropped
  and reported by `pdf_anchor_issues`.

## [0.5.18] - 2026-12-07

### Added

- **Every page action with data behind it is a Web API operation** (CLI,
  Python, MCP and REST from one declaration):
  - `papers.download` (`POST /api/v1/live-paper/papers/download`,
    `format` = `pdf` | `tex` | `claims` | `bundle`): a short-lived
    `download_url` the host signs, with filename, content type, size and
    SHA-256. `bundle` is one zip of the bundle's files. Needs scitex-sdk
    0.5.12 (`scitex_sdk.host.download_link`).
  - `citations.list`: each citation's verification status.
  - `comments.list` (filter by `claim_id` or `page`), `comments.get`, and
    `comments.create` (scope `live-paper:comments:write`, project write
    access, `Idempotency-Key`, the host's storage check; the caller is the
    author).
  - `claims.get` carries `evidence`: the claim's entry of the review packet
    the evidence pane shows (state, reason, source value, trace graph,
    failing nodes), or `null` without an evidence report.
  - `claims.list` takes `type`; `papers.list` rows carry `legend` (the Key's
    wording) and `formats` (what `papers.download` can hand out).
- **Citations are their own kind of claim in the reader.** A bundle whose
  `claims.json` lists citation claims (claim registry schema 1.7,
  `citations`: one per cited entry, `claim_type: "citation"`) gets a
  "Citations (v/N)" tab beside the other kinds, listing each citation with its
  state (verified / suspect / failed). Opening one, from the tab or from a
  citation mark in the PDF, shows its source: the formatted reference, the DOI
  link, the reason, and the entry compared with the resolved record, field by
  field (title, first author, year), with where the entry lives and its hash.
  The claims API returns them as `citations` (`items`, `counts`, `summary`,
  `meanings`); only well-formed values pass (https links only).
- **The banner reads "N claims · K citations".** The four states and the kinds
  below it still count claims only; the Citations tab carries the citations'
  own verified/total. The reader never imports the registry: it reads
  `claims.json` through the versioned contract.

### Changed

- Comment validation and the comment sidecar live in
  `scitex_live_paper._comments`, shared by the viewer and the Web API. The
  sidecar is replaced atomically and never written through a link.
- `viewer.js`'s layout helpers (evidence drawer, manuscript format tabs, PDF
  theme, reader height, header picker) moved to `reader-layout.js`.


## [0.5.17] - 2026-12-07

### Added

- **Web API provider (`scitex.apis` → `live-paper`).** Three read-only
  operations a SciTeX host serves at `/api/v1/live-paper/` and as MCP tools:
  `papers.list` (the project's paper: manuscript, claim counts by status,
  stage, reproduction receipt), `claims.list` (filter by `status` or `q`,
  paginated) and `claims.get` (one claim traced to its data file, hash,
  session, producing script and PDF anchor). A host lists them on the Live
  Paper page and in its API docs from this declaration alone.
- `scitex_live_paper.project_bundle`: where a project keeps its bundle
  (`data/live_paper/bundle`, `.scitex/live_paper/bundle`, the root), stated
  once for every reader.

## [0.5.16] - 2026-12-07

### Added

- **Claim-type tabs show verified/total.** The tabs of the claims pane read
  "All (v/t)", "Sentences (v/t)", "Values (v/t)" and so on, where v counts the
  claims of that kind in the Key's verified state (the grouping the summary
  above them uses) and t all claims of that kind. Kinds with no claims are not
  offered. On a phone the row wraps so every tab stays in view.
- **The Key's attribution line shows the tool's mark.** When
  `legend.attribution` carries `icon` (an inline base64 SVG data URI), it is
  drawn at text height in the line's own colour (a CSS mask), so it reads in
  both themes. Any other icon value is dropped; nothing is fetched.

## [0.5.15] - 2026-12-07

### Added

- **The Key shows the bundle's attribution line.** When `claims.json` carries
  `legend.attribution` (`text`, `url`: what provided the marks, e.g.
  "Provenance marks provided by SciTeX Clew vX.Y.Z"), the reader's Key ends
  with it in small muted text, linked to that page (https only; any other
  address shows the text unlinked). Bundles without it show no line. The
  claims API passes it through as `legend.attribution`.

## [0.5.14] - 2026-12-07

### Changed

- The claim summary above the reader counts claims in the Key's four states,
  with the Key's colours: `Verified (n/total) · Suspect · Failed · Exception`,
  then one count per claim kind present (`Sentences`, `Values`, `Statistics`,
  `Tables`, `Figures`, from each claim's `claim_type`). It replaces the
  provider-state chips (`Supported by evidence`, `Not supported`,
  `Registered, not checkable`, `No evidence graph`) and the
  `n verified · n to inspect` line, which used words the Key does not. A
  claim's state is the group its registry resolved (claims.json
  `display_group`), else the registry's `display_groups` map, else the
  reader's own status map. The summary shows whenever the bundle has claims;
  the review packet link and the self-proof line stay beneath it.
- A claim the registry resolved to a different group than its raw status
  (a verified claim whose chain has a hand-declared step is an `exception`)
  is marked on the PDF in that group's colour, as the Key and the summary say.

### Added

- The claims API's `legend.statuses[]` carries `meaning` (the plain line
  without the state name) when claims.json has one; the summary shows it on
  hover. Optional; older bundles give `null`.

## [0.5.13] - 2026-12-07

### Added

Figure frames and citation verdicts have a written contract, so a writer can
supply them without viewer changes:

- The PDF anchors sidecar may carry `figures` (keyed by figure id: figrecipe's
  recipe id for a figrecipe figure) and `anchors[<id>].kind` (`claim` or
  `figure`). A writer puts each figure's box in `anchors` under the figure id,
  so a figure claim registered under that id is framed. JSON Schema:
  `scitex_live_paper/evidence/pdf-anchors.schema.json`.
- `citation-verification.json` may carry a top-level `checker`
  (`name`, `version`, `state: checked|unchecked`, `offline`, `reason`) and a
  per-verdict `match` (`doi`, `identifier`, `metadata`, `unresolved`,
  `not_found`, `placeholder`, `not_in_bib`, `unchecked`). A build that could
  not check its citations writes `state: unchecked` with every verdict
  `unknown`, instead of no file. JSON Schema:
  `scitex_live_paper/evidence/citation-verification.schema.json`.
- `scitex-live-paper validate` reports a PDF anchors sidecar or
  `citation-verification.json` that a reader would ignore (bound to another
  PDF, malformed, states outside the contract, a figure without an anchor).
  Absent sidecars are not issues.

All fields are optional additions within v1; existing bundles and readers are
unaffected.

## [0.5.12] - 2026-12-07

### Fixed

Scrolling the reader is smooth, and claims are visible on the PDF:

- A fast scroll no longer shows empty page boxes. Every page gets a soft
  preview raster, drawn once in the pauses between scrolls (nearest pages
  first) and kept; a zoom only stretches it. Sharp pages are drawn once the
  reader settles (300 ms without a scroll), for the pages within one viewport,
  and kept until they are 1.5 viewports away; releases also wait for the
  reader to settle. Nothing renders during a scroll (`js/pdf-pages.js`).
  Measured on a 16-page paper (390x844 phone, 4x CPU throttle): visible empty
  page frames during a scroll 125 -> 0; the full before/after table is in
  #178.
- The first page arrives sooner: the PDF, the PDF.js worker, both modules and
  the boot RPCs now load side by side instead of one round trip after another.
- Claim marks were nearly invisible: a 30 % grey tint blended with `multiply`,
  which goes black on the dark (inverted) page. Marks are now a tint plus a
  solid underline (figures: a frame) coloured by status, with brighter
  colours on the dark page, a larger touch target on phones, the status in
  each mark's accessible name, and a "Key" in the toolbar
  (`css/claim-marks.css`).
- Best with scitex-sdk >= 0.5.8, whose page renderer builds the text layer
  off the live document (older SDKs still work).

## [0.5.11] - 2026-12-07

### Fixed

The reader was too slow to scroll on a real 16-page paper:

- The Django reader rendered every page (twice: at 150 %, then again at fit
  width) and re-rendered all of them on each refit, emptying the page list
  while it did, so the reader was thrown back to page 1. Pages now sit in
  slots sized from their viewports (`js/pdf-pages.js`): the SDK renderer is
  handed one page at a time, only while it is within half a viewport of the
  visible area, nearest first and once a fling has come to rest; pages that
  scroll away are released; a refit resizes the slots in place and corrects the
  scroll before the render is awaited, so a jump made meanwhile stands. The
  first page opens at fit width (it opened at 150 %, cut off on the right).
- The page rail reaches any page at once (it waited for that page to render).
- On a phone the page rail starts minimized and the claim sheet sits below
  the paper (2/5 of the height) instead of covering ~70 % of it.
- The bundle graph in the claim pane drew boxes without names: mermaid 10
  needs `flowchart.htmlLabels: false` for SVG text labels. The 3 MB mermaid
  bundle is now fetched when a graph is first drawn, not on every load.
- The static viewer paints only the pages near the viewport, at device-pixel
  size (up to 2x), and fits a phone's width.
- The PDF URL carried a timestamp, so every visit downloaded the PDF again.
  The URL is now stable and `api/pdf` sends a content-hash `ETag` with
  `Cache-Control: private, no-cache`; a revalidation is a `304`.
- A shared claim link (`&claim=`) on a page that is not rendered yet still
  selects the claim and jumps to it.

## [0.5.10] - 2026-12-07

### Fixed

Found by building the live paper of a real scitex-writer + scitex-clew
project:

- Claims of writer-built papers had no PDF overlays: the loader now reads
  scitex-writer's `manuscript.pdf-anchors.json`. One shared reader
  (`scitex_live_paper._pdf_anchors`) now serves `bundle.load()`, the static
  viewer and the Django handlers (it replaces the Django-only reader). It
  accepts `<manuscript>.pdf-anchors.json` first, then `pdf-anchors.json`, and
  uses the first that passes its checks: not a symlink, a regular file of at
  most 1 MiB, `pdf_sha256` matching the PDF, and each box with a page >= 1 and
  finite `x0 < x1`, `y0 < y1`. A sidecar anchor replaces an inline
  `claim.anchor` for the same claim (it is tied to the exact PDF bytes);
  claims it does not cover keep their inline anchor.
- The Django claims API now sends `label`. A claim with no metadata and no
  value is labelled with its `claim_id`, so the sidebar and detail pane show
  the claim id where they used to fall back to `file_path`.
- `claims.json` from `scitex_clew.export_claims_json` carries `schema_version`,
  not `schema`; the loader now reads it.
- Writer claims listed as bare numbers (`7`): `Claim.label` reads the claim's
  `metadata.context` / `value.display` / `value.unit` ("Submissions to GPU
  resource types: 7"); sidebar, detail pane and overlay titles use it.
- The claims page labelled `source_file` (a data file) as "Producing script".
  It is now "Source file", and the producing script comes from
  `provenance.yaml` (`Bundle.producing_script`), also in the Django detail pane.

## [0.5.9] - 2026-12-06

### Added
- A host can say what the reader should do next when it has no paper to
  show. `BundleNotFound(message, title=..., action_label=..., action_url=...)`:
  the viewer's empty state shows the title, the message and one primary
  button. The action URL must be a same-origin path; anything else is dropped.

### Changed
- The default empty state no longer tells a reader to append
  `?working_dir=/absolute/path` to the URL; it says "No paper yet" and asks
  them to open a paper from their project.
- A paper with no claims says the one step to get one: "No claims yet.
  Register a claim to link a number to its data and code."

## [0.5.8] - 2026-12-03

### Added
- A figure claim opens its figure. The Selected claim pane shows the figure
  itself (the figure port's fragment, the same one its popup shows) with its
  provenance links; the image opens the popup.
- The HTML manuscript shows a scitex-writer document's figures. The writer
  keeps each caption in `contents/figures/caption_and_media/NN_<name>.tex`
  and never puts the float in the body; the reader now lays them out as the
  writer compiles them: thumbnail (from the bundle's `figz/`), "Figure N."
  and the caption, placed where the body puts `\scitexfig{NN}` or else in a
  Figures section after the text, numbered as LaTeX numbers them (placed
  figures first, then file-name order; panels `NNa_*` excluded). Caption
  files no claim is located in are listed through the rooted reader
  (`ResourceReader.names`, which follows no link).

### Fixed
- `\ref` to a figure or table reads "N" after a written "Figure"/"Table"
  (`Figure~\ref{fig:x}` reads "Figure 1", not "Figure Figure 1"), and a
  figure claim reads "Figure N — caption title" when `api/claims` numbers it
  (`figure.number`); its stated value reads as the figure's name, not
  `\ref{...}`.
- A figure port fragment's `mime` reflects the figure it embeds: left out,
  it is read from the fragment (inline SVG, or the `data:` image's type)
  instead of defaulting to `image/svg+xml` for every figure.
- A figure claim reads as its label and caption, not as the raw
  `\ref{fig:<name>}` it states. `api/claims` adds `figure: {label, caption}`
  for figure claims, reading the caption from the claim's own location (the
  figure's `\label` line) through the rooted reader; the claims list, claim
  pane, PDF overlay and evidence preview show "label — caption title", and the
  pane quotes the full caption.

## [0.5.7] - 2026-12-03

### Added
- A reader notice for a paper that has not passed peer review: a bundle whose
  `state.yaml` states `draft`, `preprint` or `in_review` shows "Work in
  progress · Not peer-reviewed" (or "Preprint · ...", "Under review · ...")
  above the manuscript, with the optional new `state.yaml` fields `version`
  and `built_at`. No notice without `state.yaml`, or from `accepted` on;
  `api/bundle-info` reports both fields (#162).
- The manifest declares `opens.projects_with` (a project holding
  `data/live_paper/bundle/claims.json` or `claims.json`), so a host's
  "Open with" menu offers Live Paper on exactly the projects it can show.

### Changed
- **Live Paper displays claim graphs; it no longer draws them.** Evidence
  report contract 1.4.0 adds the optional `graph.rendering` (an SVG drawing
  plus a box per node). The claim pane, the static claim-graph page and the
  static paper panel show it as an image with one accessible button per
  node, through one shared asset (`graph-figure.js`). A graph that arrives
  without a drawing is drawn by an installed `graph-render` adapter (new
  port; scitex-clew provides one) or, with none, listed as nodes.
  `graph_to_mermaid` and Mermaid for claim graphs are removed; Mermaid
  remains only for the bundle-wide `dag.mmd` navigator.
- `api/dag?claim_id=` returns `drawing` (or `null`) instead of `mermaid`;
  each reference gains `index`.

### Fixed
- The claim pane shows stated and source values as the manuscript states
  them (`5000`, not `{"value":5000}`), by the same rule as the server-side
  renderer.
- The claims list shows a short state name (`✓ Supported`) so the badge no
  longer wraps in a narrow pane; the full label and reason stay on hover.

## [0.5.6] - 2026-12-03

- The PDF reader line joins the release: Rich PDF 0.1.4 page and bookmark navigation, a
  docked evidence drawer, the PDF context menu (scoped notes, evidence), a Comments tab,
  shared claim links, claim type tabs and search, dark PDF reading, typed evidence graph
  nodes with zoom/pan and image export, PDF/HTML in one pane, native Stats evidence
  previews, citation verdict highlights, and split PDF downloads (#146).
- A claim's source and location link to the host's file page in a new tab when the host
  supplies `live_paper_evidence_links`; `api/claims` carries `links` for files inside the
  authorized root (#154).
- Figures the bundle ships in `figz/` appear as clickable thumbnails in the HTML manuscript
  and open with their provenance; `\ref{fig:...}` reads "Figure N"; figure provenance links
  go through the host link function, and a `figure_id` must be a plain file name (#155).
- The Selected claim pane shows the provider's assessment (state, reading-order position,
  Previous / Next / Next needing inspection, reason, stated vs source value, locator,
  provider verdict and checks, the minimal graph's runs and files); the claims list shows
  each claim's evidence state with needing inspection first; state counters in the banner;
  `#claim-<id>` deep links (#156).

## [0.5.5] - 2026-12-03

- PDF.js and Mermaid ship once (under `_django/static/live_paper/`) instead of twice; the static
  renderer and the evidence pages copy or serve that single copy (`scitex_live_paper._vendor`).
  Exported sites keep the same `assets/pdfjs/` and `assets/mermaid/` paths. The wheel shrinks by ~5 MB.
- Evidence report contract 1.3.0 (additive): `project_root` is deprecated and providers
  should omit it; optional `project_name` (a name, never a path) and `external` on
  `location` / `source`; paths, including those inside `details`, are project-relative,
  and paths outside the root stay absolute. 1.2.x reports are still accepted.
- Review packet 1.4.0 carries `project_name` and `location.external` / `source.external`;
  `project_root` is null when the report omits it.
- `render --evidence-root` now also roots the manuscript text, so a report without
  `project_root` still renders `paper.html` (`render_evidence_pages(text_root=...)`).
- Read an optional `self-proof.json` reproduction receipt from a bundle (`Bundle.self_proof`;
  review packet 1.3.0 `self_proof`) and show it as one line under the claim summary in the PDF
  reader and the evidence view; a FAIL verdict is shown as a warning with the first failure.
- Compare a stated value with its source value after normalising types and the stated
  precision (476 and "476" match); a supported claim never shows "differs".
- Show multi-value claims as the manuscript states them (51/51), never as a dict, in the
  paper text, the evidence panel, the graph page and the claims list.
- Render common inline LaTeX in the reader view (arrows, %, thin spaces, dashes, emphasis,
  bold, refs as links; environments, labels and bookmarks hidden); the source toggle still
  shows the original text.
- Draw a wide minimal evidence graph left-to-right in the evidence panel instead of a thin strip.

## [0.5.4] - 2026-11-22

- Show revision-bound PDF highlights, claim graphs, and local previews of recorded files.
- Expose per-claim HTTP evidence and deterministic Python previews for archives and IDX windows.
- Provide a raw PDF download and a review summary linked to the versioned review packet.

## [0.5.3] - 2026-11-20

- Use the released Rich PDF provider for the native synchronized claims feed. Preserve Writer’s existing frontend exports.
- Include the shared paper workflow architecture and hosted documentation updates.

## [0.5.2] - 2026-11-20

### Added

- Serve `paper.html`, per-claim `graph.html`, `review.json`, `review.txt` and
  their installed assets through the same authorized Django mount as the viewer.
  Hosts may bind a neutral evidence snapshot and an authorized resource root;
  standalone bundles may supply `evidence-report.json`. Every link retains host
  selectors. Reads refuse traversal, symlinks, non-regular and oversized files;
  report metadata never selects a filesystem root. Viewer shells link to the
  manuscript when a report is present. These GETs never rerun a provider.

### Fixed

- Require SDK 0.3.25 for the corrected explicit standalone project picker and
  registered host API identity behavior.
- Include the renderer templates/assets, Django templates/plugin manifest,
  vendored Mermaid and PDF.js resources in both sdist and wheel. Source-tree
  availability no longer conceals missing resources in installed packages.
  CI builds real archives and compares every owned non-Python resource byte.
- Pin release promotion to the already qualified immutable workflow revision
  that uses ordinary expected-head merges and retains its CI gate.
- Enable HTML escaping for the actual `.html.j2` renderer templates, including
  report metadata. Draw standalone graphs with Mermaid's strict security mode;
  mounted pages use private responses and a restrictive content security policy.

## [0.5.1] - 2026-11-20

### Fixed

- Display a registered manuscript claim's stated value in place of its
  `\vclaim{...}` macro, with the highlight confined to that value. Single-value
  wrappers display as numbers in both the manuscript and its evidence panel.
  Unsupported claims retain their stated value and verdict; unregistered text
  remains unassessed.

### Added

- **Review-packet JSON Schema.** `evidence/review-packet.schema.json`
  (`$id` `https://scitex.ai/schemas/scitex-live-paper/review-packet/1.2.0`,
  draft 2020-12, self-contained) publishes the `scitex-live-paper.review-packet`
  contract that was defined only in code. Shipped in the wheel next to
  `evidence-report.schema.json`; tests validate real reference-provider
  packets (built, rendered `review.json`, no embedded graphs) against it.
  `jsonschema` joins the `test` extra.

## [0.5.0]

### Added

- **Navigate the paper through its claims (`paper.html`).** Selecting a
  registered claim's mark (click, tap, or Enter) opens an in-page
  **evidence panel** instead of leaving the paper: state and reason, stated
  vs source value, source and locator, provider verdict, where the evidence
  broke, and the claim's **minimal evidence graph drawn inline** (the graph
  page's own mermaid source, top-down; failing nodes keep the dash-dot
  outline and `⚠ KIND` line). Selecting a graph node (click, Enter, Space,
  or the node list beside it) shows its file, hash, run, and failure mark.
  The panel steps to the previous/next claim (reading order) or the next
  claim needing inspection (inspection order), opens the source node's
  details, and links to the full graph page.
- **Claims navigator** on `paper.html`, needs inspection first: scrolls to
  the claim, highlights it (black outline, not a hue), and opens its panel.
- **Deep links and history**: `paper.html#claim-<id>` opens that claim's
  panel on load; every claim opened is a history entry, so back/forward
  step through them. The graph pages' "Show in paper" link uses it.
- Accessibility: a non-modal `role="dialog"` panel, focus moves into it and
  returns to the claim on Esc/close, keyboard-operable graph nodes plus an
  equivalent node list, state never by colour alone, 44px touch targets,
  bottom-sheet layout on narrow screens, reduced-motion respected.
- Static-site friendly: classic scripts (`assets/paper-panel.js`,
  `assets/paper.js`, `assets/paper.css`) and the claims data embedded in the
  page, so it works from `file://`; without JavaScript every mark still
  links to its graph page and every navigator entry to its mark.
- **Evidence contract 1.2.0**: optional `source.value`, the value the
  provider read at the locator (backwards compatible: 1.0/1.1 reports stay
  valid). Review packet 1.2.0 adds `source.value` + `source.value_reported`;
  the panel and graph page show stated vs source value and say in words when
  they differ; `review.txt` prints both.
- CI: a `browser (chromium, py3.12)` leg runs the Playwright navigation tests
  with `LP_REQUIRE_BROWSER=1` (a missing browser fails instead of skipping)
  and uploads screenshots. Locally the tests skip cleanly without Playwright
  or Chromium; `LP_SCREENSHOT_DIR` saves screenshots.

### Changed

- The `render` / `export-review` CLI is unchanged (no new options);
  `paper.html` gains the panel and navigator automatically when evidence is
  given. The embedded data comes from
  `scitex_live_paper._renderer.paper.claims_data` (internal module).

## [0.4.0]

### Added

- **Evidence contract 1.1.0: where the evidence broke.** A provider may
  mark graph nodes with an optional `failure: {kind, detail}`
  (`changed` / `missing` / `mismatched`, any other token shown verbatim).
  Backwards compatible: every 1.0.0 report is a valid 1.1.0 report. The
  claim graph page draws failing nodes with a dash-dot vermillion outline
  and a `⚠ KIND` label (never colour alone), lists them above the graph,
  and the node overlay says "Evidence broke here". The review packet
  (now 1.1.0) adds `failing_nodes` per claim; `review.txt` prints
  `evidence broke at:` lines and tags failing nodes in edge lists.

### Changed

- Docs (`dev-quickstart.md` bundle-ownership table,
  `dev/ports-events-contract.md`, `dev/api-consistency.md`,
  `demo/README.md`) name the bundle producer neutrally instead of a
  specific provider package.

## [0.3.0]

### Added

- **Evidence-provider contract** (`scitex_live_paper.evidence`,
  `docs/evidence-provider-contract.md`). An evidence report
  (`scitex-live-paper.evidence-report` v1.0.0, JSON Schema shipped as
  `evidence/evidence-report.schema.json`) gives each **registered** claim one
  of four neutral states: supported, not supported, registered but not
  checkable, or no evidence graph. Each claim also gets a plain-language
  reason, its source and locator, and its minimal evidence graph
  (nodes/edges). Providers connect through the existing ports seam
  (`scitex.livepaper.renderers` entry point, new port `evidence`,
  `EvidencePort`) or through a report file. Text that is not a registered
  claim is never marked.
- Reviewer view: `paper.html` marks each registered claim in the manuscript
  with a colour-blind-safe highlight. States also differ by underline style
  and symbol. Hovering a mark shows its reason, and clicking opens the
  claim's minimal-graph page (`claim-graph-*.html`). `claims.html` now opens
  with a **Needs inspection** list (not supported, then not checkable, then
  no evidence graph), followed by the supported claims.
- Machine adapter: `review.json` / `review.txt` in the site, the
  `export-review` CLI command, and the MCP tools `live_paper_evidence_review`
  and `live_paper_evidence_claim`. All serve the same review packet
  (`scitex-live-paper.review-packet` v1.0.0), and the human pages are rendered
  from it, so the two cannot disagree.
- `render --evidence-report / --evidence-provider / --evidence-root`.

### Changed

- live-paper is provider-neutral. It no longer imports any evidence provider
  and has no extra for one. The Django re-verify endpoints
  (`api/claim/verify`, `api/claims/verify`) now ask the configured evidence
  provider (`SCITEX_LIVE_PAPER_EVIDENCE_PROVIDER`,
  `SCITEX_LIVE_PAPER_EVIDENCE_ROOT`) and return its evidence state as
  `status`. With no provider installed they degrade to `unassessed`
  (fallback).

### Removed

- The provider-specific optional extra.

## [0.2.21]

### Fixed

- Declare the canonical SDK base dependency for static AppHeader assets instead
  of installing the retired `scitex-ui` distribution. Django remains optional;
  the server extra uses the same qualified SDK>=0.3.22 runtime minimum.
- Synchronize the Python, frontend package and Django manifest release versions.
  The frontend rich-PDF protocol and existing SDK>=0.3.17 peer contract are unchanged.

## [0.2.20]

### Added

- Public rich-PDF document, overlay, comment, mutation, policy and event ports,
  with typed frontend exports and a wheel-contained package discovery helper.
- Native viewer adapter using the SDK renderer for raster, selectable text and
  links. Consumers supply their own authorized application adapters.
- Reproducible frontend builds from the installed SDK package; server and
  frontend integrations require SDK>=0.3.17.

### Fixed

- Enforce CSRF for native comment creation using the page DOM token, including
  HttpOnly-cookie and session-backed CSRF configurations.
- Return explicit missing-bundle404 responses and a clear native empty state;
  malformed existing bundle content remains an error.
- Keep full/embed authorized request-local project views consistent without
  treating a raw query alias as header selection or remembering read navigation.

- Remove the leaf header-border override and use automatic shared asset versions for the header and viewer stylesheet.

- Pin the shared AppHeader script URL to the picker-adoption asset revision so
  an ordinary reload fetches the corrected header startup behavior.

## [0.2.19] - 2026-11-01

### Added

- Bundle source-backed renderer, host-mount, evidence-port and environment skills in the wheel and expose them through the existing MCP skill tools.
- Verify installed skill discovery and retrieval, with the canonical skill audit and real demo render commands.

## [0.2.18] - 2026-11-01

### Fixed

- Preserve explicit project and working-directory selectors on same-origin viewer RPC, PDF, comments, port and archive requests, keeping a bundle link independent of another tab's project selection.

## [0.2.17] - 2026-11-01

### Fixed

- Place the Django project picker in its own canonical SDK header slot instead of searching inside the viewer main.
- Limit header observation to the owning header and skip absent pickers, avoiding unrelated host DOM subscriptions.
- Keep MNIST generator help usable without optional plotting dependencies; align existing regression tests with source filenames and the shared test-quality audit.


## [0.2.16] - 2026-10-24

### Added

- Anchored-comments provider (`GET/POST /api/comments`, sidecar
  persist, overlay markers, badges, detail-pane section) and the
  consumer translator layer (`ports.translate_consumer_payload`).

### Fixed

- Overlay paints before text/annotation layers; MNIST figure axis
  follows the data.

## [0.2.15] - 2026-10-24

### Fixed

- Harness-proof the MNIST generator test: drop ambient `PYTHONPATH`
  for the generator subprocess (agent/harness venvs shadow PIL ABI).

## [0.2.14] - 2026-10-24

### Added

- Static export mounts the canonical SDK AppHeader (header-parity):
  `[data-stx-app-header]` + vendored SDK CSS/JS; new `--project-label`;
  custom header duplicates retired.
- `example-project-mnist` seed bundle: computed MNIST demo for the
  shared example project (writer / live-paper / agentic-journal).

## [0.2.13] - 2026-10-22

### Fixed

- Empty state hides the stale "Loading bundle info…" line (was stuck
  above the guidance); help-text quote closed.

## [0.2.12] - 2026-10-22

### Fixed

- Static M1 viewer: PDF.js URL is module-relative (`./pdfjs/…`, resolved
  against `assets/viewer.js`) — the bare `assets/…` specifier never
  resolved, so the vendored viewer stayed blank over http. Quickstart
  notes the file:// module-script restriction.

## [0.2.11] - 2026-10-22

### Fixed

- Re-verify failure reason surfaces as a hover tooltip on the status
  pill (was console-only), in both single and bulk paths (beta-5).

## [0.2.10] - 2026-10-22

### Added

- PDF anchor click opens the claim detail pane (beta-4): provenance
  + live DAG, the same pane sidebar rows open.

## [0.2.9] - 2026-10-22

### Added

- Claim-anchor overlays paint on the PDF (beta-2): `pickAnchor()` reads
  `claim.anchor` with `claim.extras.anchor` fallback; same for the
  `figure_id` port attrs. Accepted-fixture anchors moved to page 1
  (single-page placeholder PDF).
- Evidence popup bounded by the viewport with scroll + port SVGs
  constrained to the popup box (beta-3).

## [0.2.8] - 2026-10-22

### Added

- Anchored-comments provider (prompt-10 provider item): `GET/POST
  /api/comments` with `live-paper-comments.json` sidecar persist;
  overlay region markers, per-claim count badges, and a list + add
  form in the claim detail pane (`comments.js`).
- Consumer translator layer (`ports.translate_consumer_payload`):
  thin intake normalizing writer/journal-style payloads (comment
  bodies, port aliases, claim refs) into canonical comment / port
  actions. Pure function, pinned by contract tests.
- Static export mounts the canonical SDK AppHeader (operator
  header-parity rule): the four `.j2` pages render
  `[data-stx-app-header]` with the SDK CSS/JS vendored into
  `assets/` (mounts over `http(s)`; `file://` keeps a static
  fallback title line). New `--project-label` on `render` feeds the
  header's project slot. Custom `<header class="live-paper-header">`
  duplicates retired from templates + CSS. Pins in
  `tests/scitex_live_paper/_renderer/test_sdk_header_parity.py`.
- `example-project-mnist` seed bundle
  (`examples/example-project-mnist/`): computed MNIST demo —
  logistic-regression + kNN test accuracies with claim anchors over
  the accuracy figure, DAG, provenance — for the shared example
  project (writer / live-paper / agentic-journal). Regenerate with
  `examples/make_example_project_mnist.py`. Pins in
  `tests/examples/test_example_project_mnist.py`; quickstart
  documents the Hub `?working_dir=` serving path.
- Leaf API-consistency rules (`docs/dev/api-consistency.md`, R1–R7
  across Python/CLI/MCP/Skills/Web) with §6 MCP↔Python parity pins
  (`tests/scitex_live_paper/test__mcp_server.py`) and docs-sync pins
  (`tests/custom/test_goal_docs_sync.py`).
- Viewer boot chrome (beta-1): rendered bundle header (stage, journal,
  DOI, manuscript, claim count) replaces the raw JSON dump; diagnostics
  collapsed; stale loading label cleared.

### Fixed

- Overlay paints before the text/annotation layers in the PDF viewer:
  a slow figure-page text layer can no longer starve claim anchors
  and comment markers (found live on the MNIST figure page).
- MNIST accuracy figure: axis floor follows the data (was fixed 0.9
  with values below it) and value labels sit above the bars.
- Docs drift: README M3 shipped at `/apps/live-paper/`, `[server]`
  extra + `scitex.livepaper.renderers` group documented;
  quickstart/runbook/demo fixture paths moved to
  `tests/scitex_live_paper/fixtures/`; `_django/` skeleton landed.
- PS-140 cross-package gate: added `scitex_sdk.app`; PS-204 clean.

## [0.2.7] - 2026-10-20

### Added

- Project selector in the canonical AppHeader (stats pattern):
  server-rendered SDK picker (?project= deep link carries current),
  moved into the header slot at boot.

## [0.2.6] - 2026-10-20

### Fixed

- No accent separator under the global header (operator rule):
  neutralise the AppHeader bottom border on the leaf surface.

## [0.2.5] - 2026-10-20

### Fixed

- AppHeader spacing: include the SDK app-header.css so the title
  and version badge render with proper styling instead of jammed
  together (CCT follow-up).

## [0.2.4] - 2026-10-20

### Changed

- Viewer uses the canonical SDK AppHeader (stats pattern) instead of
  its own h1/subtitle block; the shell supplies the official SciTeX
  tab mark (CCT4925).

## [0.2.3] - 2026-10-20

### Changed

- Viewer uses the canonical SDK AppHeader (stats pattern) instead of
  its own h1/subtitle block; leaf AppConfig version shown as badge.

## [0.2.2] - 2026-10-20

### Fixed

- Friendly empty state when no paper is selected: the viewer page
  renders the shell (HTTP 200) with guidance (open from the file
  browser, or `?working_dir=`) instead of a bare-text 404. The API
  keeps the machine-readable 404; access-denied stays 403.

## [0.2.1] - 2026-10-20

### Fixed

- Hub plugin discovery: declare the `scitex.apps` entry point
  (`live-paper = scitex_live_paper._django.apps:LivePaperConfig`)
  so the Hub's generic mount finds the leaf (`mount_route` resolves
  `apps/live-paper/`, login-gated per manifest). Without it
  `loaded_plugin_configs()` never saw the package and the mount
  silently did nothing.

## [0.2.0] - 2026-10-20

Independent GUI app on scitex-sdk: the viewer runs inside the shared
SDK workspace shell and ships as a standalone package that also
provides the `/apps/live-paper/` Hub plugin mount.

### Added

- PDF base layer + event overlay (CCT 3000, binding): claim-anchor
  regions painted over PDF.js pages from anchor bboxes
  (`claim-overlays.js`, zoom-safe repaint); hover/click evidence
  popups over PDF regions via the port bus (`port-events.js`);
  print/export strips the overlay (`@media print`), archive keeps
  PDF + event-log sidecar for replay.
- Archive session persist: POST `api/event-log` validates the
  `scitex-live-paper.event-log/v1` sidecar and stores it verbatim
  as `live-paper-events.json` in the bundle directory; the viewer
  Archive button persists server-side with a client-download
  fallback, so the archive action always produces a sidecar.
- scitex-sdk shell migration: the Django surface runs on
  `scitex-sdk` (`ScitexAppConfig`, shared `standalone_shell`,
  `run_standalone` launcher); new `[server]` extra
  (`django` + `scitex-sdk[gui]>=0.3.7`); `serve`, settings, and
  guards hardened (DEBUG defaults false, ALLOWED_HOSTS switch,
  loud missing-dependency errors, no silent fallbacks).

### Changed

- Hub mount path finalized as `/apps/live-paper/` (manifest, URL
  docs, and mount notes updated from `/viewer-v2/`); host deep-link
  contract is resolver-based via `mount(resolver=...)` — no leaf
  URL-shape change.

## [0.1.1] - 2026-10-19

### Added

- Tile manifest `category` + `accent_color` per hub tile schema (#68).
- Serve-defaults wiring (contract §5): standalone `serve` injects the
  bundled figure-port default with no host code. New
  `LivePaperServeContextMiddleware` (standalone `settings.py` only —
  hub/hosts untouched) attaches the env-pinned `BundleContext` when a
  request has none; `handle_port` registers `FigzFigureAdapter`
  on demand and never overrides an explicit host adapter.

- `api/dag` endpoint + sidebar claim detail/DAG pane (slice C/D):
  the viewer sidebar now opens a per-claim detail pane (status,
  provenance, anchor) with the bundle DAG rendered from the new
  endpoint via the vendored mermaid bundle (offline-safe, MIT).
  Missing `dag.mmd` → JSON 404 and the pane says so.

- Ports/events injection lane (CCT 2998, binding): neutral core with
  external renderers. New `scitex_live_paper.ports` package
  (`protocols` figure/snippet/claim-graph, `Registry`,
  `EventBus`/`Event`, fragment envelopes with mandatory provenance,
  entry-point `discover`, bundled `FigzFigureAdapter` default);
  `api/port/<port>/<target>` dispatch with JSON-404 semantics;
  `port-events.js` DOM bus (`live-paper:*` custom events + popup
  renderer); contract doc at `docs/dev/ports-events-contract.md`.
  Hosts inject via resolver-built `BundleContext(renderers=...)`;
  the core never imports a renderer.

- Monday looks-only viewer mock (`docs/demo/monday-mock.html`): a
  single-file, zero-dependency static page for the Monday demo — styled
  paper sheet, three claim anchors in the clew palette with pure-CSS
  hover popups, inline-SVG provenance mini-graphs, and the claims
  sidebar, all hand-baked from `tests/fixtures/bundle-accepted/`.
  Looks-only, not product UI; the workspace tile stays Coming Soon.

- Support for clew's `unsourced` claim status (clew 0.8.1,
  `claims.json` schema 1.4 / unified 1.6). `unsourced` is accepted by
  `validate` as a resting claim status, and renders in the **amber
  `suspect` colour** — one amber "questionable" bucket rather than a
  row of its own.
  The fold is a **colour-layer alias**, not a status rewrite: the
  status string stays `unsourced` everywhere it is read or displayed,
  so the sidebar still tells you *which* of the two amber states a
  claim is in. This is deliberately unlike legacy `partial`, which
  **is** normalized to `suspect` at ingest — `partial` was a rename
  with no surviving concept, whereas `unsourced` is a distinct state.
  The live re-verify endpoint likewise passes `unsourced` through
  verbatim, so it cannot disagree with the rendered sidebar.
  Colours come from clew's **fine** per-claim `color` palette, not the
  coarse `display_color` / `display_group` fields — the coarse palette
  buckets `mismatch`+`missing` into "failed" and `registered` into
  "suspect", which would silently revert the v1.3 palette below.
  clew's per-claim `grounded` (bool | null) is absorbed by
  `Claim.extras`, so the schema bump needs no typed-field change.

### Fixed

- M2 re-verify handlers (`api/claim/verify` + `api/claims/verify`) now
  call clew's real `verify_claim(claim_id_or_location)` signature — a
  single positional arg — instead of the non-existent
  `verify_claim(claim_id=, against=, bundle_root=)` kwargs that 500'd
  against a real `scitex-clew` install. The response now reads the
  nested `result["claim"]["status"]` / `["verified_at"]` (clew's real
  shape) instead of absent top-level keys, and maps clew's flat
  `not_found` result to `ok: false`. `pinned_commit` is now metadata
  only (echoed as `verified_against`): clew is git-agnostic, so the
  host/deployment owns checking out the commit and pointing clew's DB
  via `SCITEX_CLEW_DB_PATH` before serving — these handlers never
  mutate the working tree.
- Claim-status colour palette (static `claims.css` + SPA `viewer.css`)
  aligned to clew's canonical claim vocabulary — palette v1.3
  (clew 0.7.0): `verified`→green, `suspect`→amber, `mismatch`→red,
  `missing`→its own dark red (`#a40e26`, distinct from mismatch),
  `registered`/`not_found`→grey. Previously the palettes keyed on
  statuses clew never emits (`stale`/`failed`/`contradicted` as claim
  statuses), so failed verifications rendered uncoloured. Legacy
  `partial` (pre-0.7.0 exports / older installed clews) is normalized
  to `suspect` at bundle ingest and in the re-verify envelope,
  mirroring clew's own read-time behaviour. The M4 `ReReviewBadge`
  vocabulary (`verified`/`concerns`/`contradicted`/`stale`) is
  separate and unchanged.

## [0.1.0] — 2026-06-13

The first formal release. Encompasses M1 (read-only static-site
renderer), M2 (live re-verify backend + SPA UI), M3 (Django mount
helper + multi-tenant `mount(resolver=...)`), M4 prep (`ReReviewBadge`
transport contract for `scitex-agentic-journal`), and the operator
CLI (`render` / `serve` / `info` / `validate`).

100% test coverage across every Python source file
(593 tests, no mocks per the ecosystem doctrine).

### Added — M1 (read-only static-site renderer, PRs #14-#22)

- Bundle loader (`scitex_live_paper.bundle.load(path) -> Bundle`)
  with lenient `Claim.extras` passthrough so a `scitex-clew` schema
  bump doesn't require a release here.
- Per-surface renderers under `scitex_live_paper._renderer`:
  index landing page, PDF.js viewer page, claims sidebar page,
  Mermaid DAG navigator. All assets vendored (no CDN).
- `scitex-live-paper render <bundle> --out <site>` CLI: emits a
  self-contained static site that opens from `file://`.
- M3-prep `_django/` app skeleton mirroring `scitex_writer._django`
  (SPA shell + `<path:endpoint>` `api_dispatch` + standalone
  bootstrap).
- Dispatcher loud-return contract: handlers must return a `Mapping`
  or `HttpResponse`; non-conformant returns surface a JSON 500
  with the handler name + actual type rather than a bare TypeError.

### Added — Reusable component design (PRs #23-#27)

- `BundleSource` (frozen) — three constructors
  (`from_directory`, `from_bundle`, `from_resolver`) so hosts that
  already have a bundle in memory or a DB-backed lookup don't have
  to write to disk.
- `BundleContext` (frozen) — per-render / per-request context
  the renderer reads (source + paper_state + api_base + options +
  re_review_badge).
- `PaperState` (frozen) — render-time lifecycle metadata. Five
  stages (`draft` / `preprint` / `in_review` / `accepted` /
  `published`). Drives header label + verification-badge visibility
  + re-verify enablement.
- `RendererOptions` (frozen) — display-time knobs (title,
  embed_mode, theme, extra).
- `state.yaml` bundle convention: optional file at the bundle root
  drives `Bundle.paper_state`. Absent → `PaperState(stage="preprint")`
  default. Loader coerces unquoted YAML timestamps back to ISO strings.
- `?embed=1` SPA shell variant: chrome-less iframe-friendly page
  for hub project view / writer preview / scholar mount.
- `scitex_live_paper.mount(resolver=...)` Django helper: builds URL
  patterns that inject a per-request `BundleContext` via the host's
  resolver callable. Single dispatcher works under both standalone
  (env-pinned) and hub-mounted (multi-tenant) deployments.

### Added — M2 live re-verify (PRs #31-#34)

- `POST /api/claim/verify` — per-claim re-verify endpoint. Calls
  `scitex_clew.verify_claim()` against `bundle.paper_state.pinned_commit`;
  degrades gracefully when `scitex-clew` is not installed
  (`fallback: true` per-result envelope).
- `POST /api/claims/verify` — bulk re-verify. Per-claim failures
  fold into the per-result envelope; one bad claim doesn't 500 the
  sweep. Clew probed once up-front and shared across the sweep.
- `GET /api/claims` — full claim list + `re_verify_enabled` flag
  for the SPA sidebar.
- SPA UI: claims sidebar with per-status colour palette mirroring
  scitex-clew's `VerificationStatus` (green / amber / red / grey)
  + per-claim Re-verify button gated on `re_verify_enabled` +
  sticky "Re-verify all" button.
- `viewer.js` module split: 5 focused vanilla ES modules
  (`viewer.js` orchestrator + `pdf-viewer.js` +
  `claims-sidebar.js` + `reverify-all.js` + `_utils.js`).
- `[clew]` optional dependency extra: `pip install scitex-live-paper[clew]`
  installs `scitex-clew` so the M2 path stops falling back.

### Added — Writer PDF viewer dogfood (PRs #28-#30)

- Vanilla ES-module port of `scitex_writer/_django/frontend/src/pdf-viewer.ts`
  into `scitex_live_paper/_django/static/live_paper/js/`. Same
  class surface (PDFViewer with `load` / `render` / `clear` /
  `setZoom` / `setFitWidth` / `renderPlaceholder` / `zoomPercent`),
  same vendored PDF.js bundle, same `?doc_type=` parameter. Writer
  can adopt this with zero API churn.
- Text layer + Annotation layer + native Ctrl-F find: closes the
  three features writer's pdf-viewer.ts explicitly deferred.
  Native browser Ctrl-F walks the text-layer spans automatically;
  PDF-internal links open in a new tab via
  `externalLinkTarget: 2`.
- `GET /api/pdf` — serves the bundle's manuscript PDF bytes via
  Django `FileResponse`. Adapts writer's `compile.py:handle_pdf`
  pattern.

### Added — M4 prep (PR #38)

- `ReReviewBadge` (frozen) — paper-level re-review verdict pushed
  in by `scitex-agentic-journal`. Four-status palette
  (`verified` / `concerns` / `contradicted` / `stale`). Distinct
  from M2 per-claim verification chips.
- `BundleContext.re_review_badge` optional field — hosts inject
  per request via `mount(resolver=...)`.
- `api/bundle-info` surfaces the badge as a top-level
  `re_review_badge` field; SPA `re-review-badge.js` module renders
  it above the claims sidebar with the same colour palette as the
  M2 chips. Absent → SPA hides the badge entirely.
- `docs/dev/m4-re-review-badge-contract.md` — contract document
  for the agentic-journal side.

### Added — Operator CLI (PRs #39-#40)

- `scitex-live-paper info <bundle>` — one-screen pre-flight summary
  (manuscript / schema / claim count + status palette / DAG present
  / full PaperState block). `--json` flag for machine-parseable
  output stable across runs.
- `scitex-live-paper validate <bundle>` — pre-flight audit.
  Checks for duplicate claim_ids, unknown statuses, non-hex
  source_hashes, accepted/published stages without `pinned_commit`.
  Exits 0 on clean, non-zero issue count otherwise (POSIX cap 125).

### Added — Documentation (PRs #18, #28, #35)

- `docs/dev-quickstart.md` — installable-from-scratch dev loop.
- `docs/research/writer-pdf-viewer-findings.md` — discovery doc on
  the writer PDF viewer architecture + scitex.ai deployment.
- `docs/dev/m2-reverify-runbook.md` — operator-facing trace for
  the M2 live re-verify path.
- `docs/dev/m4-re-review-badge-contract.md` — agentic-journal
  contract for the M4 paper-level re-review badge.

### Coverage — 100% (PRs #36-#37)

- Every Python source file in `src/scitex_live_paper/` at 100%
  coverage.
- Two `# pragma: no cover` lines with named justification.

### Schema ownership boundary (unchanged across the release)

This package is a **thin consumer**:

- `Claim` model + `VerificationStatus` + DAG: owned by
  [`scitex-clew`](https://github.com/scitex-ai/scitex-clew).
- Bundle layout / `\vclaim` macros / `figz`-`pltz` blobs: owned by
  [`scitex-writer`](https://github.com/scitex-ai/scitex-writer).
- Re-review verdicts: owned by `scitex-agentic-journal` (M4
  contract documented; not yet shipped on their side).
- Auth / hub mount: owned by
  [`scitex-hub`](https://github.com/scitex-ai/scitex-hub).

If a feature requires a new claim field, open the upstream issue
against `scitex-clew` — never invent fields here.

## [0.1.0-alpha] — 2026-06-12

Initial scaffold (README + minimum package skeleton + 5-milestone
roadmap). Detailed history of the scaffold lives in the git log;
this entry marks the pre-release that PR #1-#13 + the first round
of M1 work (PRs #14-#22) built on.
