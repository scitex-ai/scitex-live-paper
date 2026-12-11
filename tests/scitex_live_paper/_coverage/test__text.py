"""Label patterns of the coverage scan: what a number is when it is not a value."""

from scitex_live_paper._coverage._text import _CONFIDENCE, _part_counts


def test_a_word_count_line_is_all_labels():
    # Arrange
    text = "6 figures, 4 tables and 4,321 words in the main text"

    # Act
    spans = _part_counts(text)

    # Assert
    assert [text[a:b].split()[0] for a, b in spans] == ["6", "4", "4,321"]


def test_a_single_counted_part_is_not_a_word_count_line():
    # Arrange
    text = "We analysed 8,000 words of interview transcripts"

    # Act
    spans = _part_counts(text)

    # Assert
    assert spans == []


def test_the_confidence_level_of_an_interval_is_a_label():
    # Arrange
    text = "0.41 (95% CI 0.3-0.5) and a 90% credible interval; 87% accuracy"

    # Act
    found = [match[0].split("%")[0] for match in _CONFIDENCE.finditer(text)]

    # Assert
    assert found == ["95", "90"]
