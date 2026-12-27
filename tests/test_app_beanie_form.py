"""Des réponses de l’écran au bonnet calculé (CLA-209, ADR 0041)."""

from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from knitproof.app.beanie_form import (
    SIZE_LABELS,
    AnswerProblem,
    BeanieAnswers,
    CalculatedBeanie,
    FormField,
    ValueOrigin,
    beanie_choices,
    calculate_beanie,
    keeps_proposed_model,
    proposed_answers,
    shown_cm,
    with_proposed_height,
)
from knitproof.domain.ease import EdgeStitch
from knitproof.domain.needle import NeedleKind

ANSWERS = BeanieAnswers(
    size="child-3-10-ans",
    head="48",
    stitches="20",
    washed="yes",
    needle="4",
    height="21,6",
    height_for="child-3-10-ans",
    folded="yes",
    brim="5",
    edge="2/2",
    fit="proposed",
    needle_kind="double_pointed",
)


def _calculated(**changes: str) -> CalculatedBeanie:
    found = calculate_beanie(ANSWERS.model_copy(update=changes))
    assert isinstance(found, CalculatedBeanie), found
    return found


def _problems(**changes: str) -> dict[FormField, str]:
    found = calculate_beanie(ANSWERS.model_copy(update=changes))
    assert not isinstance(found, CalculatedBeanie)
    assert all(isinstance(problem, AnswerProblem) for problem in found)
    return {problem.field: problem.text for problem in found}


def test_the_choices_come_from_the_library_without_preemies() -> None:
    choices = beanie_choices()

    assert [size.id for size in choices.sizes] == list(SIZE_LABELS)
    assert not any("preemie" in size.id for size in choices.sizes)
    child = next(size for size in choices.sizes if size.id == "child-3-10-ans")
    assert child.height.in_cm == Decimal("21.59")
    assert shown_cm(child.height) == "21,6"


def test_the_example_of_the_mockup() -> None:
    found = _calculated()
    plan = found.calc.report.result

    assert plan is not None
    assert plan.cast_on == 92
    assert found.calc.cast_on is not None
    assert found.calc.cast_on.finished_cm == Decimal(46)
    assert plan.brim_cm == Decimal(10)
    assert round(plan.body_end_cm, 1) == Decimal("20.9")
    assert len(plan.crown.rounds) == 17
    assert plan.crown.decrease_rounds == 10
    assert found.closing_stitches == 10


def test_each_value_keeps_its_origin() -> None:
    found = _calculated()

    assert found.head_cm.origin is ValueOrigin.MEASUREMENT
    assert found.stitches_per_10_cm.origin is ValueOrigin.SWATCH
    assert (found.height_cm.value, found.height_cm.origin) == (
        Decimal("21.59"),
        ValueOrigin.REFERENCE,
    )
    assert found.height_cm.to_verify is True
    assert found.reduction_cm.value == Decimal("2.4")
    assert found.reduction_cm.origin is ValueOrigin.PROPOSED
    assert found.brim_cm.origin is ValueOrigin.PROPOSED
    assert found.stitch_multiple.origin is ValueOrigin.PROPOSED
    assert found.rows_per_10_cm is not None
    assert found.rows_per_10_cm.origin is ValueOrigin.REFERENCE
    assert found.rows_per_10_cm.reference == "DROPS Children 49-25"


def test_a_changed_value_becomes_a_choice() -> None:
    found = _calculated(height="20", brim="4", edge="1/1")

    assert (found.height_cm.value, found.height_cm.origin) == (Decimal(20), ValueOrigin.CHOICE)
    assert found.height_cm.to_verify is False
    assert found.brim_cm.origin is ValueOrigin.CHOICE
    assert found.stitch_multiple.origin is ValueOrigin.CHOICE
    assert found.edge is EdgeStitch.RIB_1X1


def test_an_untouched_height_follows_the_size() -> None:
    """La page sans JavaScript garde la hauteur proposée pour une autre taille."""
    found = _calculated(size="adult-woman", head="56")

    assert found.height_cm.value == Decimal("27.94")
    assert found.height_cm.origin is ValueOrigin.REFERENCE


def test_measured_rows_replace_the_estimate() -> None:
    found = _calculated(rows="28")

    assert found.rows_per_10_cm is not None
    assert found.rows_per_10_cm.value == Decimal(28)
    assert found.rows_per_10_cm.origin is ValueOrigin.SWATCH


def test_a_thick_yarn_gets_its_cast_on_and_the_question() -> None:
    found = _calculated(stitches="14", needle="6")

    assert found.rows_per_10_cm is None
    assert found.calc.report.result is None
    assert found.calc.cast_on is not None
    assert found.calc.cast_on.stitches == 64
    assert found.closing_stitches is None


def test_fewer_centimetres_than_the_head() -> None:
    found = _calculated(fit="less", less="3")

    assert found.reduction_cm.value == Decimal(3)
    assert found.reduction_cm.origin is ValueOrigin.CHOICE


def test_a_loved_beanie_gives_the_reduction() -> None:
    found = _calculated(fit="loved", loved="46")

    assert found.reduction_cm.value == Decimal(2)
    assert found.reduction_cm.origin is ValueOrigin.MEASUREMENT


def test_straight_needles_work_flat_and_close_the_selvedges() -> None:
    found = _calculated(needle_kind="straight")

    assert found.needle.kind is NeedleKind.STRAIGHT
    assert found.calc.flat is not None
    plan = found.calc.report.result
    assert plan is not None
    assert found.closing_stitches == plan.crown.remaining + found.calc.flat.selvedges


def test_an_unwashed_swatch_is_said() -> None:
    assert _calculated(washed="no").washed is False


def test_an_empty_form_names_the_five_questions_in_order() -> None:
    found = calculate_beanie(proposed_answers())

    assert not isinstance(found, CalculatedBeanie)
    assert [problem.field for problem in found] == [
        FormField.SIZE,
        FormField.HEAD,
        FormField.STITCHES,
        FormField.WASHED,
        FormField.NEEDLE,
    ]


@pytest.mark.parametrize("head", ["", "abc", "-48", "0", "48,25", "480", "1e9", "NaN", "٤٨"])
def test_an_unreadable_head_is_refused(head: str) -> None:
    assert list(_problems(head=head)) == [FormField.HEAD]


@pytest.mark.parametrize("head", ["48,5", "48.5", " 48,5 "])
def test_comma_and_dot_are_both_read(head: str) -> None:
    assert _calculated(head=head).head_cm.value == Decimal("48.5")


@pytest.mark.parametrize(
    ("field", "changes"),
    [
        (FormField.SIZE, {"size": "preemie-1"}),
        (FormField.WASHED, {"washed": "maybe"}),
        (FormField.NEEDLE, {"needle": "x"}),
        (FormField.HEIGHT, {"height": "x"}),
        (FormField.BRIM, {"brim": "30"}),
        (FormField.EDGE, {"edge": "3/3"}),
        (FormField.FIT, {"fit": "x"}),
        (FormField.LESS, {"fit": "less"}),
        (FormField.LESS, {"fit": "less", "less": "50"}),
        (FormField.LOVED, {"fit": "loved"}),
        (FormField.NEEDLE_KIND, {"needle_kind": "x"}),
        (FormField.ROWS, {"rows": "x"}),
    ],
)
def test_each_problem_names_its_field(field: FormField, changes: dict[str, str]) -> None:
    assert list(_problems(**changes)) == [field]


def test_the_proposed_model_is_kept_until_it_changes() -> None:
    assert keeps_proposed_model(proposed_answers())
    assert keeps_proposed_model(ANSWERS)
    assert not keeps_proposed_model(ANSWERS.model_copy(update={"brim": "4"}))
    assert not keeps_proposed_model(ANSWERS.model_copy(update={"height": "20"}))


def test_the_form_shows_the_height_of_the_chosen_size() -> None:
    changed = with_proposed_height(ANSWERS.model_copy(update={"size": "adult-woman"}))
    chosen = with_proposed_height(ANSWERS.model_copy(update={"height": "20"}))

    assert (changed.height, changed.height_for) == ("27,9", "adult-woman")
    assert chosen.height == "20"


_NUMBERS = st.decimals(min_value="0.1", max_value="99.9", places=1).map(str)


@given(
    size=st.sampled_from(list(SIZE_LABELS)),
    head=_NUMBERS,
    stitches=_NUMBERS,
    washed=st.sampled_from(["yes", "no"]),
    needle=_NUMBERS,
    height=st.one_of(st.just(""), _NUMBERS),
    brim=_NUMBERS,
    edge=st.sampled_from(["1/1", "2/2"]),
    fit=st.sampled_from(["proposed", "less", "loved"]),
    less=_NUMBERS,
    loved=_NUMBERS,
    needle_kind=st.sampled_from([kind.value for kind in NeedleKind]),
    rows=st.one_of(st.just(""), _NUMBERS),
)
def test_readable_answers_always_give_a_cast_on_or_a_problem(**written: str) -> None:
    found = calculate_beanie(BeanieAnswers.model_validate(written))

    if isinstance(found, CalculatedBeanie):
        assert found.calc.cast_on is not None
    else:
        assert found
