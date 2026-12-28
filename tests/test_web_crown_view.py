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


def _summary(view: CrownView) -> list[tuple[str, str]]:
    return [(line.rounds, line.text.replace("\u00a0", " ")) for line in view.summary]


def test_the_flat_rhythm_decreases_on_right_side_rows_only() -> None:
    assert _summary(_view(92, flat=True)) == [
        ("Rangs 1 à 17", "8 diminutions réparties, tous les 2 rangs dès le rang 1"),
        ("Rang 19", "2 mailles ensemble sur tout le rang, sauf les lisières"),
    ]


def test_the_smallest_crown_has_no_rhythm_to_repeat() -> None:
    assert _summary(_view(32)) == [
        ("Rang 1", "8 diminutions réparties"),
        ("Rang 2", "encore 8 diminutions"),
        ("Rang 3", "2 mailles ensemble sur tout le rang"),
    ]


@pytest.mark.parametrize("flat", [False, True])
@pytest.mark.parametrize("stitches", range(32, 161))
def test_the_summary_names_every_round_that_decreases(stitches: int, flat: bool) -> None:
    view = _view(stitches, flat=flat)
    named: list[int] = []
    for rounds, _ in _summary(view):
        first, *last = (int(number) for number in re.findall(r"\d+", rounds))
        named += range(first, (last or [first])[0] + 1, 2)

    assert named == [line.number for line in view.rounds if line.left is not None]


def test_unequal_parts_are_explained_only_when_they_happen() -> None:
    assert "une maille de plus" in _view(92).help
    assert "une maille de plus" not in _view(88).help


def test_an_even_split_is_one_group() -> None:
    assert _texts(_view(88))[0] == (1, "8 fois : 9 m, 2 ens.", 80)


def test_flat_rows_leave_out_the_selvedges_and_purl_back() -> None:
    view = _view(92, flat=True)

    assert _texts(view)[:2] == [
        (1, "4 fois : 9 m, 2 ens., 10 m, 2 ens.", 86),
        (2, "tout à l’envers", None),
    ]
    assert "2 mailles de lisière" in view.help
    assert "« reste » les compte" in view.help
    assert "lisière" not in _view(92).help


def test_equal_groups_are_gathered() -> None:
    assert _texts(_view(90))[0] == (1, "2 fois : [3 fois (9 m, 2 ens.), 10 m, 2 ens.]", 82)


@pytest.mark.parametrize("flat", [False, True])
@pytest.mark.parametrize("stitches", range(32, 161))
def test_the_written_rounds_use_and_leave_every_stitch(stitches: int, flat: bool) -> None:
    """Relire le texte comme une tricoteuse redonne chaque compte du moteur."""
    selvedges = 2 if flat else 0
    count = stitches
    for _, text, left in _texts(_view(stitches, flat=flat)):
        if left is None:
            continue
        used, made = _read(text)
        assert used == count
        assert made + selvedges == left
        count = made


def _read(text: str) -> tuple[int, int]:
    """Mailles prises et mailles laissées, répétitions comprises."""
    times, _, group = text.rpartition(" fois : ")
    unfolded = re.sub(
        r"(\d+) fois \(([^)]*)\)",
        lambda found: ", ".join([found[2]] * int(found[1])),
        group.strip("[]"),
    )
    parts = unfolded.split(", ")
    together = parts.count("2 ens.")
    worked = sum(int(part.removesuffix(" m")) for part in parts if part != "2 ens.")
    repeats = int(times or 1)
    return repeats * (worked + 2 * together), repeats * (worked + together)
