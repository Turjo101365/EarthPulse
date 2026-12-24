import pytest

from backend.app.chat.language import detect_language_mode


@pytest.mark.parametrize("text, expected", [
    ("What is the ETA of the fire trucks?", "en"),
    ("Is the wind speed N/A for this fire?", "en"),
    ("Show the strongest fires in Brazil", "en"),
    ("ajke kothay agun lagse", "banglish"),
    ("eta ki", "banglish"),
    ("eta ache na", "banglish"),
    ("আজ কোথায় আগুন লেগেছে?", "bn"),
])
def test_language_of_a_question(text, expected):
    assert detect_language_mode(text) == expected
