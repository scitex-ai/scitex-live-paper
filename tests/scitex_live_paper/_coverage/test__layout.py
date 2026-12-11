"""Page structure helpers of the coverage scan: headings and superscripts."""

from scitex_live_paper._coverage._layout import _is_heading, _raised


def _chars(text, *, size=10.0, baseline=100.0, bold=False):
    return [
        {"c": c, "size": size, "origin": (0.0, baseline), "bold": bold} for c in text
    ]


def test_a_short_bold_line_is_a_heading():
    # Arrange
    line = {
        "text": "Data Availability",
        "chars": _chars("Data Availability", bold=True),
    }

    # Act
    heading = _is_heading(line)

    # Assert
    assert heading is True


def test_a_reference_entry_is_not_a_heading():
    # Arrange
    text = "[3] Smith J. Bold Title. Nature 12, 2020."
    line = {"text": text, "chars": _chars(text, bold=True)}

    # Act
    heading = _is_heading(line)

    # Assert
    assert heading is False


def test_small_raised_digits_are_a_superscript():
    # Arrange: "tolerance 10" followed by a raised, smaller "6"
    chars = _chars("tolerance 10") + _chars("6", size=6.0, baseline=96.0)

    # Act
    raised = _raised(chars, len(chars) - 1, len(chars))

    # Assert
    assert raised is True


def test_digits_on_the_baseline_are_not_a_superscript():
    # Arrange
    chars = _chars("tolerance 10")

    # Act
    raised = _raised(chars, len(chars) - 2, len(chars))

    # Assert
    assert raised is False
