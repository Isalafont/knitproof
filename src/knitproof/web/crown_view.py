"""La calotte rang par rang, en mots de tricoteuse (CLA-209).

Les rangs viennent du moteur ; cette page les regroupe (« 4 fois : … ») sans rien compter.
"""

from collections.abc import Iterable, Iterator, Sequence
from itertools import groupby

from pydantic import BaseModel, ConfigDict

from knitproof.domain.crown import Crown
from knitproof.domain.pattern import Op, Repeat, Round, Stitch, Work
from knitproof.web.text import NBSP

_ROUND_HELP = (
    "« 9 m » : tricotez 9 mailles à l’endroit. « 2 ens. » : 2 mailles ensemble à l’endroit."
)
_FLAT_HELP = (
    f"{_ROUND_HELP} Vos 2 mailles de lisière se tricotent en plus de chaque rang écrit, une à "
    "chaque bout ; « reste » les compte."
)


class RoundLine(BaseModel):
    """Un rang de la calotte ; `left` ne s’écrit que s’il a diminué."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    number: int
    text: str
    left: int | None


class CrownView(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    help: str
    rounds: tuple[RoundLine, ...]


def crown_view(crown: Crown, *, flat: bool) -> CrownView:
    return CrownView(
        help=_FLAT_HELP if flat else _ROUND_HELP,
        rounds=tuple(_line(round_, flat) for round_ in crown.rounds),
    )


def _line(round_: Round, flat: bool) -> RoundLine:
    ops = round_.ops[1:-1] if flat else round_.ops
    if round_.stated_count is None:
        # À plat, les rangs sans diminution sont sur l’envers du jersey (ADR 0028).
        text = "tout à l’envers" if flat else "tout à l’endroit"
        return RoundLine(number=round_.start, text=text, left=None)
    return RoundLine(number=round_.start, text=_decreases(ops), left=round_.stated_count)


def _decreases(ops: Sequence[Op]) -> str:
    """« 4 fois : 9 m, 2 ens., 10 m, 2 ens. », ou les groupes à la suite s’ils sont inégaux."""
    sections = tuple(_sections(ops))
    size = _period(sections)
    if size == len(sections):
        return _grouped(sections)
    group = _grouped(sections[:size])
    return f"{len(sections) // size} fois : " + (f"[{group}]" if "(" in group else group)


def _grouped(sections: Sequence[str]) -> str:
    """Les sections à la suite, les identiques réunies : « 3 fois (9 m, 2 ens.), 10 m, 2 ens. »."""
    groups = [(section, len(list(same))) for section, same in groupby(sections)]
    return ", ".join(
        section if times == 1 else f"{times} fois ({section})" for section, times in groups
    )


def _period(sections: Sequence[str]) -> int:
    """La longueur du plus petit groupe qui, répété, redonne le rang entier."""
    total = len(sections)
    return next(
        size
        for size in range(1, total + 1)
        if total % size == 0 and all(sections[i] == sections[i % size] for i in range(total))
    )


def _sections(ops: Sequence[Op]) -> Iterator[str]:
    """Le rang coupé après chaque diminution."""
    current: list[str] = []
    for op in _flattened(ops):
        if isinstance(op, Work):
            current.append(f"{op.work}{NBSP}m")
            continue
        yield ", ".join([*current, f"2{NBSP}ens."])
        current = []
    if current:
        yield ", ".join(current)


def _flattened(ops: Iterable[Op]) -> Iterator[Work | Stitch]:
    for op in ops:
        if isinstance(op, Repeat):
            for _ in range(op.repeat.times):
                yield from _flattened(op.repeat.body)
        else:
            yield op
