from datetime import datetime, timezone
import json
from typing import Dict, Any, Optional
from uuid import uuid4
from pydantic import BaseModel, Field, ConfigDict

class EventEnvelope(BaseModel):
    """Envelope wrapper for all outbound domain/integration events in Kafka."""
    model_config = ConfigDict(populate_by_name=True)

    event_id: str = Field(default_factory=lambda: str(uuid4()))
    event_type: str
    correlation_id: str
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    data: Dict[str, Any]

    def serialize(self) -> bytes:
        """Serializes event to bytes for sending over Kafka."""
        return json.dumps(self.model_dump()).encode('utf-8')

    @classmethod
    def deserialize(cls, payload_bytes: bytes) -> 'EventEnvelope':
        """Deserializes event bytes into an EventEnvelope."""
        data_dict = json.loads(payload_bytes.decode('utf-8'))
        return cls(**data_dict)


class OutboxEventModel(BaseModel):
    """Pydantic model representing a row in the transactional outbox table."""
    id: str
    aggregate_type: str
    aggregate_id: str
    event_type: str
    payload: Dict[str, Any]
    created_at: datetime
    processed: bool
    processed_at: Optional[datetime] = None
