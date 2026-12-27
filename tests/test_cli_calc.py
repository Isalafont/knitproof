"""`knitproof calc` : sortie de référence, codes de sortie 0, 1, 2 et 3 (CLA-69)."""

import datetime
from pathlib import Path

import pytest
import yaml

from knitproof.cli.main import main

EXAMPLES = Path(__file__).parent.parent / "examples"
REQUEST = EXAMPLES / "bonnet-3-ans.yaml"
TIMES = "\N{MULTIPLICATION SIGN}"
MINUS = "\N{MINUS SIGN}"


def _write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "demande.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def test_the_output_is_the_reference_file_byte_for_byte(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = main(["calc", str(REQUEST)])

    expected = (EXAMPLES / "sorties" / "bonnet-3-ans.calc.txt").read_text("utf-8")
    assert code == 0
    assert capsys.readouterr().out == expected


def test_the_reference_file_shows_the_values_of_the_engine() -> None:
    expected = (EXAMPLES / "sorties" / "bonnet-3-ans.calc.txt").read_text("utf-8")

    for shown in ("86,4 m", "88 m", "44 cm", "75 rangs", "30 rangs", "28 rangs", "17 rangs"):
        assert shown in expected
    for shown in ("96 m", "48 cm", "120 m", "60 cm"):
        assert shown in expected


def test_without_row_gauge_exit_1_with_the_questions_on_stdout(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = yaml.safe_load(REQUEST.read_text(encoding="utf-8"))
    data["swatch"]["after_blocking"] = {"stitches": "20", "width": {"value": "10", "unit": "cm"}}

    code = main(["calc", str(_write(tmp_path, yaml.safe_dump(data, allow_unicode=True)))])

    captured = capsys.readouterr()
    assert code == 1
    assert "Combien de rangs" in captured.out
    assert "Calotte" not in captured.out


def test_a_missing_file_exits_3_on_stderr(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main(["calc", str(tmp_path / "absent.yaml")])

    captured = capsys.readouterr()
    assert code == 3
    assert "introuvable" in captured.err
    assert captured.out == ""


def test_an_invalid_request_exits_3_without_raw_pydantic_message(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main(["calc", str(_write(tmp_path, "head_circumference: 48\nextra: 1\n"))])

    captured = capsys.readouterr()
    assert code == 3
    assert "demande de bonnet invalide" in captured.err
    assert "validation error" not in captured.err
    assert "pydantic" not in captured.err.lower()


def test_without_argument_exits_2() -> None:
    with pytest.raises(SystemExit) as raised:
        main(["calc"])

    assert raised.value.code == 2


def test_the_needle_text_is_rendered(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    data = yaml.safe_load(REQUEST.read_text(encoding="utf-8"))
    data["needles"] = [{"size": "US 6", "kind": "double_pointed"}]

    main(["calc", str(_write(tmp_path, yaml.safe_dump(data, allow_unicode=True)))])

    out = capsys.readouterr().out
    assert "Aiguilles   US 6 : 4 ou 4,25 mm selon le CYC, À VÉRIFIER sur l’emballage" in out


def test_the_reference_file_shows_the_needles() -> None:
    expected = (EXAMPLES / "sorties" / "bonnet-3-ans.calc.txt").read_text("utf-8")

    assert "Aiguilles   4 mm\n" in expected


def test_the_row_gauge_source_is_shown_on_the_height_line() -> None:
    expected = (EXAMPLES / "sorties" / "bonnet-3-ans.calc.txt").read_text("utf-8")

    assert "(30 rangs / 10 cm, À VÉRIFIER, d’après DROPS Children 49-25)" in expected


def test_without_a_source_the_height_line_is_unchanged(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = yaml.safe_load(REQUEST.read_text(encoding="utf-8"))
    for key in ("before_blocking", "after_blocking"):
        del data["swatch"][key]["rows_source"]

    main(["calc", str(_write(tmp_path, yaml.safe_dump(data, allow_unicode=True)))])

    assert "75 rangs (30 rangs / 10 cm)\n" in capsys.readouterr().out


def _data() -> dict[str, object]:
    loaded = yaml.safe_load(REQUEST.read_text(encoding="utf-8"))
    assert isinstance(loaded, dict)
    return loaded


def _run(
    tmp_path: Path, data: dict[str, object], capsys: pytest.CaptureFixture[str]
) -> tuple[int, str, str]:
    code = main(["calc", str(_write(tmp_path, yaml.safe_dump(data, allow_unicode=True)))])
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def _swatch(data: dict[str, object]) -> dict[str, object]:
    swatch = data["swatch"]
    assert isinstance(swatch, dict)
    return swatch


def test_a_before_blocking_swatch_alone_shows_its_source_to_verify(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = _data()
    del _swatch(data)["after_blocking"]
    del data["proposed_cast_on"]

    code, out, _ = _run(tmp_path, data, capsys)

    assert code == 0
    assert "22 m / 10 cm, avant blocage, À VÉRIFIER (source : votre échantillon)" in out
    assert "bloquer (laver puis sécher)" in out
    assert "(30 rangs / 10 cm, À VÉRIFIER, d’après DROPS Children 49-25)" in out


def test_an_unknown_blocking_swatch_exits_1_with_the_question_and_no_summary(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = _data()
    swatch = _swatch(data)
    swatch["unknown_blocking"] = swatch.pop("after_blocking")
    del swatch["before_blocking"]

    code, out, _ = _run(tmp_path, data, capsys)

    assert code == 1
    assert "Ton échantillon a-t-il été mesuré après lavage (blocage) ou avant ?" in out
    assert "Échantillon" not in out
    assert "Calotte" not in out


def test_unknown_blocking_with_another_measure_exits_3(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = _data()
    swatch = _swatch(data)
    swatch["unknown_blocking"] = dict(swatch["after_blocking"])  # type: ignore[call-overload]

    code, _, err = _run(tmp_path, data, capsys)

    assert code == 3
    assert "unknown_blocking" in err


def test_a_label_without_swatch_shows_the_label_source(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = _data()
    del data["swatch"], data["proposed_cast_on"]
    width = {"value": "10", "unit": "cm"}
    data["label_gauge"] = {"stitches": "20", "width": width, "rows": "30", "height": width}

    code, out, _ = _run(tmp_path, data, capsys)

    assert code == 0
    assert "20 m / 10 cm, étiquette, À VÉRIFIER (source : fabricant)" in out
    assert "jauge du fabricant, état de blocage inconnu" in out
    assert "(30 rangs / 10 cm)" in out


def test_neither_swatch_nor_label_exits_1_with_the_question(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = _data()
    del data["swatch"], data["proposed_cast_on"]

    code, out, _ = _run(tmp_path, data, capsys)

    assert code == 1
    assert "QUESTION" in out
    assert "Échantillon" not in out


def test_a_swatch_far_from_the_label_warns_and_keeps_the_blocked_summary(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = _data()
    data["label_gauge"] = {"stitches": "24", "width": {"value": "10", "unit": "cm"}}

    code, out, _ = _run(tmp_path, data, capsys)

    assert code == 0
    assert "ALERTE" in out
    assert "pas assez de mailles pour 10 cm : aiguilles plus fines" in out
    assert "20 m / 10 cm, après blocage (source : votre échantillon)" in out


def test_a_head_in_inches_with_percent_ease_shows_the_formulas_in_cm(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = _data()
    data["head_circumference"] = {"value": "20", "unit": "in", "provenance": "measured"}
    del data["proposed_cast_on"]

    code, out, _ = _run(tmp_path, data, capsys)

    assert code == 0
    assert f"Tour visé   45,72 cm (50,8 {TIMES} 0,9)" in out
    assert f"91,44 m calculées (45,72 {TIMES} 20 / 10) → 92 m" in out


def test_a_head_in_inches_with_cm_ease_shows_the_head_in_cm(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = _data()
    data["head_circumference"] = {"value": "20", "unit": "in", "provenance": "measured"}
    data["ease"] = {"value": "-2", "unit": "cm", "provenance": "entered"}
    del data["proposed_cast_on"]

    code, out, _ = _run(tmp_path, data, capsys)

    assert code == 0
    assert f"Tour visé   48,8 cm (50,8 {MINUS} 2)" in out
    assert f"(48,8 {TIMES} 20 / 10) → 96 m" in out


def test_a_head_in_inches_is_recalled_in_a_conversions_line_before_the_target(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = _data()
    data["head_circumference"] = {"value": "20", "unit": "in", "provenance": "measured"}
    del data["proposed_cast_on"]

    _, out, _ = _run(tmp_path, data, capsys)

    assert "Conversions 20 in = 50,8 cm (tour de tête)\n" in out
    assert out.index("Conversions") < out.index("Tour visé")


def test_a_height_in_inches_is_recalled_in_the_conversions_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = _data()
    data["total_height"] = {"value": "8", "unit": "in", "provenance": "entered"}
    del data["proposed_cast_on"]

    _, out, _ = _run(tmp_path, data, capsys)

    assert "Conversions 8 in = 20,32 cm (hauteur finie)\n" in out


def test_the_conversions_line_only_cites_the_inputs_in_inches(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = _data()
    data["head_circumference"] = {"value": "20", "unit": "in", "provenance": "measured"}
    del data["proposed_cast_on"]

    _, out, _ = _run(tmp_path, data, capsys)

    assert "hauteur finie" not in out
    assert "bord)" not in out


def test_without_inches_there_is_no_conversions_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _, out, _ = _run(tmp_path, _data(), capsys)

    assert "Conversions" not in out


def test_several_inputs_in_inches_are_joined_by_a_spaced_semicolon(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = _data()
    data["head_circumference"] = {"value": "20", "unit": "in", "provenance": "measured"}
    data["total_height"] = {"value": "8", "unit": "in", "provenance": "entered"}
    del data["proposed_cast_on"]

    _, out, _ = _run(tmp_path, data, capsys)

    assert "Conversions 20 in = 50,8 cm (tour de tête) ; 8 in = 20,32 cm (hauteur finie)\n" in out


def test_a_height_in_inches_is_shown_in_cm_on_the_height_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = _data()
    data["total_height"] = {"value": "8", "unit": "in", "provenance": "entered"}
    del data["proposed_cast_on"]

    _, out, _ = _run(tmp_path, data, capsys)

    assert "20,32 cm finis + 5 cm de revers = 25,32 cm tricotés : 76 rangs" in out


def test_a_brim_in_inches_is_shown_in_cm_on_the_brim_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = _data()
    data["total_height"] = {"value": "8", "unit": "in", "provenance": "entered"}
    data["brim_height"] = {"value": "2", "unit": "in", "provenance": "entered"}
    del data["proposed_cast_on"]

    _, out, _ = _run(tmp_path, data, capsys)

    assert f"le revers se tricote deux fois : 2 {TIMES} 5,08 cm)" in out
    assert "2 in = 5,08 cm (bord)" in out
    assert "20,32 cm finis + 5,08 cm de revers = 25,4 cm tricotés" in out


def _flat(height: str, brim: str = "5") -> dict[str, object]:
    data = _data()
    data["worked"] = "flat"
    data["stitch_multiple"] = {"repeat_multiple": 4, "repeat_offset": 2, "provenance": "entered"}
    data["total_height"] = {"value": height, "unit": "cm", "provenance": "entered"}
    data["brim_height"] = {"value": brim, "unit": "cm", "provenance": "entered"}
    del data["proposed_cast_on"]
    return data


def test_a_flat_body_adjusted_down_for_parity_shows_the_difference_then_the_adjustment(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _, out, _ = _run(tmp_path, _flat("19"), capsys)

    assert (
        f"Corps       24 rangs (72 {MINUS} 30 {MINUS} 17 = 25, {MINUS} 1 : "
        "bord et corps en nombre pair à plat)\n"
    ) in out


def test_a_flat_body_adjusted_up_for_parity_shows_the_difference_then_the_adjustment(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _, out, _ = _run(tmp_path, _flat("16", "3.5"), capsys)

    assert (
        f"Corps       21 rangs (58 {MINUS} 21 {MINUS} 17 = 20, + 1 : "
        "bord et corps en nombre pair à plat)\n"
    ) in out


def test_a_flat_body_without_adjustment_shows_the_plain_difference(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _, out, _ = _run(tmp_path, _flat("20"), capsys)

    assert f"Corps       28 rangs (75 {MINUS} 30 {MINUS} 17)\n" in out


def test_the_cast_on_line_shows_the_offset_of_the_stitch_multiple_in_the_round(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = _data()
    data["stitch_multiple"] = {"repeat_multiple": 4, "repeat_offset": 2, "provenance": "entered"}
    del data["proposed_cast_on"]

    _, out, _ = _run(tmp_path, data, capsys)

    assert f"Montage     86,4 m calculées (43,2 {TIMES} 20 / 10) → 86 m, multiple de 4 + 2\n" in out


def test_the_cast_on_line_shows_the_offset_of_the_stitch_multiple_when_flat(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _, out, _ = _run(tmp_path, _flat("20"), capsys)

    assert f"Montage     86,4 m calculées (43,2 {TIMES} 20 / 10) → 86 m, multiple de 4 + 2\n" in out


def _unknown_blocking(data: dict[str, object], choice: str | None) -> dict[str, object]:
    swatch = _swatch(data)
    swatch["unknown_blocking"] = swatch.pop("after_blocking")
    del swatch["before_blocking"]
    del data["proposed_cast_on"]
    if choice is not None:
        data["decisions"] = [
            {
                "question": "gauge_blocking_unknown",
                "choice": choice,
                "decided_on": datetime.date(2026, 11, 23),
                "reason": "mesuré après un lavage",
            }
        ]
    return data


def test_a_decision_after_washing_answers_the_question_and_is_shown(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = _unknown_blocking(_data(), "après lavage")

    code, out, _ = _run(tmp_path, data, capsys)

    assert code == 0
    assert "20 m / 10 cm, après blocage (source : votre choix)" in out
    assert "CHOIX       gauge_blocking_unknown : après lavage" in out
    assert "Le 23/11/2026" in out
    assert "mesuré après un lavage" in out
    assert "Décidé par : votre choix" in out
    assert "QUESTION" not in out
    assert "(30 rangs / 10 cm, À VÉRIFIER, d’après DROPS Children 49-25)" in out


def test_a_decision_before_washing_follows_the_unblocked_swatch_to_verify(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = _unknown_blocking(_data(), "avant lavage")

    code, out, _ = _run(tmp_path, data, capsys)

    assert code == 0
    assert "avant blocage, À VÉRIFIER (source : votre choix)" in out
    assert "CHOIX       gauge_blocking_unknown : avant lavage" in out


def test_a_decision_with_an_unknown_option_exits_3_and_names_the_question(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = _unknown_blocking(_data(), "oui")

    code, out, err = _run(tmp_path, data, capsys)

    assert code == 3
    assert "gauge_blocking_unknown" in err
    assert out == ""


def test_the_blocking_question_shows_its_code_and_choices(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = _unknown_blocking(_data(), None)

    _, out, _ = _run(tmp_path, data, capsys)

    assert "Code : gauge_blocking_unknown" in out
    assert "Choix : après lavage, avant lavage" in out


def test_a_question_that_cannot_be_answered_by_a_decision_shows_no_code(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = _data()
    _swatch(data)["after_blocking"] = {"stitches": "20", "width": {"value": "10", "unit": "cm"}}

    _, out, _ = _run(tmp_path, data, capsys)

    assert "Combien de rangs" in out
    assert "Code :" not in out
    assert "Choix :" not in out


def test_the_odd_crown_question_is_shown_without_a_code(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = _data()
    data["stitch_multiple"] = {"repeat_multiple": 2, "repeat_offset": 1, "provenance": "entered"}
    del data["proposed_cast_on"]

    _, out, _ = _run(tmp_path, data, capsys)

    assert "QUESTION" in out
    assert "Code :" not in out


def test_each_part_shows_its_height_in_cm(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _, out, _ = _run(tmp_path, _data(), capsys)

    assert "10 cm tricotés, rangs estimés d’après DROPS Children 49-25" in out
    assert ("jusqu’à 19,3 cm depuis le montage, rangs estimés d’après DROPS Children 49-25") in out
    assert "environ 5,7 cm" in out


def test_rows_measured_by_the_person_are_not_marked_as_estimated(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = _data()
    for key in ("before_blocking", "after_blocking"):
        del _swatch(data)[key]["rows_source"]  # type: ignore[attr-defined]

    _, out, _ = _run(tmp_path, data, capsys)

    assert "10 cm tricotés\n" in out
    assert "jusqu’à 19,3 cm depuis le montage\n" in out
    assert "estimés" not in out


def test_rows_from_the_label_are_marked_as_estimated(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = _data()
    del data["swatch"], data["proposed_cast_on"]
    width = {"value": "10", "unit": "cm"}
    data["label_gauge"] = {"stitches": "20", "width": width, "rows": "30", "height": width}

    _, out, _ = _run(tmp_path, data, capsys)

    assert "jusqu’à 19,3 cm depuis le montage, rangs estimés d’après l’étiquette\n" in out


def test_without_row_gauge_the_cast_on_is_shown_before_the_question(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = _data()
    _swatch(data)["after_blocking"] = {"stitches": "20", "width": {"value": "10", "unit": "cm"}}

    code, out, _ = _run(tmp_path, data, capsys)

    assert code == 1
    assert f"Montage     86,4 m calculées (43,2 {TIMES} 20 / 10) → 88 m, multiple de 4\n" in out
    assert "Tour fini réel : 44 cm" in out
    assert "Aiguilles   4 mm\n" in out
    assert out.index("88 m, multiple") < out.index("Combien de rangs")
    for absent in ("Hauteur  ", "Bord  ", "Calotte", "Corps"):
        assert absent not in out


def test_without_row_gauge_a_flat_cast_on_counts_its_selvedges(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = _flat("20")
    _swatch(data)["after_blocking"] = {"stitches": "20", "width": {"value": "10", "unit": "cm"}}

    code, out, _ = _run(tmp_path, data, capsys)

    assert code == 1
    assert "→ 86 m, multiple de 4 + 2" in out
    assert "Montage à plat : 88 m, lisières comprises" in out


def test_a_flat_body_ends_on_a_wrong_side_row(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _, out, _ = _run(tmp_path, _flat("19"), capsys)

    assert "jusqu’à 18,3 cm depuis le montage, en finissant par un rang envers" in out


def test_a_brim_in_inches_shows_one_decimal_once_knitted(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = _data()
    data["brim_height"] = {"value": "1.77", "unit": "in", "provenance": "entered"}

    _, out, _ = _run(tmp_path, data, capsys)

    assert f"2 {TIMES} 4,5 cm" in out
    assert " 9 cm tricotés" in out
