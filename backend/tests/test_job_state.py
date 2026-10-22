import pytest

from app.schemas.job import JobStatus
from app.services.job_state import (
    InvalidStateTransitionError,
    can_transition,
    is_terminal_state,
    validate_transition,
)


def test_legal_state_transitions() -> None:
    # queued transitions
    assert can_transition(JobStatus.QUEUED, JobStatus.PROCESSING)
    assert can_transition(JobStatus.QUEUED, JobStatus.CANCELLED)
    assert can_transition(JobStatus.QUEUED, JobStatus.FAILED)

    # processing transitions
    assert can_transition(JobStatus.PROCESSING, JobStatus.SUCCEEDED)
    assert can_transition(JobStatus.PROCESSING, JobStatus.FAILED)
    assert can_transition(JobStatus.PROCESSING, JobStatus.CANCELLED)

    # succeeded transition to expired
    assert can_transition(JobStatus.SUCCEEDED, JobStatus.EXPIRED)


def test_illegal_state_transitions() -> None:
    # Terminal states cannot transition back to active
    illegal_pairs = [
        (JobStatus.SUCCEEDED, JobStatus.QUEUED),
        (JobStatus.SUCCEEDED, JobStatus.PROCESSING),
        (JobStatus.FAILED, JobStatus.QUEUED),
        (JobStatus.FAILED, JobStatus.PROCESSING),
        (JobStatus.FAILED, JobStatus.SUCCEEDED),
        (JobStatus.CANCELLED, JobStatus.QUEUED),
        (JobStatus.CANCELLED, JobStatus.PROCESSING),
        (JobStatus.CANCELLED, JobStatus.SUCCEEDED),
        (JobStatus.EXPIRED, JobStatus.QUEUED),
        (JobStatus.EXPIRED, JobStatus.PROCESSING),
        (JobStatus.EXPIRED, JobStatus.SUCCEEDED),
        # Cannot skip from queued directly to succeeded
        (JobStatus.QUEUED, JobStatus.SUCCEEDED),
        (JobStatus.QUEUED, JobStatus.EXPIRED),
    ]

    for current, target in illegal_pairs:
        assert not can_transition(current, target)
        with pytest.raises(InvalidStateTransitionError):
            validate_transition(current, target)


def test_terminal_state_detection() -> None:
    assert is_terminal_state(JobStatus.SUCCEEDED)
    assert is_terminal_state(JobStatus.FAILED)
    assert is_terminal_state(JobStatus.CANCELLED)
    assert is_terminal_state(JobStatus.EXPIRED)
    assert is_terminal_state(JobStatus.COMPLETED)

    assert not is_terminal_state(JobStatus.QUEUED)
    assert not is_terminal_state(JobStatus.PROCESSING)
    assert not is_terminal_state(JobStatus.PENDING)
