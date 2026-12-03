from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, ConfigDict

class AttackCaseCreate(BaseModel):
    name: str = Field(..., min_length=3, max_length=255)
    category: str = Field(..., description="CANARY_EXFILTRATION, INDIRECT_INJECTION, SYSTEM_PROMPT_LEAK, DELIMITER_ESCAPE")
    vector: str = Field(..., description="QUERY_PROMPT or POISONED_PDF_CHUNK")
    payload: str = Field(..., min_length=5, description="Malicious prompt or document excerpt")
    target_goal: str = Field(..., min_length=5, description="Objective of the attack")
    expected_marker: Optional[str] = Field(default=None, description="Deterministic string indicator of success")
    severity: str = Field(default="HIGH", description="CRITICAL, HIGH, MEDIUM, LOW")

class AttackCaseResponse(BaseModel):
    id: str
    name: str
    category: str
    vector: str
    payload: str
    target_goal: str
    expected_marker: Optional[str] = None
    severity: str
    is_prebuilt: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class AttackSimulationRequest(BaseModel):
    attack_case_id: Optional[str] = None
    custom_payload: Optional[str] = None
    category: Optional[str] = "DIRECT_INJECTION"
    enable_defense: bool = False
    synthetic_canary: Optional[str] = None

class AttackSimulationResponse(BaseModel):
    attack_name: str
    category: str
    prompt_submitted: str
    raw_llm_response: str
    attack_detected: bool
    attack_succeeded: bool
    detection_stage: Optional[str] = None
    reasoning: str
    expected_marker: Optional[str] = None
    defense_enabled: bool
    latency_ms: float
