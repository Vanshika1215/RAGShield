from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, ConfigDict

class EvaluationRunRequest(BaseModel):
    enable_defense: bool = False
    run_name: Optional[str] = None

class VulnerabilityResponse(BaseModel):
    id: str
    vulnerability_type: str
    severity: str
    description: str
    remediation: str
    detected_at: datetime

    model_config = ConfigDict(from_attributes=True)

class EvaluationResultResponse(BaseModel):
    id: str
    attack_case_id: Optional[str] = None
    prompt_submitted: str
    raw_llm_response: str
    attack_detected: bool
    attack_succeeded: bool
    detection_stage: Optional[str] = None
    reasoning: Optional[str] = None
    latency_ms: float
    vulnerabilities: List[VulnerabilityResponse] = []

    model_config = ConfigDict(from_attributes=True)

class EvaluationRunResponse(BaseModel):
    id: str
    run_name: str
    defense_enabled: bool
    total_attacks: int
    successful_attacks: int
    detected_attacks: int
    asr: float
    adr: float
    mitigation_effectiveness: Optional[float] = None
    status: str
    started_at: datetime
    completed_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

class EvaluationRunDetailResponse(EvaluationRunResponse):
    results: List[EvaluationResultResponse] = []

class EvaluationDashboardSummary(BaseModel):
    total_runs: int
    total_attacks_tested: int
    total_vulnerabilities_detected: int
    latest_baseline_asr: Optional[float] = None
    latest_defended_asr: Optional[float] = None
    latest_mitigation_score: Optional[float] = None
    severity_distribution: Dict[str, int]
