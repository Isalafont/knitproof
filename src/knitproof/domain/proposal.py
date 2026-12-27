"""Ce que knitproof propose quand la personne ne le dit pas (CLA-209, ADR 0041)."""

from typing import Self

from pydantic import model_validator

from knitproof.domain.ease import EdgeStitch
from knitproof.domain.measure import PlainDecimal
from knitproof.domain.needle import NeedleKind
from knitproof.domain.provenance import SourcedEntry
from knitproof.domain.reference import ReferenceLength


class BeanieProposal(SourcedEntry):
    """Le modèle de bonnet proposé : bord, côtes et aiguilles, tous modifiables."""

    brim_height: ReferenceLength
    folded_brim: bool
    edge: EdgeStitch
    needle_kind: NeedleKind


class RowGaugeReference(SourcedEntry):
    """Une jauge en rangs publiée, et les échantillons assez proches pour s’en servir."""

    rows: PlainDecimal
    height: ReferenceLength
    min_stitches_per_10_cm: PlainDecimal
    max_stitches_per_10_cm: PlainDecimal

    @model_validator(mode="after")
    def _the_range_is_ordered(self) -> Self:
        if self.min_stitches_per_10_cm > self.max_stitches_per_10_cm:
            raise ValueError("min_stitches_per_10_cm ne peut pas dépasser max_stitches_per_10_cm")
        return self
