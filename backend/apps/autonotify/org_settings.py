"""An organization's automatic-notification settings, with the defaults when it never saved any."""

from apps.autonotify.models import AutoNotifySettings


def get(charity) -> AutoNotifySettings:
    """The saved row, or an unsaved one holding the defaults (reading never writes)."""
    return AutoNotifySettings.objects.filter(charity=charity).first() or AutoNotifySettings(charity=charity)


def locked(charity) -> AutoNotifySettings:
    """The row under a lock (inside a transaction): sends that count against the daily cap run one at a time per
    organization. Created with the defaults when missing (`bulk_create` keeps it out of the change history)."""
    row = AutoNotifySettings.objects.select_for_update().filter(charity=charity).first()
    if row is None:
        AutoNotifySettings.objects.bulk_create([AutoNotifySettings(charity=charity)], ignore_conflicts=True)
        row = AutoNotifySettings.objects.select_for_update().get(charity=charity)
    return row


def sender_name(charity, settings: AutoNotifySettings) -> str:
    return settings.sender_name or charity.name
