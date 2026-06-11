from datetime import UTC, datetime

from app.services.parsing.filters import FilterConfig, evaluate_text_filters, passes_date
from app.services.parsing.language import is_russian


def test_keyword_match_required():
    cfg = FilterConfig(keywords=["куплю", "продам"])
    assert evaluate_text_filters("Продам велосипед", cfg).passed
    assert not evaluate_text_filters("Просто привет", cfg).passed


def test_negative_keyword_excludes():
    cfg = FilterConfig(keywords=["продам"], negative_keywords=["казино"])
    result = evaluate_text_filters("Продам доступ в казино", cfg)
    assert not result.passed
    assert result.reason == "negative_keyword"
    assert "казино" in result.matched_negative


def test_negative_applied_before_keywords():
    cfg = FilterConfig(keywords=["продам"], negative_keywords=["спам"])
    result = evaluate_text_filters("спам продам", cfg)
    assert result.reason == "negative_keyword"


def test_russian_filter():
    cfg = FilterConfig(require_russian=True)
    assert evaluate_text_filters("Привет, как дела", cfg).passed
    assert not evaluate_text_filters("Hello how are you friend", cfg).passed


def test_is_russian_short_text_passes():
    assert is_russian("+79991234567") is True


def test_passes_date_range():
    cfg = FilterConfig(
        date_from=datetime(2026, 5, 1, tzinfo=UTC),
        date_to=datetime(2026, 5, 31, tzinfo=UTC),
    )
    assert passes_date(datetime(2026, 5, 15, tzinfo=UTC), cfg)
    assert not passes_date(datetime(2026, 4, 15, tzinfo=UTC), cfg)
    assert not passes_date(datetime(2026, 6, 15, tzinfo=UTC), cfg)


def test_no_keywords_means_all_pass():
    cfg = FilterConfig()
    assert evaluate_text_filters("любой текст", cfg).passed
