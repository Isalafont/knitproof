"""Les diminutions écrites rang par rang (CLA-209, règles de l’ADR 0019)."""

import re

import pytest

from knitproof.domain.construction import CrownRule
from knitproof.engine.crown import crown_plan
from knitproof.library.loader import load_library
from knitproof.web.crown_view import CrownView, crown_view

[RULE] = load_library().entries_of(CrownRule)


def _view(stitches: int, *, flat: bool = False) -> CrownView:
    return crown_view(crown_plan(stitches, RULE, flat=flat), flat=flat)


def _texts(view: CrownView) -> list[tuple[int, str, int | None]]:
    return [(line.number, line.text.replace("\u00a0", " "), line.left) for line in view.rounds]


def test_the_crown_of_the_example() -> None:
    found = _texts(_view(92))

    assert found[:3] == [
        (1, "4 fois : 9 m, 2 ens., 10 m, 2 ens.", 84),
        (2, "tout à l’endroit", None),
        (3, "4 fois : 8 m, 2 ens., 9 m, 2 ens.", 76),
    ]
    assert found[-3:] == [
        (15, "4 fois : 2 m, 2 ens., 3 m, 2 ens.", 28),
        (16, "4 fois : 1 m, 2 ens., 2 m, 2 ens.", 20),
        (17, "10 fois : 2 ens.", 10),
    ]


def test_an_even_split_is_one_group() -> None:
    assert _texts(_view(88))[0] == (1, "8 fois : 9 m, 2 ens.", 80)


def test_flat_rows_leave_out_the_selvedges_and_purl_back() -> None:
    view = _view(92, flat=True)

    assert _texts(view)[:2] == [
        (1, "4 fois : 9 m, 2 ens., 10 m, 2 ens.", 86),
        (2, "tout à l’envers", None),
    ]
    assert "lisières" in view.help
    assert "lisières" not in _view(92).help


@pytest.mark.parametrize("stitches", range(32, 161))
def test_the_written_rounds_use_and_leave_every_stitch(stitches: int) -> None:
    """Relire le texte comme une tricoteuse redonne chaque compte du moteur."""
    count = stitches
    for _, text, left in _texts(_view(stitches)):
        if left is None:
            continue
        used, made = _read(text)
        assert used == count
        assert made == left
        count = left


def _read(text: str) -> tuple[int, int]:
    used = made = 0
    for group in text.split(", puis "):
        times, _, body = group.rpartition(" fois : ")
        for part in re.split(r", ", body):
            if part == "2 ens.":
                stitches, kept = 2, 1
            else:
                stitches = kept = int(part.removesuffix(" m"))
            used += int(times or 1) * stitches
            made += int(times or 1) * kept
    return used, made
