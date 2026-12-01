"""The quotes of the day (0.3.6.1): the data, the rules of choice, the day log, the block and the screens."""

import random
from datetime import date, timedelta
from pathlib import Path

import pytest

from zibaldone.core.blocks import QuoteBlock
from zibaldone.core.quotes import MIN_DAYS_BETWEEN, find_quote, load_quotes, pick_prompt, pick_quote
from zibaldone.storage import quote_log
from zibaldone.storage.database import Store
from zibaldone.ui.navigation import parse_route


def test_data_is_complete_and_clean() -> None:
    quotes = load_quotes()
    assert len(quotes) == 366
    assert len({quote.id for quote in quotes}) == 366
    for quote in quotes:
        assert quote.text and quote.author and quote.years and quote.field and quote.work
        assert len(quote.context) > 80, quote.id
        assert quote.link.startswith("https://"), quote.id
        assert 1 <= len(quote.prompts) <= 6, quote.id
        assert all(item.kind and item.text for item in quote.prompts)
        if quote.translation is not None:
            assert quote.translation.strip(), quote.id
    assert sum(len(quote.prompts) for quote in quotes) > 1000


def test_pick_quote_skips_recent_ones() -> None:
    quotes = load_quotes()
    recent = {quote.id for quote in quotes[:-1]}
    assert pick_quote(recent, random.Random(1)) == quotes[-1]
    assert pick_quote({quote.id for quote in quotes}, random.Random(1)) is not None  # all recent: any


def test_pick_prompt_shows_unseen_first_then_starts_again() -> None:
    quote = next(item for item in load_quotes() if len(item.prompts) >= 3)
    rng = random.Random(3)
    seen = set()
    for _ in range(len(quote.prompts)):
        prompt = pick_prompt(quote, seen, rng)
        assert prompt.id not in seen
        seen.add(prompt.id)
    assert pick_prompt(quote, seen, rng) is not None  # all seen: the cycle starts again
    assert pick_prompt(quote, seen, rng, current=quote.prompts[0].id).id != quote.prompts[0].id


def test_daily_quote_is_kept_and_does_not_return_within_a_week(isolated_data_dir: Path) -> None:
    isolated_data_dir.mkdir(parents=True, exist_ok=True)
    first_day = date(2026, 12, 1)
    with Store.open(isolated_data_dir) as store:
        rng = random.Random(7)
        shown = [quote_log.daily_quote(store, (first_day + timedelta(days=n)).isoformat(), rng) for n in range(40)]
        again = quote_log.daily_quote(store, first_day.isoformat(), random.Random(99))
        assert again == shown[0]  # reopening the app does not change the day
        for n, (quote, _) in enumerate(shown):
            assert quote.id not in {shown[m][0].id for m in range(max(0, n - MIN_DAYS_BETWEEN + 1), n)}
        counts = quote_log.days_seen(store)
        assert sum(counts.values()) == 40


def test_another_prompt_counts_as_seen(isolated_data_dir: Path) -> None:
    isolated_data_dir.mkdir(parents=True, exist_ok=True)
    with Store.open(isolated_data_dir) as store:
        rng = random.Random(5)
        quote, prompt = quote_log.daily_quote(store, "2026-12-01", rng)
        if len(quote.prompts) > 1:
            other = quote_log.another_prompt(store, "2026-12-01", rng)
            assert other.id != prompt.id
            assert quote_log.daily_quote(store, "2026-12-01")[1] == other
            rows = store.connection.execute("SELECT COUNT(*) FROM quote_views WHERE quote = ?", (quote.id,)).fetchone()[0]
            assert rows == 2


def test_quote_block_normalizes_and_writes_text() -> None:
    block = QuoteBlock()
    quote = load_quotes()[11]
    assert block.normalize("c012", {}) == {"id": "c012"}
    assert block.normalize({"id": "c012", "prompt": "c012.2"}, {}) == {"id": "c012", "prompt": "c012.2"}
    for bad in ({"id": "x"}, {"id": "c012", "prompt": "c013.1"}, 5, {"id": "c012", "altro": 1}):
        with pytest.raises(ValueError):
            block.normalize(bad, {})
    assert quote.author in block.to_text({"id": quote.id, "prompt": quote.prompts[0].id}, {})
    assert block.to_text({"id": "c999"}, {}) == "citazione"
    assert find_quote("c999") is None


def test_routes() -> None:
    route = parse_route("/citazione/c012")
    assert route.screen == "citazione" and route.section == "oggi"
    route = parse_route("/citazione/c012/scrivi/riflessione_pensiero")
    assert route.screen == "citazione_scrivi"
