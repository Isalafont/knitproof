"""Ce que montre le résultat : montage, étapes, doutes et origines, prêts à afficher.

Aucun nombre n’est calculé ici : chacun vient de `app`, et cette page l’écrit en français.
"""

from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from knitproof.app.beanie_form import CalculatedBeanie, FormField, TracedValue, ValueOrigin
from knitproof.domain.beanie import BeaniePlan
from knitproof.domain.cast_on import CastOnResult
from knitproof.domain.needle import NeedleKind
from knitproof.domain.notice import NoticeCode
from knitproof.web.crown_view import CrownView, crown_view
from knitproof.web.text import (
    EDGE_LABELS,
    MINUS,
    NBSP,
    NEEDLE_KIND_NAMES,
    TIMES,
    cm,
    equals,
    rounded,
)


class Callout(BaseModel):
    """Un doute : ce qui l’est, le geste attendu, et le champ où répondre."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    title: str
    text: str
    button: str | None = None
    field: FormField | None = None


class Step(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    title: str
    text: str
    callouts: tuple[Callout, ...] = ()
    crown: CrownView | None = None


class OriginLine(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    label: str
    value: str
    origin: ValueOrigin


class ResultView(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    title: str
    subtitle: str
    verified: bool
    cast_on: int
    finished: str
    callouts: tuple[Callout, ...]
    steps: tuple[Step, ...]
    origins: tuple[OriginLine, ...]
    references: str
    calculation: tuple[str, ...]


_BODY_TOO_SHORT = Callout(
    title="Bonnet trop court",
    text=(
        "Avec cette hauteur et ce bord, il ne reste aucun rang pour le corps. "
        "Choisissez un bonnet plus haut ou un bord plus court."
    ),
    button="Changer la hauteur",
    field=FormField.HEIGHT,
)

_TOO_FEW_STITCHES = Callout(
    title="Trop peu de mailles",
    text=(
        "knitproof ne sait pas former le haut du bonnet avec si peu de mailles. "
        "Vérifiez le tour de tête, les mailles pour 10 cm et le serrage choisi."
    ),
    button="Vérifier mes réponses",
    field=FormField.HEAD,
)

_ROWS_MISSING = Callout(
    title="Il manque vos rangs",
    text=(
        "Votre échantillon est trop différent de celui que knitproof connaît pour estimer les "
        "rangs. Comptez-les sur 10 cm pour obtenir les étapes suivantes."
    ),
    button="Donner mes rangs",
    field=FormField.ROWS,
)

_UNWASHED = Callout(
    title="Échantillon pas encore lavé",
    text=(
        "Lavez et séchez votre échantillon, puis mesurez-le de nouveau : la laine change au lavage."
    ),
)

_SMALLER_ROUNDS = Callout(
    title="Le tricot se tend ?",
    text=(
        "Quand il reste trop peu de mailles pour votre aiguille circulaire, passez au magic loop "
        "ou aux aiguilles double pointe."
    ),
)

_FLAT_DEPTH = Callout(
    title="Hauteur à vérifier",
    text="La forme du haut est calculée à plat : essayez le bonnet avant de fermer.",
)

_CAST_ON_NEEDLES: dict[NeedleKind, str] = {
    NeedleKind.DOUBLE_POINTED: "Sur les aiguilles double pointe {size}, puis joindre en rond.",
    NeedleKind.CIRCULAR: "Sur l’aiguille circulaire {size}, puis joindre en rond.",
    NeedleKind.STRAIGHT: (
        "Sur les aiguilles droites {size}. À chaque rang, glissez la première maille et tricotez "
        "la dernière comme elle se présente : ce sont vos lisières, pour la couture."
    ),
}


def result_view(found: CalculatedBeanie) -> ResultView:
    cast_on = found.calc.cast_on
    if cast_on is None:
        raise ValueError("l’écran demande toujours un échantillon : le montage est attendu")
    plan = found.calc.report.result
    codes = {entry.code for entry in found.calc.report.entries}
    blockers: tuple[Callout, ...] = ()
    if not found.enough_stitches:
        blockers = (_TOO_FEW_STITCHES,)
    elif NoticeCode.BODY_TOO_SHORT in codes:
        blockers = (_BODY_TOO_SHORT,)
    missing_rows = () if plan is not None or blockers else (_ROWS_MISSING,)
    unwashed = () if found.washed else (_UNWASHED,)
    return ResultView(
        title="Votre bonnet à revers" if found.folded else "Votre bonnet",
        subtitle=f"{found.size.label}, tête {cm(found.head_cm.value)}",
        verified=not blockers,
        cast_on=cast_on.stitches if found.calc.flat is None else found.calc.flat.total,
        finished=_finished(found, cast_on),
        callouts=(*blockers, *unwashed, *missing_rows),
        steps=() if plan is None else _steps(found, plan),
        origins=_origins(found),
        references=_references(found),
        calculation=_calculation(found, cast_on),
    )


def _finished(found: CalculatedBeanie, cast_on: CastOnResult) -> str:
    width = f"Tour fini : {cm(cast_on.finished_cm)}"
    if not found.close_to_target:
        return f"{width}, pour {cm(cast_on.target.in_cm)} visés."
    tighter = cast_on.finished_cm < found.head_cm.value
    if found.reduction_cm.origin is ValueOrigin.PROPOSED and tighter:
        return f"{width}, un peu plus serré que la tête, comme prévu."
    return f"{width}, pour une tête de {cm(found.head_cm.value)}."


def _steps(found: CalculatedBeanie, plan: BeaniePlan) -> tuple[Step, ...]:
    flat = found.calc.flat is not None
    edge = EDGE_LABELS[found.edge]
    remaining = found.closing_stitches
    unfolded = ", revers déplié" if found.folded else ""
    last_row = " Finissez par un rang envers." if flat else ""
    closing = f"Passer le fil dans les {remaining} mailles restantes et serrer."
    return (
        Step(
            title=f"Monter {plan.cast_on} mailles",
            text=_CAST_ON_NEEDLES[found.needle.kind].format(
                size=f"{found.needle.size.original.replace('.', ',')}{NBSP}mm"
            ),
        ),
        Step(
            title=f"Bord : {cm(plan.brim_cm)} de côtes {edge}",
            text=(
                f"Une fois replié, il fera {cm(found.brim_cm.value)}."
                if found.folded
                else "Sans revers."
            ),
        ),
        Step(
            title=f"Corps : jusqu’à {cm(plan.body_end_cm)}",
            text=f"En jersey, mesuré depuis le montage{unfolded}.{last_row}",
        ),
        Step(
            title=f"Calotte : environ {len(plan.crown.rounds)} rangs",
            text=(
                f"Dont {plan.crown.decrease_rounds} rangs de diminutions, "
                f"jusqu’à {remaining} mailles."
            ),
            callouts=_crown_callouts(found),
            crown=crown_view(plan.crown, flat=flat),
        ),
        Step(title="Fermer", text=f"{closing} Coudre le côté." if flat else closing),
    )


def _crown_callouts(found: CalculatedBeanie) -> tuple[Callout, ...]:
    codes = {entry.code for entry in found.calc.report.entries}
    rows = found.rows_per_10_cm
    callouts: list[Callout] = []
    if rows is not None and rows.reference is not None:
        callouts.append(_estimated_rows(rows, rows.reference))
    if NoticeCode.NEEDLE_CHANGE in codes:
        callouts.append(_SMALLER_ROUNDS)
    if NoticeCode.CROWN_DEPTH_FLAT in codes:
        callouts.append(_FLAT_DEPTH)
    return tuple(callouts)


def _estimated_rows(rows: TracedValue, reference: str) -> Callout:
    return Callout(
        title="Rangs estimés",
        text=(
            f"{rounded(rows.value)} rangs pour 10 cm, d’après {reference}. "
            "Comptez vos rangs sur 10 cm pour un chiffre plus juste."
        ),
        button="Donner mes rangs",
        field=FormField.ROWS,
    )


def _origins(found: CalculatedBeanie) -> tuple[OriginLine, ...]:
    washed = "Échantillon lavé" if found.washed else "Échantillon pas lavé"
    brim = "Bord replié" if found.folded else "Bord"
    multiple = f"multiple de {found.stitch_multiple.value}"
    lines = [
        _line("Tour de tête", cm(found.head_cm.value), found.head_cm),
        _line(washed, _per_10_cm(found.stitches_per_10_cm.value, "m"), found.stitches_per_10_cm),
        _line("Hauteur", cm(found.height_cm.value), found.height_cm),
    ]
    if found.rows_per_10_cm is not None:
        rows = found.rows_per_10_cm
        lines.append(_line("Rangs", _per_10_cm(rows.value, ""), rows))
    lines += [
        _line("Serrage", _reduction(found.reduction_cm.value), found.reduction_cm),
        _line(brim, cm(found.brim_cm.value), found.brim_cm),
        _line(f"Côtes {EDGE_LABELS[found.edge]}", multiple, found.stitch_multiple),
        OriginLine(
            label="Type d’aiguilles",
            value=NEEDLE_KIND_NAMES[found.needle.kind],
            origin=found.needle_kind_origin,
        ),
    ]
    return tuple(lines)


def _line(label: str, value: str, traced: TracedValue) -> OriginLine:
    shown = f"{label}, à vérifier" if traced.to_verify else label
    return OriginLine(label=shown, value=value, origin=traced.origin)


def _per_10_cm(value: Decimal, unit: str) -> str:
    counted = f"{rounded(value)}{NBSP}{unit}" if unit else rounded(value)
    return f"{counted} / 10{NBSP}cm"


def _reduction(value: Decimal) -> str:
    if value == 0:
        return "comme la tête"
    return f"{cm(abs(value))} de {'moins' if value > 0 else 'plus'}"


def _references(found: CalculatedBeanie) -> str:
    """Les sources publiées, citées par leur référence exacte (docs/design.md)."""
    cited: list[str] = []
    if found.height_cm.reference is not None:
        # L’adresse, longue, reste dans la bibliothèque : le titre suffit à retrouver la table.
        table = found.height_cm.reference.partition(", https://")[0]
        cited.append(f"Hauteur : {table}.")
    if found.rows_per_10_cm is not None and found.rows_per_10_cm.reference is not None:
        cited.append(f"Rangs : patron {found.rows_per_10_cm.reference}.")
    return " ".join(cited)


def _calculation(found: CalculatedBeanie, cast_on: CastOnResult) -> tuple[str, ...]:
    head = rounded(found.head_cm.value)
    reduction = found.reduction_cm.value
    # Tête et serrage : trois décimales au plus, donc écrits exactement.
    sign = MINUS if reduction >= 0 else "+"
    target = rounded(cast_on.target.in_cm, 3)
    gauge = rounded(found.stitches_per_10_cm.value)
    lines = [
        f"{head} {sign} {rounded(abs(reduction), 3)} = {target} cm visés",
        f"{target} {TIMES} {gauge} / 10 {equals(cast_on.raw_stitches)} m",
        f"multiple de {found.stitch_multiple.value} : {cast_on.stitches} m",
        f"{cast_on.stitches} {TIMES} 10 / {gauge} {equals(cast_on.finished_cm)} cm finis",
    ]
    if found.calc.flat is not None:
        flat = found.calc.flat
        lines.append(f"{flat.body.stitches} + {flat.selvedges} de lisière = {flat.total} m")
    return tuple(lines)
