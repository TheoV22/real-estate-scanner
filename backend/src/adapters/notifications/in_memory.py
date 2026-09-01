"""In-memory notification adapter for deal alerts."""

from backend.src.core.entities.property import PropertyEntity


class InMemoryNotificationAdapter:
    """Collects alerts in-memory for inspectability and web UI/API notifications."""

    def __init__(self) -> None:
        self.sent_alerts: list[PropertyEntity] = []

    async def send_deal_alert(self, property_deal: PropertyEntity) -> bool:
        self.sent_alerts.append(property_deal)
        return True
