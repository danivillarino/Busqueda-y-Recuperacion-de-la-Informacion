from typing import Dict, List

from app.solr_client import execute_handler, execute_query


def get_search_suggestions(prefix: str, limit: int = 10) -> List[str]:
    prefix = prefix.strip()
    if not prefix:
        return []
    if limit < 1 or limit > 20:
        raise ValueError("limit debe estar entre 1 y 20")

    response = execute_handler(
        "suggest",
        {
            "suggest": "true",
            "suggest.q": prefix,
            "suggest.count": limit,
            "wt": "json",
        },
    )
    suggestions: List[str] = []
    suggest_data = response.get("suggest", {})
    if isinstance(suggest_data, dict):
        for dictionary in suggest_data.values():
            if not isinstance(dictionary, dict):
                continue
            for entry in dictionary.values():
                if not isinstance(entry, dict):
                    continue
                for item in entry.get("suggestions", []):
                    term = item.get("term") if isinstance(item, dict) else None
                    if term and term not in suggestions:
                        suggestions.append(term)
                        if len(suggestions) >= limit:
                            return suggestions
    return suggestions


def format_suggestions(suggestions: List[str]) -> Dict[str, List[str]]:
    return {"suggestions": suggestions}


def get_spelling_suggestions(query: str) -> List[str]:
    query = query.strip()
    if not query:
        return []

    response = execute_query(
        {
            "q": query,
            "rows": 0,
            "spellcheck": "true",
            "spellcheck.collate": "true",
            "spellcheck.maxCollations": 5,
            "wt": "json",
        }
    )
    spellcheck = response.get("spellcheck", {})
    suggestions: List[str] = []

    collations = spellcheck.get("collations", [])
    if isinstance(collations, list):
        for collation in collations:
            candidate = None
            if isinstance(collation, dict):
                candidate = collation.get("collation")
            elif isinstance(collation, str):
                candidate = collation
            if (
                isinstance(candidate, str)
                and candidate.lower() != "collation"
                and candidate != query
                and candidate not in suggestions
            ):
                suggestions.append(candidate)

    return suggestions


def check_query_spelling(query: str) -> Dict:
    corrections = get_spelling_suggestions(query)
    return {
        "original_query": query,
        "corrections": corrections,
        "suggested_query": corrections[0] if corrections else None,
        "has_correction": bool(corrections),
    }
