from pathlib import Path

from zibaldone.core.blocks import BLOCK_TYPES

DOC = Path(__file__).resolve().parents[1] / "docs" / "tecnica" / "blocchi.md"


def test_every_block_type_is_in_the_blocks_doc() -> None:
    text = DOC.read_text(encoding="utf-8")
    missing = [name for name in BLOCK_TYPES if f"| `{name}` |" not in text]
    assert not missing, f"aggiungi una riga in docs/tecnica/blocchi.md per i tipi di blocco: {', '.join(missing)}"
