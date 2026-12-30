"""Les diminutions écrites rang par rang (CLA-209, règles des ADR 0019 et 0042)."""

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
        (1, "4 fois : 1 m, surjet simple, 17 m, 2 ens., 1 m", 84),
        (2, "tout à l’endroit", None),
        (3, "4 fois : 1 m, surjet simple, 15 m, 2 ens., 1 m", 76),
    ]
    assert found[-3:] == [
        (15, "4 fois : 1 m, surjet simple, 3 m, 2 ens., 1 m", 28),
        (16, "4 fois : 1 m, surjet simple, 1 m, 2 ens., 1 m", 20),
        (17, "10 fois : 2 ens.", 10),
    ]


def _summary(view: CrownView) -> list[tuple[str, str, int]]:
    return [(line.rounds, line.text, line.left) for line in view.summary]


def test_the_rhythm_of_the_example() -> None:
    assert _summary(_view(92)) == [
        (
            "Rangs 1 à 15",
            "8 diminutions par rang, un rang sur deux dès le premier. "
            "Les autres rangs tout à l’endroit.",
            28,
        ),
        ("Rang 16", "8 diminutions, aux marqueurs.", 20),
        ("Rang 17", "2 mailles ensemble sur tout le rang.", 10),
    ]


def test_the_flat_rhythm_decreases_on_right_side_rows_only() -> None:
    assert _summary(_view(92, flat=True)) == [
        (
            "Rangs 1 à 17",
            "8 diminutions par rang, un rang sur deux dès le premier. "
            "Les autres rangs tout à l’envers.",
            22,
        ),
        ("Rang 19", "2 mailles ensemble sur tout le rang, sauf les lisières.", 12),
    ]


def test_the_smallest_crown_has_no_rhythm_to_repeat() -> None:
    assert _summary(_view(32)) == [
        ("Rang 1", "8 diminutions, aux marqueurs.", 24),
        ("Rang 2", "8 diminutions, aux marqueurs.", 16),
        ("Rang 3", "2 mailles ensemble sur tout le rang.", 8),
    ]


def test_a_lone_last_stitch_is_said() -> None:
    assert _summary(_view(91))[-1] == (
        "Rang 17",
        "2 mailles ensemble sur tout le rang, la dernière maille seule à l’endroit.",
        10,
    )


@pytest.mark.parametrize("flat", [False, True])
@pytest.mark.parametrize("stitches", range(32, 161))
def test_the_summary_alone_gives_the_same_counts(stitches: int, flat: bool) -> None:
    """Suivre le résumé sans déplier redonne les rangs et les comptes du détail."""
    view = _view(stitches, flat=flat)
    detail = {line.number: line.left for line in view.rounds if line.left is not None}
    selvedges = 2 if flat else 0
    count = stitches
    followed: dict[int, int] = {}
    for rounds, text, left in _summary(view):
        first, *last = (int(number) for number in re.findall(r"\d+", rounds))
        for number in range(first, (last or [first])[0] + 1, 2):
            count = count - 8 if text.startswith("8 ") else (count + 1) // 2
            followed[number] = count + selvedges
        assert count + selvedges == left

    assert followed == detail


def test_unequal_parts_are_explained_only_when_they_happen() -> None:
    assert "une maille de plus" in _view(90).help
    assert "une maille de plus" not in _view(92).help


def test_an_even_split_is_one_group() -> None:
    assert _texts(_view(88))[0] == (1, "4 fois : 1 m, surjet simple, 16 m, 2 ens., 1 m", 80)


def test_flat_rows_leave_out_the_selvedges_and_purl_back() -> None:
    view = _view(92, flat=True)

    assert _texts(view)[:2] == [
        (1, "4 fois : 1 m, surjet simple, 17 m, 2 ens., 1 m", 86),
        (2, "tout à l’envers", None),
    ]
    assert "2 mailles de lisière" in view.help
    assert "« reste » les compte" in view.help
    assert "lisière" not in _view(92).help


def test_unequal_quarters_run_on_without_splitting_the_stitches_of_a_line() -> None:
    assert _texts(_view(90))[0] == (
        1,
        "2 fois : 1 m, surjet simple, 16 m, 2 ens., 2 m, surjet simple, 17 m, 2 ens., 1 m",
        82,
    )


def test_equal_quarters_are_gathered() -> None:
    assert _texts(_view(89))[0] == (
        1,
        "3 fois (1 m, surjet simple, 16 m, 2 ens., 1 m), 1 m, surjet simple, 17 m, 2 ens., 1 m",
        81,
    )


def _placement(view: CrownView) -> str:
    return view.placement.replace("\u00a0", " ")


def test_the_markers_carry_the_mirrored_decreases() -> None:
    assert _placement(_view(92)) == (
        "Placez 4 marqueurs, le premier au début du rang, un toutes les 23 m. "
        "Avant chaque marqueur : 2 ens., 1 m. Après chaque marqueur : 1 m, surjet simple."
    )
    assert "en comptant 22, 23, 22 puis 23 m jusqu’à la fin du rang" in _placement(_view(90))
    assert "puis 23 m jusqu’à la dernière lisière" in _placement(_view(90, flat=True))


def test_flat_markers_leave_the_selvedges_out() -> None:
    assert _placement(_view(92, flat=True)) == (
        "Après la première lisière, placez 3 marqueurs, un toutes les 23 m. "
        "Avant chaque marqueur et avant la dernière lisière : 2 ens., 1 m. "
        "Après chaque marqueur et après la première lisière : 1 m, surjet simple."
    )


def test_the_glossary_tells_how_to_knit_each_decrease() -> None:
    entries = [
        (e.term.replace("\u00a0", " "), e.how.replace("\u00a0", " ")) for e in _view(92).glossary
    ]

    assert entries == [
        (
            "2 ens. (2 mailles ensemble)",
            "Piquez l’aiguille droite dans 2 mailles à la fois, comme pour une maille à "
            "l’endroit, et tricotez-les ensemble. Il reste 1 maille, qui penche à droite.",
        ),
        (
            "Surjet simple",
            "Glissez 1 maille sur l’aiguille droite comme pour la tricoter à l’endroit, sans la "
            "tricoter. Tricotez la maille suivante à l’endroit, puis passez la maille glissée "
            "par-dessus. Il reste 1 maille, qui penche à gauche.",
        ),
    ]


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
    decreases = {"2 ens.", "surjet simple"}
    together = sum(part in decreases for part in parts)
    worked = sum(int(part.removesuffix(" m")) for part in parts if part not in decreases)
    repeats = int(times or 1)
    return repeats * (worked + 2 * together), repeats * (worked + together)
