
"""Shared configuration for the Secure Classroom Voting System."""

from datetime import datetime, timezone

# Saudi Arabia is UTC+3.
VOTING_START = datetime(2026, 11, 29, 0, 0, tzinfo=timezone.utc)
VOTING_END = datetime(2026, 12, 30, 20, 59, tzinfo=timezone.utc)
CANDIDATES = {
    "1": "Candidate 1",
    "2": "Candidate 2",
    "3": "Candidate 3",
}


def utc_now():
    return datetime.now(timezone.utc)


def as_utc(value):
    """Normalize datetime to UTC. Naive datetime is treated as UTC for tests."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def voting_is_open(now=None):
    """Voting opens at start and closes exactly at VOTING_END."""
    moment = as_utc(now or utc_now())
    return VOTING_START <= moment < VOTING_END


def voting_has_ended(now=None):
    """Results are available at or after the closing time."""
    moment = as_utc(now or utc_now())
    return moment >= VOTING_END
