"""Mise en forme des nombres et des mots français de l’écran."""

from decimal import Decimal

from knitproof.domain.ease import EdgeStitch
from knitproof.domain.needle import NeedleKind

NBSP = "\N{NO-BREAK SPACE}"
MINUS = "\N{MINUS SIGN}"
TIMES = "\N{MULTIPLICATION SIGN}"

EDGE_LABELS: dict[EdgeStitch, str] = {EdgeStitch.RIB_1X1: "1/1", EdgeStitch.RIB_2X2: "2/2"}

NEEDLE_KIND_LABELS: dict[NeedleKind, str] = {
    NeedleKind.DOUBLE_POINTED: "Aiguilles double pointe",
    NeedleKind.CIRCULAR: "Aiguille circulaire",
    NeedleKind.STRAIGHT: "Aiguilles droites (à plat, avec une couture)",
}


NEEDLE_KIND_NAMES: dict[NeedleKind, str] = {
    NeedleKind.DOUBLE_POINTED: "double pointe",
    NeedleKind.CIRCULAR: "circulaire",
    NeedleKind.STRAIGHT: "droites",
}


def rounded(value: Decimal, places: int = 1) -> str:
    """Un nombre à la virgule, sans zéro inutile."""
    step = Decimal(1).scaleb(-places)
    return format(value.quantize(step).normalize(), "f").replace(".", ",")


def cm(value: Decimal) -> str:
    return f"{rounded(value)}{NBSP}cm"


def equals(value: Decimal) -> str:
    """« = 45,6 », ou « ≈ 45,59 » quand deux décimales ne suffisent pas."""
    sign = "=" if value == value.quantize(Decimal("0.01")) else "\N{ALMOST EQUAL TO}"
    return f"{sign} {rounded(value, 2)}"
