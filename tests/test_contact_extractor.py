from app.services.parsing.contact_extractor import (
    extract_contacts,
    extract_phones,
    extract_usernames,
)


def test_extract_russian_phone_formats():
    text = "Звоните +7 999 123-45-67 или 8 (999) 765 43 21"
    phones = extract_phones(text)
    assert "+79991234567" in phones
    assert "+79997654321" in phones


def test_extract_username_variants():
    text = "Пишите @seller_ivan или https://t.me/realtor_pro"
    usernames = extract_usernames(text)
    assert "seller_ivan" in usernames
    assert "realtor_pro" in usernames


def test_extract_contacts_combined():
    result = extract_contacts("Контакт @ivan_petrov телефон +79991234567")
    assert "ivan_petrov" in result.usernames
    assert "+79991234567" in result.phones
    assert not result.is_empty()


def test_empty_text_returns_nothing():
    result = extract_contacts("")
    assert result.is_empty()


def test_junk_numbers_rejected():
    assert extract_phones("номер 12345") == []
    assert extract_phones("0000000000000") == []
