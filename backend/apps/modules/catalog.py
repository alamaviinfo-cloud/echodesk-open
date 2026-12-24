"""The modules an organization can switch on or off, and which API paths belong to each.

The gate (`api.modules.gate`) maps the first path segment after `/charities/{id}/` to a module and refuses the request
when that module is off. A segment that is not listed here is core and always available (members, tasks, files, settings).
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Module:
    key: str
    # API path segments under /charities/{charity_id}/ that belong to this module.
    segments: tuple[str, ...]
    default_on: bool = False
    # Modules it cannot work without: it is off while any of them is off.
    requires: tuple[str, ...] = ()


MODULES: tuple[Module, ...] = (
    Module(
        "beneficiaries",
        (
            "beneficiaries",
            "beneficiary-counts",
            "beneficiary-reach-report",
            "distributions",
            "households",
            "feedback",
            "feedback-counts",
            "assessments",
            "assessment-rounds",
        ),
        default_on=True,
    ),
    # Child files sit on the households of the beneficiaries module. Off until the organization turns it on.
    Module("orphans", ("orphans",), requires=("beneficiaries",)),
    Module("surveys", ("surveys", "survey-responses"), default_on=True),
    Module("applications", ("applications", "application-forms")),
    Module("volunteers", ("volunteers", "volunteer-roles")),
)

MODULE_KEYS: tuple[str, ...] = tuple(m.key for m in MODULES)
MODULES_BY_KEY: dict[str, Module] = {m.key: m for m in MODULES}
_SEGMENT_TO_MODULE: dict[str, str] = {segment: m.key for m in MODULES for segment in m.segments}


def module_for_segment(segment: str) -> str | None:
    """The module that owns an API segment; None for core paths."""
    return _SEGMENT_TO_MODULE.get(segment)


def chosen_modules(charity) -> set[str]:
    """The defaults with the organization's own choices applied."""
    choices = charity.module_choices or {}
    return {m.key for m in MODULES if bool(choices.get(m.key, m.default_on))}


def effective_modules(charity) -> list[str]:
    """Modules that are on, in catalog order, without those that miss a required module."""
    enabled = chosen_modules(charity)
    while True:
        # Repeat until stable: dropping one module may drop another that needed it.
        blocked = {key for key in enabled if not set(MODULES_BY_KEY[key].requires) <= enabled}
        if not blocked:
            return [key for key in MODULE_KEYS if key in enabled]
        enabled -= blocked


def module_states(charity) -> list[dict]:
    """Every module as the settings page shows it, in catalog order."""
    effective, chosen = set(effective_modules(charity)), chosen_modules(charity)
    return [
        {
            "key": m.key,
            "enabled": m.key in effective,
            "chosen": m.key in chosen,
            "default_on": m.default_on,
            "requires": list(m.requires),
            "missing_requires": [key for key in m.requires if key not in effective],
        }
        for m in MODULES
    ]
