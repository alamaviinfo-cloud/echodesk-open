"""Survey questions without the API: what a definition may say, show-if rules, and how answers are checked."""

import pytest

from api.surveys import answers, conditions
from api.surveys import definition as definitions
from tests.survey_helpers import ANSWERS, NEEDS, SCHOOLS, form, question


def normalize(document, **kwargs) -> dict:
    return definitions.normalize(document, ["en", "ar"], "en", **kwargs)


def refusal(run, *args, **kwargs) -> tuple[str, str]:
    with pytest.raises((definitions.DefinitionError, answers.AnswerError)) as refused:
        run(*args, **kwargs)
    error = refused.value
    return error.code.removeprefix("error.surveys."), getattr(error, "key", "") or getattr(error, "question_key", "")


@pytest.mark.parametrize(
    ("index", "change", "code"),
    [
        (1, {"key": "q_name"}, "duplicate_key"),
        (0, {"key": "Bad Key"}, "invalid_key"),
        (0, {"text": {"ar": "نص"}}, "question_text_required"),
        (0, {"type": "slider"}, "invalid_type"),
        # A rule may only look back.
        (0, {"show_if": {"question": "q_rating", "op": "answered"}}, "condition_order"),
        (2, {"show_if": {"question": "q_has_children", "op": "gt", "value": 1}}, "invalid_condition"),
        (4, {"show_if": {"question": "q_needs", "op": "contains", "value": "toys"}}, "invalid_condition"),
        (3, {"options": NEEDS[:1]}, "options_required"),
        (4, {"scale_max": 11}, "invalid_scale"),
        (2, {"min": 10, "max": 1}, "invalid_bounds"),
    ],
)
def test_a_wrong_definition_names_its_question(index, change, code):
    document = form()
    changed = document["sections"][0]["questions"][index]
    changed.update(change)
    assert refusal(normalize, document) == (code, changed["key"])


def test_photos_and_signatures_are_not_for_a_public_survey():
    for kind in ("photo", "signature"):
        assert refusal(normalize, form(question("q_file", kind)), public=True) == ("media_not_public", "q_file")


def test_every_free_text_is_sensitive_whatever_the_builder_says():
    document = form(question("q_more", "short_text", sensitive=False), question("q_place", "gps"))
    kept = {q["key"]: q["sensitive"] for _, q in definitions.questions_of(normalize(document))}
    assert kept["q_name"] and kept["q_comment"] and kept["q_more"]  # nobody marked them
    assert kept["q_faith"] and not kept["q_rating"] and not kept["q_place"]


def test_answers_to_sensitive_questions_are_kept_apart():
    clean = answers.collect(normalize(form()), {**ANSWERS, "q_faith": "a"})
    assert clean.sensitive == {"q_name": "Mary", "q_comment": "Private comment", "q_faith": "a"}
    assert clean.answers == {"q_has_children": False, "q_needs": ["food"], "q_rating": 4}


def test_hidden_questions_are_dropped_and_shown_ones_required():
    document = normalize(form())
    clean = answers.collect(document, {**ANSWERS, "q_children": 3, "q_school": "a"})
    assert "q_children" not in clean.answers and "q_school" not in clean.answers
    with_children = {**ANSWERS, "q_has_children": True}
    assert refusal(answers.collect, document, with_children) == ("answer_required", "q_children")
    assert refusal(answers.collect, document, {**with_children, "q_children": 2}) == ("answer_required", "q_school")


@pytest.mark.parametrize(
    ("key", "value"),
    [("q_rating", 6), ("q_children", 2.5), ("q_needs", ["toys"]), ("q_has_children", "yes"), ("q_name", "x" * 501)],
)
def test_wrong_values_are_refused(key, value):
    raw = {**ANSWERS, "q_has_children": True, "q_children": 1, "q_school": "a", key: value}
    assert refusal(answers.collect, normalize(form()), raw) == ("invalid_answer", key)


def test_a_sensitive_point_never_becomes_the_place_of_the_response():
    document = normalize(form(question("q_home", "gps", sensitive=True), question("q_site", "gps")))
    home = {"q_home": {"lat": 10.5, "lng": 20.5}}
    clean = answers.collect(document, {**ANSWERS, **home})
    assert clean.location is None and clean.sensitive["q_home"]["lat"] == 10.5
    clean = answers.collect(document, {**ANSWERS, **home, "q_site": {"lat": 1, "lng": 2}})
    assert clean.location == (1.0, 2.0)


def test_rules_on_missing_answers_texts_positions_and_dates():
    questions = {
        "q": {"key": "q", "type": "single_choice", "options": SCHOOLS},
        "t": {"key": "t", "type": "short_text", "options": []},
        "l": {"key": "l", "type": "likert", "options": SCHOOLS},
        "d": {"key": "d", "type": "date", "options": []},
    }

    def holds(key, op, value=None, **given) -> bool:
        return conditions.simple_holds({"question": key, "op": op, "value": value}, questions, given)

    # Every operator but answered / not_answered is false on a missing answer, the negations too.
    assert not holds("q", "not_equals", "a") and not holds("q", "not_in", ["a"]) and holds("q", "not_answered")
    assert holds("q", "not_equals", "a", q="b")
    assert holds("t", "equals", "sample", t=" SAMPLE ") and holds("t", "contains", "river", t="The River bank")
    assert holds("l", "gte", 2, l="b") and not holds("l", "gt", 2, l="b")  # a likert answer counts by position
    assert holds("d", "lt", "2026-01-01", d="2025-12-31")


def test_an_answer_counts_for_later_rules_only_while_its_question_is_shown():
    after = {"question": "q_b", "op": "equals", "value": True}
    document = normalize(
        {"sections": [{"key": "s", "questions": [
            question("q_a", "yes_no"),
            question("q_b", "yes_no", show_if={"question": "q_a", "op": "equals", "value": True}),
            question("q_c", "short_text", show_if=after),
        ]}]}
    )  # fmt: skip
    visible, kept = conditions.visible_answers(document, {"q_a": False, "q_b": True, "q_c": "x"})
    assert visible == {"q_a"} and kept == {"q_a": False}
