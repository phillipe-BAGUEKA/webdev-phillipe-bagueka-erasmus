"""Serialize and count provider attempts without retaining student text."""

from datetime import datetime, timezone

from django.db import transaction

from .models import SuggestionAllowance, User

MAX_ATTEMPTS_PER_HOUR = 10


def take_allowance(user_id: int, now: datetime) -> bool:
    """Grant at most ten attempts per account and UTC hour across workers."""
    hour = now.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0)
    with transaction.atomic():
        # Use the same stable user row for simultaneous requests from workers.
        User.objects.select_for_update().get(pk=user_id)
        allowance, _ = SuggestionAllowance.objects.get_or_create(
            user_id=user_id, hour=hour,
        )
        if allowance.attempts >= MAX_ATTEMPTS_PER_HOUR:
            return False
        allowance.attempts += 1
        allowance.save(update_fields=["attempts"])
        return True
