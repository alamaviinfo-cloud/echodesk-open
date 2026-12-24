#!/usr/bin/env python3
"""Fill an empty EchoDesk Open organization with invented data, through the public API only.

    DEMO_PASSWORD=... python3 create_demo_data.py --email owner@example.org

Run it once, on a new organization, after its owner has accepted the invitation. It signs in as that owner, so what it
may do is what an owner may do. Every person, place and number is invented and stands for no real country, community or
organization. Never run it on a server that holds real data: it refuses any address that is not on this computer.

Needs Python 3.9 or later and nothing else.
"""

import argparse
import getpass
import json
import os
import struct
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zlib
from datetime import date, timedelta

TODAY = date.today()
COUNTRY, CITY = "Exampleland", "Samplefield"


def day(offset: int) -> str:
    return (TODAY + timedelta(days=offset)).isoformat()


def born(years: int, days: int = 40) -> str:
    """A birth date that keeps the person at this age for most of a year."""
    return (TODAY.replace(day=1) - timedelta(days=round(years * 365.25) + days)).isoformat()


def picture(width=480, height=320, colour=(214, 224, 236)) -> bytes:
    """A plain PNG, drawn here so that the demo carries no photo of anyone."""
    row = b"\0" + bytes(colour) * width
    chunk = lambda kind, body: struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(row * height)) + chunk(b"IEND", b"")


class Problem(Exception):
    pass


class Api:
    """The few calls this script needs: JSON in, JSON out, a clear message when the server says no."""

    def __init__(self, base: str):
        self.base = base.rstrip("/")
        self.token = ""
        self.charity = ""

    def call(self, method: str, path: str, body=None, *, form=None, files=None, public=False):
        headers, data = {}, None
        if files is not None:
            boundary = uuid.uuid4().hex
            data = b""
            for name, value in (form or {}).items():
                data += f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()
            for name, (filename, kind, content) in files.items():
                head = f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; filename="{filename}"\r\n'
                data += f"{head}Content-Type: {kind}\r\n\r\n".encode() + content + b"\r\n"
            data += f"--{boundary}--\r\n".encode()
            headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
        elif form is not None:
            data = urllib.parse.urlencode(form).encode()
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        elif body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        if self.token and not public:
            headers["Authorization"] = f"Bearer {self.token}"
        prefix = f"/charities/{self.charity}" if self.charity and not public and not path.startswith("/auth") else ""
        request = urllib.request.Request(self.base + prefix + path, data, headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=60) as answer:
                text = answer.read()
        except urllib.error.HTTPError as error:
            raise Problem(f"{method} {prefix and '…'}{path} → {error.code} {error.read().decode()[:600]}") from None
        return json.loads(text) if text else None

    def get(self, path):
        return self.call("GET", path)

    def post(self, path, body=None, **more):
        return self.call("POST", path, {} if body is None and not more else body, **more)

    def put(self, path, body):
        return self.call("PUT", path, body)

    def patch(self, path, body):
        return self.call("PATCH", path, body)


def sign_in(api: Api, email: str, password: str) -> None:
    answer = api.post("/auth/token", form={"username": email, "password": password})
    if "access_token" not in answer:
        raise Problem("This account asks for a two-factor code; use an owner without one for the demo.")
    api.token = answer["access_token"]
    charities = api.get("/charities")
    if len(charities) != 1:
        raise Problem("The demo needs an account that belongs to exactly one organization.")
    api.charity = charities[0]["id"]


def open_modules(api: Api, password: str) -> None:
    for key in ("beneficiaries", "surveys", "applications", "volunteers", "orphans"):
        api.put(f"/modules/{key}", {"enabled": True})
    # Child files ask for the password again before they open.
    api.post("/orphans/step-up", {"password": password})


# ── households and assessments ──

# (head, gender, relation to the children, community, phone, members, answers)
# A member: given name, birth year, gender, relation, school or work.
FAMILIES = (
    ("Ilvara Quenby", "female", "mother", "Hillside", 11,
     (("Ilvara", 1989, "female", "head", "unemployed"), ("Tobin", 2015, "male", "child", "out_of_school"),
      ("Marlo", 2018, "female", "child", "in_school")),
     {"head_marital_status": "widowed", "monthly_income_band": "under_5000", "income_sources": ["ngo_aid"],
      "housing_type": "rent", "housing_problems": ["damp"], "meal_skipping": "often",
      "food_access": "insufficient", "school_age_out_of_school": 1, "chronic_illness": "no",
      "interventions": ["orphan_sponsorship", "monthly_food", "winter_kit", "education_support"],
      "mother_needs": ["vocational_training"], "mother_vocational_field": "Tailoring", "mother_education": "primary",
      "father_education": "unknown", "literacy": "yes", "languages": ["en"], "elderly_over_60": 0, "pregnant_or_lactating": 0,
      "members_with_disability": 0, "has_support_nearby": "yes", "support_from": ["neighbours"],
      "support_note": "A neighbour looks after the girl when the mother is out.", "working_members": 0, "has_debt": "yes",
      "other_aid": ["municipality"], "other_aid_note": "Firewood, once a winter", "monthly_rent": 350, "rooms": 2,
      "heating": "stove", "healthcare_access": "limited", "regular_medication": "no",
      "observation": "One room is heated. The boy stopped school last spring."}),
    ("Orrin Vellacott", "male", "grandparent", "Hillside", 12,
     (("Orrin", 1958, "male", "head", "retired"), ("Pell", 2013, "male", "grandchild", "in_school"),
      ("Sunniva", 2016, "female", "grandchild", "in_school"), ("Juno", 2021, "female", "grandchild", "not_school_age")),
     {"head_marital_status": "widowed", "monthly_income_band": "5000_10000", "income_sources": ["relative_support"],
      "housing_type": "owned", "housing_problems": ["overcrowded"], "meal_skipping": "sometimes",
      "food_access": "partial", "chronic_illness": "yes", "regular_medication": "yes", "wg_walking": "a_lot_of_difficulty",
      "interventions": ["orphan_sponsorship", "health", "monthly_food"],
      "observation": "The grandfather walks with difficulty and collects the children from school himself."}),
    ("Thessa Marrowby", "female", "mother", "Riverside", 13,
     (("Thessa", 1992, "female", "head", "working"), ("Corwin", 1990, "male", "spouse", "unemployed"),
      ("Linnet", 2019, "female", "child", "not_school_age")),
     {"head_marital_status": "married", "monthly_income_band": "10000_20000", "income_sources": ["daily_work"],
      "housing_type": "rent", "meal_skipping": "never", "food_access": "adequate", "chronic_illness": "no",
      "interventions": ["livelihood"], "father_needs": ["employment"], "observation": "Looking for steady work."}),
    ("Bramwell Ostrey", "male", "father", "Lakeside", 14,
     (("Bramwell", 1984, "male", "head", "working"), ("Odalie", 2012, "female", "child", "in_school"),
      ("Fenwick", 2014, "male", "child", "out_of_school")),
     {"head_marital_status": "widowed", "monthly_income_band": "5000_10000", "income_sources": ["daily_work"],
      "housing_type": "rent", "housing_problems": ["eviction_risk"], "has_debt": "yes", "meal_skipping": "sometimes",
      "food_access": "partial", "school_age_out_of_school": 1, "chronic_illness": "unknown",
      "interventions": ["education_support", "housing"], "observation": "Two months of rent are owed."}),
    ("Yevara Lindquill", "female", "other_relative", "Lakeside", 15,
     (("Yevara", 1975, "female", "head", "homemaker"), ("Rowan", 2017, "male", "other_relative", "in_school")),
     {"head_marital_status": "single", "monthly_income_band": "none", "income_sources": ["no_income"],
      "housing_type": "free_by_relatives", "meal_skipping": "often", "food_access": "insufficient",
      "chronic_illness": "no", "interventions": ["monthly_food", "psychosocial"],
      "observation": "An aunt cares for the boy since last year."}),
    ("Maren Holloway", "female", "mother", "Riverside", 16,
     (("Maren", 1994, "female", "head", "working"), ("Isolde", 2017, "female", "child", "in_school"),
      ("Bran", 2020, "male", "child", "not_school_age"), ("Edda", 2022, "female", "child", "not_school_age")),
     {"head_marital_status": "divorced", "monthly_income_band": "5000_10000", "income_sources": ["daily_work"],
      "housing_type": "rent", "heating": "electric", "meal_skipping": "sometimes", "food_access": "partial",
      "chronic_illness": "no", "interventions": ["hygiene_kit", "income_project"], "mother_needs": ["new_business"],
      "observation": "Bakes at home and would like to sell at the market."}),
    ("Corbin Ashgrove", "male", "father", "Hillside", 17,
     (("Corbin", 1981, "male", "head", "unable"), ("Wenna", 1985, "female", "spouse", "homemaker"),
      ("Tamsin", 2011, "female", "child", "out_of_school"), ("Jory", 2015, "male", "child", "in_school")),
     {"head_marital_status": "married", "monthly_income_band": "under_5000", "income_sources": ["state_aid"],
      "housing_type": "rent", "housing_problems": ["unsafe_building"], "has_debt": "yes", "meal_skipping": "often",
      "food_access": "insufficient", "school_age_out_of_school": 1, "chronic_illness": "yes", "wg_seeing": "cannot_do",
      "members_with_disability": 1, "interventions": ["health", "education_support", "monthly_food"],
      "observation": "The girl stays at home to help her father, who lost his sight."}),
    ("Selwyn Fernhollow", "male", "grandparent", "Riverside", 18,
     (("Selwyn", 1955, "male", "head", "retired"), ("Greta", 1957, "female", "spouse", "homemaker"),
      ("Lowen", 2014, "male", "grandchild", "in_school")),
     {"head_marital_status": "married", "monthly_income_band": "5000_10000", "income_sources": ["state_aid"],
      "housing_type": "owned", "elderly_over_60": 2, "meal_skipping": "never", "food_access": "adequate",
      "chronic_illness": "yes", "regular_medication": "yes", "interventions": ["orphan_sponsorship", "winter_kit"],
      "observation": "The grandparents have cared for the boy for four years."}),
)


def phone(number: int) -> str:
    return f"+1 202 555 01{number:02d}"  # 555-0100 to 555-0199 are reserved for fiction


def assessments(api: Api) -> dict[str, dict]:
    """A round and one form per family → {head name: the saved assessment}."""
    spring = api.post("/assessment-rounds", {
        "name": "Household visits", "code_prefix": "HHA", "country": COUNTRY, "region": CITY, "starts_on": day(-30),
        "ends_on": day(60), "status": "active", "description": "First visits of the year.",
    })  # fmt: skip
    saved = {}
    for index, (head, gender, relation, community, number, members, answers) in enumerate(FAMILIES):
        family = head.split()[-1]
        children = [m for m in members if TODAY.year - m[1] < 18]
        saved[head] = api.post("/assessments", {
            "round_id": spring["id"],
            "household": {"head_name": head, "phone": phone(number), "community": community, "city": CITY, "country": COUNTRY,
                          "address": f"{number} Example Street"},
            "visit_date": day(-24 + 3 * index), "country": COUNTRY, "city": CITY, "region": community, "interview_place": "home",
            "consent_given": True, "consent_by": "head", "consent_language": "en", "head_full_name": head,
            "head_gender": gender, "head_birth_year": members[0][1], "head_relation_to_children": relation,
            "total_members": len(members), "adults": len(members) - len(children), "children_under_18": len(children),
            "members": [
                {"given_name": given, "family_name": family, "birth_year": year, "gender": sex, "relation": role,
                 "school_work": school, "create_new": True}
                for given, year, sex, role, school in members
            ],
            **answers,
        })  # fmt: skip
    return saved


def aid(api: Api, saved: dict[str, dict]) -> None:
    for head, kind, quantity, note in (
        ("Ilvara Quenby", "food_parcel", 1, "Monthly parcel"), ("Ilvara Quenby", "winter_kit", 1, "Coats and blankets"),
        ("Orrin Vellacott", "food_parcel", 1, "Monthly parcel"), ("Bramwell Ostrey", "school_kit", 2, "Two school bags"),
    ):  # fmt: skip
        api.post("/distributions", {
            "household_id": saved[head]["household"]["id"], "aid_type": kind, "quantity": quantity, "unit": "piece",
            "description": note, "distributed_at": day(-6), "status": "distributed", "id_verified": True,
        })  # fmt: skip
    for head, kind, message, sensitive in (
        ("Thessa Marrowby", "suggestion", "Could parcels be handed out in the evening too?", False),
        ("Bramwell Ostrey", "complaint", "A helper spoke rudely to my daughter.", True),
    ):
        api.post("/feedback", {
            "household_id": saved[head]["household"]["id"], "type": kind, "channel": "in_person", "message": message,
            "is_sensitive": sensitive,
        })  # fmt: skip


# ── child files ──


def child_file(api: Api, household_id: str, child: dict, **answers) -> dict:
    return api.post("/orphans", {
        "household_id": household_id, "child": child, "languages": ["English"], "attends_school": True,
        "legal_representative": "custodial_parent", **answers,
    })  # fmt: skip


def child_files(api: Api, saved: dict[str, dict]) -> None:
    api.put("/orphans/settings", {"file_prefix": "CF", "visit_interval_months": 3})
    worker = api.get("/members")[0]["user_id"]
    # The assessment asks only for a birth year; the papers of a child file give the day.
    birthdays = {given: date(year, 1 + len(given) % 9, 3 + 2 * len(given)).isoformat()
                 for family in FAMILIES for given, year, *_ in family[5]}  # fmt: skip
    people = {}
    for assessment in saved.values():
        for row in api.get(f"/beneficiaries?household_id={assessment['household']['id']}")["results"]:
            people[row["first_name"]] = row["id"]
            api.patch(f"/beneficiaries/{row['id']}", {"date_of_birth": birthdays[row["first_name"]]})

    # A file with everything in it: the one to open first.
    quenby = saved["Ilvara Quenby"]["household"]["id"]
    tobin = child_file(
        api, quenby, None, beneficiary_id=people["Tobin"], father_status="deceased", father_status_year=TODAY.year - 2,
        father_cause="illness", father_evidence="document", mother_status="alive", mother_name="Ilvara Quenby",
        lives_with="mother", caregiver_name="Ilvara Quenby", caregiver_relation="mother", caregiver_birth_year=1989,
        caregiver_phone=phone(11), caregiver_work="unemployed", attends_school=False, not_attending_reason="cost",
        responsible_worker_id=worker, intake_date=day(-75), mother_tongue="English", hobbies="Football, drawing",
        favourite_subjects="Maths", talents="Repairs small things at home", dream="To build bridges",
        own_words="I want to sit next to my friend again.",
    )  # fmt: skip
    follow_up(api, tobin["id"], "Ilvara Quenby", [(-75, "intake"), (-8, "presence")], wellbeing=[(-75, 2), (-8, 3)])
    api.post(f"/orphans/{tobin['id']}/goals", {
        "area": "education", "goal": "Back in school by the start of the next term", "for_child": True, "status": "in_progress",
        "due_on": day(45), "next_review_on": day(20), "referral_note": "The school asks for the birth certificate.",
    })  # fmt: skip
    api.post("/orphans/protection", {
        "household_id": quenby, "orphan_id": tobin["id"], "concern_type": "child_labour", "risk_level": "medium",
        "observed": "The boy says he carries boxes at the market on school days.",
        "actions_taken": "Talked with the mother. She did not know about the hours.", "next_follow_up_on": day(7),
    })  # fmt: skip

    ostrey = saved["Bramwell Ostrey"]["household"]["id"]
    odalie = child_file(
        api, ostrey, None, beneficiary_id=people["Odalie"], father_status="alive", father_name="Bramwell Ostrey",
        mother_status="deceased", mother_status_year=TODAY.year - 1, mother_cause="illness", mother_evidence="caregiver_declaration",
        lives_with="father", caregiver_name="Bramwell Ostrey", caregiver_relation="father", caregiver_phone=phone(14),
        caregiver_work="daily", responsible_worker_id=worker, intake_date=day(-12), school_type="middle", grade="8",
        attendance="regular", performance="above", favourite_subjects="Biology", dream="To become a nurse",
    )  # fmt: skip
    follow_up(api, odalie["id"], "Bramwell Ostrey", [(-12, "intake")], wellbeing=[(-12, 3)], assent="given")
    api.post(f"/orphans/{odalie['id']}/submit", {"note": "All papers seen at the first visit."})

    # A new file, still without papers or a visit.
    child_file(
        api, saved["Orrin Vellacott"]["household"]["id"], None, beneficiary_id=people["Sunniva"], father_status="missing",
        mother_status="deceased", mother_status_year=TODAY.year - 3, lives_with="grandparent", caregiver_name="Orrin Vellacott",
        caregiver_relation="grandfather", caregiver_phone=phone(12), caregiver_work="retired",
        legal_representative="de_facto_caregiver", responsible_worker_id=worker, school_type="primary", grade="4",
    )  # fmt: skip


def follow_up(api: Api, file_id: str, caregiver: str, visits, wellbeing, assent: str = "informed") -> None:
    first = visits[0][0]
    api.post(f"/orphans/{file_id}/consents", {
        "purpose": "registration", "given_by_type": "custodial_parent", "given_by_name": caregiver, "child_assent": assent,
        "method": "signature", "language": "en", "given_on": day(first), "valid_until": day(first + 700),
    })  # fmt: skip
    for kind in ("birth_certificate", "caregiver_id", "death_certificate"):
        api.put(f"/orphans/{file_id}/documents/{kind}", {"present": True, "issued_on": day(-900), "verified": True})
    api.post(
        f"/orphans/{file_id}/documents/birth_certificate/file",
        form={}, files={"file": ("birth-certificate.png", "image/png", picture())},
    )  # fmt: skip
    said = {
        "intake": {"school_attendance": "not_attending", "support_received": "no", "new_needs": "Winter shoes, a school place",
                   "note": "First talk at home. The child was shy at first."},
        "presence": {"school_attendance": "not_attending", "support_received": "partly", "new_needs": "A school place",
                     "note": "The winter kit arrived. The child was at home and talked with us."},
    } if len(visits) > 1 else {
        "intake": {"school_attendance": "regular", "support_received": "no", "new_needs": "A desk to study at",
                   "note": "The child was at home and talked with us."},
    }  # fmt: skip
    for (offset, kind), (_, score) in zip(visits, wellbeing):
        visit = api.post(f"/orphans/{file_id}/visits", {
            "kind": kind, "outcome": "done", "visit_date": day(offset), "child_seen": True, "same_address": True,
            "same_caregiver": True, "health_status": "fair", **said[kind],
        })  # fmt: skip
        api.post(f"/orphans/{file_id}/wellbeing", {
            "assessed_on": day(offset), "visit_id": visit["id"], "nutrition": score, "shelter_care": score, "protection": score,
            "health": 3, "psychosocial": score, "education": 2,
        })  # fmt: skip


# ── surveys, applications, volunteers, tasks, files ──


def survey(api: Api) -> None:
    made = api.post("/surveys", {"title": {"en": "After the food parcel"}, "purpose": "pdm", "template": "blank", "languages": ["en"],
                                 "default_language": "en"})  # fmt: skip
    received = {"question": "q_received", "op": "equals", "value": True}
    api.put(f"/surveys/{made['id']}/definition", {"definition": {"sections": [{
        "key": "s_main", "title": {"en": "Your parcel"}, "questions": [
            {"key": "q_received", "type": "yes_no", "text": {"en": "Did you receive a parcel this month?"}, "required": True},
            {"key": "q_rating", "type": "rating", "text": {"en": "How useful was it?"}, "scale_min": 1, "scale_max": 5, "show_if": received},
            {"key": "q_missing", "type": "multiple_choice", "text": {"en": "What was missing?"}, "show_if": received, "options": [
                {"value": "oil", "label": {"en": "Oil"}}, {"value": "milk", "label": {"en": "Baby milk"}},
                {"value": "soap", "label": {"en": "Soap"}}]},
            {"key": "q_comment", "type": "long_text", "text": {"en": "Anything else?"}},
        ]}]}})  # fmt: skip
    api.patch(f"/surveys/{made['id']}", {"field_enabled": True, "internal_enabled": True})
    api.post(f"/surveys/{made['id']}/open")
    version = api.get(f"/surveys/{made['id']}/collect")["version"]["id"]
    for rating, missing in ((4, ["oil"]), (5, []), (2, ["milk", "soap"]), (None, None)):
        answers = {"q_received": rating is not None}
        if rating is not None:
            answers |= {"q_rating": rating, "q_missing": missing}
        api.post(f"/surveys/{made['id']}/responses", {
            "client_uuid": str(uuid.uuid4()), "version_id": version, "channel": "field", "language": "en", "answers": answers,
            "location_label": "Hillside",
        })  # fmt: skip


def forms(api: Api) -> None:
    for kind, title in (("volunteer", "Become a volunteer"), ("beneficiary", "Ask for support")):
        api.post("/application-forms", {
            "kind": kind, "language": "en", "title": title, "intro": "It takes about five minutes.", "is_active": True,
            "thank_you_text": "Thank you. We read every application.", "consent_text": "You may use my answers to handle this application.",
        })  # fmt: skip


def volunteers(api: Api) -> list[dict]:
    made = []
    for index, (first, last, skills) in enumerate((("Kestrel", "Dunmore", "Driving"), ("Amary", "Thistlewood", "First aid"),
                                                  ("Perrin", "Halloway", "Teaching"))):  # fmt: skip
        made.append(api.post("/volunteers", {
            "first_name": first, "last_name": last, "email": f"{first.lower()}@example.org", "phone": phone(30 + index),
            "date_of_birth": born(24 + index), "city": CITY, "country": COUNTRY, "availability_frequency": "weekends",
            "previous_experience": skills, "agreed_code_of_conduct": True, "agreed_data_privacy": True, "agreed_terms": True,
            "consent_channel": "in_person", "volunteer_type": "continuous",
        }))  # fmt: skip
    for volunteer in made[:2]:
        for status in ("under_review", "approved", "active"):
            api.post(f"/volunteers/{volunteer['id']}/transition", {"to_status": status, "note": ""})
    return made


def tasks(api: Api, helpers: list[dict]) -> None:
    board = api.post("/task-boards", {"name": "Field work", "description": "Visits and deliveries", "color": "emerald"})
    me = api.get("/members")[0]["id"]
    for title, due, priority, volunteer in (
        ("Deliver the winter kit to Hillside", 2, "high", helpers[0]), ("Call the school about a free place", 4, "normal", None),
        ("Print new paper forms", 9, "low", None), ("Check the first aid boxes", -1, "normal", helpers[1]),
    ):
        api.post("/tasks", {
            "board_id": board["id"], "title": title, "due_date": day(due), "priority": priority, "member_assignee_ids": [me],
            "volunteer_assignee_ids": [volunteer["id"]] if volunteer else [],
        })  # fmt: skip


def documents(api: Api) -> None:
    text = b"Example Aid - field guide (demo)\n\n1. Say who you are.\n2. Ask before you write.\n3. Thank the family.\n"
    api.post("/files", form={"name": "Field guide", "note": "Read before the first visit"},
             files={"file": ("field-guide.txt", "text/plain", text)})  # fmt: skip
    api.post("/files", form={"name": "Vehicle insurance", "expires_at": day(20)},
             files={"file": ("vehicle-insurance.png", "image/png", picture(colour=(236, 226, 208)))})  # fmt: skip


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--api", default="http://127.0.0.1:8000/api/v1", help="Address of the API (default: %(default)s).")
    parser.add_argument("--email", required=True, help="The owner's e-mail address. The password: DEMO_PASSWORD, or it is asked.")
    options = parser.parse_args()
    if urllib.parse.urlsplit(options.api).hostname not in ("127.0.0.1", "localhost", "::1"):
        sys.exit("The demo data goes only into a server on this computer.")
    api = Api(options.api)
    try:
        password = os.environ.get("DEMO_PASSWORD") or getpass.getpass("Password: ")
        sign_in(api, options.email, password)
        if api.get("/assessments")["count"]:
            sys.exit("This organization already has assessments. The demo needs a new one.")
        open_modules(api, password)
        for name, step in (
            ("Households and assessments", lambda: saved.update(assessments(api))),
            ("Aid and feedback", lambda: aid(api, saved)),
            ("Child files", lambda: child_files(api, saved)),
            ("Survey", lambda: survey(api)),
            ("Application forms", lambda: forms(api)),
            ("Volunteers and tasks", lambda: tasks(api, volunteers(api))),
            ("Files", lambda: documents(api)),
        ):
            step()
            print("done:", name)
    except Problem as problem:
        sys.exit(f"Stopped: {problem}")


saved: dict[str, dict] = {}

if __name__ == "__main__":
    main()
