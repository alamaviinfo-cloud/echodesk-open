"""Aid signatures: a beneficiary's acknowledgment signature lives on the private storage and opens only
through per-viewer links (`apps.uploads.links`, kind "aid_signature"). The link is checked again at every request:
the viewer must still be active staff of the distribution's organization who may list its distributions
(`beneficiaries.view`), and a signature on a child's aid record opens only for who may see the child."""

import mimetypes

from apps.beneficiaries.models import Distribution
from apps.orphans import shield

READER = "beneficiaries.view"


def signature_url(distribution: Distribution) -> str:
    from apps.uploads import links

    return links.mint("aid_signature", distribution.id) if distribution.signature else ""


def link_target(distribution_id, user):
    """`apps.uploads.links` resolver for "aid_signature"."""
    from apps.modules import gate
    from apps.rbac.services import RBACService
    from apps.tenants.models import Membership
    from apps.uploads.links import Target

    distribution = (
        Distribution.objects.filter(id=distribution_id).exclude(signature="").select_related("charity").first()
    )
    if distribution is None:
        return None
    charity = distribution.charity
    if not gate.module_enabled_sync(charity.id, "beneficiaries"):
        return None
    membership = Membership.objects.filter(user=user, charity=charity, status=Membership.Status.ACTIVE).first()
    if membership is None:
        return None
    if not (membership.is_owner or RBACService.has_permission(user, charity, READER)):
        return None
    if (
        distribution.beneficiary_id
        and shield.child_has_file(distribution.beneficiary_id)
        and not shield.link_sees_orphan_children(user, charity)
    ):
        return None
    name = distribution.signature.name.rsplit("/", 1)[-1]
    return Target(
        field=distribution.signature, name=name, mime=mimetypes.guess_type(name)[0] or "application/octet-stream"
    )
