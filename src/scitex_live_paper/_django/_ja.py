"""The reader page's server-rendered lines in plain Japanese.

The page follows the shell's language (Django's active language, which the
SDK shell and the Hub also put on ``<html lang>``). Most of the reader's words
are translated in the browser (``static/live_paper/js/i18n.js``); the lines
the server composes -- the paper's version and stage notice -- are worded
here, so they arrive in the visitor's language with the page.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

try:
    from django.utils.translation import get_language
except ImportError as exc:  # pragma: no cover - the [server] extra
    raise ImportError("scitex_live_paper._django needs Django") from exc

__all__ = ["is_japanese", "localize_page_context", "version_text"]

_PHRASES = (
    ("Work in progress (no version tag)", "作成中の版（版番号はまだありません）"),
    ("no version tag yet", "版番号はまだありません"),
    ("version unknown", "版は不明"),
    ("(uncommitted edits)", "（保存前の変更あり）"),
    ("(no version tag)", "（版番号なし）"),
    ("Work in progress", "作成中"),
    ("Stated by the author; not found in the project's tags.", "著者による版番号です。プロジェクトの版の一覧にはありません。"),
    ("Stated by the author.", "著者による版番号です。"),
    ("The project has changed since this version.", "この版の後に、プロジェクトに変更がありました。"),
    ("Not peer-reviewed", "査読前"),
    ("Preprint", "プレプリント"),
    ("Under review", "査読中"),
    ("Accepted", "受理済み"),
    ("Published", "公開済み"),
)
_CHANGES = re.compile(r"^(?P<tag>\S+) \+ (?P<n>\d+) changes? \(work in progress\)")
_AFTER = re.compile(r"(?P<n>\d+) changes? after (?P<tag>\S+)")
_EDITS_ON = re.compile(r"uncommitted edits on (?P<tag>\S+)")
_DRAFT = re.compile(r"^draft ")


def is_japanese() -> bool:
    """True when the request's active language is Japanese."""
    return str(get_language() or "").lower().startswith("ja")


def version_text(text: str) -> str:
    """A version / stage line ("v1.2.0 + 3 changes (work in progress) · 2026-12-16") in Japanese."""
    if not text:
        return text
    out = _CHANGES.sub(lambda m: f"{m['tag']} から {m['n']} 件の変更（作成中）", text)
    out = _AFTER.sub(lambda m: f"{m['tag']} の後に {m['n']} 件の変更", out)
    out = _EDITS_ON.sub(lambda m: f"{m['tag']} に保存前の変更あり", out)
    out = _DRAFT.sub("下書き ", out)
    for english, japanese in _PHRASES:
        out = out.replace(english, japanese)
    return out


def localize_page_context(page: Mapping[str, Any]) -> dict[str, Any]:
    """*page* (the viewer template's context) in the active language.

    Adds ``reader_lang`` (``"ja"`` / ``"en"``, put on ``#live-paper-root`` so
    the browser-side words follow it whatever the host page's ``<html lang>``)
    and ``shell_lang`` for the SDK's standalone shell; with Japanese active,
    the composed version / stage lines are worded in Japanese.
    """
    result = dict(page)
    language = "ja" if is_japanese() else "en"
    result.setdefault("reader_lang", language)
    result.setdefault("shell_lang", language)
    if language != "ja":
        return result
    # A name is shown as written: a phrase of ours inside it is not ours to translate.
    named = bool(result.get("paper_version_tag"))
    for key in ("paper_version_detail", *(() if named else ("stage_notice", "paper_version_label"))):
        value = result.get(key)
        if isinstance(value, str):
            result[key] = version_text(value)
    return result
