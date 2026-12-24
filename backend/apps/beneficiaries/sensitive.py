"""Beneficiary fields that are sensitive personal data.

Hidden from people without `beneficiaries.view_sensitive`, and never kept in
the change history.
"""

BENEFICIARY_FIELDS = ("national_id_number", "phone", "vulnerability", "disability_type", "notes")
HOUSEHOLD_FIELDS = ("phone", "email", "address", "income_level", "notes")
