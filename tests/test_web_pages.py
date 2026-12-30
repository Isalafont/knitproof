"""L’écran de calcul, demandé comme par un navigateur, sans réseau (CLA-209, ADR 0041)."""

import html
import re

import pytest
from fastapi.testclient import TestClient

from knitproof.web.server import app

ANSWERS = {
    "size": "child-3-10-ans",
    "head": "48",
    "stitches": "20",
    "washed": "yes",
    "needle": "4",
    "height": "21,6",
    "height_for": "child-3-10-ans",
    "folded": "yes",
    "brim": "5",
    "edge": "2/2",
    "fit": "proposed",
    "needle_kind": "double_pointed",
}

client = TestClient(app)


def _text(page: str) -> str:
    """Le texte lu, sans balises ni espaces insécables."""
    main = page.split("<main", 1)[1]
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", " ", main)))


def _beanie(**changes: str) -> str:
    found = client.post("/bonnet", data=ANSWERS | changes)
    assert found.status_code == 200
    return _text(found.text)


def test_the_first_visit_shows_the_five_questions_and_the_proposed_model() -> None:
    page = client.get("/")

    assert page.status_code == 200
    text = _text(page.text)
    for question in (
        "Pour qui ?",
        "Tour de tête (cm)",
        "Mailles pour 10 cm",
        "Votre échantillon est-il lavé et séché ?",
        "Taille des aiguilles (mm)",
    ):
        assert question in text
    assert "Un bonnet à revers, avec un bord de 5 cm en côtes 2/2" in text
    assert "à revoir" not in text


def test_the_example_of_the_mockup() -> None:
    text = _beanie()

    for expected in (
        "Votre bonnet à revers",
        "Enfant, 3 à 10 ans, tête 48 cm",
        "Calcul vérifié",
        "Montez 92 mailles",
        "Tour fini : 46 cm, un peu plus serré que la tête, comme prévu.",
        "Sur les aiguilles double pointe 4 mm, puis joindre en rond.",
        "Bord : 10 cm de côtes 2/2",
        "Une fois replié, il fera 5 cm.",
        "Corps : jusqu’à 20,9 cm",
        "En jersey, mesuré depuis le montage, revers déplié.",
        "Calotte : environ 17 rangs",
        "Dont 10 rangs de diminutions, jusqu’à 10 mailles.",
        "Passer le fil dans les 10 mailles restantes et serrer.",
        "Hauteur : Knit Picks, « Hat Size Charts », 17/12/2009. Rangs : patron DROPS",
        "30 rangs pour 10 cm, d’après DROPS Children 49-25.",
        "48 \N{MINUS SIGN} 2,4 = 45,6 cm visés",
        "45,6 \N{MULTIPLICATION SIGN} 20 / 10 = 91,2 m",
        "multiple de 4 : 92 m",
        "92 \N{MULTIPLICATION SIGN} 10 / 20 = 46 cm finis",
    ):
        assert expected in text


@pytest.mark.parametrize(
    "line",
    [
        "Tour de tête 48 cm Votre mesure",
        "Échantillon lavé 20 m / 10 cm Échantillon",
        "Hauteur, à vérifier 21,6 cm Référence",
        "Rangs, à vérifier 30 / 10 cm Référence",
        "Serrage, à vérifier 2,4 cm de moins Proposé",
        "Bord replié 5 cm Proposé",
        "Côtes 2/2 multiple de 4 Proposé",
        "Type d’aiguilles double pointe Proposé",
    ],
)
def test_each_figure_says_where_it_comes_from(line: str) -> None:
    assert line in _beanie()


def test_changed_values_are_the_choice_of_the_person() -> None:
    text = _beanie(height="20", brim="4", fit="less", less="3")

    assert "Hauteur 20 cm Votre choix" in text
    assert "Bord replié 4 cm Votre choix" in text
    assert "Serrage 3 cm de moins Votre choix" in text


def test_measured_rows_remove_the_doubt() -> None:
    text = _beanie(rows="28")

    assert "Rangs estimés" not in text
    assert "Rangs 28 / 10 cm Échantillon" in text


def test_a_thick_yarn_gets_its_cast_on_and_the_question() -> None:
    text = _beanie(stitches="14", needle="6")

    assert "Montez 64 mailles" in text
    assert "Il manque vos rangs" in text
    assert "Les étapes" not in text


def test_an_unwashed_swatch_asks_to_wash_it() -> None:
    text = _beanie(washed="no")

    assert "Échantillon pas encore lavé" in text
    assert "Échantillon pas lavé 20 m / 10 cm" in text


def test_a_brim_too_high_for_the_height_is_explained() -> None:
    text = _beanie(height="8", stitches="24")

    assert "Bonnet trop court" in text
    assert "Calcul vérifié" not in text


def test_too_few_stitches_are_explained() -> None:
    text = _beanie(head="10")

    assert "Trop peu de mailles" in text
    assert "Calcul vérifié" not in text


def test_too_few_stitches_are_explained_before_asking_for_the_rows() -> None:
    text = _beanie(stitches="3")

    assert "Trop peu de mailles" in text
    assert "Il manque vos rangs" not in text
    assert "Calcul vérifié" not in text


def test_a_file_in_place_of_an_answer_leads_back_to_the_form() -> None:
    page = client.post("/bonnet", files={"head": b"x"}, follow_redirects=False)

    assert (page.status_code, page.headers["location"]) == (303, "/")


def test_straight_needles_speak_of_seams_and_purl_rows() -> None:
    text = _beanie(needle_kind="straight")

    assert "Montez 94 mailles" in text
    assert "Finissez par un rang envers." in text
    assert "Coudre le côté." in text
    assert "92 + 2 de lisière = 94 m" in text


def test_a_beanie_without_a_folded_brim() -> None:
    text = _beanie(folded="")

    assert "Votre bonnet Enfant" in text
    assert "Bord : 5 cm de côtes 2/2 Sans revers." in text
    assert "Bord 5 cm Votre choix" in text
    assert "revers déplié" not in text


def test_a_loved_beanie_larger_than_the_head() -> None:
    text = _beanie(fit="loved", loved="52")

    assert "Tour fini : 52 cm, pour une tête de 48 cm." in text
    assert "Serrage 4 cm de plus Votre mesure" in text
    assert "48 + 4 = 52 cm visés" in text


def test_a_finished_width_far_from_the_target_is_said() -> None:
    text = _beanie(head="40", stitches="10")

    assert "Tour fini : 36 cm, pour 38 cm visés." in text
    assert "comme prévu" not in text


def test_the_written_calculation_is_exact() -> None:
    text = _beanie(head="48,5")

    assert "48,5 \N{MINUS SIGN} 2,425 = 46,075 cm visés" in text
    assert "46,075 \N{MULTIPLICATION SIGN} 20 / 10 = 92,15 m" in text


def test_a_circular_needle_warns_about_the_crown() -> None:
    assert "passez au magic loop" in _beanie(needle_kind="circular")


def test_every_problem_is_listed_and_linked_to_its_field() -> None:
    page = client.post("/bonnet", data=ANSWERS | {"head": "abc", "brim": "30"})

    assert page.status_code == 422
    assert "2 réponses sont à revoir" in _text(page.text)
    assert "<title>Erreur : " in page.text
    for field in ("head", "brim"):
        assert f'href="#{field}"' in page.text
        assert f'id="{field}"' in page.text
        assert f'id="{field}-error"' in page.text
    assert 'value="abc"' in page.text
    assert '<details class="disclosure disclosure--button" open>' in page.text


def test_the_answers_come_back_to_be_changed() -> None:
    page = client.post("/", data=ANSWERS)

    assert page.status_code == 200
    assert 'value="48"' in page.text
    assert '<option value="child-3-10-ans" data-height="21,6" selected>' in page.text
    assert "Un bonnet à revers de 21,6 cm de haut" in _text(page.text)


def test_what_is_written_never_becomes_html() -> None:
    page = client.post("/bonnet", data=ANSWERS | {"head": '"><script>alert(1)</script>'})

    assert "<script>alert" not in page.text


def test_the_result_address_alone_leads_to_the_form() -> None:
    page = client.get("/bonnet", follow_redirects=False)

    assert (page.status_code, page.headers["location"]) == (303, "/")


def test_nothing_is_loaded_from_another_site() -> None:
    style = client.get("/static/style.css")

    assert style.status_code == 200
    assert "http" not in style.text
    for font in re.findall(r'url\("([^"]+)"\)', style.text):
        assert client.get(f"/static/{font}").status_code == 200
    assert not re.search(r'(?:src|href)="https?:', client.get("/").text)


def test_the_decreases_are_written_round_by_round() -> None:
    text = _beanie()

    assert (
        "Avant chaque marqueur : 2 ens., 1 m. Après chaque marqueur : 1 m, surjet simple. "
        "Rangs 1 à 15 8 diminutions par rang, un rang sur deux dès le premier. "
        "Les autres rangs tout à l’endroit. Reste 28 m. "
        "Rang 16 8 diminutions, aux marqueurs. Reste 20 m. "
        "Rang 17 2 mailles ensemble sur tout le rang. Reste 10 m. "
        "Glossaire des points 2 ens. (2 mailles ensemble) "
        "Piquez l’aiguille droite dans 2 mailles à la fois, comme pour une maille à l’endroit, "
        "et tricotez-les ensemble. Il reste 1 maille, qui penche à droite. "
        "Surjet simple Glissez 1 maille sur l’aiguille droite comme pour la tricoter à l’endroit, "
        "sans la tricoter. Tricotez la maille suivante à l’endroit, puis passez la maille "
        "glissée par-dessus. Il reste 1 maille, qui penche à gauche. "
        "Le détail, rang par rang"
    ) in text
    assert "ssk" not in text
    assert "Rang 1 reste 84 m 4 fois : 1 m, surjet simple, 17 m, 2 ens., 1 m" in text
    assert "Rang 17 reste 10 m 10 fois : 2 ens." in text


def test_the_flat_decreases_mind_the_selvedges() -> None:
    text = _beanie(needle_kind="straight")

    assert "Rang 2 tout à l’envers" in text
    assert "À chaque rang, glissez la première maille" in text
