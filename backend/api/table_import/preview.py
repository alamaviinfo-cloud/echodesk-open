"""The "which column fills what" part of an import preview: each sheet column with the field it feeds and samples."""

from collections.abc import Callable

from .reader import Table

_SAMPLES = 3


def column_samples(table: Table, index: int) -> list[str]:
    return [cells[index] for _, cells in table.rows if cells[index]][:_SAMPLES]


def columns_out(
    table: Table, mapping: list, guessed: list, hides: Callable[[str | None, str | None], bool]
) -> list[dict]:
    """`hides(field, guessed_field)`: whether this column's samples are withheld (`samples_hidden` says there were some)."""
    out = []
    for index, header in enumerate(table.header):
        key = mapping[index]
        hidden = hides(key, guessed[index])
        samples = column_samples(table, index)
        out.append(
            {
                "index": index,
                "header": header,
                "field": key,
                "auto": key is not None and key == guessed[index],
                "samples": [] if hidden else samples,
                "samples_hidden": hidden and bool(samples),
            }
        )
    return out
