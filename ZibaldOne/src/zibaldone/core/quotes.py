"""The quotes of the day (0.3.6.1): 366 quotes, each with where it comes from and some prompts to think about.

The data is `data/citazioni.json` (see `scripts` notes in the release docs). Which quote and which prompt
a day shows is chosen once and kept by the Store (`storage/quote_log.py`); this module only knows the data
and the rules: a quote does not come back before `MIN_DAYS_BETWEEN` days, and a prompt of a quote that
comes back is one the person has not seen yet, until all of them have been seen.
"""

import json
import random
import re
from dataclasses import dataclass
from functools import lru_cache
from importlib import resources
from typing import Any, Collection, Dict, Optional, Tuple

MIN_DAYS_BETWEEN = 7  # Alex 2026-12-01: at least 7 days before a quote can return, then pure chance
QUOTE_ID = re.compile(r"^c\d{3}$")


@dataclass(frozen=True)
class Prompt:
    id: str  # «c012.2»: the quote and the position in its list
    kind: str  # «Dilemma», «Domanda personale», ...
    text: str


@dataclass(frozen=True)
class Quote:
    id: str
    text: str
    author: str
    years: str
    field: str
    work: str  # where it comes from: work and passage
    context: str  # the curated explanation: where it comes from and why it matters
    link: str  # the original text, on Wikisource in its language
    attested: bool  # False: «tradition», the words are not literal or the source is uncertain
    translation: Optional[str]  # who translated it, or None when the text is the original (Italian authors)
    original: str  # the text in its original language, when short and certain; may be empty
    prompts: Tuple[Prompt, ...]

    @property
    def source(self) -> str:
        return self.work

    def prompt(self, prompt_id: str) -> Optional[Prompt]:
        return next((item for item in self.prompts if item.id == prompt_id), None)


def _quote(data: Dict[str, Any]) -> Quote:
    quote_id = str(data["id"])
    prompts = tuple(Prompt(f"{quote_id}.{number}", str(item["tipo"]), str(item["testo"])) for number, item in enumerate(data["spunti"], 1))
    return Quote(
        id=quote_id,
        text=str(data["testo"]),
        author=str(data["autore"]),
        years=str(data["anni"]),
        field=str(data["campo"]),
        work=str(data["opera"]),
        context=str(data["contesto"]),
        link=str(data["link"]),
        attested=bool(data["attestata"]),
        translation=data.get("traduzione"),
        original=str(data.get("originale", "")),
        prompts=prompts,
    )


@lru_cache(maxsize=1)
def load_quotes() -> Tuple[Quote, ...]:
    """Every quote, in file order. A missing or damaged file gives none: the app must always open."""
    try:
        raw = (resources.files("zibaldone") / "data" / "citazioni.json").read_bytes()
        items = json.loads(raw.decode("utf-8"))["citazioni"]
        return tuple(_quote(item) for item in items)
    except (OSError, ValueError, KeyError, TypeError):
        return ()


def find_quote(quote_id: str) -> Optional[Quote]:
    return next((quote for quote in load_quotes() if quote.id == quote_id), None)


def pick_quote(recent: Collection[str], rng: Optional[random.Random] = None, quotes: Optional[Tuple[Quote, ...]] = None) -> Optional[Quote]:
    """A quote by chance among those not in `recent` (the ones of the last days); none left means any."""
    pool = quotes if quotes is not None else load_quotes()
    if not pool:
        return None
    rng = rng or random.Random()
    free = [quote for quote in pool if quote.id not in recent]
    return rng.choice(free or list(pool))


def pick_prompt(quote: Quote, seen: Collection[str], rng: Optional[random.Random] = None, current: str = "") -> Optional[Prompt]:
    """A prompt the person has not seen; when all were seen the cycle starts again (never the one just shown, if there are others)."""
    if not quote.prompts:
        return None
    rng = rng or random.Random()
    unseen = [item for item in quote.prompts if item.id not in seen and item.id != current]
    if unseen:
        return rng.choice(unseen)
    others = [item for item in quote.prompts if item.id != current]
    return rng.choice(others or list(quote.prompts))
