"""Deterministic, bounded views of recorded bytes. No extraction or execution."""

import base64
import functools
import gzip
import io
import re
import stat
import struct
import tarfile
import zipfile
import zlib
from pathlib import Path, PurePosixPath

import scitex_logging as slogging
from scitex_sdk import turns

log = slogging.getLogger(__name__)

__all__ = ["PreviewError", "preview_byte_limit", "preview_file"]


class PreviewError(ValueError):
    """The requested preview is unavailable. `code` is machine-readable."""

    def __init__(self, message: str, code: str):
        super().__init__(message)
        self.code = code

MAX_INLINE_BYTES = 512 * 1024
MAX_CONTAINER_BYTES = 16 * 1024 * 1024
_MAX_DECODED = 64 * 1024 * 1024
_MAX_TEXT = 16_000
#: Bytes unpacked of a compressed text: its shown start, also with four bytes per character.
_MAX_GZIP_TEXT = 4 * _MAX_TEXT
#: A program is shown whole: the line that made a number may stand at its end.
_MAX_PROGRAM = 200_000
_PROGRAMS = frozenset({".py", ".r", ".sh"})
_MAX_MEMBERS = 32
_TEXT = frozenset({
    ".csv", ".ini", ".ipynb", ".json", ".jsonl", ".md", ".py", ".r", ".sh",
    ".tex", ".toml", ".tsv", ".txt", ".yaml", ".yml",
})
#: Tables and texts as others publish them; the code and settings of a project are UTF-8.
_PUBLISHED_TEXT = frozenset({".csv", ".tsv", ".txt"})
#: Two or more Japanese characters in a row (kana, kanji, full-width signs and letters).
_JAPANESE_WORD = re.compile(r"[\u3000-\u30ff\u3400-\u9fff\uff01-\uff9f]{2,}")
_CODE_LANGUAGE = {
    ".ini": "ini", ".ipynb": "json", ".json": "json", ".jsonl": "json",
    ".md": "markdown", ".py": "python", ".r": "r", ".sh": "bash",
    ".tex": "latex", ".toml": "ini", ".yaml": "yaml", ".yml": "yaml",
}
_IMAGES = {".png": "image/png", ".jpeg": "image/jpeg", ".jpg": "image/jpeg"}
_CONTAINERS = {".tar", ".tgz", ".gz", ".zip"}
_PDF = {".pdf"}
#: Longest side of a rendered PDF page, whatever page size the file declares.
_PAGE_PIXELS = 1600


def _has(path, suffixes):
    return Path(path).suffix.lower() in suffixes


def preview_byte_limit(name: str) -> int:
    """Maximum stored bytes the preview API accepts for this filename."""
    return MAX_CONTAINER_BYTES if _has(name, _CONTAINERS | _PDF) else MAX_INLINE_BYTES


@functools.cache
def _statistics_reader():
    """SciTeX Stats' own reading of its results; None, said once a process, where it is not there."""
    try:
        from scitex_stats.result_preview import preview_result
    except ImportError as error:
        log.warning(
            "scitex-stats 1.4.2 or newer is needed to show a file of test results as a table of "
            "tests with their effect sizes; until then such a file is shown as plain text (%s)", error,
        )
        return None
    return preview_result


def _statistics(text):
    reader = _statistics_reader()
    return reader(text) if reader is not None else None


def _is_japanese(text):
    """Whether what is not ASCII reads as Japanese: words, not one odd character here and there.

    A Western file (``r\u00e9sum\u00e9`` in Latin-1) can pass as cp932, with single kanji between its letters.
    """
    other = sum(not char.isascii() for char in text)
    return other > 0 and 2 * sum(map(len, _JAPANESE_WORD.findall(text))) > other


def _decoded(content, *, japanese):
    """``(text, encoding)``; the encoding is ``None`` for UTF-8. Every attempt is strict: nothing is replaced or left out.

    Japanese authorities publish many tables in cp932 (Shift_JIS). EUC-JP comes first, because cp932 accepts much
    EUC-JP text as half-width katakana, while ordinary cp932 text fails as EUC-JP. Bytes that read as nothing but
    half-width katakana in cp932 and as EUC-JP too are refused: evidence is not guessed.
    """
    try:
        return content.decode("utf-8"), None
    except UnicodeDecodeError:
        pass
    read = {}
    for encoding in ("euc_jp", "cp932") if japanese else ():
        try:
            read[encoding] = content.decode(encoding)
        except UnicodeDecodeError:
            continue
    # Half-width katakana in cp932 (names, bank data) is also valid EUC-JP, as other words: nobody can tell which.
    unclear = len(read) == 2 and all(char.isascii() or "\uff61" <= char <= "\uff9f" for char in read["cp932"])
    for encoding, text in read.items():
        if _is_japanese(text) and not unclear:
            return text, encoding
    raise PreviewError("The text encoding of this evidence file is not known.", "cannot_decode")


def _regular(name, content):
    suffix = Path(name).suffix.lower()
    if suffix in {".gz", ".tgz"} or content.startswith(b"\x1f\x8b"):
        return _gzip(name, content)
    if suffix in _IMAGES:
        return {
            "kind": "image", "media_type": _IMAGES[suffix],
            "data": base64.b64encode(content).decode("ascii"),
        }
    if suffix in _TEXT:
        text, encoding = _decoded(content, japanese=suffix in _PUBLISHED_TEXT)
        if suffix == ".json" and (statistics := _statistics(text)) is not None:
            return {"kind": "statistics", "statistics": statistics}
        longest = _MAX_PROGRAM if suffix in _PROGRAMS else _MAX_TEXT
        result = {"kind": "text", "text": text[:longest], "truncated": len(text) > longest}
        if encoding:
            result["encoding"] = encoding
        if language := _CODE_LANGUAGE.get(suffix):
            result["language"] = language
        return result
    return {"kind": "metadata", "description": "Inline preview is unavailable for this format."}


def _gzip(name, content):
    """The first lines of one compressed text or table (``x.csv.gz``); other gzip files by name only.

    Never more than ``_MAX_GZIP_TEXT`` bytes are unpacked, whatever the file says about its size. A longer
    file ends after its last whole line, so that no character is cut in two.
    """
    inner = Path(name).stem if _has(name, {".gz"}) else ""
    if not _has(inner, _TEXT):
        return {"kind": "metadata", "description": "Gzip-compressed file."}
    with gzip.GzipFile(fileobj=io.BytesIO(content)) as stream:
        data = stream.read(_MAX_GZIP_TEXT + 1)
    if len(data) <= _MAX_GZIP_TEXT:
        return _regular(inner, data)
    whole = data.rfind(b"\n") + 1
    if not whole:
        return {"kind": "metadata", "description": "Gzip-compressed file."}
    text, encoding = _decoded(data[:whole], japanese=_has(inner, _PUBLISHED_TEXT))
    result = {"kind": "text", "text": text[:_MAX_TEXT], "truncated": True}
    return {**result, "encoding": encoding} if encoding else result


def _pdf_page(content, page):
    """One whole page as an image. ``page`` is 1-based, as printed in a citation.

    No region is marked: a page is the only location a PDF citation carries.
    ``text_layer`` is false for a scanned page, whose numbers were read by
    someone or something and cannot be re-read from the file.

    Call it inside ``turns.pdf()``: it uses PyMuPDF and returns plain data.
    """
    try:
        import pymupdf
    except ImportError as error:
        raise PreviewError(
            "Install scitex-live-paper[pdf] to preview PDF evidence.",
            "preview_unavailable",
        ) from error

    try:
        with pymupdf.open(stream=content, filetype="pdf") as document:
            if document.needs_pass:
                raise PreviewError("This PDF is password-protected.", "cannot_decode")
            count = document.page_count
            if not 1 <= page <= count:
                raise PreviewError(f"This PDF has no page {page}.", "outside_window")
            sheet = document[page - 1]
            longest = max(sheet.rect.width, sheet.rect.height)
            if not longest > 0:
                raise PreviewError("This PDF page has no size.", "cannot_decode")
            zoom = _PAGE_PIXELS / longest
            image = sheet.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
            return {
                "kind": "image", "media_type": "image/png",
                "data": base64.b64encode(image.tobytes("png")).decode("ascii"),
                "page": page, "page_count": count,
                "text_layer": bool(sheet.get_text().strip()),
            }
    except (pymupdf.FileDataError, pymupdf.EmptyFileError, RuntimeError, ValueError) as error:
        if isinstance(error, PreviewError):
            raise
        raise PreviewError("The recorded file could not be decoded for preview.", "cannot_decode") from None


class _BoundedArchive:
    def __init__(self, stream):
        self.stream = stream

    def tell(self):
        return self.stream.tell()

    def seek(self, offset):
        if not 0 <= offset <= _MAX_DECODED:
            raise PreviewError("The archive preview exceeds its scan limit.", "too_large")
        return self.stream.seek(offset)

    def read(self, size):
        if not 0 <= size <= _MAX_DECODED - self.tell():
            raise PreviewError("The archive preview exceeds its scan limit.", "too_large")
        return self.stream.read(size)


def _safe_member(name):
    path = PurePosixPath(name)
    return bool(path.parts) and not path.is_absolute() and ".." not in path.parts and "\\" not in name


def _zip(stream, selected):
    # Read the end record before zipfile allocates its central directory.
    size = stream.seek(0, io.SEEK_END)
    stream.seek(max(0, size - 65_557))
    tail = stream.read()
    offset = tail.rfind(b"PK\x05\x06")
    if offset < 0:
        raise PreviewError("Archive directory is unavailable.", "cannot_decode")
    end = struct.unpack_from("<4s4H2LH", tail, offset)
    if (
        end[1] or end[2] or end[3] != end[4] or end[4] > 4096
        or end[5] > MAX_INLINE_BYTES
        or tail[max(0, offset - 20):offset - 16] == b"PK\x06\x07"
        or offset + 22 + end[-1] != len(tail)
    ):
        raise PreviewError("The archive directory exceeds its preview limits.", "too_large")
    members = []
    with zipfile.ZipFile(stream) as archive:
        for index, item in enumerate(archive.infolist()[:_MAX_MEMBERS]):
            if item.is_dir() or stat.S_ISLNK(item.external_attr >> 16) or not _safe_member(item.filename):
                continue
            members.append({"id": index, "name": item.filename, "size": item.file_size})
            if selected == index:
                if item.file_size > MAX_INLINE_BYTES:
                    raise PreviewError("This archive member exceeds the inline size limit.", "too_large")
                with archive.open(item) as resource:
                    data = resource.read(MAX_INLINE_BYTES + 1)
                if len(data) > MAX_INLINE_BYTES:
                    raise PreviewError("This archive member exceeds the inline size limit.", "too_large")
                return {
                    "member": item.filename,
                    **_regular(item.filename, data),
                }
    if selected is not None:
        raise PreviewError("This archive member is outside the preview listing.", "member_not_found")
    return {"kind": "archive", "members": members}


def _tar(stream, selected):
    members = []
    with tarfile.open(fileobj=_BoundedArchive(stream), mode="r:") as archive:
        for index, member in enumerate(archive):
            if index >= _MAX_MEMBERS or member.offset_data > _MAX_DECODED:
                break
            if member.type not in {tarfile.REGTYPE, tarfile.AREGTYPE} or not _safe_member(member.name):
                continue
            if member.offset_data + member.size > _MAX_DECODED:
                break
            members.append({"id": index, "name": member.name, "size": member.size})
            if selected == index:
                if member.size > MAX_INLINE_BYTES:
                    raise PreviewError("This archive member exceeds the inline size limit.", "too_large")
                with archive.extractfile(member) as resource:
                    return {
                        "member": member.name,
                        **_regular(member.name, resource.read()),
                    }
    if selected is not None:
        raise PreviewError("This archive member is outside the preview listing.", "member_not_found")
    return {"kind": "archive", "members": members}


def preview_file(
    name: str, content: bytes, *, start: int = 0, member: int | None = None, page: int = 1,
) -> dict:
    """Preview a known file format or report its metadata as JSON-safe data.

    ``member`` selects an ID from a ZIP or uncompressed TAR listing. Of a
    compressed text or table (``x.csv.gz``) the start is shown; other gzip files
    are shown as files. ``page`` selects a 1-based PDF page and is ignored for
    other formats. Callers provide the original filename and verify access
    and provenance before supplying bytes. A PDF waits for its turn and raises
    ``scitex_sdk.turns.PdfBusy`` (503) when that is not free in time.
    """
    if type(start) is not int or start < 0 or type(page) is not int or page < 1 or (
        member is not None and (type(member) is not int or member < 0)
    ):
        raise PreviewError("Invalid preview window or member.", "invalid_selector")
    if start:
        raise PreviewError("Record windows are unavailable for file previews.", "outside_window")
    if len(content) > preview_byte_limit(name):
        raise PreviewError("The stored file exceeds its preview limit.", "too_large")
    try:
        if content.startswith(b"\x1f\x8b") or _has(name, {".gz", ".tgz"}):
            return _regular(name, content)
        if _has(name, {".zip", ".tar"}):
            with io.BytesIO(content) as stream:
                return _zip(stream, member) if _has(name, {".zip"}) else _tar(stream, member)
        if _has(name, _PDF):
            with turns.pdf():
                return _pdf_page(content, page)
        return _regular(name, content)
    except (OSError, EOFError, RuntimeError, struct.error, tarfile.TarError, zipfile.BadZipFile, zlib.error):
        raise PreviewError("The recorded file could not be decoded for preview.", "cannot_decode") from None
