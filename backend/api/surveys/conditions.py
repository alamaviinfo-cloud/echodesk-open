"""Show-if rules: which sections and questions a respondent sees, given the answers so far.

The server evaluates them again on every submission (whatever the device showed): answers to hidden questions are
dropped and `required` applies to visible questions only. Semantics (the frontend applies the same rules):
a referenced answer is *missing* when its question is hidden or unanswered; `answered` / `not_answered` test that,
and every other operator is false on a missing answer — `not_equals` and `not_in` included.
"""

from .definition import questions_of


def is_missing(value) -> bool:
    return value is None or value == "" or value == [] or value == {}


def _fold(text: str) -> str:
    """Trimmed, lower-cased the Turkish way (I → ı, İ → i), as the frontend does."""
    return str(text).strip().replace("İ", "i").replace("I", "ı").lower()


def _position(question: dict, value) -> int | None:
    for index, option in enumerate(question.get("options") or []):
        if option["value"] == value:
            return index + 1
    return None


def _ordered(question: dict, answer):
    """The comparable form of an answer for gt/gte/lt/lte (likert: the option's 1-based position)."""
    if question["type"] == "likert":
        return _position(question, answer)
    if question["type"] == "date":
        return str(answer)
    if isinstance(answer, bool) or not isinstance(answer, (int, float)):
        return None
    return answer


def _compare(op: str, left, right) -> bool:
    if left is None or right is None:
        return False
    try:
        return {"gt": left > right, "gte": left >= right, "lt": left < right, "lte": left <= right}[op]
    except TypeError:
        return False


def _equals(question: dict, answer, value) -> bool:
    if question["type"] in ("short_text", "long_text"):
        return isinstance(answer, str) and isinstance(value, str) and _fold(answer) == _fold(value)
    if isinstance(answer, bool) != isinstance(value, bool):
        return False
    return answer == value


def _in(question: dict, answer, values: list) -> bool:
    if question["type"] == "multiple_choice":
        return isinstance(answer, list) and any(item in values for item in answer)
    return answer in values


def _contains(question: dict, answer, value) -> bool:
    if question["type"] == "multiple_choice":
        return isinstance(answer, list) and value in answer
    return isinstance(answer, str) and isinstance(value, str) and _fold(value) in _fold(answer)


def simple_holds(condition: dict, questions: dict, answers: dict) -> bool:
    question = questions.get(condition["question"])
    answer = answers.get(condition["question"])
    op = condition["op"]
    missing = question is None or is_missing(answer)
    if op == "answered":
        return not missing
    if op == "not_answered":
        return missing
    if missing:
        return False
    value = condition.get("value")
    if op == "equals":
        return _equals(question, answer, value)
    if op == "not_equals":
        return not _equals(question, answer, value)
    if op == "in":
        return _in(question, answer, value or [])
    if op == "not_in":
        return not _in(question, answer, value or [])
    if op == "contains":
        return _contains(question, answer, value)
    return _compare(op, _ordered(question, answer), value)


def holds(condition, questions: dict, answers: dict) -> bool:
    """A section's or question's rule (None = always shown)."""
    if condition is None:
        return True
    if "all" in condition:
        return all(simple_holds(item, questions, answers) for item in condition["all"])
    if "any" in condition:
        return any(simple_holds(item, questions, answers) for item in condition["any"])
    return simple_holds(condition, questions, answers)


def visible_answers(definition: dict, answers: dict) -> tuple[set[str], dict]:
    """The keys of the questions the respondent sees and the answers that remain once hidden ones are dropped.

    Walks the questions in order; an answer counts for later rules only while its question is visible."""
    questions = {question["key"]: question for _, question in questions_of(definition)}
    kept: dict = {}
    visible: set[str] = set()
    for section in definition.get("sections", []):
        section_shown = holds(section.get("show_if"), questions, kept)
        for question in section["questions"]:
            if not section_shown or not holds(question.get("show_if"), questions, kept):
                continue
            visible.add(question["key"])
            if question["key"] in answers and not is_missing(answers[question["key"]]):
                kept[question["key"]] = answers[question["key"]]
    return visible, kept
