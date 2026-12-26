"""The web search sends only language codes Brave's search_lang documents; a code it does not know (Indonesian "id",
Persian "fa") is left out, so the service finds the language itself instead of refusing the request."""
from app.services import search_service

# api-dashboard.search.brave.com/api-reference/web/search/get, query parameter search_lang (checked 24 Dec 2026)
BRAVE = set("ar eu bn bg ca zh-hans zh-hant hr cs da nl en en-gb et fi fr gl de el gu he hi hu is it ja jp kn ko lv lt "
            "ms ml mr nb pl pt-br pt-pt pa ro ru sr sk sl es sv ta te th tr uk vi".split())


def test_only_codes_brave_knows():
    assert set(search_service._BRAVE_LANGUAGES.values()) <= BRAVE
    assert "id" not in search_service._BRAVE_LANGUAGES and "fa" not in search_service._BRAVE_LANGUAGES
