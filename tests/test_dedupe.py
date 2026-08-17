from app.dedupe import dedupe_key, normalize_phone, normalize_website


def test_normalize_website_ignores_scheme_www_and_trailing_slash():
    assert normalize_website("https://www.example.com/shop/") == normalize_website("http://example.com/shop")


def test_normalize_phone_strips_non_digits():
    assert normalize_phone("03-1234-5678") == "0312345678"
    assert normalize_phone("03(1234)5678") == "0312345678"


def test_dedupe_key_prefers_website_over_phone_and_name():
    key = dedupe_key(website="https://example.com/a", phone="03-0000-0000", name="店A", address="住所A")
    assert key.startswith("web:")


def test_dedupe_key_falls_back_to_phone_when_no_website():
    key = dedupe_key(website="", phone="03-0000-0000", name="店A", address="住所A")
    assert key.startswith("tel:")


def test_dedupe_key_falls_back_to_name_and_address_when_no_website_or_phone():
    key = dedupe_key(website="", phone="", name="店A", address="住所A")
    assert key.startswith("na:")


def test_dedupe_key_empty_when_nothing_usable():
    assert dedupe_key(website="", phone="", name="", address="") == ""


def test_same_website_different_formatting_produces_same_key():
    key1 = dedupe_key(website="https://www.example.com/shop/", phone="", name="店A", address="住所A")
    key2 = dedupe_key(website="http://example.com/shop", phone="", name="店B", address="住所B")
    assert key1 == key2
