"""Photo and signature answers on the private storage, opened only through per-viewer links
(`apps.uploads.links` kind "survey_media", checked again at every request): the viewer must still be active staff
of the organization holding `surveys.view`, and `surveys.view_sensitive` for the answer of a sensitive question."""

import mimetypes

from apps.surveys.models import SurveyMedia

LINK_KIND = "survey_media"


def link_target(media_id, user):
    """`apps.uploads.links` resolver for "survey_media"."""
    from apps.modules import gate
    from apps.rbac.services import RBACService
    from apps.tenants.models import Membership
    from apps.uploads.links import Target

    media = SurveyMedia.objects.filter(id=media_id).exclude(file="").select_related("charity").first()
    if media is None:
        return None
    charity = media.charity
    access = gate.charity_access_sync(charity.id)
    if not access.exists or access.blocked or "surveys" not in access.modules:
        return None
    membership = Membership.objects.filter(user=user, charity=charity, status=Membership.Status.ACTIVE).first()
    if membership is None:
        return None
    if not membership.is_owner:
        permissions = RBACService.get_user_permissions(user, charity)
        if "surveys.view" not in permissions:
            return None
        if media.is_sensitive and "surveys.view_sensitive" not in permissions:
            return None
    name = media.file.name.rsplit("/", 1)[-1]
    return Target(field=media.file, name=name, mime=media.content_type or mimetypes.guess_type(name)[0] or "")
