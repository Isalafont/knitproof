"""L’écran de calcul dans un vrai navigateur : clavier, accessibilité, petits écrans (CLA-209).

Chrome installé, ou le navigateur de `KNITPROOF_BROWSER`. Sans navigateur, ces tests sont
sautés en local et échouent en CI.
"""

import os
import socket
import threading
from collections.abc import Iterator
from importlib.resources import files

import pytest
import uvicorn
from playwright.sync_api import Browser, Error, Page, sync_playwright

from knitproof.web.server import app

PHONE, NARROW, TABLET = 390, 320, 820
AXE = files("axe_playwright_python").joinpath("axe.min.js").read_text(encoding="utf-8")
SCREENS = ["form", "model", "errors", "result", "decreases", "origins", "question"]


@pytest.fixture(scope="module")
def address() -> Iterator[str]:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]})
        thread.start()
        try:
            yield f"http://127.0.0.1:{listener.getsockname()[1]}"
        finally:
            server.should_exit = True
            thread.join()


@pytest.fixture(scope="module")
def browser() -> Iterator[Browser]:
    path = os.environ.get("KNITPROOF_BROWSER")
    with sync_playwright() as playwright:
        try:
            found = playwright.chromium.launch(
                executable_path=path, channel=None if path else "chrome"
            )
        except Error:
            if os.environ.get("CI"):
                raise
            pytest.skip("aucun navigateur : installer Chrome ou définir KNITPROOF_BROWSER")
        yield found
        found.close()


@pytest.fixture
def page(browser: Browser, address: str) -> Iterator[Page]:
    context = browser.new_context(
        base_url=address, viewport={"width": PHONE, "height": 844}, reduced_motion="reduce"
    )
    yield context.new_page()
    context.close()


def _answer(page: Page, *, stitches: str = "20") -> None:
    page.goto("/")
    page.get_by_label("Pour qui ?").select_option("child-3-10-ans")
    page.get_by_label("Tour de tête (cm)").fill("48")
    page.get_by_label("Mailles pour 10 cm").fill(stitches)
    page.get_by_label("Oui").check()
    page.get_by_label("Taille des aiguilles (mm)").fill("4")


def _calculate(page: Page) -> None:
    page.get_by_role("button", name="Calculer mon bonnet").click()


def _open(page: Page, screen: str) -> None:
    match screen:
        case "form":
            page.goto("/")
        case "model":
            page.goto("/")
            page.get_by_text("Modifier le modèle").click()
            page.get_by_label("Je choisis les cm en moins").check()
        case "errors":
            page.goto("/")
            _calculate(page)
        case "question":
            _answer(page, stitches="14")
            _calculate(page)
        case _:
            _answer(page)
            _calculate(page)
            if screen == "decreases":
                page.get_by_text("Glossaire des points").click()
                page.get_by_text("Le détail, rang par rang").click()
            if screen == "origins":
                page.get_by_text("D’où viennent les chiffres").click()


@pytest.mark.parametrize("screen", SCREENS)
def test_axe_finds_no_error(page: Page, screen: str) -> None:
    _open(page, screen)
    page.evaluate(AXE)

    violations = page.evaluate(
        "async () => (await axe.run()).violations.map("
        "(v) => `${v.id} : ${v.nodes.map((n) => n.html).join(' ; ')}`)"
    )

    assert violations == []


@pytest.mark.parametrize("screen", SCREENS)
@pytest.mark.parametrize(("width", "zoom"), [(NARROW, 100), (PHONE, 200), (TABLET, 100)])
def test_nothing_scrolls_sideways(page: Page, screen: str, width: int, zoom: int) -> None:
    page.set_viewport_size({"width": width, "height": 800})
    _open(page, screen)
    page.evaluate("(zoom) => { document.documentElement.style.fontSize = `${zoom}%`; }", zoom)

    assert page.evaluate("document.documentElement.scrollWidth") <= width


@pytest.mark.parametrize("screen", SCREENS)
def test_every_target_is_large_enough(page: Page, screen: str) -> None:
    _open(page, screen)

    small = page.evaluate(
        "() => [...document.querySelectorAll("
        "'a, button, select, summary, input[type=text], .choice')]"
        ".filter((e) => e.checkVisibility() && e.getBoundingClientRect().height < 44)"
        ".map((e) => e.outerHTML)"
    )

    assert small == []


def test_the_beanie_is_calculated_with_the_keyboard_alone(page: Page) -> None:
    page.goto("/")
    page.get_by_label("Pour qui ?").focus()
    keyboard = page.keyboard
    keyboard.type("Enfant, 3")
    keyboard.press("Tab")
    keyboard.type("48")
    keyboard.press("Tab")
    keyboard.type("20")
    keyboard.press("Tab")
    keyboard.press("Space")
    keyboard.press("Tab")
    keyboard.type("4")
    keyboard.press("Enter")

    page.get_by_role("heading", name="Montez 92 mailles").wait_for()


def test_the_focus_is_visible(page: Page) -> None:
    page.goto("/")
    page.keyboard.press("Tab")

    outline = page.evaluate("getComputedStyle(document.activeElement).outlineStyle")

    assert outline == "solid"


def test_the_summary_of_errors_leads_to_the_field(page: Page) -> None:
    _open(page, "errors")

    assert page.evaluate("document.activeElement.id") == "erreurs"
    page.get_by_role("link", name="Écrivez le tour de tête").click()
    assert page.evaluate("document.activeElement.id") == "head"


def test_giving_the_rows_removes_the_doubt(page: Page) -> None:
    _open(page, "result")
    page.get_by_role("button", name="Donner mes rangs").click()
    page.wait_for_function("document.activeElement.id === 'rows'")
    page.keyboard.type("28")
    _calculate(page)

    page.get_by_role("heading", name="Montez 92 mailles").wait_for()
    assert page.get_by_text("Rangs estimés").count() == 0


def test_the_size_proposes_its_height_until_it_is_changed(page: Page) -> None:
    page.goto("/")
    size = page.get_by_label("Pour qui ?")
    height = page.get_by_label("Hauteur finie (cm)")
    page.get_by_text("Modifier le modèle").click()

    size.select_option("adult-woman")
    assert height.input_value() == "27,9"
    height.fill("25")
    size.select_option("child-3-10-ans")
    assert height.input_value() == "25"


def test_the_screen_works_without_javascript(browser: Browser, address: str) -> None:
    context = browser.new_context(base_url=address, java_script_enabled=False)
    page = context.new_page()
    _answer(page)
    _calculate(page)
    page.get_by_role("heading", name="Montez 92 mailles").wait_for()
    page.get_by_role("button", name="Donner mes rangs").click()

    assert page.get_by_label("Tour de tête (cm)").input_value() == "48"
    context.close()
