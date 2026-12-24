"""Staff changes to a stored response: its links to records, or its deletion (sync). Answers never change:
a response is what the respondent gave."""

from django.db import transaction

from api.scoping import ensure_rows_sync

from .collect import refuse_hidden_child
from .results import get_response

LINK_FIELDS = ("beneficiary_id", "household_id")


def relink_sync(charity, survey, response_id, data: dict) -> None:
    from apps.beneficiaries.models import Beneficiary, BeneficiaryHousehold

    for name, model in (("beneficiary_id", Beneficiary), ("household_id", BeneficiaryHousehold)):
        if data.get(name):
            ensure_rows_sync(model, charity.id, [data[name]])
    refuse_hidden_child(data.get("beneficiary_id"))
    with transaction.atomic():
        response = get_response(charity, survey, response_id)
        changed = []
        for name in LINK_FIELDS:
            if name in data:
                setattr(response, name, data[name])
                changed.append(name)
        if data.get("location_label") is not None:
            response.location_label = data["location_label"].strip()[:120]
            changed.append("location_label")
        if changed:
            response.save(update_fields=changed)


def delete_sync(charity, survey, response_id) -> None:
    response = get_response(charity, survey, response_id)
    with transaction.atomic():
        # Its photos and signatures go with it (their files after commit: apps.files.stored_files).
        response.delete()
