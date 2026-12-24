"""The words the served pages write around a paper, in the reader's language.

English is the source. The reader itself is worded in the browser
(``_django/static/live_paper/js/i18n.js``) and its version line in
``_django/_ja.py``; here are the words of the two pages a reader opens from it:
the HTML view of the text and the large evidence graph.
"""

from __future__ import annotations

from collections.abc import Callable

__all__ = ["translator"]

_JA = {
    # The HTML view of the text (paper.html.j2)
    "Show LaTeX source": "LaTeX の原文を表示",
    "Sections": "目次",
    "Abstract": "要旨",
    "Introduction": "序論",
    "Methods": "方法",
    "Results": "結果",
    "Discussion": "考察",
    ", ": "、",
    "Only the parts with a registered number are shown here. Not shown: {parts}.": (
        "登録された数値のある部分だけを表示しています。表示していない部分：{parts}。"
    ),
    "The PDF has the whole text.": "全文は PDF にあります。",
    "Manuscript sections": "記事の目次",
    "Figures": "図",
    "Show {name} and its provenance": "{name} と来歴を表示",
    "{name}: the figure image is not shipped with this paper.": (
        "{name}：図の画像はこの記事に含まれていません。"
    ),
    "Figure reference — view source for details.": (
        "図の参照です。詳しくは原文を表示してください。"
    ),
    # The large evidence graph (dag.html.j2)
    "Evidence graph of {name}": "{name} の根拠の経路",
    "Evidence state": "根拠の判定",
    "{file}, line {n}": "{file} {n}行目",
    "Source:": "元資料：",
    "Where the evidence broke:": "根拠が途切れた場所：",
    "All claims": "すべての数値",
    "Show in paper": "記事で見る",
    "Details": "詳細",
    "Claim": "数値",
    "Reason:": "理由：",
    "Source": "元資料",
    "locator": "資料の中の場所",
    "no locator": "場所の記載なし",
    "(none)": "（なし）",
    "provider verdict": "提供元の判定",
    "Stated value": "記事の数値",
    "source value": "元資料の数値",
    "not stated": "記載なし",
    "matches the stated value": "記事の数値と一致",
    "matches the stated value at its stated precision": "記事の桁で一致",
    "accepted by the evidence provider within its tolerance": (
        "提供元の許容範囲で一致"
    ),
    "differs from the stated value": "記事の数値と違う",
    "No drawing of this graph is available. Its nodes:": (
        "経路の図はありません。経路にあるもの："
    ),
    "No evidence graph for this claim": "この数値には根拠の経路がありません",
    "Close overlay": "閉じる",
    "Supported by evidence": "根拠あり",
    "Not supported": "根拠と一致しない",
    "Registered, not checkable": "登録済み・確認できない",
    "No evidence graph": "根拠の経路なし",
    "Declared by hand, not re-run": "手で申告・再実行なし",
    # The present state (evidence/_present_packet.py) and the record's day (_as_of.html.j2)
    "Changed since the record": "記録のあとに変更",
    "Changed": "変わっています",
    "Missing": "見つからない",
    "Mismatched": "不一致",
    "Not confirmed": "未確認",
    "Checking…": "確認中…",
    "As of the record": "記録のとおり",
    "Not checked": "確認できていません",
    "As of the record of {day}. The files were not read again for this page.": (
        "{day} の記録のとおりです。このページでは、根拠のファイルを読み直していません。"
    ),
    "As of the record. The files were not read again for this page.": (
        "記録したときの状態です。このページでは、根拠のファイルを読み直していません。"
    ),
}


def translator(language: str) -> Callable[..., str]:
    """``tr("{file}, line {n}", file=..., n=...)`` in *language* ("ja", else English)."""

    def tr(text: str, **values: object) -> str:
        worded = _JA.get(text, text) if language == "ja" else text
        return worded.format(**values) if values else worded

    return tr
