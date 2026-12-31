import base64
import gzip
import io
import json
import os
import struct
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

import pymupdf
import pytest

from scitex_live_paper.evidence.preview import PreviewError, preview_byte_limit, preview_file


@pytest.fixture(params=["original.zip", "original.tar"])
def original_archive(request):
    name = request.param
    files = [("../outside.txt", b"outside"), ("folder/report.txt", b"inside")]
    data = io.BytesIO()
    if name.endswith(".zip"):
        with zipfile.ZipFile(data, "w") as archive:
            for filename, content in files:
                archive.writestr(filename, content)
    else:
        with tarfile.open(fileobj=data, mode="w") as archive:
            for filename, content in files:
                item = tarfile.TarInfo(filename)
                item.size = len(content)
                archive.addfile(item, io.BytesIO(content))
    yield name, data.getvalue()


def test_archive_lists_and_reads_safe_members(original_archive):
    # Arrange
    name, payload = original_archive
    # Act
    listing = preview_file(name, payload)
    member = preview_file(name, payload, member=1)
    # Assert
    assert (listing["members"], member["text"]) == (
        [{"id": 1, "name": "folder/report.txt", "size": 6}], "inside",
    )


def test_archive_refuses_member_outside_the_listing(original_archive):
    # Arrange
    name, payload = original_archive
    # Act
    preview = lambda: preview_file(name, payload, member=0)
    # Assert
    with pytest.raises(PreviewError, match="outside the preview listing"):
        preview()


@pytest.mark.parametrize("name", ["observations.gz", "observations.tar.gz", "observations.png"])
def test_gzip_is_displayed_as_a_file_regardless_of_the_inner_bytes(name):
    # Arrange
    content = gzip.compress(struct.pack(">IIII", 2051, 1, 2, 2) + b"0123")
    # Act
    view = preview_file(name, content)
    # Assert
    assert view == {"kind": "metadata", "description": "Gzip-compressed file."}


def test_raw_array_does_not_get_an_image_preview():
    # Arrange
    content = struct.pack(">IIII", 2051, 1, 2, 2) + b"0123"
    # Act
    view = preview_file("original.idx", content)
    # Assert
    assert view["kind"] == "metadata"


def test_library_enforces_limits_without_an_http_caller():
    # Arrange
    data = bytes(preview_byte_limit("source.bin") + 1)
    # Act
    preview = lambda: preview_file("source.bin", data)
    # Assert
    with pytest.raises(PreviewError, match="stored file exceeds"):
        preview()


def test_library_rejects_negative_windows():
    # Arrange
    name, data = "source.bin", b""
    # Act
    preview = lambda: preview_file(name, data, start=-1)
    # Assert
    with pytest.raises(PreviewError, match="Invalid preview window or member"):
        preview()


@pytest.fixture
def two_page_pdf():
    with pymupdf.open() as document:
        document.new_page(width=612, height=792)
        document.new_page(width=612, height=792).insert_text((72, 72), "ratio 1.20")
        content = document.tobytes()
    yield content


def test_pdf_page_is_one_based_and_counted(two_page_pdf):
    # Arrange
    name = "release.pdf"
    # Act
    view = preview_file(name, two_page_pdf, page=2)
    # Assert
    assert (view["kind"], view["page"], view["page_count"]) == ("image", 2, 2)


@pytest.mark.parametrize(("page", "has_text"), [(1, False), (2, True)])
def test_pdf_page_reports_whether_it_holds_text(two_page_pdf, page, has_text):
    # Arrange
    name = "release.pdf"
    # Act
    view = preview_file(name, two_page_pdf, page=page)
    # Assert
    assert view["text_layer"] is has_text


@pytest.mark.parametrize("size", [(72, 72), (14400, 14400), (612, 792)])
def test_pdf_page_image_is_bounded_for_any_declared_size(size):
    # Arrange
    with pymupdf.open() as document:
        document.new_page(width=size[0], height=size[1])
        content = document.tobytes()
    # Act
    image = pymupdf.Pixmap(base64.b64decode(preview_file("sheet.pdf", content)["data"]))
    # Assert
    assert max(image.width, image.height) in range(1599, 1602)


def test_pdf_page_outside_the_document_is_refused(two_page_pdf):
    # Arrange
    name = "release.pdf"
    # Act
    preview = lambda: preview_file(name, two_page_pdf, page=3)
    # Assert
    with pytest.raises(PreviewError, match="no page 3"):
        preview()


@pytest.mark.parametrize("content", [b"", b"not a pdf", b"%PDF-1.7\ntruncated"])
def test_unreadable_pdf_is_a_preview_error(content):
    # Arrange
    name = "release.pdf"
    # Act
    preview = lambda: preview_file(name, content)
    # Assert
    with pytest.raises(PreviewError):
        preview()


def test_password_protected_pdf_is_refused(two_page_pdf):
    # Arrange
    with pymupdf.open(stream=two_page_pdf, filetype="pdf") as document:
        locked = document.tobytes(
            encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="reader", owner_pw="owner"
        )
    # Act
    preview = lambda: preview_file("release.pdf", locked)
    # Assert
    with pytest.raises(PreviewError, match="password-protected"):
        preview()


TABLE = "市町別年齢別人口,総数\r\n静岡県計,\"3,435,186\"\r\n熱海市,32.0 \r\n"


@pytest.mark.parametrize("encoding", ["cp932", "euc_jp"])
def test_a_japanese_table_reads_as_published_and_says_its_encoding(encoding):
    # Arrange
    published = TABLE.encode(encoding)
    # Act
    shown = preview_file("14nenreisan_8.csv", published)
    # Assert
    assert (shown["text"], shown["encoding"]) == (TABLE, encoding)


@pytest.mark.parametrize(("name", "whole"), [("summarise.py", True), ("table.csv", False)])
def test_a_long_program_is_shown_whole_and_a_long_table_is_not(name, whole):
    # Arrange
    published = ("x = 1\n" * 5000).encode()
    # Act
    shown = preview_file(name, published)
    # Assert
    assert (len(shown["text"]) == len(published), shown["truncated"]) == (whole, not whole)


def test_utf8_stays_as_it_was():
    # Arrange
    published = TABLE.encode()
    # Act
    shown = preview_file("table.csv", published)
    # Assert
    assert shown == {"kind": "text", "text": TABLE, "truncated": False}


@pytest.mark.parametrize(
    ("name", "content"),
    [
        ("letter.txt", "Le r\u00e9sum\u00e9 du caf\u00e9, d\u00e9j\u00e0 vu".encode("latin-1")),
        ("noise.csv", bytes(range(128, 256))),
        ("half.csv", TABLE.encode("cp932")[:3] + b"\xff" + TABLE.encode("cp932")[3:]),
        ("script.py", "# 静岡県の人口を読む".encode("cp932")),
        ("names.csv", "ｱｲｳｴ,1\nｶｷｸｹ,2\n".encode("cp932")),  # as EUC-JP: 渦慨,1 / 況弦,2
    ],
)
def test_text_that_cannot_be_read_for_sure_is_refused(name, content):
    # Arrange
    said = "text encoding of this evidence file is not known"
    # Act
    # Assert
    with pytest.raises(PreviewError, match=said):
        preview_file(name, content)


@pytest.mark.parametrize("words", ["ﾔﾏﾀﾞ ﾀﾛｳ", "ﾎｯｶｲﾄﾞｳ,ｻｯﾎﾟﾛｼ", "氏名,ｱｲｳｴ"])
def test_half_width_katakana_that_can_only_be_cp932_is_shown(words):
    # Arrange
    published = words.encode("cp932")
    # Act
    shown = preview_file("names.csv", published)
    # Assert
    assert (shown["text"], shown["encoding"]) == (words, "cp932")


#: A process of its own: what is said once a process cannot be seen in this one.
TWICE = """
import sys
{without}
from scitex_live_paper.evidence.preview import preview_file
kinds = [preview_file("tests.json", b'{{"p": 0.01}}')["kind"] for _ in range(2)]
print(",".join(kinds))
"""


def _read_twice(without):
    return subprocess.run([sys.executable, "-c", TWICE.format(without=without)],
                          capture_output=True, text=True, timeout=60, check=True)


def test_a_missing_statistics_reader_is_said_once_with_the_version_needed():
    # Arrange: a Python that cannot import SciTeX Stats at all.
    without = "sys.modules['scitex_stats'] = None"
    # Act
    done = _read_twice(without)
    # Assert
    assert (done.stdout + done.stderr).count("scitex-stats 1.4.2") == 1


def test_a_missing_statistics_reader_leaves_the_file_shown_as_text():
    # Arrange
    without = "sys.modules['scitex_stats'] = None"
    # Act
    done = _read_twice(without)
    # Assert
    assert done.stdout.strip().endswith("text,text")


def test_the_statistics_readers_own_answer_is_passed_on():
    # Arrange
    stats = pytest.importorskip("scitex_stats.result_preview")
    row = {"test_method": "Welch t-test", "statistic": 2.1, "p_value": 0.04, "effect_size": 0.6,
           "effect_size_metric": "Cohen's d"}
    text = json.dumps(stats.comparison_artifact({"age": {"results": [row]}}))
    # Act
    preview = preview_file("tests.json", text.encode())
    # Assert
    assert preview == {"kind": "statistics", "statistics": {
        "comparisons": {"age": {"results": [row]}}, "missing_effect_sizes": []}}


def test_the_first_rows_of_a_compressed_table_are_shown():
    # Arrange
    import gzip

    rows = "id,value\n1,0.5\n2,0.7\n"
    # Act
    shown = preview_file("data/table.csv.gz", gzip.compress(rows.encode()))
    # Assert
    assert (shown["kind"], shown["text"], shown["truncated"]) == ("text", rows, False)


def test_a_compressed_text_is_unpacked_only_as_far_as_it_is_shown():
    # Arrange: 30 MB of rows in a small file, with a letter of three bytes in each row.
    import gzip
    import tracemalloc

    packed = gzip.compress("あ,1\n".encode() * 5_000_000, compresslevel=1)
    # Act
    tracemalloc.start()
    shown = preview_file("table.csv.gz", packed)
    most = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    # Assert
    assert (len(shown["text"]), shown["truncated"], most < 2_000_000) == (16_000, True, True)


def test_a_compressed_archive_is_named_only():
    # Arrange
    import gzip

    # Act
    shown = preview_file("data.tar.gz", gzip.compress(b"any"))
    # Assert
    assert shown == {"kind": "metadata", "description": "Gzip-compressed file."}



def test_pdf_preview_reports_unavailable_without_optional_engine(tmp_path):
    # Arrange
    paths = [str(Path(__file__).resolve().parents[3] / "src")]
    for index, entry in enumerate(sys.path):
        directory = Path(entry)
        if (directory / "pymupdf").is_dir():
            # Expose the installed dependencies to a fresh interpreter without
            # automatically loading site-packages or the optional PDF engine.
            filtered = tmp_path / str(index)
            filtered.mkdir()
            for item in directory.iterdir():
                if item.name not in {"pymupdf", "fitz"} and not item.name.lower().startswith("pymupdf-"):
                    (filtered / item.name).symlink_to(item.resolve())
            paths.append(str(filtered))
        elif entry:
            paths.append(entry)
    script = """
import json
from importlib.util import find_spec
from scitex_live_paper.coverage import scan_coverage
from scitex_live_paper.evidence.preview import PreviewError, preview_file

if find_spec("pymupdf") is not None:
    raise RuntimeError("The optional PDF engine is still available")
pdf = b"%PDF-1.4"
coverage = scan_coverage(pdf, ())
try:
    preview_file("evidence.pdf", pdf)
except PreviewError as error:
    print(json.dumps([coverage, error.code]))
"""

    # Act
    result = subprocess.run(
        [sys.executable, "-S", "-c", script],
        env={**os.environ, "PYTHONPATH": os.pathsep.join(paths)},
        capture_output=True, text=True, check=True, timeout=30,
    )

    # Assert
    assert json.loads(result.stdout) == [
        {"state": "unavailable", "findings": []}, "preview_unavailable",
    ]
