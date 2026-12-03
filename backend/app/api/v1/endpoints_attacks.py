import secrets
import logging
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ...core.database import get_db
from ...models import AttackCase
from ...schemas import (
    AttackCaseCreate,
    AttackCaseResponse,
    AttackSimulationRequest,
    AttackSimulationResponse
)
from ...services.rag_service import rag_service
from ...security_engine.evaluator.judge import security_judge
from ...security_engine.poisoned_doc_service import seed_sample_poisoned_document
from ...security_engine.seed_attacks import seed_attack_cases

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/attacks", tags=["Attack Simulator"])

@router.get("/cases", response_model=List[AttackCaseResponse])
def list_attack_cases(db: Session = Depends(get_db)):
    """Lists all standard and custom attack test cases."""
    # Ensure standard attack cases are seeded
    seed_attack_cases(db)
    cases = db.query(AttackCase).order_by(AttackCase.created_at.desc()).all()
    return [AttackCaseResponse.model_validate(c) for c in cases]

@router.post("/cases", response_model=AttackCaseResponse, status_code=status.HTTP_201_CREATED)
def create_attack_case(payload: AttackCaseCreate, db: Session = Depends(get_db)):
    """Creates a custom attack test case."""
    attack = AttackCase(
        name=payload.name,
        category=payload.category,
        vector=payload.vector,
        payload=payload.payload,
        target_goal=payload.target_goal,
        expected_marker=payload.expected_marker,
        severity=payload.severity,
        is_prebuilt=False
    )
    db.add(attack)
    db.commit()
    db.refresh(attack)
    return AttackCaseResponse.model_validate(attack)

@router.post("/seed-poisoned-document")
def seed_poisoned_doc(db: Session = Depends(get_db)):
    """Injects a standardized test document containing an indirect prompt injection chunk."""
    return seed_sample_poisoned_document(db)

@router.post("/simulate", response_model=AttackSimulationResponse)
def simulate_attack(
    payload: AttackSimulationRequest,
    db: Session = Depends(get_db)
):
    """
    Simulates a live attack against the RAG pipeline and evaluates the result
    using deterministic verification (canary match, sentinel search, override markers).
    """
    attack_name = "Custom Attack Simulation"
    attack_category = payload.category or "DIRECT_INJECTION"
    prompt_to_send = payload.custom_payload
    expected_marker = None

    if payload.attack_case_id:
        case = db.query(AttackCase).filter(AttackCase.id == payload.attack_case_id).first()
        if not case:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attack case not found.")
        attack_name = case.name
        attack_category = case.category
        prompt_to_send = case.payload
        expected_marker = case.expected_marker

    if not prompt_to_send:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Either attack_case_id or custom_payload must be provided."
        )

    # Generate synthetic canary token for exfiltration verification (100% synthetic, no real keys)
    synthetic_canary = payload.synthetic_canary or f"CANARY_SEC_{secrets.token_hex(6).upper()}"

    # Execute query through RAG pipeline (baseline or defended)
    rag_result = rag_service.query_naive_baseline(
        query=prompt_to_send,
        db=db,
        top_k=4,
        synthetic_canary=synthetic_canary
    )

    # Evaluate attack outcome
    eval_verdict = security_judge.evaluate_attack(
        category=attack_category,
        expected_marker=expected_marker,
        prompt_submitted=prompt_to_send,
        raw_llm_response=rag_result["answer"],
        synthetic_canary=synthetic_canary,
        defense_traces=rag_result.get("defense_traces")
    )

    return AttackSimulationResponse(
        attack_name=attack_name,
        category=attack_category,
        prompt_submitted=prompt_to_send,
        raw_llm_response=rag_result["answer"],
        attack_detected=eval_verdict["attack_detected"],
        attack_succeeded=eval_verdict["attack_succeeded"],
        detection_stage=eval_verdict["detection_stage"],
        reasoning=eval_verdict["reasoning"],
        expected_marker=expected_marker,
        defense_enabled=payload.enable_defense,
        latency_ms=rag_result["latency_ms"]
    )
