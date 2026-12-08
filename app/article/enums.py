"""Article status enumeration."""

from enum import Enum


class ArticleStatus(str, Enum):
    """Lifecycle status for a news article."""

    PENDING = "Pending"
    PROCESSING = "Processing"
    COMPLETED = "Completed"
    FAILED = "Failed"

    @classmethod
    def from_str(cls, value: str) -> "ArticleStatus":
        """Resolve status in a case-insensitive way (value or member name)."""
        if value is None:
            raise ValueError("Status value is required")

        normalized = value.strip()
        if not normalized:
            raise ValueError("Status value cannot be empty")

        for member in cls:
            if member.value.lower() == normalized.lower() or member.name.lower() == normalized.lower():
                return member

        allowed = ", ".join(member.value for member in cls)
        raise ValueError(f"Invalid status '{value}'. Allowed values: {allowed}")
