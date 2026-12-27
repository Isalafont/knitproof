"""L’écran de calcul : des réponses de la personne au bonnet calculé (CLA-209, ADR 0041).

Les réponses arrivent en texte. Une réponse illisible donne un message rattaché à son champ ;
une valeur que la personne ne change pas garde son origine (« Proposé » ou « Référence »).
"""

import re
from collections.abc import Mapping
from decimal import Decimal
from enum import StrEnum
from functools import lru_cache

from pydantic import BaseModel, ConfigDict

from knitproof.app.baseline_judge import TOLERANCE_CM
from knitproof.app.beanie import BeanieCalc, calc_request
from knitproof.app.beanie_reading import EDGE_MULTIPLES, ReadEdge
from knitproof.app.beanie_request import (
    BeanieRequest,
    EnteredEase,
    EnteredLength,
    EnteredStitchMultiple,
    Origin,
    RequestSwatch,
    RequestSwatchMeasurement,
    RowsSource,
)
from knitproof.domain.construction import CrownRule
from knitproof.domain.ease import BaseEase, EaseOutcome, EaseSource, EaseUnit, EdgeStitch, Fit
from knitproof.domain.measure import EXACT, Length, LengthUnit, SwatchMeasurement
from knitproof.domain.needle import (
    KnittingMethod,
    Needle,
    NeedleKind,
    NeedleSize,
    NeedleSystem,
)
from knitproof.domain.proposal import BeanieProposal, RowGaugeReference
from knitproof.domain.reference import Quantity, ReferenceMeasurement
from knitproof.domain.yarn import Yarn
from knitproof.engine.ease import propose_ease
from knitproof.engine.gauge import estimated_rows
from knitproof.library.loader import Library, load_library

# Les lignes de la table Knit Picks offertes à « Pour qui ? » ; jamais les prématurés
# (ADR 0031, point 7).
SIZE_LABELS: Mapping[str, str] = {
    "newborn": "Nouveau-né",
    "baby-3-6-mois": "Bébé, 3 à 6 mois",
    "baby-6-12-mois": "Bébé, 6 à 12 mois",
    "toddler-12-mois-3-ans": "Enfant, 12 mois à 3 ans",
    "child-3-10-ans": "Enfant, 3 à 10 ans",
    "pre-teens-and-teens": "Préado ou ado",
    "adult-woman": "Femme",
    "adult-man": "Homme",
}

EDGES: Mapping[str, EdgeStitch] = {"2/2": EdgeStitch.RIB_2X2, "1/1": EdgeStitch.RIB_1X1}

# Au-delà, le multiple de mailles a trop écarté le tour fini du tour visé pour le dire « comme
# prévu » : la même tolérance que l’évaluation (ADR 0035).
_CLOSE_CM = TOLERANCE_CM

_GAUGE_WIDTH = Length(value=Decimal(10), unit=LengthUnit.CM)
_ONE_DECIMAL = re.compile(r"[0-9]{1,2}(?:[.,][0-9])?")
_TWO_DECIMALS = re.compile(r"[0-9]{1,2}(?:[.,][0-9]{1,2})?")


class FormField(StrEnum):
    """Les champs du formulaire, nommés comme dans la page."""

    SIZE = "size"
    HEAD = "head"
    STITCHES = "stitches"
    WASHED = "washed"
    NEEDLE = "needle"
    HEIGHT = "height"
    BRIM = "brim"
    EDGE = "edge"
    FIT = "fit"
    LESS = "less"
    LOVED = "loved"
    NEEDLE_KIND = "needle_kind"
    ROWS = "rows"


class FitChoice(StrEnum):
    """Comment le bonnet doit tenir : jamais un pourcentage demandé (ADR 0031, point 6)."""

    PROPOSED = "proposed"
    LESS = "less"
    LOVED = "loved"


class BeanieAnswers(BaseModel):
    """Les réponses telles qu’écrites ; vide, une réponse manque ou garde la proposition.

    `height_for` retient la ligne pour laquelle `height` a été proposée : une hauteur restée
    telle quelle suit « Pour qui ? », même sans JavaScript.
    """

    model_config = ConfigDict(frozen=True, extra="ignore")

    size: str = ""
    head: str = ""
    stitches: str = ""
    washed: str = ""
    needle: str = ""
    height: str = ""
    height_for: str = ""
    folded: str = ""
    brim: str = ""
    edge: str = ""
    fit: str = FitChoice.PROPOSED
    less: str = ""
    loved: str = ""
    needle_kind: str = ""
    rows: str = ""


class AnswerProblem(BaseModel):
    """Une réponse à corriger : son champ, et ce qu’il faut écrire."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    field: FormField
    text: str


class SizeOption(BaseModel):
    """Une réponse possible à « Pour qui ? », avec la hauteur que sa ligne propose."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str
    label: str
    height: Length
    reference: str


class BeanieChoices(BaseModel):
    """Ce que le formulaire offre : les tailles, et le modèle proposé."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    sizes: tuple[SizeOption, ...]
    proposal: BeanieProposal


class ValueOrigin(StrEnum):
    """D’où vient une valeur montrée au résultat."""

    MEASUREMENT = "measurement"
    SWATCH = "swatch"
    REFERENCE = "reference"
    PROPOSED = "proposed"
    CHOICE = "choice"


class TracedValue(BaseModel):
    """Une valeur d’entrée du calcul, avec son origine et, s’il y en a une, sa source."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    value: Decimal
    origin: ValueOrigin
    to_verify: bool = False
    reference: str | None = None


class CalculatedBeanie(BaseModel):
    """Le bonnet calculé et l’origine de chaque entrée, à côté de la demande (ADR 0041)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    size: SizeOption
    washed: bool
    folded: bool
    edge: EdgeStitch
    needle: Needle
    needle_kind_origin: ValueOrigin
    head_cm: TracedValue
    stitches_per_10_cm: TracedValue
    height_cm: TracedValue
    rows_per_10_cm: TracedValue | None
    reduction_cm: TracedValue
    brim_cm: TracedValue
    stitch_multiple: TracedValue
    enough_stitches: bool
    calc: BeanieCalc

    @property
    def close_to_target(self) -> bool:
        """Vrai si le tour fini suit le tour visé, au multiple de mailles près."""
        cast_on = self.calc.cast_on
        if cast_on is None:
            return False
        return abs(EXACT.subtract(cast_on.finished_cm, cast_on.target.in_cm)) <= _CLOSE_CM

    @property
    def closing_stitches(self) -> int | None:
        """Les mailles à fermer en haut, lisières comprises à plat."""
        plan = self.calc.report.result
        if plan is None:
            return None
        selvedges = 0 if self.calc.flat is None else self.calc.flat.selvedges
        return plan.crown.remaining + selvedges


class _Reader:
    """Lit les réponses une à une et garde les problèmes, dans l’ordre du formulaire."""

    def __init__(self) -> None:
        self.problems: list[AnswerProblem] = []

    def refuse(self, field: FormField, text: str) -> None:
        self.problems.append(AnswerProblem(field=field, text=text))

    def number(self, field: FormField, text: str, form: re.Pattern[str], help_text: str) -> Decimal:
        """Le nombre écrit, ou zéro et un problème : zéro n’est jamais une réponse admise."""
        written = text.strip()
        value = Decimal(written.replace(",", ".")) if form.fullmatch(written) else Decimal(0)
        if value == 0:
            self.refuse(field, help_text)
        return value

    def option[OptionT](
        self, field: FormField, text: str, options: Mapping[str, OptionT], help_text: str
    ) -> OptionT | None:
        found = options.get(text)
        if found is None:
            self.refuse(field, help_text)
        return found


@lru_cache(maxsize=1)
def _library() -> Library:
    return load_library()


@lru_cache(maxsize=1)
def beanie_choices() -> BeanieChoices:
    """Les tailles dans l’ordre de `SIZE_LABELS` et le modèle proposé, lus dans la bibliothèque."""
    rows = {
        row.id: row
        for row in _library().entries_of(ReferenceMeasurement)
        if row.quantity is Quantity.HEIGHT
    }
    [proposal] = _library().entries_of(BeanieProposal)
    return BeanieChoices(
        sizes=tuple(_size_option(rows[key], label) for key, label in SIZE_LABELS.items()),
        proposal=proposal,
    )


def _size_option(row: ReferenceMeasurement, label: str) -> SizeOption:
    if row.value is None:
        raise ValueError(f"{row.id} : une hauteur est attendue")
    return SizeOption(
        id=row.id, label=label, height=row.value.length, reference=row.source.reference
    )


def proposed_answers() -> BeanieAnswers:
    """Le formulaire avant toute réponse : le modèle proposé, et rien d’autre."""
    proposal = beanie_choices().proposal
    [edge] = (label for label, stitch in EDGES.items() if stitch is proposal.edge)
    return BeanieAnswers(
        folded="yes" if proposal.folded_brim else "",
        brim=shown_cm(proposal.brim_height.length),
        edge=edge,
        needle_kind=proposal.needle_kind,
    )


def keeps_proposed_model(answers: BeanieAnswers) -> bool:
    """Vrai si la personne n’a rien changé au modèle proposé, hauteur comprise."""
    proposed = proposed_answers()
    return (
        _keeps_proposed_height(answers)
        and (answers.folded, answers.edge, answers.fit, answers.needle_kind)
        == (proposed.folded, proposed.edge, proposed.fit, proposed.needle_kind)
        and answers.brim.strip() == proposed.brim
    )


def with_proposed_height(answers: BeanieAnswers) -> BeanieAnswers:
    """Les réponses à réafficher : une hauteur laissée telle quelle suit « Pour qui ? »."""
    if not _keeps_proposed_height(answers):
        return answers
    found = _proposed_heights().get(answers.size, "")
    return answers.model_copy(update={"height": found, "height_for": answers.size})


def shown_cm(length: Length) -> str:
    """Une hauteur proposée comme le champ l’affiche : une décimale, à la virgule."""
    return format(length.in_cm.quantize(Decimal("0.1")).normalize(), "f").replace(".", ",")


def calculate_beanie(answers: BeanieAnswers) -> CalculatedBeanie | tuple[AnswerProblem, ...]:
    """Le bonnet calculé, ou les réponses à corriger, toutes d’un coup."""
    choices = beanie_choices()
    reader = _Reader()
    size = reader.option(
        FormField.SIZE,
        answers.size,
        {option.id: option for option in choices.sizes},
        "Choisissez pour qui est le bonnet.",
    )
    head = reader.number(
        FormField.HEAD,
        answers.head,
        _ONE_DECIMAL,
        "Écrivez le tour de tête en cm, avec une décimale au plus : 48 ou 48,5.",
    )
    stitches = reader.number(
        FormField.STITCHES,
        answers.stitches,
        _ONE_DECIMAL,
        "Écrivez le nombre de mailles comptées sur 10 cm : 20 ou 20,5.",
    )
    washed = reader.option(
        FormField.WASHED,
        answers.washed,
        {"yes": True, "no": False},
        "Dites si votre échantillon est lavé et séché.",
    )
    needle_mm = reader.number(
        FormField.NEEDLE,
        answers.needle,
        _TWO_DECIMALS,
        "Écrivez la taille des aiguilles en mm : 4 ou 3,75.",
    )
    height = _height(reader, answers, size)
    folded = answers.folded == "yes"
    brim = _brim(reader, answers, folded, height)
    edge = reader.option(
        FormField.EDGE, answers.edge, EDGES, "Choisissez les côtes du bord : 2/2 ou 1/1."
    )
    ease = _ease(reader, answers, head, edge)
    kind = reader.option(
        FormField.NEEDLE_KIND,
        answers.needle_kind,
        {str(kind.value): kind for kind in NeedleKind},
        "Choisissez un type d’aiguilles.",
    )
    rows = _measured_rows(reader, answers)
    if (
        reader.problems
        or size is None
        or washed is None
        or edge is None
        or kind is None
        or height is None
        or ease is None
    ):
        return tuple(reader.problems)
    gauge = _gauge(stitches, rows)
    needle = Needle(size=NeedleSize(system=NeedleSystem.MM, original=str(needle_mm)), kind=kind)
    multiple = EDGE_MULTIPLES[ReadEdge(edge.value)]
    request = BeanieRequest(
        head_circumference=_entered(head, Origin.MEASURED),
        ease=ease.entered,
        swatch=RequestSwatch(
            stitch=EdgeStitch.STOCKINETTE,
            needle=needle,
            after_blocking=gauge if washed else None,
            before_blocking=None if washed else gauge,
        ),
        needles=(needle,),
        stitch_multiple=EnteredStitchMultiple(
            repeat_multiple=multiple, repeat_offset=0, provenance=Origin.ENTERED
        ),
        total_height=EnteredLength(
            value=height.length.value, unit=height.length.unit, provenance=Origin.ENTERED
        ),
        brim_height=_entered(brim.value, Origin.ENTERED),
        folded_brim=folded,
        worked=KnittingMethod.FLAT if kind is NeedleKind.STRAIGHT else KnittingMethod.ROUND,
    )
    calc = calc_request(request, _library())
    return CalculatedBeanie(
        size=size,
        washed=washed,
        folded=folded,
        edge=edge,
        needle=needle,
        needle_kind_origin=_kept(kind is choices.proposal.needle_kind),
        head_cm=TracedValue(value=head, origin=ValueOrigin.MEASUREMENT),
        stitches_per_10_cm=TracedValue(value=stitches, origin=ValueOrigin.SWATCH),
        height_cm=height.traced,
        rows_per_10_cm=_traced_rows(gauge),
        reduction_cm=TracedValue(
            value=EXACT.subtract(head, request.circumference.in_cm),
            origin=ease.origin,
            to_verify=ease.origin is ValueOrigin.PROPOSED,
        ),
        brim_cm=brim,
        stitch_multiple=TracedValue(
            value=Decimal(multiple), origin=_kept(edge is choices.proposal.edge)
        ),
        enough_stitches=_enough_stitches(calc),
        calc=calc,
    )


class _Height(BaseModel):
    length: Length
    traced: TracedValue


class _FitEase(BaseModel):
    entered: EnteredEase
    origin: ValueOrigin


def _height(reader: _Reader, answers: BeanieAnswers, size: SizeOption | None) -> _Height | None:
    """La hauteur de la table, exacte, sauf si la personne en a écrit une autre."""
    if _keeps_proposed_height(answers):
        if size is None:
            return None
        traced = TracedValue(
            value=size.height.in_cm,
            origin=ValueOrigin.REFERENCE,
            to_verify=True,
            reference=size.reference,
        )
        return _Height(length=size.height, traced=traced)
    value = reader.number(
        FormField.HEIGHT,
        answers.height,
        _ONE_DECIMAL,
        "Écrivez la hauteur du bonnet en cm, avec une décimale au plus : 21 ou 21,5.",
    )
    if value == 0:
        return None
    return _Height(
        length=Length(value=value, unit=LengthUnit.CM),
        traced=TracedValue(value=value, origin=ValueOrigin.CHOICE),
    )


def _keeps_proposed_height(answers: BeanieAnswers) -> bool:
    written = answers.height.strip()
    return not written or written == _proposed_heights().get(answers.height_for)


def _proposed_heights() -> dict[str, str]:
    return {option.id: shown_cm(option.height) for option in beanie_choices().sizes}


def _brim(
    reader: _Reader, answers: BeanieAnswers, folded: bool, height: _Height | None
) -> TracedValue:
    proposal = beanie_choices().proposal
    value = reader.number(
        FormField.BRIM,
        answers.brim,
        _ONE_DECIMAL,
        "Écrivez la hauteur du bord en cm, avec une décimale au plus : 5 ou 4,5.",
    )
    if height is not None and value >= height.length.in_cm:
        reader.refuse(FormField.BRIM, "Le bord doit être moins haut que le bonnet.")
    kept = value == proposal.brim_height.length.in_cm and folded is proposal.folded_brim
    return TracedValue(value=value, origin=_kept(kept))


def _ease(
    reader: _Reader, answers: BeanieAnswers, head: Decimal, edge: EdgeStitch | None
) -> _FitEase | None:
    """L’aisance en % de la bibliothèque, ou en cm d’après la réponse de la personne."""
    fit = reader.option(
        FormField.FIT,
        answers.fit,
        {str(choice.value): choice for choice in FitChoice},
        "Dites comment le bonnet doit tenir.",
    )
    match fit:
        case None:
            return None
        case FitChoice.PROPOSED:
            return None if edge is None else _proposed_ease(edge)
        case FitChoice.LESS:
            less = reader.number(
                FormField.LESS,
                answers.less,
                _ONE_DECIMAL,
                "Écrivez de combien de cm le bonnet est plus petit que la tête : 2 ou 2,5.",
            )
            if less >= head > 0:
                reader.refuse(FormField.LESS, "Ce nombre doit être plus petit que le tour de tête.")
            return _FitEase(entered=_ease_cm(-less, Origin.ENTERED), origin=ValueOrigin.CHOICE)
        case FitChoice.LOVED:
            loved = reader.number(
                FormField.LOVED,
                answers.loved,
                _ONE_DECIMAL,
                "Écrivez le tour du bonnet que vous aimez, mesuré à plat puis doublé, en cm : 46.",
            )
            return _FitEase(
                entered=_ease_cm(EXACT.subtract(loved, head), Origin.MEASURED),
                origin=ValueOrigin.MEASUREMENT,
            )


def _proposed_ease(edge: EdgeStitch) -> _FitEase:
    library = _library()
    outcome: EaseOutcome = propose_ease(
        library.entries_of(EaseSource),
        library.entries_of(Yarn),
        library.entries_of(BaseEase),
        Fit.FITTED,
        edge,
        EdgeStitch.STOCKINETTE,
        None,
    )
    if outcome.value is None:
        raise ValueError(f"aucune aisance proposée pour {edge}")
    entered = EnteredEase(value=outcome.value, unit=EaseUnit.PERCENT, provenance=Origin.ENTERED)
    return _FitEase(entered=entered, origin=ValueOrigin.PROPOSED)


def _ease_cm(value: Decimal, provenance: Origin) -> EnteredEase:
    return EnteredEase(value=value, unit=EaseUnit.CM, provenance=provenance)


def _measured_rows(reader: _Reader, answers: BeanieAnswers) -> Decimal | None:
    if not answers.rows.strip():
        return None
    return reader.number(
        FormField.ROWS,
        answers.rows,
        _ONE_DECIMAL,
        "Écrivez le nombre de rangs comptés sur 10 cm : 28 ou 28,5. Ou laissez vide.",
    )


def _gauge(stitches: Decimal, rows: Decimal | None) -> RequestSwatchMeasurement:
    """L’échantillon, avec les rangs mesurés, sinon estimés d’après un patron proche."""
    if rows is not None:
        return RequestSwatchMeasurement(
            stitches=stitches, width=_GAUGE_WIDTH, rows=rows, height=_GAUGE_WIDTH
        )
    bare = SwatchMeasurement(stitches=stitches, width=_GAUGE_WIDTH)
    found = estimated_rows(bare, _library().entries_of(RowGaugeReference))
    if found is None:
        return RequestSwatchMeasurement(stitches=stitches, width=_GAUGE_WIDTH)
    return RequestSwatchMeasurement(
        stitches=stitches,
        width=_GAUGE_WIDTH,
        rows=found.rows,
        height=found.height.length,
        rows_source=RowsSource(reference=found.source.reference, to_verify=found.source.to_verify),
    )


def _traced_rows(gauge: RequestSwatchMeasurement) -> TracedValue | None:
    rows = gauge.rows_per_10_cm
    if rows is None:
        return None
    source = gauge.rows_source
    if source is None:
        return TracedValue(value=rows, origin=ValueOrigin.SWATCH)
    return TracedValue(
        value=rows,
        origin=ValueOrigin.REFERENCE,
        to_verify=source.to_verify,
        reference=source.reference,
    )


def _enough_stitches(calc: BeanieCalc) -> bool:
    """Le minimum de la calotte (ADR 0019, règle 8), contrôlé même quand les rangs manquent."""
    [rule] = _library().entries_of(CrownRule)
    return calc.cast_on is not None and calc.cast_on.stitches >= rule.min_cast_on


def _entered(value: Decimal, provenance: Origin) -> EnteredLength:
    return EnteredLength(value=value, unit=LengthUnit.CM, provenance=provenance)


def _kept(proposal_kept: bool) -> ValueOrigin:
    return ValueOrigin.PROPOSED if proposal_kept else ValueOrigin.CHOICE
