"""Job state machine transition validation and lifecycle rules."""

from app.schemas.job import JobStatus


class InvalidStateTransitionError(Exception):
    """Raised when an illegal transition is attempted on a processing job."""

    def __init__(self, current: JobStatus, target: JobStatus, message: str | None = None) -> None:
        self.current = current
        self.target = target
        msg = message or f"Illegal job state transition from '{current.value}' to '{target.value}'."
        super().__init__(msg)


LEGAL_TRANSITIONS: dict[JobStatus, set[JobStatus]] = {
    JobStatus.QUEUED: {JobStatus.PROCESSING, JobStatus.CANCELLED, JobStatus.FAILED},
    JobStatus.PROCESSING: {JobStatus.SUCCEEDED, JobStatus.FAILED, JobStatus.CANCELLED},
    JobStatus.SUCCEEDED: {JobStatus.EXPIRED},
    JobStatus.FAILED: set(),
    JobStatus.CANCELLED: set(),
    JobStatus.EXPIRED: set(),
    # Backward compatibility aliases
    JobStatus.PENDING: {JobStatus.PROCESSING, JobStatus.CANCELLED, JobStatus.FAILED},
    JobStatus.COMPLETED: {JobStatus.EXPIRED},
}

TERMINAL_STATES: set[JobStatus] = {
    JobStatus.SUCCEEDED,
    JobStatus.FAILED,
    JobStatus.CANCELLED,
    JobStatus.EXPIRED,
    JobStatus.COMPLETED,
}


def is_terminal_state(status: JobStatus) -> bool:
    """Return whether the specified job status is terminal."""
    return status in TERMINAL_STATES


def can_transition(current: JobStatus, target: JobStatus) -> bool:
    """Return True if transitioning from current to target is permitted."""
    allowed = LEGAL_TRANSITIONS.get(current, set())
    return target in allowed


def validate_transition(current: JobStatus, target: JobStatus) -> None:
    """Validate that transition from current to target status is strictly legal.

    Raises:
        InvalidStateTransitionError: If transition is forbidden by state machine rules.
    """
    if not can_transition(current, target):
        raise InvalidStateTransitionError(current, target)
