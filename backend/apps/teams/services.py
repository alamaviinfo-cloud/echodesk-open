"""Team service layer: default-team seeding + assignment helpers."""

from __future__ import annotations

from django.db import transaction

from apps.tenants.models import Charity

from .models import Team

# Default teams seeded for every new charity. Idempotent — created with
# is_system=True so they can't be deleted but can be renamed/edited via API.
DEFAULT_TEAMS = [
    {
        "slug": "social-media",
        "name": "Social Media",
        "description": "Manages social channels, posts, hashtags, and online community engagement.",
        "icon": "megaphone",
        "color": "rose",
        "sort_order": 0,
    },
    {
        "slug": "communications",
        "name": "Communications",
        "description": "Internal and external messaging, press, newsletters, and storytelling.",
        "icon": "mail",
        "color": "sky",
        "sort_order": 1,
    },
    {
        "slug": "outreach",
        "name": "Outreach",
        "description": "Community engagement, partnerships, and beneficiary contact.",
        "icon": "heart-handshake",
        "color": "emerald",
        "sort_order": 2,
    },
    {
        "slug": "operations",
        "name": "Operations",
        "description": "Day-to-day logistics, warehouse, distribution, transport.",
        "icon": "package",
        "color": "amber",
        "sort_order": 3,
    },
    {
        "slug": "fundraising",
        "name": "Fundraising",
        "description": "Donor relations, campaigns, grant applications, and major gifts.",
        "icon": "hand-coins",
        "color": "violet",
        "sort_order": 4,
    },
    {
        "slug": "finance",
        "name": "Finance",
        "description": "Budgets, accounting, reporting, and treasury.",
        "icon": "wallet",
        "color": "indigo",
        "sort_order": 5,
    },
    {
        "slug": "volunteer-coordination",
        "name": "Volunteer Coordination",
        "description": "Volunteer onboarding, scheduling, retention, and recognition.",
        "icon": "users",
        "color": "teal",
        "sort_order": 6,
    },
    {
        "slug": "programs",
        "name": "Programs",
        "description": "Project design, monitoring, evaluation, and impact reporting.",
        "icon": "kanban",
        "color": "cyan",
        "sort_order": 7,
    },
    {
        "slug": "it-and-data",
        "name": "IT & Data",
        "description": "Tools, websites, databases, and data analytics.",
        "icon": "server",
        "color": "slate",
        "sort_order": 8,
    },
    {
        "slug": "administration",
        "name": "Administration",
        "description": "HR, governance, compliance, and office management.",
        "icon": "briefcase",
        "color": "stone",
        "sort_order": 9,
    },
]


# The default teams in the organization's language; English (DEFAULT_TEAMS) is the fallback.
TEAM_TEXTS: dict[str, dict[str, tuple[str, str]]] = {
    "tr": {
        "social-media": (
            "Sosyal Medya",
            "Sosyal medya hesaplarını, paylaşımları, etiketleri ve çevrim içi topluluğu yönetir.",
        ),
        "communications": ("İletişim", "Kurum içi ve dışı iletişim, basın, bültenler ve hikâye anlatımı."),
        "outreach": ("Saha ve Topluluk", "Topluluk ilişkileri, ortaklıklar ve faydalanıcılarla temas."),
        "operations": ("Operasyon", "Günlük lojistik, depo, dağıtım ve ulaşım."),
        "fundraising": ("Kaynak Geliştirme", "Bağışçı ilişkileri, kampanyalar, hibe başvuruları ve büyük bağışlar."),
        "finance": ("Finans", "Bütçe, muhasebe, raporlama ve nakit yönetimi."),
        "volunteer-coordination": (
            "Gönüllü Koordinasyonu",
            "Gönüllülerin katılımı, planlaması, devamlılığı ve takdiri.",
        ),
        "programs": ("Programlar", "Proje tasarımı, izleme, değerlendirme ve etki raporlama."),
        "it-and-data": ("Bilgi İşlem ve Veri", "Araçlar, web siteleri, veri tabanları ve veri analizi."),
        "administration": ("İdari İşler", "İnsan kaynakları, yönetişim, uyum ve ofis yönetimi."),
    },
}


def team_text(spec: dict, locale: str) -> tuple[str, str]:
    """A default team's name and description in `locale`, English when there is no translation."""
    return TEAM_TEXTS.get(locale, {}).get(spec["slug"], (spec["name"], spec["description"]))


def seed_default_teams(charity: Charity) -> int:
    """Create the default teams for a charity, in its language. Idempotent — existing slugs
    are skipped. Returns the number of teams newly created."""
    created = 0
    with transaction.atomic():
        for spec in DEFAULT_TEAMS:
            name, description = team_text(spec, charity.default_locale)
            _, was_created = Team.objects.get_or_create(
                charity=charity,
                slug=spec["slug"],
                defaults={
                    "name": name,
                    "description": description,
                    "icon": spec["icon"],
                    "color": spec["color"],
                    "sort_order": spec["sort_order"],
                    "is_system": True,
                },
            )
            if was_created:
                created += 1
    return created
