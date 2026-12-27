"""Ce que montre le formulaire : réponses, choix offerts et problèmes, prêts à afficher."""

from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict

from knitproof.app.beanie_form import (
    EDGES,
    AnswerProblem,
    BeanieAnswers,
    FormField,
    SizeOption,
    beanie_choices,
    keeps_proposed_model,
    shown_cm,
    with_proposed_height,
)
from knitproof.web.text import NBSP, NEEDLE_KIND_LABELS

_QUESTIONS = frozenset(
    {
        FormField.SIZE,
        FormField.HEAD,
        FormField.STITCHES,
        FormField.WASHED,
        FormField.NEEDLE,
    }
)


class Option(BaseModel):
    """Un choix d’une liste ; `height` sert à la hauteur proposée par « Pour qui ? »."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    value: str
    label: str
    height: str | None = None


class FormView(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    answers: BeanieAnswers
    problems: tuple[AnswerProblem, ...]
    errors: dict[str, str]
    sizes: tuple[Option, ...]
    edges: tuple[Option, ...]
    needle_kinds: tuple[Option, ...]
    height_help: str
    model_summary: str
    model_open: bool


def form_view(answers: BeanieAnswers, problems: Sequence[AnswerProblem] = ()) -> FormView:
    shown = with_proposed_height(answers)
    choices = beanie_choices()
    size = next((option for option in choices.sizes if option.id == shown.size), None)
    changed = not keeps_proposed_model(shown) or bool(shown.rows)
    return FormView(
        answers=shown,
        problems=tuple(problems),
        errors={problem.field.value: problem.text for problem in reversed(problems)},
        sizes=tuple(
            Option(value=option.id, label=option.label, height=shown_cm(option.height))
            for option in choices.sizes
        ),
        edges=tuple(Option(value=label, label=label) for label in EDGES),
        needle_kinds=tuple(
            Option(value=kind.value, label=label) for kind, label in NEEDLE_KIND_LABELS.items()
        ),
        height_help=_height_help(size),
        model_summary="Vous avez changé le modèle proposé." if changed else _summary(size),
        model_open=any(problem.field not in _QUESTIONS for problem in problems),
    )


def _height_help(size: SizeOption | None) -> str:
    if size is None:
        return "Laissez vide : knitproof la propose selon « Pour qui ? »."
    return f"Proposée pour : {size.label.lower()}."


def _summary(size: SizeOption | None) -> str:
    proposal = beanie_choices().proposal
    [edge] = (label for label, stitch in EDGES.items() if stitch is proposal.edge)
    brim = shown_cm(proposal.brim_height.length)
    height = "" if size is None else f" de {shown_cm(size.height)}{NBSP}cm de haut"
    return (
        f"Un bonnet à revers{height}, avec un bord de {brim}{NBSP}cm en côtes {edge}, "
        "un peu plus serré que la tête."
    )
