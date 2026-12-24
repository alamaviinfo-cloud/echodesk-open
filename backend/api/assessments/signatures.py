"""The consent signature drawn on an assessment: private storage, per-viewer links (`apps.uploads.links` kind
"assessment_signature"), re-checked at every request: active staff of the assessment's
organization holding `assessments.view_sensitive` (or the owner)."""

import base64
import binascii
import mimetypes

from fastapi import HTTPException

from apps.assessments.models import HouseholdAssessment
from apps.uploads import pipeline

POLICY = pipeline.Policy(types=pipeline.IMAGES, max_bytes=300 * 1024)


def decode(data: str | None) -> bytes | None:
    """A data URL or bare base64 → bytes; None when nothing was drawn."""
    if not data:
        return None
    payload = data.split(",", 1)[1] if data.startswith("data:") else data
    try:
        return base64.b64decode(payload, validate=True)
    except binascii.Error, ValueError:
        raise HTTPException(status_code=400, detail="error.assessments.invalid_signature") from None


def signature_url(assessment: HouseholdAssessment) -> str:
    from apps.uploads import links

    return links.mint("assessment_signature", assessment.id) if assessment.consent_signature else ""


def link_target(assessment_id, user):
    """`apps.uploads.links` resolver for "assessment_signature"."""
    from apps.modules import gate
    from apps.rbac.services import RBACService
    from apps.tenants.models import Membership
    from apps.uploads.links import Target

    assessment = (
        HouseholdAssessment.objects.filter(id=assessment_id)
        .exclude(consent_signature="")
        .select_related("charity")
        .first()
    )
    if assessment is None:
        return None
    charity = assessment.charity
    if not gate.module_enabled_sync(charity.id, "beneficiaries"):
        return None
    membership = Membership.objects.filter(user=user, charity=charity, status=Membership.Status.ACTIVE).first()
    if membership is None:
        return None
    if not (membership.is_owner or RBACService.has_permission(user, charity, "assessments.view_sensitive")):
        return None
    name = assessment.consent_signature.name.rsplit("/", 1)[-1]
    return Target(
        field=assessment.consent_signature, name=name, mime=mimetypes.guess_type(name)[0] or "application/octet-stream"
    )
