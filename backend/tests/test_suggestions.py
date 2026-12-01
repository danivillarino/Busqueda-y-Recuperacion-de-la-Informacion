from app.suggestions import suggestions


def test_get_search_suggestions_extracts_unique_terms(monkeypatch):
    monkeypatch.setattr(
        suggestions,
        "execute_handler",
        lambda handler, params: {
            "suggest": {
                "default": {
                    "progra": {
                        "suggestions": [
                            {"term": "programación"},
                            {"term": "programación web"},
                            {"term": "programación"},
                        ]
                    }
                }
            }
        },
    )

    result = suggestions.get_search_suggestions("progra", limit=3)

    assert result == ["programación", "programación web"]


def test_get_search_suggestions_skips_solr_for_empty_prefix(monkeypatch):
    monkeypatch.setattr(
        suggestions,
        "execute_handler",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            AssertionError("Solr should not be called for an empty prefix")
        ),
    )

    assert suggestions.get_search_suggestions("  ") == []


def test_get_search_suggestions_validates_limit():
    try:
        suggestions.get_search_suggestions("test", limit=21)
    except ValueError as exc:
        assert "1 y 20" in str(exc)
    else:
        raise AssertionError("Expected invalid suggestion limit to raise")


def test_check_query_spelling_returns_collations(monkeypatch):
    monkeypatch.setattr(
        suggestions,
        "execute_query",
        lambda params: {
            "spellcheck": {
                "collations": [
                    {"collation": "programación en Python"},
                    {"collation": "programación"},
                ]
            }
        },
    )

    result = suggestions.check_query_spelling("programacion en pythn")

    assert result == {
        "original_query": "programacion en pythn",
        "corrections": ["programación en Python", "programación"],
        "suggested_query": "programación en Python",
        "has_correction": True,
    }


def test_check_query_spelling_ignores_solr_collation_marker(monkeypatch):
    monkeypatch.setattr(
        suggestions,
        "execute_query",
        lambda params: {
            "spellcheck": {
                "collations": ["collation", "programación"],
            }
        },
    )

    result = suggestions.check_query_spelling("progrmacion")

    assert result == {
        "original_query": "progrmacion",
        "corrections": ["programación"],
        "suggested_query": "programación",
        "has_correction": True,
    }
