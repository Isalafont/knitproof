"""Propriétés de la calotte en rond (CLA-68, CLA-209, ADR 0019 et 0042)."""

import datetime

from hypothesis import given
from hypothesis import strategies as st

from knitproof.domain.construction import CrownRule
from knitproof.domain.pattern import Op, Pattern, Repeat, Round, Stitch, Work
from knitproof.domain.provenance import SourceKind
from knitproof.engine.crown import crown_plan
from knitproof.engine.verification import verify

RULE = CrownRule.model_validate(
    {
        "id": "calotte",
        "source": {
            "kind": SourceKind.PERSON_DECISION,
            "reference": "Isabelle, ADR 0019",
            "read_on": datetime.date(2026, 11, 2),
        },
        "decreases_per_round": 8,
        "last_round_below": 24,
        "min_cast_on": 32,
        "every_round_last": 3,
    }
)
STITCHES = st.integers(min_value=32, max_value=400)


@given(stitches=STITCHES)
def test_the_crown_has_twice_the_decrease_rounds_minus_three(stitches: int) -> None:
    crown = crown_plan(stitches, RULE)

    assert crown.round_count == 2 * crown.decrease_rounds - 3
    assert sum(1 for r in crown.rounds if Stitch.K2TOG in _kinds(r)) == crown.decrease_rounds


@given(stitches=STITCHES)
def test_the_last_round_leaves_8_to_12_stitches(stitches: int) -> None:
    assert 8 <= crown_plan(stitches, RULE).remaining <= 12


@given(stitches=STITCHES)
def test_the_remainder_is_spread_by_the_formula_on_the_quarters(stitches: int) -> None:
    crown = crown_plan(stitches, RULE)
    count = stitches
    for round_ in crown.rounds[:-1]:
        if Stitch.K2TOG in _kinds(round_):
            expected = [
                count // 4 + (i + 1) * (count % 4) // 4 - i * (count % 4) // 4 for i in range(4)
            ]
            assert [sum(op.consumes for op in quarter) for quarter in _quarters(round_)] == expected
            count -= 8


@given(stitches=STITCHES, flat=st.booleans())
def test_each_line_keeps_2_stitches_between_mirrored_decreases(stitches: int, flat: bool) -> None:
    """Chaque quart s’ouvre par « 1 m, ssk » et se ferme par « k2tog, 1 m » (ADR 0042)."""
    crown = crown_plan(stitches, RULE, flat=flat)
    for round_ in crown.rounds[:-1]:
        if round_.stated_count is None:
            continue
        quarters = _quarters(round_)
        assert len(quarters) == 4
        for quarter in quarters:
            assert quarter[:2] == (Work(work=1), Stitch.SSK)
            assert quarter[-2:] == (Stitch.K2TOG, Work(work=1))


@given(stitches=STITCHES)
def test_the_crown_passes_verification(stitches: int) -> None:
    crown = crown_plan(stitches, RULE)

    assert verify(Pattern(cast_on=stitches, rounds=crown.rounds)) == []


def _kinds(round_: Round) -> set[object]:
    kinds: set[object] = set()
    for op in round_.ops:
        if isinstance(op, Repeat):
            kinds.update(op.repeat.body)
        else:
            kinds.add(op)
    return kinds


def _quarters(round_: Round) -> list[tuple[Op, ...]]:
    """Les quarts du rang, chacun déplié ; les lisières restent hors des répétitions."""
    return [
        op.repeat.body
        for op in round_.ops
        if isinstance(op, Repeat)
        for _ in range(op.repeat.times)
    ]
