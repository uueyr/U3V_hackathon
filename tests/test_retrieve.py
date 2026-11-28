"""retrieve.py: guide passages by topic.  (not built yet: spec tests)"""
from __future__ import annotations

from conftest import not_built

from pruneguide import retrieve


@not_built
def test_returns_passages_for_a_topic_with_source_and_page():
    hits = retrieve.by_topic("water_sprouts", k=3)
    assert 1 <= len(hits) <= 3
    for source, text in hits:
        assert source.passage_id and source.source and source.page > 0 and text


@not_built
def test_unknown_topic_returns_nothing():
    assert retrieve.by_topic("bananas") == []
