import uuid

from django.db import models


class Team(models.Model):
    """Charity-scoped working group (e.g. Social Media, Operations). Members
    belong to teams via TeamMembership."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey(
        "tenants.Charity",
        on_delete=models.CASCADE,
        related_name="teams",
    )
    name = models.CharField(max_length=100)
    slug = models.SlugField(
        max_length=80,
        help_text="Stable identifier for the team (e.g. 'social-media').",
    )
    description = models.TextField(blank=True, default="")
    icon = models.CharField(
        max_length=50,
        blank=True,
        default="",
        help_text="Lucide icon name shown on the team card (e.g. 'megaphone').",
    )
    color = models.CharField(
        max_length=20,
        blank=True,
        default="slate",
        help_text="Tailwind color keyword used for the team badge (e.g. 'rose').",
    )
    is_system = models.BooleanField(
        default=False,
        help_text="System-seeded team — cannot be deleted, name/slug locked.",
    )
    sort_order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("charity", "slug")
        ordering = ["sort_order", "name"]

    def __str__(self):
        return f"{self.name} ({self.charity.slug})"


class TeamMembership(models.Model):
    """Through table linking a Team to a Membership. A member can be in many
    teams; a team can have many members. The optional `role` label captures
    the member's function inside that team (e.g. 'Lead', 'Coordinator')."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    team = models.ForeignKey(
        Team,
        on_delete=models.CASCADE,
        related_name="team_memberships",
    )
    membership = models.ForeignKey(
        "tenants.Membership",
        on_delete=models.CASCADE,
        related_name="team_memberships",
    )
    role = models.CharField(
        max_length=80,
        blank=True,
        default="",
        help_text="Optional label for the member's role inside this team (e.g. 'Lead').",
    )
    is_lead = models.BooleanField(default=False)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("team", "membership")
        ordering = ["-is_lead", "joined_at"]

    def __str__(self):
        return f"{self.membership} → {self.team}"


class VolunteerTeamMembership(models.Model):
    """Links a Team to a Volunteer. Mirrors TeamMembership but for the
    volunteer pool instead of charity members."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    team = models.ForeignKey(
        Team,
        on_delete=models.CASCADE,
        related_name="volunteer_memberships",
    )
    volunteer = models.ForeignKey(
        "volunteers.Volunteer",
        on_delete=models.CASCADE,
        related_name="team_memberships",
    )
    role = models.CharField(max_length=80, blank=True, default="")
    is_lead = models.BooleanField(default=False)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("team", "volunteer")
        ordering = ["-is_lead", "joined_at"]

    def __str__(self):
        return f"{self.volunteer} → {self.team}"
