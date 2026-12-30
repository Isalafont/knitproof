"""Valeurs proposées par l’écran de calcul et jauge en rangs estimée (CLA-209, ADR 0041)."""

import datetime
from decimal import Decimal

import pytest
from pydantic import ValidationError

from knitproof.domain.ease import EdgeStitch
from knitproof.domain.measure import Length, LengthUnit, SwatchMeasurement
from knitproof.domain.needle import NeedleKind
from knitproof.domain.proposal import BeanieProposal, RowGaugeReference
from knitproof.domain.provenance import SourceKind
from knitproof.engine.gauge import estimated_rows
from knitproof.library.loader import load_library

CM_10 = Length(value=Decimal(10), unit=LengthUnit.CM)


def _reference() -> RowGaugeReference:
    [found] = load_library().entries_of(RowGaugeReference)
    return found


def _swatch(stitches: str, width: Length = CM_10) -> SwatchMeasurement:
    return SwatchMeasurement(stitches=Decimal(stitches), width=width)


def test_the_proposed_beanie_is_a_decision_of_the_person() -> None:
    [found] = load_library().entries_of(BeanieProposal)

    assert found.brim_height.length == Length(value=Decimal(5), unit=LengthUnit.CM)
    assert found.folded_brim is True
    assert found.edge is EdgeStitch.RIB_2X2
    assert found.needle_kind is NeedleKind.DOUBLE_POINTED
    assert found.source.kind is SourceKind.PERSON_DECISION


def test_the_row_gauge_comes_from_its_pattern_and_stays_to_verify() -> None:
    found = _reference()

    assert found.rows == Decimal(30)
    assert found.height.length == CM_10
    assert found.source.reference == "DROPS Children 49-25"
    assert found.source.to_verify is True


@pytest.mark.parametrize("stitches", ["20", "22", "24"])
def test_a_close_swatch_borrows_the_row_gauge(stitches: str) -> None:
    assert estimated_rows(_swatch(stitches), (_reference(),)) == _reference()


@pytest.mark.parametrize("stitches", ["14", "19.9", "24.1", "30"])
def test_a_distant_swatch_borrows_nothing(stitches: str) -> None:
    assert estimated_rows(_swatch(stitches), (_reference(),)) is None


def test_the_swatch_is_compared_over_10_cm() -> None:
    width = Length(value=Decimal(5), unit=LengthUnit.CM)

    assert estimated_rows(_swatch("11", width), (_reference(),)) == _reference()


def test_a_reversed_range_is_refused() -> None:
    with pytest.raises(ValidationError, match="min_stitches_per_10_cm"):
        RowGaugeReference.model_validate(
            {
                "id": "x",
                "rows": "30",
                "height": {"value": "10", "unit": "cm"},
                "min_stitches_per_10_cm": "24",
                "max_stitches_per_10_cm": "20",
                "source": {
                    "kind": "reference_measurement",
                    "reference": "x",
                    "read_on": datetime.date(2026, 12, 27),
                },
            }
        )
