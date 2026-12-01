"""What each day showed of the quotes of the day (0.3.6.1), kept in the database so backups carry it.

`quote_days`: one row per day with the quote and the prompt it shows. `quote_views`: every prompt that was
shown, so a quote that comes back brings a prompt not seen yet. A future page can count, per quote, on how
many days it was seen; nothing here is ever shown as a full list.
"""

import random
from datetime import date, timedelta
from typing import Any, Dict, Optional, Set, Tuple

from zibaldone.core.quotes import MIN_DAYS_BETWEEN, Prompt, Quote, find_quote, pick_prompt, pick_quote

DayQuote = Tuple[Quote, Optional[Prompt]]


def _seen(store: Any, quote_id: str) -> Set[str]:
    rows = store.connection.execute("SELECT DISTINCT prompt FROM quote_views WHERE quote = ?", (quote_id,)).fetchall()
    return {row[0] for row in rows}


def _record(store: Any, day: str, quote: Quote, prompt: Optional[Prompt]) -> None:
    prompt_id = prompt.id if prompt else ""
    with store.transaction() as cursor:
        cursor.execute("INSERT OR REPLACE INTO quote_days (day, quote, prompt) VALUES (?, ?, ?)", (day, quote.id, prompt_id))
        if prompt_id:
            cursor.execute("INSERT OR IGNORE INTO quote_views (quote, prompt, day) VALUES (?, ?, ?)", (quote.id, prompt_id, day))


def daily_quote(store: Any, day: str, rng: Optional[random.Random] = None) -> Optional[DayQuote]:
    """The quote and the prompt of `day` (AAAA-MM-GG): chosen the first time it is asked, then always the same."""
    row = store.connection.execute("SELECT quote, prompt FROM quote_days WHERE day = ?", (day,)).fetchone()
    if row is not None:
        quote = find_quote(row[0])
        if quote is not None:
            return quote, quote.prompt(row[1])
    rng = rng or random.Random()
    start = (date.fromisoformat(day) - timedelta(days=MIN_DAYS_BETWEEN - 1)).isoformat()
    recent = {r[0] for r in store.connection.execute("SELECT quote FROM quote_days WHERE day >= ? AND day < ?", (start, day)).fetchall()}
    quote = pick_quote(recent, rng)
    if quote is None:
        return None
    prompt = pick_prompt(quote, _seen(store, quote.id), rng)
    _record(store, day, quote, prompt)
    return quote, prompt


def another_prompt(store: Any, day: str, rng: Optional[random.Random] = None) -> Optional[Prompt]:
    """«Un altro spunto»: a prompt of the day's quote that was not seen yet; it becomes the day's prompt."""
    shown = daily_quote(store, day, rng)
    if shown is None:
        return None
    quote, current = shown
    prompt = pick_prompt(quote, _seen(store, quote.id), rng, current.id if current else "")
    if prompt is not None:
        _record(store, day, quote, prompt)
    return prompt


def days_seen(store: Any) -> Dict[str, int]:
    """For each quote, the number of days it was the quote of the day (for a future «those that inspired you most»)."""
    return {row[0]: row[1] for row in store.connection.execute("SELECT quote, COUNT(*) FROM quote_days GROUP BY quote")}
