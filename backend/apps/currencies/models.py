import uuid

from django.db import models


class Currency(models.Model):
    """The currency list: shared entries (no organization, added by `seed_currencies`) and an organization's own ones.

    An amount is always kept in the currency it was given in. Nothing here converts between currencies.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey(
        "tenants.Charity",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="custom_currencies",
    )
    code = models.CharField(max_length=5)
    name = models.CharField(max_length=100)
    symbol = models.CharField(max_length=5)
    decimal_places = models.PositiveSmallIntegerField(default=2)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]
        verbose_name_plural = "currencies"
        constraints = [
            models.UniqueConstraint(
                fields=["code"],
                condition=models.Q(charity__isnull=True),
                name="uniq_global_currency_code",
            ),
            models.UniqueConstraint(
                fields=["charity", "code"],
                name="uniq_charity_currency_code",
            ),
        ]

    @property
    def is_custom(self) -> bool:
        return self.charity_id is not None

    def __str__(self):
        return f"{self.code} ({self.symbol})"
