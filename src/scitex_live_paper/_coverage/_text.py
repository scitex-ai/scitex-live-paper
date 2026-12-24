"""What a number on a typeset page is, when it is not a value: the label patterns."""

from __future__ import annotations

import re

_NUMBER = re.compile(
    r"(?<![A-Za-z\d_])[-+−]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:\s*[%％])?(?![A-Za-z\d_])"
)
_REFERENCE = re.compile(
    r"\[\d+(?:\s*[,;–-]\s*\d+)*\]|\([A-Z][\w'’-]+(?:\s+et\s+al\.)?,?\s+(?:19|20)\d{2}[a-z]?\)"
)
# A caption starts with its label and number and then a separator; "Table 3
# lists ..." is a sentence that begins with a cross-reference, not a caption.
_CAPTION = re.compile(
    r"^\s*(?P<kind>Figure|Fig\.|Table|図|表)\s*S?\d+(?:\.\d+)*[a-z]?\s*(?:[.:|–—-]|\s*$)",
    re.IGNORECASE,
)
_REFERENCE_HEADING = re.compile(
    r"^\s*(?:\d+(?:\.\d+)*\.?\s*)?(?:references|bibliography|参考文献)\s*$",
    re.IGNORECASE,
)
_NUMBER_ONLY = re.compile(r"\s*\d{1,5}\s*")
# The headings that open the body; everything above the first one is front matter.
_BODY_HEADING = re.compile(
    r"^\s*(?:\d+(?:\.\d+)*\.?\s*)?(?:abstract|summary|introduction|background|"
    r"要旨|概要|はじめに|序論)\s*[.:：]?\s*$",
    re.IGNORECASE,
)
# "Abstract. We measured ...": the heading runs into the text.
_ABSTRACT_RUN_IN = re.compile(
    r"^\s*(?:abstract|summary|要旨|概要)\s*[.:：—–]", re.IGNORECASE
)
# A section number printed apart from its title: "3", "3.1", "A.2".
_SECTION_NUMBER_ONLY = re.compile(r"\s*(?:[A-Z]|\d+)(?:\.\d+)*\.?\s*")
# "1. Methods", "3.2 Results": a numbered section heading.
_SECTION_NUMBER = re.compile(r"^\s*\d+(?:\.\d+)*\.?\s+[A-Z]")
_AFFILIATION = re.compile(
    r"\b(?:Universit(?:y|é|ät|à|ad|eit)|Institut(?:e|o)?|Department|Dept\.|Faculty|"
    r"School|College|Hospital|Laborator(?:y|ies)|Cent(?:er|re)|Graduate)\b|大学|研究所|病院",
    re.IGNORECASE,
)
# "6 figures, 4 tables and 4,321 words": the manuscript counting its own parts.
_PART_COUNT = re.compile(
    r"(?<![\d.,])\d{1,3}(?:,\d{3})*\s+(?P<part>words?|figures?|tables?|pages?|"
    r"references?|characters?)\b",
    re.IGNORECASE,
)
# "95% CI", "90% credible interval": the interval's convention, not a result.
_CONFIDENCE = re.compile(
    r"(?<![\d.])\d{2}(?:\.\d+)?\s*[%％]\s*(?:CIs?|CrIs?|HDIs?|PIs?|confidence|"
    r"credible|prediction|uncertainty|highest|bootstrap\s+CIs?)\b"
)
_LABEL_WORDS = (
    r"Sections?|Secs?\.|§§?|Chapters?|Chap\.|Ch\.|Appendix|Appendices|"
    r"Figures?|Figs?\.|Tables?|Tabs?\.|Boxe?s?|Panels?|Equations?|Eqs?\.|"
    r"Algorithms?|Alg\.|Listings?|Lines?|Steps?|Notes?|Refs?\.|References?|"
    r"Supplementary\s+(?:Figures?|Tables?|Notes?|Sections?|Methods?)|"
    r"図|表|式|節"
)
_REF_ITEM = r"\(?[A-Z]?\d+(?:\.\d+)*[a-z]?\)?"
# "Section 3.1", "Sections 3.3 and 3.4", "Figs. 1-3", "Eq. (2)": labels, not values.
_CROSS_REF = re.compile(
    rf"(?<![A-Za-z])(?:{_LABEL_WORDS})\s*~?{_REF_ITEM}"
    rf"(?:\s*(?:,|and|or|&|–|—|-|to)\s*{_REF_ITEM})*"
)
# "(3)" or "(2.1a)": an equation tag or an inline list label.
_TAG = re.compile(r"\(\s*\d+(?:\.\d+)*[a-z]?\s*\)")
# Section and list numbers at the start of a line: "1. Introduction", "2) ...".
_LINE_LABEL = re.compile(r"^\s*\(?\d+(?:\.\d+)*[.)](?=\s)")
# A heading number set in bold without a trailing dot: "3.1 Recording".
_BOLD_LEAD = re.compile(r"^\s*\d+(?:\.\d+)*(?=\s)")
_MONTH = (
    r"Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|"
    r"Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?"
)
_DATE = re.compile(
    rf"(?<![A-Za-z])(?:{_MONTH})\.?\s+\d{{1,2}}(?:st|nd|rd|th)?,?\s+\d{{4}}"
    rf"|\b\d{{1,2}}(?:st|nd|rd|th)?\s+(?:{_MONTH})\.?,?\s+\d{{4}}"
    rf"|(?<![A-Za-z])(?:{_MONTH})\.?,?\s+\d{{4}}"
    r"|\b\d{4}-\d{1,2}(?:-\d{1,2})?\b|\b\d{4}年(?:\d{1,2}月(?:\d{1,2}日)?)?"
)
# A year in an author-year citation that is not a link: "(Smith 2020; Lee, 2021)".
_YEAR_CITATION = re.compile(
    r"\((?=[^()]*[A-Z][a-z])[^()]*?\b(?:19|20)\d{2}[a-z]?\b[^()]*\)"
    r"|et\s+al\.?,?\s+\(?(?:19|20)\d{2}[a-z]?\)?"
)
_URL_WORD = re.compile(
    r"://|^www\.|^doi:|^arxiv:|^https?|@\w|\b10\.\d{4,9}/|\.(?:com|org|net|io|ai|edu|gov)\b",
    re.IGNORECASE,
)
_VERSION_WORD = re.compile(r"^v\d+(?:\.\d+)*\S*$|^\d+(?:\.\d+){2,}\S*$", re.IGNORECASE)
_PATH_WORD = re.compile(r"[\\/][A-Za-z_]|[A-Za-z_][\\/]|_\w")
# The number is the tail of an identifier: "E2-1", "SHA-256", "level-1".
_IDENTIFIER_HEAD = re.compile(r"[A-Za-z][\w]*[-‐‑–]$")
_STRIP = "([{\"'“‘<"
_STRIP_END = ")]}\"'”’>.,;:!?"
_MONO_FONT = re.compile(
    r"mono|courier|typewriter|consol|menlo|(?:^|[+-])[a-z]*tt\d", re.IGNORECASE
)
_BOLD = 16
_MONOSPACED = 8


def _spans(pattern, text):
    return [(match.start(), match.end()) for match in pattern.finditer(text)]


def _word(text, start, end):
    left = start
    while left > 0 and not text[left - 1].isspace():
        left -= 1
    right = end
    while right < len(text) and not text[right].isspace():
        right += 1
    return text[left:right].lstrip(_STRIP).rstrip(_STRIP_END)


def _not_a_value(text, match, chars, labels):
    """Why the number at ``match`` is a label rather than a value, else ``None``."""
    start, end = match.span()
    if all(char["mono"] for char in chars[start:end]):
        return "code"
    if any(a <= start and end <= b for a, b in labels):
        return "label"
    if _IDENTIFIER_HEAD.search(text[:start]):
        return "identifier"
    word = _word(text, start, end)
    if _URL_WORD.search(word):
        return "url"
    if _VERSION_WORD.match(word) or re.search(
        r"(?i)\bv(?:ersion)?\.?\s*$", text[:start]
    ):
        return "version"
    if _PATH_WORD.search(word):
        return "identifier"
    return None


def _part_counts(text):
    """Spans of a manuscript-statistics line: two or more kinds of parts counted."""
    matches = list(_PART_COUNT.finditer(text))
    parts = {match["part"].lower().rstrip("s") for match in matches}
    if len(parts) < 2 or not parts & {"word", "page"}:
        return []
    return [match.span() for match in matches]
