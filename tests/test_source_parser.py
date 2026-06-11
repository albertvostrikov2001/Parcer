from pathlib import Path

from app.services.parsing.source_parser import parse_source, parse_sources
from app.utils.files import read_csv_first_column, read_text_lines

FIXTURES = Path(__file__).parent / "fixtures"


def test_parse_at_username():
    p = parse_source("@durov")
    assert p.valid and p.normalized_ref == "durov"


def test_parse_https_link():
    p = parse_source("https://t.me/telegram")
    assert p.valid and p.normalized_ref == "telegram"


def test_parse_tme_link():
    p = parse_source("t.me/python")
    assert p.valid and p.normalized_ref == "python"


def test_parse_invite_link():
    p = parse_source("https://t.me/+AbCdEfGhIjKlMnOp")
    assert p.valid and p.kind == "invite"
    assert p.normalized_ref.startswith("+")


def test_parse_private_c_link():
    p = parse_source("https://t.me/c/123456/789")
    assert p.kind == "private_c"
    assert p.normalized_ref == "c/123456"


def test_parse_invalid():
    p = parse_source("not a link ###")
    assert not p.valid


def test_parse_sources_dedup():
    lines = read_text_lines((FIXTURES / "sources.txt").read_bytes())
    valid, invalid = parse_sources(lines)
    refs = [v.normalized_ref for v in valid]
    assert refs.count("durov") == 1  # deduped
    assert any(not i.valid for i in invalid)


def test_csv_first_column():
    rows = read_csv_first_column((FIXTURES / "sources.csv").read_bytes())
    assert "@durov" in rows
    valid, _ = parse_sources(rows)
    assert {"durov", "telegram", "python"}.issubset({v.normalized_ref for v in valid})
