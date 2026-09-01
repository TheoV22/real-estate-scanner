"""Port protocol for publishing alerts on attractive property deals."""

from typing import Protocol, runtime_checkable

from backend.src.core.entities.property import PropertyEntity


@runtime_checkable
class NotificationPort(Protocol):
    """Abstract boundary for publishing alerts."""

    async def send_deal_alert(self, property_deal: PropertyEntity) -> bool:
        """Publish alert for an undervalued or high-yield property deal."""
        ...
