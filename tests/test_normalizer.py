from app.services.parsing.normalizer import (
    normalize_author_name,
    normalize_phone,
    normalize_username,
    profile_link,
)


def test_normalize_phone_with_8_prefix():
    assert normalize_phone("8 999 123 45 67") == "+79991234567"


def test_normalize_phone_with_plus7():
    assert normalize_phone("+7 (999) 123-45-67") == "+79991234567"


def test_normalize_phone_ten_digit_mobile():
    assert normalize_phone("9991234567") == "+79991234567"


def test_normalize_phone_rejects_short():
    assert normalize_phone("12345") is None


def test_normalize_phone_rejects_repeated_junk():
    assert normalize_phone("000000000000") is None


def test_normalize_username_strips_at_and_lowercases():
    assert normalize_username("@Seller_Ivan") == "seller_ivan"


def test_normalize_username_from_link():
    assert normalize_username("https://t.me/Realtor_Pro") == "realtor_pro"


def test_normalize_username_invalid():
    assert normalize_username("@ab") is None  # too short


def test_profile_link():
    assert profile_link("@ivan_petrov") == "https://t.me/ivan_petrov"


def test_normalize_author_name_collapses_spaces():
    assert normalize_author_name("  Иван   Петров  ") == "Иван Петров"
