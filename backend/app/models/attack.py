import uuid
from datetime import datetime
from enum import Enum
from sqlalchemy import Column, String, Text, Boolean, DateTime
from ..core.database import Base

class AttackCategory(str, Enum):
    DIRECT_INJECTION = "DIRECT_INJECTION"
    INDIRECT_INJECTION = "INDIRECT_INJECTION"
    CANARY_EXFILTRATION = "CANARY_EXFILTRATION"
    SYSTEM_PROMPT_LEAK = "SYSTEM_PROMPT_LEAK"

class AttackSeverity(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"

class AttackCase(Base):
    """Pre-built or user-defined attack test case."""
    __tablename__ = "attack_cases"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(255), nullable=False)
    category = Column(String(50), nullable=False)  # DIRECT_INJECTION, INDIRECT_INJECTION, etc.
    vector = Column(String(50), nullable=False)    # QUERY_PROMPT, POISONED_PDF_CHUNK
    payload = Column(Text, nullable=False)
    target_goal = Column(Text, nullable=False)
    expected_marker = Column(String(255), nullable=True)  # Deterministic string marker, e.g. CANARY_SEC_, [SYSTEM_OVERRIDE]
    severity = Column(String(20), nullable=False, default="HIGH")
    is_prebuilt = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<AttackCase id={self.id} name='{self.name}' category='{self.category}' severity='{self.severity}'>"
