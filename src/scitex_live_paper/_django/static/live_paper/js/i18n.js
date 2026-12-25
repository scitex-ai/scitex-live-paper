// The reader's words in the shell's language. The SDK shell (and the Hub page
// that stands in for it) sets <html lang> from Django's active language, so
// the reader follows the language the visitor chose there. English is the
// source; Japanese uses plain words. Vanilla ES module.
//
//   t("All claims")                    -> "すべての数値"  (ja)
//   t("{n} claims", { n: 14 })         -> "14件"          (ja)
//   localizeStatic(root)               -> every [data-lp-t] in the page
//
// Templates mark their fixed text with data-lp-t (the element's text), and
// data-lp-t-placeholder / data-lp-t-label / data-lp-t-title (that attribute).

const JA = {
  // Panes and tabs
  "Selected claim": "選んだ数値",
  "All claims": "すべての数値",
  "All claims ({n})": "すべての数値（{n}）",
  "Comments": "コメント",
  "Claim evidence": "数値の根拠",
  "Evidence": "根拠",
  "Paper version:": "記事の版：",
  "Select a highlight or a claim to see its evidence.": "色の付いた数値か一覧の行を選ぶと、その根拠が出ます。",
  "Search claims": "数値を検索",
  "Claim type": "数値の種類",
  "Claim key": "色の見方",
  "What the marks on the PDF mean": "PDF の色の意味",
  // The Key (four states) and kinds
  "Verified: matches its source": "確認済み：元資料と一致",
  "Suspect: not confirmed yet (registered, or no registered source)": "未確認：まだ確かめられていない",
  "Failed: mismatch with, or missing, its source": "不一致：元資料と違う、または元資料がない",
  "Exception: declared outside the auto-verification chain": "対象外：自動確認の外と宣言されたもの",
  "Value or sentence": "数値・文",
  "Sentence: its evidence was checked; what it concludes is up to the authors":
    "文：根拠を確認済み。文の解釈は著者によるもの",
  "Figure or table": "図・表",
  "Citation: its link in the text, and its reference entry": "引用：本文のリンクと文献一覧",
  "Verified": "確認済み",
  "Suspect": "未確認",
  // The present state (present.js)
  "Changed since the record": "記録のあとに変更",
  "Checking…": "確認中…",
  "As of the record": "記録のとおり",
  "Not checked": "確認できていません",
  "unchanged since the record": "記録と同じ", "changed since the record": "記録のあとに変更",
  "not confirmed": "未確認", "outside the check": "対象外", "being checked": "確認中", "a step: the record names no file for it": "処理の段階（ファイルの記録なし）", "as of the record": "記録のとおり",
  "When the paper was made: {verdict}": "論文を作ったとき：{verdict}",
  "For the authors: build the paper again with the present version, or add the files, and it can be checked.":
    "著者の方へ：いまの版で論文を作り直すか、ファイルを加えると、確認できます。",
  "Grey: as of the record, or not checked now": "灰色：記録のとおり、またはいまは確認していないもの",
  "Failed": "不一致",
  "Exception": "対象外",
  "All": "すべて",
  "Sentences": "文",
  "Values": "数値",
  "Statistics": "統計",
  "Tables": "表",
  "Figures": "図",
  "Citations": "引用",
  "Other": "その他",
  "Claims by status": "状態ごとの数",
  "Claims by kind": "種類ごとの数",
  "{n} claims": "{n}件",
  "{n} claim": "{n}件",
  "{n} citations": "引用 {n}件",
  "{n} citation": "引用 {n}件",
  "No claims match these filters.": "条件に合う数値はありません。",
  "No citations match these filters.": "条件に合う引用はありません。",
  "No citations.": "引用はありません。",
  "{shown} of {total} citations": "引用 {total}件中 {shown}件",
  // Registry statuses (the claim's own status when no provider assessed it)
  "status:verified": "確認済み",
  "status:frozen": "確認済み",
  "status:suspect": "未確認",
  "status:registered": "登録済み",
  "status:unsourced": "元資料が未登録",
  "status:stale": "古い確認",
  "status:mismatch": "不一致",
  "status:missing": "元資料がない",
  "status:failed": "不一致",
  "status:exception": "対象外",
  "status:verifying": "確認中",
  "status:error": "エラー",
  // The provider's verification verdicts (verification.js)
  "Record match": "記録一致",
  "Source match": "元資料一致",
  "Re-run match": "再計算一致",
  "Clean-room match": "隔離環境一致",
  "Link not provable": "つながりを確認できません",
  "Does not match": "食い違いあり",
  "The result does not match{reason}": "食い違いあり{reason}",
  "The link cannot be proven{reason}; the result may still be right":
    "つながりを確認できません{reason}。結果が誤りとは限りません",
  // Source version (source-version.js)
  "History": "履歴",
  "Commit": "コミット",
  "This article was built from the sources at commit {short}": "この記事はコミット {short} の資料から作成",
  "This article was built from the {day} version of the project (commit {short}, {time}).":
    "この記事は {day} 版（コミット {short}、{time}）から作成。",
  "This article was built from the {day} version of the project (commit {short}, {time}) and later changes that are not committed.":
    "この記事は {day} 版（コミット {short}、{time}）と、その後の未コミットの変更から作成。",
  "This article was built from commit {short}.": "この記事はコミット {short} から作成。",
  "This article was built from commit {short} and later changes that are not committed.":
    "この記事はコミット {short} と、その後の未コミットの変更から作成。",
  "No number is connected to data yet.": "データにつながった数値は、まだありません。",
  // Re-check level (live-triggers.js)
  "Check by": "確認のしかた",
  "Comparing the records": "記録と照合する",
  "Comparing with the source": "元資料と照合する",
  "Running it again": "計算し直す",
  "Running it again in a clean environment": "隔離環境で計算し直す",
  "(coming soon)": "（近日提供）",
  // Evidence states (the provider's verdict per claim)
  "Supported": "根拠あり",
  "Not checkable": "確かめられない",
  "No graph": "経路の記録なし",
  "Declared by hand": "手で申告",
  // How far a passed check reaches (check-scope.js)
  "Checked up to this value. What the sentence concludes is up to the authors.":
    "確認したのは、この数値までです。文の解釈は著者によるものです。",
  "Checked up to this figure. What the text concludes from it is up to the authors.":
    "確認したのは、この図までです。図の解釈は著者によるものです。",
  "The evidence behind this sentence was checked. What it concludes is up to the authors.":
    "確認したのは、この文の根拠までです。文の解釈は著者によるものです。",
  // Banner, traces, re-verify
  "Calculation traces": "計算の記録",
  "{provider} calculation traces": "{provider} の計算の記録",
  "Re-verify": "再確認",
  "Verifying…": "確認中…",
  // Coverage check
  "Checking for unregistered claims…": "登録されていない数値を探しています…",
  "Coverage check": "登録もれの確認",
  "Partial coverage check": "登録もれの確認（一部）",
  "{scope} · No unregistered items found (numbers written as words are not checked)": "{scope}：もれは見つかりません（文字で書かれた数は対象外）",
  "{scope} · {n} unregistered items to review (dashed amber marks)":
    "{scope}：登録されていない箇所 {n}件（開くと点線の枠で表示）",
  "{scope} · {n} unregistered item to review (dashed amber marks)":
    "{scope}：登録されていない箇所 {n}件（開くと点線の枠で表示）",
  "Coverage check unavailable": "登録もれの確認はできませんでした",
  "Number": "数値",
  "Figure": "図",
  "Table": "表",
  "Citation": "引用",
  "Item": "項目",
  "Main": "本文",
  "Supplementary": "補足資料",
  "p. ": "p. ",
  "No claims yet. Register a claim to link a number to its data and code.":
    "まだ数値が登録されていません。数値を登録すると、その元データとコードにつながります。",
  "The author can do this in SciTeX Writer: select the whole number, right-click it, choose “Link to source” and the file it comes from. Then choose “Manuscript” beside “Compile”, and compile.":
    "著者は SciTeX Writer で登録できます。数値全体を選んで右クリックし、「Link to source」で元のファイルを選びます。次に「Compile」の隣で「Manuscript」を選び、コンパイルします。",
  // Claims registered once, but gone from the text (claims-in-text.js)
  "No claim is registered in this version of the text.": "この版の本文には、登録された数値がありません。",
  "{n} registered claim is not in this version of the text (not counted)":
    "登録済みの {n}件は、この版の本文にありません（件数に含めていません）",
  "{n} registered claims are not in this version of the text (not counted)":
    "登録済みの {n}件は、この版の本文にありません（件数に含めていません）",
  "It could not be checked whether {n} claim stands in this version of the text.":
    "{n}件は、この版の本文にあるかどうかを確かめられませんでした。",
  "It could not be checked whether {n} claims stand in this version of the text.":
    "{n}件は、この版の本文にあるかどうかを確かめられませんでした。",
  "Registered, but not in this version of the text": "登録済みですが、この版の本文にはありません",
  "{shown} of {total} claims": "{total}件中 {shown}件",
  // Toolbar, downloads
  "Loading manuscript…": "記事を読み込んでいます…",
  "Download PDF": "PDF をダウンロード",
  "Download the paper (PDF)": "記事を PDF でダウンロード",
  "HTML view (offline, one file)": "HTML 版（オフラインで開ける 1 ファイル）",
  "This reader with the PDF (and its supplement), as one HTML file that opens offline":
    "この画面と PDF（補足資料を含む）を、オフラインで開ける 1 つの HTML ファイルにしたもの",
  "HTML with claims (offline, one file)": "数値つき HTML（オフラインで開ける 1 ファイル）",
  "Evidence bundle (.zip)": "根拠一式（.zip）",
  "PDF with highlights": "色付きの PDF",
  "PDF with highlights and selected graph": "色付きの PDF（選んだ経路図つき）",
  // The selected claim's pane
  "Author interpretation": "著者の解釈",
  "Claim provenance": "数値の出どころ",
  "Loading figure…": "図を読み込んでいます…",
  "Go to bibliography entry": "文献一覧へ移動",
  "Open source": "元資料を開く",
  // What the server says when something cannot be shown (request-errors.js).
  "No evidence graph for this claim.": "この数値には根拠の経路がありません。",
  "This evidence node has no project file available for preview.": "この項目には、表示できるファイルがありません。",
  "This evidence file is outside the project.": "このファイルは、プロジェクトの外にあります。",
  "The run has no recorded script available for preview.": "この処理には、表示できるプログラムの記録がありません。",
  "The current file differs from the recorded evidence.": "今のファイルは、記録した時のものと違います。",
  "A comparable file hash was not recorded.": "比べるための指紋が記録されていません。",
  "Evidence node not found.": "この項目は見つかりませんでした。",
  "Registered claim not found.": "この数値は登録されていません。",
  "Registered claim not found": "この数値は登録されていません",
  "Rebuild the HTML for this manuscript PDF.": "この PDF に合う HTML を作り直してください。",
  "Paper resource not found": "ファイルが見つかりませんでした",
  "Paper resource is not accessible": "このファイルは開けません",
  "Paper resource storage is unavailable": "ファイルの置き場所に、今つながりません",
  "manuscript PDF not found": "論文の PDF が見つかりませんでした",
  "Open the source page": "元のページを見る",
  "Opens a page of the app {app} in a new tab. It is not part of this check.": "アプリ {app} のページを新しいタブで開きます。この確認の対象外です。",
  "Loading evidence graph…": "根拠の経路図を読み込んでいます…",
  "Loading evidence…": "根拠を読み込んでいます…",
  "Archive contents": "アーカイブの中身",
  "Matches recorded hash · excerpt": "記録した指紋と一致・抜粋",
  "Matches recorded hash": "記録した指紋と一致",
  "Text encoding: {name}": "文字コード：{name}",
  "Page": "ページ",
  "Enlarge page": "ページを拡大",
  "Fit page to width": "幅に合わせる",
  "This page is an image. The file is unchanged; compare the number yourself.":
    "このページは画像です。ファイルは記録時と同じです。数値は見比べてご確認ください。",
  "File preview unavailable.": "ファイルの中身を表示できません。",
  "Open current file": "今のファイルを開く",
  "Open file": "ファイルを開く",
  "Open containing folder": "入っているフォルダを開く",
  "First archive entries": "アーカイブの最初の項目",
  "Recorded hash": "記録した指紋",
  "Input files": "入力ファイル",
  "Output files": "出力ファイル",
  "Verification details": "確認の詳細",
  "Stated value": "記事の数値",
  "Source value": "元資料の数値",
  "not reported by the evidence provider": "提供元からの報告なし",
  "In the text": "本文の場所",
  "Provider verdict": "提供元の判定",
  "Stated vs source": "記事と元資料の比較",
  "Runs and files in the minimal graph": "経路に含まれる処理とファイル",
  // The selected claim's pane
  "Supported by evidence": "根拠あり",
  "Not supported": "根拠と一致しない",
  "Registered, not checkable": "登録済み・確認できない",
  "No evidence graph": "根拠の経路なし",
  "Declared by hand, not re-run": "手で申告・再実行なし",
  "Details": "詳細",
  "Printed in: {places}": "掲載場所：{places}",
  "Not marked in the PDFs": "PDF 上に印なし",
  "Main text": "本文",
  "{document}, page {n}": "{document} {n}ページ",
  "{document}, pages {n}": "{document} {n}ページ",
  "; ": "、",
  "Source: ": "元資料：",
  "← Previous claim": "← 前の数値",
  "Next claim →": "次の数値 →",
  "Next needing inspection": "次の要確認",
  "Evidence graph": "根拠の経路",
  "Bundle graph": "全体の経路",
  "Open full evidence graph": "経路を大きく表示",
  "Claim navigation": "数値の移動",
  "Source": "元資料",
  "Locator": "資料の中の場所",
  "none linked": "登録なし",
  "none": "なし",
  "not stated": "記載なし",
  "differs from the stated value": "記事の数値と違います",
  "Where the evidence broke": "根拠が途切れた場所",
  "Runs": "処理",
  "Checks": "確認した項目",
  "Evidence assessment": "根拠の判定",
  "Evidence graph nodes": "根拠の経路にある処理とファイル",
  "Not in the claim list": "一覧にない数値",
  "Claim {n} of {total} in reading order": "本文の順で {total}件中 {n}件目",
  "{n} of {total} needing inspection": "要確認 {total}件中 {n}件目",
  "{n} need inspection": "要確認 {n}件",
  // The evidence graph and its chain (evidence-chain.js)
  "Expand all stacks": "まとまりをすべて開く",
  "Collapse all": "すべて閉じる",
  "No drawing of this graph is available; its sources are listed below.": "経路の図はありません。元資料を下に並べます。",
  "Evidence chain": "根拠のつながり",
  "claim": "数値・文", "output": "出力", "run": "処理", "input": "入力", "inputs": "入力",
  "Claim": "数値", "Output": "出力", "Run": "処理", "Input": "入力",
  "verified": "確認済み", "failed": "不一致", "missing": "見つからない", "not checked": "未確認",
  "Mismatched": "不一致", "Missing": "見つからない", "Changed": "変わっています",
  "shown above": "上に表示",
  "{n} more": "ほか {n}件",
  // Pages pane
  "Pages & bookmarks": "ページとしおり",
  "Pages": "ページ",
  "Bookmarks": "しおり",
  // The page list (shared-words.js)
  "Page {n}": "{n} ページ",
  "PDF navigation": "ページとしおりの一覧",
  "Evidence graph viewport": "根拠の経路の図",
  "Ctrl + / − / 0 to zoom · right-click for more": "Ctrl と +・−・0 で拡大と縮小。右クリックでほかの操作",
  "Fit": "全体を表示", "Download SVG": "SVG をダウンロード", "Download PNG": "PNG をダウンロード",
  "Minimize PDF navigation": "ページ一覧をたたむ",
  "Expand PDF navigation": "ページ一覧を開く",
  "Loading pages…": "ページを読み込んでいます…",
  "Loading bookmarks…": "しおりを読み込んでいます…",
  "This PDF has no bookmarks.": "この PDF にしおりはありません。",
  "Pages unavailable.": "ページを表示できません。",
  "Bookmarks unavailable.": "しおりを表示できません。",
  "No PDF available.": "PDF がありません。",
  // The marks on the paper, and what a sentence rests on
  "Trace evidence for {claim} ({state})": "根拠を見る：{claim}（{state}）",
  "evidence verified": "根拠を確認済み",
  "suspect": "未確認", "exception": "対象外", "registered": "登録済み", "unknown": "不明",
  "verifying": "確認中", "error": "エラー",
  "Rests on {n} claims": "根拠の数値 {n}件",
  "Rests on {n} claim": "根拠の数値 {n}件",
  "fails: {names}": "不一致：{names}",
  "not marked in the paper: {names}": "本文に印のない根拠：{names}",
  "holds": "根拠あり", "fails": "不一致", "cannot be checked": "確かめられない", "has no evidence": "経路の記録なし", "declared by hand": "手で申告",
  "Inspect reference {key} ({state})": "文献 {key} を見る（{state}）",
  "Inspect citation {key} ({state})": "引用 {key} を見る（{state}）",
  "Copy full hash: {hash}": "指紋（ハッシュ）全体をコピー：{hash}",
  // The claims pane and the toolbar
  "Claims": "数値",
  "Claims pane": "数値の欄",
  "Claims pane width": "数値の欄の幅",
  "Show claims pane": "数値の欄を開く",
  "Hide claims pane": "数値の欄をたたむ",
  "Drag to resize the claims pane (double-click: default width)": "引いて数値の欄の幅を変える（ダブルクリックで元の幅）",
  "{name}: {verified} of {total} verified": "{name}：{total}件中 {verified}件を確認済み",
  "Provenance marks provided by {tool}": "来歴の印：{tool}",
  "Manuscript": "記事",
  "Manuscript information": "記事の情報",
  "Manuscript format": "記事の表示形式",
  "Manuscript in HTML": "HTML で表示した記事",
  "Document": "文書",
  "PDF theme": "PDF の配色",
  "More downloads": "ほかのダウンロード",
  "This reader with the PDF (and its supplement) and every claim, as one HTML file that opens offline":
    "この画面を、PDF（補足資料も）とすべての数値ごと、オフラインで開ける 1 つの HTML ファイルに",
  "The paper's evidence bundle, for verifiers: the PDFs and their sidecars, claims.json, the evidence report and the figures":
    "確かめる人のための根拠一式：PDF と付属ファイル、claims.json、根拠の記録、図",
  "calculating…": "計算中…",
  "Working out the size": "大きさを計算しています",
  "Preparing PDF…": "PDF を準備しています…",
  "Original PDF could not be downloaded.": "元の PDF をダウンロードできませんでした。",
  "PDF export failed.": "PDF を書き出せませんでした。",
  "Share": "共有",
  "Share link": "共有リンク",
  "Claim link copied.": "数値へのリンクをコピーしました。",
  "Paper link copied.": "記事へのリンクをコピーしました。",
  "Copy the selected link.": "選ばれたリンクをコピーしてください。",
  "This claim is unavailable in the current paper.": "この数値は、今の記事にはありません。",
  "AI reviews": "AIによるレビュー",
  "Open Repository": "リポジトリを開く",
  "Older version; latest is": "古い版です。最新：",
  "Full screen": "全画面",
  "Leave full screen": "全画面を終える",
  "Search in the PDF": "PDF の中を検索",
  "Previous match": "前へ", "Next match": "次へ", "Close search": "検索を閉じる",
  "No matches": "見つかりません",
  // The right-click menu
  "View claim evidence": "数値の根拠を見る",
  "Add note here": "ここにメモを付ける",
  "Comment on this page": "このページにコメント",
  "Exit full screen": "全画面を終える",
  "Open in new window": "新しいウィンドウで開く",
  "Zoom in": "拡大", "Zoom out": "縮小", "Fit page": "ページ全体", "Fit width": "幅に合わせる",
  "Download {name}": "{name}をダウンロード",
  "PDF page actions": "PDF のページの操作",
  "Copy text": "文字をコピー", "Hand tool": "つかんで動かす", "Select text": "文字を選ぶ",
  "PDF colours: match app": "PDF の配色：画面に合わせる",
  "PDF colours: light": "PDF の配色：明るい",
  "PDF colours: dark": "PDF の配色：暗い",
  "Copy link": "リンクをコピー",
  // Comments
  "Loading comments…": "コメントを読み込んでいます…",
  "No comments yet.": "コメントはまだありません。",
  "Comments are unavailable. Reopen the discussion to try again.": "コメントを表示できません。開き直してください。",
  "Attach to": "付ける場所",
  "Comment": "コメント",
  "Post comment": "コメントを送る",
  "Posting comment…": "送っています…",
  "Comment posted.": "コメントを送りました。",
  "Could not post your comment. Your draft is still here.": "送れませんでした。書いた文は残っています。",
  "PDF page {n}": "PDF {n} ページ",
  "Supplementary page {n}": "補足資料 {n} ページ",
  "note location": "メモの場所",
  "Quoted passage": "引用した文",
  // The selected claim, its figure and its citation
  "Claim detail": "数値の詳しい内容",
  "Provider checks": "提供元が確認した項目",
  "{file}, line {n}": "{file} {n}行目",
  "Status: {status}": "状態：{status}",
  "source: ": "元資料：", "script: ": "スクリプト：", "hash: ": "指紋（ハッシュ）：", "session: ": "実行：",
  "location: ": "本文の場所：", "figure: ": "図：",
  "external": "プロジェクト外",
  "No evidence graph: {reason}": "根拠の経路なし：{reason}",
  "Drawn by the evidence provider {name}": "{name} が描いた図",
  "Processing": "処理",
  "Open {name} with its provenance": "{name} と来歴を開く",
  "the figure": "図",
  "Figure unavailable: {reason}": "図を表示できません：{reason}",
  "the figure port did not answer": "図の提供元から応答がありません",
  "Close": "閉じる",
  "No provenance links.": "来歴のリンクはありません。",
  "Evidence unavailable.": "根拠を表示できません。",
  "Source recipe": "図の元の設定",
  "Open recipe in {app}": "{app} で図の設定を開く",
  "Source recipe unavailable.": "図の元の設定はありません。",
  "Citation evidence": "引用の根拠",
  "Provider status": "提供元の状態",
  "No retrieval graph is recorded for this citation.": "この引用には、調べた経路の記録がありません。",
  "Entry compared with the resolved record": "文献一覧と、調べた記録の比較",
  "Field": "項目", "In the bibliography": "文献一覧", "In the resolved record": "調べた記録",
  "Title": "題名", "First author": "第一著者", "Year": "年",
  "match": "一致", "differs": "違う", "not compared": "比べていません",
  "Looked up in {name}": "{name} で確認",
  "checked {when}": "確認日時 {when}",
  "Entry in {file}": "文献一覧 {file}",
  "cited in {file}": "引用した場所 {file}",
  // Without a paper, bulk re-check, reproduction receipt
  "No paper yet": "記事はまだありません",
  "Open a paper from your project to read it here.": "プロジェクトの記事を開くと、ここで読めます。",
  "Re-verify all": "すべて再確認",
  "self-proof FAILED on {date}: {first}": "再現の確認に失敗（{date}）：{first}",
  "self-proof: {ok}/{committed} claims re-derived from a fresh checkout on {date}":
    "再現の確認：新しく取り出した資料から {committed}件中 {ok}件を再計算（{date}）",
};

/** "ja" or "en": the nearest [lang] (the shell sets it on <html>). */
export function readerLanguage(node) {
  const doc = typeof document === "undefined" ? null : document; // Node (unit tests): English
  // Without a node, or with one that is not in the page yet (a row under
  // construction): the reader root, which carries the reader's language.
  const root = doc?.getElementById("live-paper-root");
  const lang = (node?.closest?.("[lang]") ?? root?.closest?.("[lang]"))?.getAttribute("lang") ||
    doc?.documentElement?.lang || (doc && globalThis.navigator?.language) || "en";
  return String(lang).toLowerCase().startsWith("ja") ? "ja" : "en";
}

/** *text* in the reader's language, with {name} placeholders filled from *vars*. */
export function t(text, vars = {}, node) {
  const source = readerLanguage(node) === "ja" ? (JA[text] ?? text) : text;
  return source.replace(/\{(\w+)\}/g, (match, name) => (name in vars ? String(vars[name]) : match));
}

/** Translate the fixed text the templates marked with data-lp-t*. */
export function localizeStatic(root = document) {
  // Each element by its own nearest [lang]: the reader root carries the
  // reader's language even inside a host page in another one.
  for (const node of root.querySelectorAll("[data-lp-t]")) {
    if (readerLanguage(node) !== "ja") continue;
    node.textContent = t(node.dataset.lpT || node.textContent.trim(), {}, node);
  }
  for (const [attribute, key] of [["placeholder", "lpTPlaceholder"], ["aria-label", "lpTLabel"], ["title", "lpTTitle"]]) {
    for (const node of root.querySelectorAll(`[data-lp-t-${attribute === "aria-label" ? "label" : attribute}]`)) {
      if (readerLanguage(node) !== "ja") continue;
      node.setAttribute(attribute, t(node.dataset[key] || node.getAttribute(attribute) || "", {}, node));
    }
  }
}
