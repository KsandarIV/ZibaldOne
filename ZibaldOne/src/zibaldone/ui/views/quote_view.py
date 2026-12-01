"""The page of a quote of the day (0.3.6.1): where it comes from, one prompt, and the ways to write about it.

Routes: `/citazione/<id>` and `/citazione/<id>/scrivi/<modello>` (a new entry that carries the quote and its prompt).
"""

from typing import Any, List, Optional, Tuple

import flet as ft

from zibaldone.core.packs import install_base_packs
from zibaldone.core.quotes import Prompt, Quote, find_quote, pick_prompt
from zibaldone.storage import quote_log
from zibaldone.ui import theme as T
from zibaldone.ui import widgets as W
from zibaldone.ui.context import AppContext
from zibaldone.ui.navigation import Route
from zibaldone.ui.views.common import not_found

BASE_TEMPLATE = "riflessione_pensiero"  # the model that opens from «Scrivi la tua riflessione»
BASE_PACK = "riflessione"  # the pack that brings it, installed the first time it is needed
QUOTE_BLOCK = "citazione"  # the key of its quote block
OTHER_KEY = "citazione_altri"  # screen state: the list of other models is open


def prompt_key(quote_id: str) -> str:
    return f"citazione:{quote_id}"


def current_prompt(ctx: AppContext, quote: Quote) -> Tuple[Optional[Prompt], bool]:
    """The prompt the page shows and whether the quote is the one of today (then the choice is kept in the database)."""
    with ctx.store() as store:
        shown = quote_log.daily_quote(store, ctx.now().date().isoformat())
    if shown is not None and shown[0].id == quote.id:
        ctx.memory[prompt_key(quote.id)] = shown[1].id if shown[1] else ""
        return shown[1], True
    return quote.prompt(ctx.memory.get(prompt_key(quote.id), "")) or (quote.prompts[0] if quote.prompts else None), False


def models_with_quote(ctx: AppContext) -> List[Any]:
    """The models that have a Citazione block, except the base one."""
    with ctx.store() as store:
        return [template for template in store.list_templates() if template.slug != BASE_TEMPLATE and any(spec.type == "quote" for spec in template.blocks)]


def quote_block_key(template: Any) -> str:
    return next((spec.key for spec in template.blocks if spec.type == "quote"), "")


def build(ctx: AppContext, route: Route) -> ft.Control:
    quote = find_quote(route.arg)
    if quote is None:
        return not_found(ctx, "Questa citazione non c'è più.")
    prompt, is_today = current_prompt(ctx, quote)

    def another(_: Any) -> None:
        if is_today:
            with ctx.store() as store:
                quote_log.another_prompt(store, ctx.now().date().isoformat())
        else:
            chosen = pick_prompt(quote, set(), current=prompt.id if prompt else "")
            ctx.memory[prompt_key(quote.id)] = chosen.id if chosen else ""
        ctx.refresh_keep_scroll()

    def write(_: Any) -> None:
        with ctx.store() as store:
            if store.find_template(BASE_TEMPLATE) is None:
                install_base_packs(store, [BASE_PACK])
        ctx.data_changed()
        ctx.go(f"/citazione/{quote.id}/scrivi/{BASE_TEMPLATE}")

    def toggle_others(_: Any) -> None:
        ctx.memory[OTHER_KEY] = not ctx.memory.get(OTHER_KEY, False)
        ctx.refresh_keep_scroll()

    meta = f"{quote.author} · {quote.years} · {quote.field}"
    controls: List[ft.Control] = [
        W.screen_header("Pensiero del giorno" if is_today else "Citazione", "", meta, on_back=ctx.back),
        W.panel(
            ft.Column(
                [
                    ft.Text(f"«{quote.text}»", size=22, italic=True, color=T.TEXT, selectable=True),
                    W.caption(f"— {quote.author}"),
                ],
                spacing=8,
            )
        ),
        _section("Da dove viene", quote.context),
        _source(ctx, quote),
    ]
    if prompt is not None:
        header = [W.section_label("Uno spunto"), W.pill(prompt.kind, T.ACCENT_2, icon="LIGHTBULB_OUTLINE")]
        row: List[ft.Control] = [ft.Row(header, spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER, wrap=True)]
        row.append(ft.Text(prompt.text, size=17, color=T.TEXT, selectable=True))
        if len(quote.prompts) > 1:
            row.append(ft.Row([W.text_button("Un altro spunto", another, icon="AUTORENEW")]))
        controls.append(W.panel(ft.Column(row, spacing=8), border_color=W.fade(T.ACCENT_2, 0.5)))
    controls.append(ft.Row([W.primary_button("Scrivi la tua riflessione", write, icon="EDIT"), W.secondary_button("Usa un altro modello", toggle_others, icon="DASHBOARD_CUSTOMIZE")], wrap=True, spacing=10))
    if ctx.memory.get(OTHER_KEY):
        controls.append(_others(ctx, quote))
    return W.screen(controls, ctx.wide)


def _section(title: str, text: str) -> ft.Control:
    return ft.Column([W.section_label(title), W.body(text, selectable=True)], spacing=4)


def _source(ctx: AppContext, quote: Quote) -> ft.Control:
    lines: List[ft.Control] = [W.section_label("Fonte"), W.body(quote.work, selectable=True)]
    if quote.translation:
        lines.append(W.caption(quote.translation))
    if not quote.attested:
        lines.append(W.caption("Frase della tradizione: la formula esatta potrebbe non essere nell'opera."))
    if quote.original:
        lines.append(W.body(quote.original, dim=True, italic=True, selectable=True))
    lines.append(ft.Row([W.secondary_button("Leggi l'originale", lambda _: ctx.open_url(quote.link), icon="OPEN_IN_NEW")]))
    return ft.Column(lines, spacing=4)


def _others(ctx: AppContext, quote: Quote) -> ft.Control:
    templates = models_with_quote(ctx)
    if not templates:
        return W.panel(W.body("Nessun altro modello ha il blocco «Citazione». Aggiungilo da Modelli: apri un modello, «Aggiungi blocco», Citazione.", dim=True))
    buttons = [W.text_button(template.name, lambda _, slug=template.slug: ctx.go(f"/citazione/{quote.id}/scrivi/{slug}"), icon="ARROW_FORWARD") for template in templates]
    return W.panel(ft.Column([W.caption("Scegli il modello per la nuova voce"), *buttons], spacing=2))


def build_write(ctx: AppContext, route: Route) -> ft.Control:
    """A new entry of the model `route.extra` with the quote already in its Citazione block."""
    from zibaldone.ui.views.entry_form import EntryForm

    quote = find_quote(route.arg)
    with ctx.store() as store:
        template = store.find_template(route.extra)
    key = quote_block_key(template) if template is not None else ""
    if quote is None or template is None or not key:
        return not_found(ctx, "Questo modello non ha un blocco «Citazione», oppure la citazione non c'è più.")
    prompt = quote.prompt(ctx.memory.get(prompt_key(quote.id), ""))
    value = {"id": quote.id, **({"prompt": prompt.id} if prompt else {})}
    return EntryForm(ctx, template, prefill={key: value}).build()
