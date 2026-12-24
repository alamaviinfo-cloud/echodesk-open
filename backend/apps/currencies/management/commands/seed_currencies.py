from django.core.management.base import BaseCommand

from apps.currencies.models import Currency

CURRENCIES = [
    ("USD", "US Dollar", "$", 2),
    ("EUR", "Euro", "\u20ac", 2),
    ("GBP", "British Pound", "\u00a3", 2),
    ("TRY", "Turkish Lira", "\u20ba", 2),
    ("JPY", "Japanese Yen", "\u00a5", 0),
    ("CNY", "Chinese Yuan", "\u00a5", 2),
    ("CHF", "Swiss Franc", "CHF", 2),
    ("CAD", "Canadian Dollar", "C$", 2),
    ("AUD", "Australian Dollar", "A$", 2),
    ("SAR", "Saudi Riyal", "\ufdfc", 2),
    ("AED", "UAE Dirham", "AED", 2),
    ("KWD", "Kuwaiti Dinar", "KWD", 3),
    ("QAR", "Qatari Riyal", "QAR", 2),
    ("EGP", "Egyptian Pound", "EGP", 2),
    ("JOD", "Jordanian Dinar", "JOD", 3),
    ("INR", "Indian Rupee", "\u20b9", 2),
    ("PKR", "Pakistani Rupee", "PKR", 2),
    ("BDT", "Bangladeshi Taka", "\u09f3", 2),
    ("IDR", "Indonesian Rupiah", "Rp", 0),
    ("MYR", "Malaysian Ringgit", "RM", 2),
    ("SGD", "Singapore Dollar", "S$", 2),
    ("THB", "Thai Baht", "\u0e3f", 2),
    ("VND", "Vietnamese Dong", "\u20ab", 0),
    ("KRW", "South Korean Won", "\u20a9", 0),
    ("BRL", "Brazilian Real", "R$", 2),
    ("MXN", "Mexican Peso", "MX$", 2),
    ("ZAR", "South African Rand", "R", 2),
    ("NGN", "Nigerian Naira", "\u20a6", 2),
    ("KES", "Kenyan Shilling", "KSh", 2),
    ("GHS", "Ghanaian Cedi", "GH\u20b5", 2),
]


class Command(BaseCommand):
    help = "Add the shared currencies. Safe to run again: existing rows are left as they are."

    def handle(self, *args, **options):
        created_count = 0
        for code, name, symbol, decimal_places in CURRENCIES:
            _, created = Currency.objects.get_or_create(
                charity=None,
                code=code,
                defaults={"name": name, "symbol": symbol, "decimal_places": decimal_places},
            )
            if created:
                created_count += 1

        self.stdout.write(self.style.SUCCESS(f"Seeded {created_count} new currencies"))
