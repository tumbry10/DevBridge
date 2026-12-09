"""Core domain services."""

from __future__ import annotations

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.core.exceptions import ValidationDomainError
from apps.core.models import ReferenceCounter


def generate_reference(prefix: str, year: int | None = None) -> str:
    """Generate a concurrency-safe yearly-resetting reference (e.g. REQ-2026-0001)."""
    valid_prefixes = {choice[0] for choice in ReferenceCounter.Prefix.choices}
    if prefix not in valid_prefixes:
        raise ValidationDomainError(
            f"Unsupported reference prefix '{prefix}'.",
            code="INVALID_REFERENCE_PREFIX",
        )

    target_year = year if year is not None else timezone.localdate().year

    with transaction.atomic():
        counter = (
            ReferenceCounter.objects.select_for_update()
            .filter(prefix=prefix, year=target_year)
            .first()
        )
        if counter is None:
            try:
                with transaction.atomic():
                    ReferenceCounter.objects.create(
                        prefix=prefix,
                        year=target_year,
                        last_number=0,
                    )
            except IntegrityError:
                pass
            counter = ReferenceCounter.objects.select_for_update().get(
                prefix=prefix,
                year=target_year,
            )

        counter.last_number += 1
        counter.save(update_fields=["last_number"])
        return f"{prefix}-{target_year}-{counter.last_number:04d}"
