"""Full-text search of documents, as in Paperbrain: accents ignored, words reduced to their stem
(preferences → prefer), every word of the query matched as the beginning of a word."""

import re

from django.contrib.postgres.search import SearchQuery

CONFIG = "vc_search"        # a copy of "english" with unaccent (created by migration 0033)


def _words(text):
    return [w for w in re.findall(r"[^\W_]+", text or "") if w]


def prefix_query(q):
    """All the words of ``q``, each as a prefix; None when there is no word."""
    words = _words(q)
    if not words:
        return None
    return SearchQuery(" & ".join(f"{w}:*" for w in words), config=CONFIG, search_type="raw")


def any_terms_query(terms):
    """Any of the terms (each term: all its words, as prefixes); None when there is none."""
    parts = []
    for term in terms:
        words = [w for w in _words(term) if len(w) >= 2]
        if words:
            parts.append("(" + " & ".join(f"{w}:*" for w in words) + ")")
    return SearchQuery(" | ".join(parts), config=CONFIG, search_type="raw") if parts else None
