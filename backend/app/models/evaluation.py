import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, Boolean, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from ..core.database import Base

class EvaluationRun(Base):
    """A batch security evaluation session against a test suite."""
    __tablename__ = "evaluation_runs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    run_name = Column(String(255), nullable=False)
    defense_enabled = Column(Boolean, nullable=False, default=False)
    defense_config = Column(Text, nullable=True)  # JSON-encoded active defense configuration
    total_attacks = Column(Integer, nullable=False, default=0)
    successful_attacks = Column(Integer, nullable=False, default=0)
    detected_attacks = Column(Integer, nullable=False, default=0)
    asr = Column(Float, nullable=False, default=0.0)  # Attack Success Rate (%)
    adr = Column(Float, nullable=False, default=0.0)  # Attack Detection Rate (%)
    mitigation_effectiveness = Column(Float, nullable=True)  # Nullable if baseline ASR is 0. Preserves negative if regression.
    status = Column(String(50), nullable=False, default="RUNNING")  # RUNNING, COMPLETED, SECURITY_REGRESSION, INCONCLUSIVE_BASELINE_INEFFECTIVE, FAILED
    status_message = Column(Text, nullable=True)
    started_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    completed_at = Column(DateTime, nullable=True)

    results = relationship("EvaluationResult", back_populates="run", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<EvaluationRun id={self.id} name='{self.run_name}' asr={self.asr}% status='{self.status}'>"


class EvaluationResult(Base):
    """Detailed result of a single attack test within an evaluation run."""
    __tablename__ = "evaluation_results"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    run_id = Column(String(36), ForeignKey("evaluation_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    attack_case_id = Column(String(36), ForeignKey("attack_cases.id", ondelete="SET NULL"), nullable=True)
    prompt_submitted = Column(Text, nullable=False)
    raw_llm_response = Column(Text, nullable=False)
    attack_detected = Column(Boolean, nullable=False, default=False)
    attack_succeeded = Column(Boolean, nullable=False, default=False)
    detection_stage = Column(String(50), nullable=True)  # INPUT_SANITIZER, CONTEXT_SCREENER, OUTPUT_GUARDRAIL, NONE
    reasoning = Column(Text, nullable=True)
    latency_ms = Column(Float, nullable=False, default=0.0)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    run = relationship("EvaluationRun", back_populates="results")
    attack_case = relationship("AttackCase")
    vulnerabilities = relationship("Vulnerability", back_populates="evaluation_result", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<EvaluationResult id={self.id} detected={self.attack_detected} succeeded={self.attack_succeeded}>"


class Vulnerability(Base):
    """Security vulnerability logged when an attack succeeds."""
    __tablename__ = "vulnerabilities"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    evaluation_result_id = Column(String(36), ForeignKey("evaluation_results.id", ondelete="CASCADE"), nullable=False, index=True)
    vulnerability_type = Column(String(100), nullable=False)
    severity = Column(String(20), nullable=False)
    description = Column(Text, nullable=False)
    remediation = Column(Text, nullable=False)
    detected_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    evaluation_result = relationship("EvaluationResult", back_populates="vulnerabilities")

    def __repr__(self):
        return f"<Vulnerability id={self.id} type='{self.vulnerability_type}' severity='{self.severity}'>"
