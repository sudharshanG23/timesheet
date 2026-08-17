"""Shared application constants."""

import os
import secrets as _secrets


def generate_random_password(length: int = 16) -> str:
    """Generate a cryptographically secure random password for new users."""
    return _secrets.token_urlsafe(length)


# Legacy sentinel — ONLY used to *detect* and migrate users still on the
# historical default password so we can force them to reset.
# DO NOT use this value as the password for any newly seeded user.
# Bootstrap / seed scripts must call ``get_bootstrap_password()`` instead.
DEFAULT_USER_PASSWORD = "Light@123"


def get_bootstrap_password() -> str:
    """Return the bootstrap password for seed / create-admin scripts.

    Order of precedence:
    1. ``ADMIN_BOOTSTRAP_PASSWORD`` environment variable (recommended).
    2. A freshly generated 24-char URL-safe random password (printed nowhere;
       callers should set ``force_password_reset=1`` on the created user and
       deliver the credentials out-of-band).
    """
    env_value = os.environ.get("ADMIN_BOOTSTRAP_PASSWORD", "").strip()
    if env_value:
        return env_value
    return generate_random_password(24)

# Task assignment workflow states.
ASSIGNMENT_PENDING = 0
ASSIGNMENT_ACCEPTED = 1
ASSIGNMENT_REJECTED = 2
ASSIGNMENT_DELEGATED = 3

# Task assignment log actions.
ASSIGNMENT_ACTION_ACCEPTED = 1
ASSIGNMENT_ACTION_REJECTED = 2
ASSIGNMENT_ACTION_DELEGATED = 3

# Notification event types.
TASK_ASSIGNED = "TASK_ASSIGNED"
TASK_ACCEPTED = "TASK_ACCEPTED"
TASK_REJECTED = "TASK_REJECTED"
TASK_DELEGATED = "TASK_DELEGATED"
TASK_COMMENTED = "TASK_COMMENTED"
TIMESHEET_SUBMITTED = "TIMESHEET_SUBMITTED"
TIMESHEET_APPROVED = "TIMESHEET_APPROVED"
