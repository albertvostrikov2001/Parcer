from app.services.parsing.classifier import CategoryRule, classify

RULES = [
    CategoryRule("лид", ["ищу", "куплю", "нужен"], 1.5),
    CategoryRule("продавец", ["продам", "продаю", "в наличии"], 1.2),
    CategoryRule("недвижимость", ["квартира", "аренда", "сдаю"], 1.0),
    CategoryRule("другое", [], 0.1),
]


def test_classify_lead():
    result = classify("Ищу поставщика, нужен опт", RULES)
    assert result.category == "лид"
    assert "ищу" in result.matched_keywords


def test_classify_seller():
    result = classify("Продам новый телефон", RULES)
    assert result.category == "продавец"


def test_classify_realestate():
    result = classify("Сдаю квартиру в аренду", RULES)
    assert result.category == "недвижимость"


def test_classify_default_other():
    result = classify("Просто текст без ключей", RULES)
    assert result.category == "другое"
    assert result.score == 0.0


def test_disabled_rule_ignored():
    rules = [CategoryRule("лид", ["ищу"], 1.5, enabled=False)]
    result = classify("ищу работу", rules)
    assert result.category == "другое"
