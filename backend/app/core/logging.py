import logging
import re
import sys

# Redaction patterns for sensitive authorization or document passwords
SENSITIVE_PATTERNS = [
    re.compile(r"(password|passphrase|secret|token)=([^\s,]+)", re.IGNORECASE),
]


class PrivacySafeFormatter(logging.Formatter):
    """Custom log formatter ensuring no sensitive user data or passwords leak into logs."""

    def format(self, record: logging.LogRecord) -> str:
        original = super().format(record)
        sanitized = original
        for pattern in SENSITIVE_PATTERNS:
            sanitized = pattern.sub(r"\1=[REDACTED]", sanitized)
        return sanitized


def setup_logging(log_level: str = "INFO") -> logging.Logger:
    logger = logging.getLogger("startup_pdf")
    logger.setLevel(getattr(logging, log_level.upper(), logging.INFO))

    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        formatter = PrivacySafeFormatter(
            fmt="%(asctime)s [%(levelname)s] [%(name)s] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)

    return logger


logger = setup_logging()
