"""La calotte rang par rang, en mots de tricoteuse (CLA-209, ADR 0042).

Les rangs viennent du moteur ; cette page les regroupe (« 4 fois : … ») sans rien compter.
"""

from collections.abc import Iterable, Iterator, Sequence
from itertools import groupby

from pydantic import BaseModel, ConfigDict

from knitproof.domain.crown import Crown
from knitproof.domain.pattern import Op, Repeat, Round, Stitch, Work
from knitproof.web.text import NBSP

_ROUND_HELP = f"« 9{NBSP}m » : tricotez 9 mailles à l’endroit."
_FLAT_HELP = (
    f"{_ROUND_HELP} Vos 2 mailles de lisière se tricotent en plus de chaque rang écrit, une à "
    "chaque bout ; « reste » les compte."
)

_UNEVEN_HELP = (
    "Les mailles ne se partagent pas en parts égales entre les marqueurs : certaines parts ont "
    "une maille de plus, réparties pour que le bonnet reste régulier."
)

_K2TOG = f"2{NBSP}ens."
_SSK = "surjet simple"
_STITCHES = {Stitch.K2TOG: _K2TOG, Stitch.SSK: _SSK}

type Section = tuple[Work | Stitch, ...]


class GlossaryEntry(BaseModel):
    """Un point, et comment le tricoter."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    term: str
    how: str


_GLOSSARY = (
    GlossaryEntry(
        term=f"{_K2TOG} (2{NBSP}mailles ensemble)",
        how=(
            "Piquez l’aiguille droite dans 2 mailles à la fois, comme pour une maille à l’endroit, "
            f"et tricotez-les ensemble. Il reste 1{NBSP}maille, qui penche à droite."
        ),
    ),
    GlossaryEntry(
        term="Surjet simple",
        how=(
            "Glissez 1 maille sur l’aiguille droite comme pour la tricoter à l’endroit, sans la "
            "tricoter. Tricotez la maille suivante à l’endroit, puis passez la maille glissée "
            f"par-dessus. Il reste 1{NBSP}maille, qui penche à gauche."
        ),
    ),
)


class RoundLine(BaseModel):
    """Un rang de la calotte ; `left` ne s’écrit que s’il a diminué."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    number: int
    text: str
    left: int | None


class SummaryLine(BaseModel):
    """Une ligne du résumé : les rangs, ce qu’on y fait, et les mailles qui restent."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    rounds: str
    text: str
    left: int


class CrownView(BaseModel):
    """La place et le rythme des diminutions, et chaque rang pour qui veut le détail."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    placement: str
    glossary: tuple[GlossaryEntry, ...]
    summary: tuple[SummaryLine, ...]
    help: str
    rounds: tuple[RoundLine, ...]


def crown_view(crown: Crown, *, flat: bool) -> CrownView:
    quarters = _sections(_inner_ops(crown.rounds[0], flat))
    uneven = "" if _period(quarters) == 1 else f" {_UNEVEN_HELP}"
    return CrownView(
        placement=_placement(quarters, flat),
        glossary=_GLOSSARY,
        summary=_summary(crown, flat),
        help=f"{_FLAT_HELP if flat else _ROUND_HELP}{uneven}",
        rounds=tuple(_line(round_, flat) for round_ in crown.rounds),
    )


def _inner_ops(round_: Round, flat: bool) -> tuple[Op, ...]:
    """Le rang sans ses lisières."""
    return round_.ops[1:-1] if flat else round_.ops


def _placement(quarters: Sequence[Section], flat: bool) -> str:
    """Où poser les marqueurs, et les deux diminutions en miroir qui les entourent (ADR 0042)."""
    sizes = [sum(op.consumes for op in quarter) for quarter in quarters]
    end = "jusqu’à la dernière lisière" if flat else "jusqu’à la fin du rang"
    spacing = _spacing(sizes, end)
    before, after = f"{_K2TOG}, 1{NBSP}m", f"1{NBSP}m, {_SSK}"
    if flat:
        return (
            f"Après la première lisière, placez {len(sizes) - 1} marqueurs, {spacing}. "
            f"Avant chaque marqueur et avant la dernière lisière : {before}. "
            f"Après chaque marqueur et après la première lisière : {after}."
        )
    return (
        f"Placez {len(sizes)} marqueurs, le premier au début du rang, {spacing}. "
        f"Avant chaque marqueur : {before}. Après chaque marqueur : {after}."
    )


def _spacing(sizes: Sequence[int], end: str) -> str:
    if len(set(sizes)) == 1:
        return f"un toutes les {sizes[0]}{NBSP}m"
    *others, last = sizes
    return f"en comptant {', '.join(map(str, others))} puis {last}{NBSP}m {end}"


def _summary(crown: Crown, flat: bool) -> tuple[SummaryLine, ...]:
    """Le rythme lu dans les rangs : un sur deux, puis chaque rang, puis « 2 ens. » partout."""
    *regular, last = [round_ for round_ in crown.rounds if round_.stated_count is not None]
    spaced = [round_ for i, round_ in enumerate(regular) if round_.start == 1 + 2 * i]
    lines = [_spaced(spaced, flat)]
    lines += [
        _summary_line(round_, f"{round_.decreases} diminutions, aux marqueurs")
        for round_ in regular[len(spaced) :]
    ]
    lines.append(_summary_line(last, _last_text(last, flat)))
    return tuple(lines)


def _spaced(rounds: Sequence[Round], flat: bool) -> SummaryLine:
    first, last = rounds[0], rounds[-1]
    if first == last:
        return _summary_line(first, f"{first.decreases} diminutions, aux marqueurs")
    others = "à l’envers" if flat else "à l’endroit"
    return SummaryLine(
        rounds=f"Rangs {first.start} à {last.start}",
        text=(
            f"{first.decreases} diminutions par rang, un rang sur deux dès le premier. "
            f"Les autres rangs tout {others}."
        ),
        left=_left(last),
    )


def _summary_line(round_: Round, text: str) -> SummaryLine:
    return SummaryLine(rounds=f"Rang {round_.start}", text=f"{text}.", left=_left(round_))


def _left(round_: Round) -> int:
    return round_.produces if round_.stated_count is None else round_.stated_count


def _last_text(last: Round, flat: bool) -> str:
    """« 2 ens. » partout ; une maille seule ou les lisières se tricotent à part."""
    alone = (
        ", la dernière maille seule à l’endroit"
        if isinstance(_inner_ops(last, flat)[-1], Work)
        else ""
    )
    selvedges = ", sauf les lisières" if flat else ""
    return f"2 mailles ensemble sur tout le rang{selvedges}{alone}"


def _line(round_: Round, flat: bool) -> RoundLine:
    if round_.stated_count is None:
        # À plat, les rangs sans diminution sont sur l’envers du jersey (ADR 0028).
        text = "tout à l’envers" if flat else "tout à l’endroit"
        return RoundLine(number=round_.start, text=text, left=None)
    return RoundLine(
        number=round_.start, text=_decreases(_inner_ops(round_, flat)), left=round_.stated_count
    )


def _decreases(ops: Sequence[Op]) -> str:
    """« 4 fois : 1 m, surjet simple, … », ou les quarts à la suite s’ils sont inégaux."""
    sections = _sections(ops)
    size = _period(sections)
    if size == len(sections):
        return _grouped(sections)
    group = _grouped(sections[:size])
    return f"{len(sections) // size} fois : " + (f"[{group}]" if "(" in group else group)


def _grouped(sections: Sequence[Section]) -> str:
    """Les quarts à la suite, les identiques réunis : « 3 fois (1 m, surjet simple, …), 1 m, … »."""
    parts: list[str] = []
    alone: list[Work | Stitch] = []
    for section, same in groupby(sections):
        times = len(list(same))
        if times == 1:
            alone.extend(section)
            continue
        parts += _written(alone)
        alone = []
        parts.append(f"{times} fois ({', '.join(_written(section))})")
    return ", ".join([*parts, *_written(alone)])


def _written(ops: Iterable[Work | Stitch]) -> list[str]:
    """Les mots d’une suite d’opérations ; « 1 m, 1 m » autour d’un marqueur devient « 2 m »."""
    words: list[str] = []
    for is_work, group in groupby(ops, key=lambda op: isinstance(op, Work)):
        if is_work:
            words.append(f"{sum(op.consumes for op in group)}{NBSP}m")
        else:
            words += [_STITCHES[op] for op in group if isinstance(op, Stitch)]
    return words


def _period(sections: Sequence[Section]) -> int:
    """La longueur du plus petit groupe qui, répété, redonne le rang entier."""
    total = len(sections)
    return next(
        size
        for size in range(1, total + 1)
        if total % size == 0 and all(sections[i] == sections[i % size] for i in range(total))
    )


def _sections(ops: Iterable[Op]) -> tuple[Section, ...]:
    """Les parts du rang, telles que le moteur les répète : un quart par ligne de diminutions."""
    return tuple(section for op in ops for section in _repeated(op))


def _repeated(op: Op) -> Iterator[Section]:
    if not isinstance(op, Repeat):
        yield (op,)
        return
    for _ in range(op.repeat.times):
        yield tuple(inner for part in op.repeat.body for inner in _flattened(part))


def _flattened(op: Op) -> Iterator[Work | Stitch]:
    if not isinstance(op, Repeat):
        yield op
        return
    for section in _repeated(op):
        yield from section
