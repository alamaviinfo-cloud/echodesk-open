"""The photo or scan of a distribution's signed paper list: kept as a sensitive file of the Files registry on the
distribution's person, tagged with the distribution. It is never the distribution's own signature image
(`services.set_signature`), which stays one person's acknowledgment.

The tag names the distribution (`distribution:<id>`). Names and signatures in an image cannot be masked, so the file is
`is_sensitive` (`files.view_sensitive`), and a distribution that involves a child takes no list at all."""

from django.db.models import Q
from django.utils import timezone
from fastapi import HTTPException

from apps.beneficiaries.models import Beneficiary, Distribution
from apps.orphans.shield import children_visible, visible, without_children
from apps.uploads import pipeline

MAX_BYTES = 10 * 1024 * 1024
POLICY = pipeline.Policy(pipeline.IMAGES | pipeline.PDF, MAX_BYTES)
SIGNED_LIST_TAG = "signed list"
ADULT_AGE = 18
CHILD_VULNERABILITIES = (Beneficiary.Vulnerability.ORPHAN, Beneficiary.Vulnerability.UNACCOMPANIED_MINOR)


def tag_of(distribution_id) -> str:
    return f"distribution:{distribution_id}"


def _child(prefix: str, today) -> Q:
    """Under 18 by the date of birth, by the roster's birth year when there is no date, or by the vulnerability."""
    try:
        cutoff = today.replace(year=today.year - ADULT_AGE)
    except ValueError:  # 29 February
        cutoff = today.replace(year=today.year - ADULT_AGE, day=28)
    return (
        Q(**{f"{prefix}date_of_birth__gt": cutoff})
        | Q(**{f"{prefix}vulnerability__in": CHILD_VULNERABILITIES})
        | Q(
            **{
                f"{prefix}date_of_birth__isnull": True,
                f"{prefix}assessment_rows__birth_year__gt": today.year - ADULT_AGE,
            }
        )
    )


def _takes_a_list(rows):
    """Not cancelled, and no child on it. A household's distribution (no beneficiary) lists every member, so a child
    among them keeps the list out too."""
    today = timezone.localdate()
    rows = (
        rows.exclude(status=Distribution.Status.CANCELLED)
        .exclude(_child("beneficiary__", today))
        .exclude(_child("household__members__", today))
    )
    if not children_visible():
        # A refusal where every member on screen is an adult would tell that a hidden child lives in the household:
        # someone the children are hidden from attaches a list to no household's distribution.
        rows = rows.filter(household__isnull=True)
    return without_children(without_children(rows, prefix="beneficiary__"), prefix="household__members__")


def attach_sync(charity, user, distribution_id, upload: dict) -> dict:
    from api.files.services import _create_file_sync

    rows = Distribution.objects.filter(id=distribution_id, charity=charity)
    distribution = visible(rows, prefix="beneficiary__").first()
    if distribution is None:
        raise HTTPException(status_code=404, detail="error.beneficiaries.not_found")
    if not _takes_a_list(rows).exists():
        # One code for every reason: which one it was could tell that a child has an orphan file.
        raise HTTPException(status_code=409, detail="error.beneficiaries.signed_list_not_allowed")
    meta = {
        "name": upload["filename"],
        "is_sensitive": True,
        "beneficiary_id": distribution.beneficiary_id,
        "tags": [SIGNED_LIST_TAG, tag_of(distribution.pk)],
    }
    return {"file_id": _create_file_sync(charity, user, upload, meta)["id"]}
