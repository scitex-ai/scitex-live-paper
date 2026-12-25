"""What the present state of a number says, in English and in Japanese.

Worded once, here: the banner, the selected claim's pane, the graph page and
the review pages all show these sentences (:mod:`._present`).
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from pathlib import PurePosixPath
from typing import Any

__all__ = ["file_words", "newer_words", "present_words"]

_TABLES = {".csv", ".tsv", ".xlsx", ".xls", ".ods", ".parquet"}
_SHOWN = 3
#: The short content hash that tells apart files recorded outside the project:
#: ``<external>/endpoint.json [4f4314c2]``. It is for the record, not for a reader.
#: Only such a path carries one: brackets at the end of any other name belong to the name.
_TAG = re.compile(r" \[[0-9a-f]{8}\]$")
_EXTERNAL = "<external>/"

_WHAT = {
    "script": ("The script", "計算のプログラム"),
    "table": ("The source table", "元の表"),
    "cited": ("The result file", "結果のファイル"),
    "file": ("The source file", "元のファイル"),
}

_REASONS = {
    "missing": (
        "{files} cannot be found, so this was not checked.",
        "{files} が見つからないため、確認できていません。",
    ),
    "too_large": (
        "{files} is too large to be read here, so this was not checked.",
        "{files} が大きすぎてここでは読めないため、確認していません。",
    ),
    "unreadable": (
        "{files} cannot be read, so this was not checked.",
        "{files} を読めないため、確認できていません。",
    ),
    "external": (
        "{files} lies outside the project, so this was not checked.",
        "{files} がプロジェクトの外にあるため、確認していません。",
    ),
    "outside": (
        "{files} lies outside the project, so this was not checked.",
        "{files} がプロジェクトの外にあるため、確認していません。",
    ),
    "no_hash": (
        "The record does not hold the content of {files}, so this cannot be checked.",
        "{files} の中身が記録されていないため、確認できません。",
    ),
    "not_included": (
        "{files} is not included in this copy, so this was not checked.",
        "{files} がこの公開版に含まれないため、確認していません。",
    ),
    "no_report": (
        "This paper holds no record of the files behind this, so it cannot be checked.",
        "根拠のファイルの記録がこの論文にないため、確認できません。",
    ),
    "no_path": (
        "The record names no file behind this, so it cannot be checked.",
        "どのファイルから来たかの記録がないため、確認できません。",
    ),
    "outdated": (
        "The record of the files belongs to another version of this paper, so this was not checked.",
        "根拠のファイルの記録が、この論文と別の版のものなので、確認していません。",
    ),
}

#: What must be done again, by the kind of the claim.
_AGAIN = {
    "sentence": (
        "The numbers behind this sentence need to be calculated again.",
        "この文の根拠の数字は、もう一度計算が必要です。",
    ),
    "figure": (
        "This figure needs to be made again.",
        "この図は、もう一度作る必要があります。",
    ),
    "table": (
        "This table needs to be made again.",
        "この表は、もう一度作る必要があります。",
    ),
    "number": (
        "This number needs to be calculated again.",
        "この数字は、もう一度計算が必要です。",
    ),
}


def _role(file: Mapping[str, Any]) -> str:
    if file.get("role") == "script":
        return "script"
    if PurePosixPath(_shown_name(file.get("path"))).suffix.lower() in _TABLES:
        return "table"
    return "cited" if file.get("role") == "cited" else "file"


def _shown_name(path: Any) -> str:
    """The file name a reader is shown: without the folder and without the content tag."""
    text = str(path or "?")
    name = PurePosixPath(text).name
    return _TAG.sub("", name) if text.startswith(_EXTERNAL) else name


def file_words(
    files: Iterable[Mapping[str, Any]], *, named: bool = True
) -> tuple[str, str]:
    """``("The source table a.csv", "元の表 a.csv")`` for one or several files."""
    files = list(files)
    # Each shown name with the outside files that bear it. A file of the project and its
    # copy beside the paper bear one name too, and they are one file to a reader.
    names: dict[str, set[str]] = {}
    for file in files:
        path = str(file.get("path") or "?")
        outside = names.setdefault(_shown_name(path), set())
        if path.startswith(_EXTERNAL):
            outside.add(path)
    more = len(names) - _SHOWN
    first = [(name, len(paths)) for name, paths in names.items()][:_SHOWN]
    en = ", ".join(f"{name} ({n} files)" if n > 1 else name for name, n in first)
    ja = "、".join(f"{name} ({n} 件)" if n > 1 else name for name, n in first)
    if more > 0:
        en, ja = f"{en} and {more} more", f"{ja} ほか {more} 件"
    if named and len(names) == 1 and first[0][1] <= 1:
        what = _WHAT[_role(files[0])]
        return f"{what[0]} {en}", f"{what[1]} {ja}"
    return en, ja


def _kind(claim_type: Any) -> str:
    kind = str(claim_type or "").strip().lower()
    if kind in ("text", "sentence"):
        return "sentence"
    return kind if kind in ("figure", "table") else "number"


def newer_words(update: Mapping[str, Any]) -> dict[str, str]:
    """Said beside an unchanged number whose own copy of the source is no longer the project's file."""
    name = PurePosixPath(str(update.get("source") or "?")).name
    if update.get("state") == "missing":
        return {
            "en": f"This number is that of the data kept with the paper. The project no longer has {name}.",
            "ja": f"この数字は、論文に付けたデータのとおりです。プロジェクトの {name} は、もうありません。",
        }
    return {
        "en": f"This number is that of the data kept with the paper. The project's {name} has been updated since.",
        "ja": f"この数字は、論文に付けたデータのとおりです。プロジェクトの {name} は、その後更新されました。",
    }


def present_words(present: Mapping[str, Any], claim_type: Any = None) -> dict[str, str]:
    """``{"en", "ja"}``: the sentence for a claim's present state."""
    state, files = present["state"], present.get("files") or []
    if state == "changed":
        changed = [f for f in files if f["state"] == "changed"]
        many = len({PurePosixPath(str(f["path"])).name for f in changed}) > 1
        en, ja = file_words(changed)
        again = _AGAIN[_kind(claim_type)]
        if many:
            en, ja = f"{en} have", f"ファイル {ja}"
        else:
            en = f"{en} has"
        return {
            "en": f"{en} changed since the record. {again[0]}",
            "ja": f"{ja} が、記録のあとに変わっています。{again[1]}",
        }
    if state == "mismatch":
        return {
            "en": "The source now holds another value.",
            "ja": "元のファイルの値が、いまの記載と違います。",
        }
    if state == "rests_on_mismatch":
        return {
            "en": "It rests on a number that no longer agrees with its source.",
            "ja": "根拠の数字が、元のファイルの値と合わなくなっています。",
        }
    if state == "checking":
        return {
            "en": "Checking the files behind it…",
            "ja": "根拠のファイルを確認しています…",
        }
    if state == "as_recorded":
        day = present.get("as_of")
        en = f"As of the record of {day}." if day else "As of the record."
        ja = f"{day} の記録のとおりです。" if day else "記録したときの状態です。"
        held = present.get("held_in")
        if held:
            number = _kind(claim_type) == "number"
            said = ("holds this value", "この値") if number else ("agrees with this", "この記載")
            en += f" The result file {held} was read again now and {said[0]}; not every file behind it can be read here."
            ja += f"結果のファイル {held} をいま読み直し、{said[1]}と一致しました。その元のファイルには、ここで読めないものがあります。"
        kept = [f for f in files if f.get("reason") == "not_published"]
        if kept:
            names, names_ja = file_words(kept, named=False)
            several = len({f["path"] for f in kept}) > 1
            why = list(dict.fromkeys(f["why"] for f in kept if f.get("why")))[:_SHOWN]
            en += f" {names} {'are' if several else 'is'} not published"
            ja += f"{names_ja} は公開していない"
            en += "." if held else ", so it was not checked again now."
            ja += "ファイルです。" if held else "ため、いまは確認していません。"
            return {
                "en": f"{en} The author's reason: {' / '.join(why)}",
                "ja": f"{ja}著者の理由：{' / '.join(why)}",
            }
        if held:
            return {"en": en, "ja": ja}
        return {
            "en": en + " Files behind it cannot be read here, so it was not checked again now.",
            "ja": ja + "根拠のファイルをここでは読めないため、いまは確認していません。",
        }
    if state == "not_checked":
        reason = present.get("reason") or "no_path"
        spoken = [f for f in files if f.get("reason") == reason]
        en, ja = file_words(spoken, named=False)
        words = _REASONS[reason]
        said = words[0]
        if len({f["path"] for f in spoken}) > 1:
            said = said.replace("{files} is ", "{files} are ").replace("{files} lies ", "{files} lie ")
        return {"en": said.format(files=en), "ja": words[1].format(files=ja)}
    count, steps = present.get("file_count") or 0, present.get("step_count") or 0
    en = (
        f"The {count} files it rests on are unchanged since the record."
        if count != 1
        else "The file it rests on is unchanged since the record."
    )
    ja = f"根拠のファイル {count} 件は、記録のあと変わっていません。"
    if steps:  # there is nothing to read of it, and that is said
        en += (
            " One step names no program, so its program was not checked."
            if steps == 1
            else f" {steps} steps name no program, so their programs were not checked."
        )
        ja += f"手順 {steps} 件は、プログラムの記録がないため、確認していません。"
    return {"en": en, "ja": ja}
