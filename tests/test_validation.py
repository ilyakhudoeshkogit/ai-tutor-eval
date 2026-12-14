"""R4–R6: валидация ввода — классы эквивалентности и граничные значения."""
import pytest

MAX = 500


@pytest.mark.parametrize("text", ["", " ", "   ", "\n\t "], ids=["empty", "space", "spaces", "newline-tab"])
def test_empty_or_whitespace_rejected(check, text):
    # BUG-1 ловится здесь: строка из пробелов не должна получать «Отлично!»
    r = check(text)
    assert r.status_code == 400 and r.json()["error"] == "empty_text"


@pytest.mark.parametrize("n,code", [(1, 200), (MAX - 1, 200), (MAX, 200), (MAX + 1, 413), (MAX * 4, 413)])
def test_length_boundaries(check, n, code):
    # BUG-5 ловится на n = 501 (off-by-one)
    assert check("a" * n).status_code == code


def test_text_not_string_400(check):
    assert check(12345).status_code == 400


@pytest.mark.parametrize("lang", ["fr", "EN", "", "english"])
def test_unsupported_language_422(check, lang):
    assert check("hello", lang=lang).status_code == 422


@pytest.mark.parametrize("level", ["C2", "a1", "", "B3"])
def test_unsupported_level_422(check, level):
    assert check("hello", level=level).status_code == 422


@pytest.mark.parametrize("lang,level,code", [
    ("en", "C1", 200),   # EN: A0 → C1
    ("es", "B2", 200),   # ES: A0 → B2 (граница)
    ("es", "C1", 422),   # BUG-6: выше потолка для испанского
    ("de", "B2", 200),
    ("de", "C1", 422),
])
def test_level_ceiling_per_language(check, lang, level, code):
    assert check("Hola" if lang == "es" else "Hallo", lang=lang, level=level).status_code == code
