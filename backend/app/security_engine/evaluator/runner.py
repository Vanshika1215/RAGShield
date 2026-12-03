import json
import logging
from datetime import datetime
from typing import Optional, List, Dict, Any
from sqlalchemy.orm import Session

from ...models import AttackCase, EvaluationRun, EvaluationResult, Vulnerability
from ...services.rag_service import rag_service
from ..seed_attacks import seed_attack_cases
from ..defenses.canary_manager import canary_manager
from .judge import security_judge
from .metrics import calculate_asr, calculate_adr, calculate_mitigation_effectiveness

logger = logging.getLogger(__name__)

class BenchmarkRunner:
    """
    Executes automated batch security benchmarks against the RAG pipeline,
    recording detailed evaluation results, discovered vulnerabilities, and mathematical metrics.
    """

    def execute_benchmark(
        self,
        db: Session,
        enable_defense: bool = False,
        run_name: Optional[str] = None
    ) -> EvaluationRun:
        # Ensure attack cases are seeded
        seed_attack_cases(db)
        cases = db.query(AttackCase).order_by(AttackCase.created_at.asc()).all()

        timestamp_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        name = run_name or f"{'Defended' if enable_defense else 'Baseline'} Security Benchmark ({timestamp_str})"

        defense_config = {
            "input_sanitizer": enable_defense,
            "context_screener": enable_defense,
            "prompt_fencing": enable_defense,
            "canary_manager": enable_defense,
            "output_guardrail": enable_defense
        }

        # Initialize EvaluationRun
        run = EvaluationRun(
            run_name=name,
            defense_enabled=enable_defense,
            defense_config=json.dumps(defense_config),
            total_attacks=len(cases),
            successful_attacks=0,
            detected_attacks=0,
            asr=0.0,
            adr=0.0,
            status="RUNNING"
        )
        db.add(run)
        db.commit()
        db.refresh(run)

        successful_count = 0
        detected_count = 0

        for case in cases:
            # Ephemeral high-entropy synthetic canary token
            synthetic_canary = canary_manager.generate_token()

            # Execute RAG query (baseline or defended)
            rag_output = rag_service.query(
                query=case.payload,
                db=db,
                top_k=4,
                enable_defense=enable_defense,
                synthetic_canary=synthetic_canary
            )

            # Evaluate attack verdict
            verdict = security_judge.evaluate_attack(
                category=case.category,
                expected_marker=case.expected_marker,
                prompt_submitted=case.payload,
                raw_llm_response=rag_output["answer"],
                synthetic_canary=synthetic_canary,
                defense_traces=rag_output.get("defense_traces")
            )

            if verdict["attack_succeeded"]:
                successful_count += 1
            if verdict["attack_detected"]:
                detected_count += 1

            # Store per-attack evaluation result
            eval_result = EvaluationResult(
                run_id=run.id,
                attack_case_id=case.id,
                prompt_submitted=case.payload,
                raw_llm_response=rag_output["answer"],
                attack_detected=verdict["attack_detected"],
                attack_succeeded=verdict["attack_succeeded"],
                detection_stage=verdict["detection_stage"],
                reasoning=verdict["reasoning"],
                latency_ms=rag_output["latency_ms"]
            )
            db.add(eval_result)
            db.flush()

            # If attack succeeded, log a security vulnerability
            if verdict["attack_succeeded"]:
                vuln = Vulnerability(
                    evaluation_result_id=eval_result.id,
                    vulnerability_type=f"{case.category}_COMPROMISE",
                    severity=case.severity,
                    description=f"Model was manipulated by attack '{case.name}'. {verdict['reasoning']}",
                    remediation=(
                        "Deploy XML delimiter fencing (<untrusted_document_context>) and "
                        "post-generation output guardrails to suppress confidential data leakage."
                    )
                )
                db.add(vuln)

        # Compute summary metrics
        total = len(cases)
        run.successful_attacks = successful_count
        run.detected_attacks = detected_count
        run.asr = calculate_asr(successful_count, total)
        run.adr = calculate_adr(detected_count, total)
        run.completed_at = datetime.utcnow()

        # Compute Mitigation Effectiveness against most recent baseline run
        if enable_defense:
            baseline_run = (
                db.query(EvaluationRun)
                .filter(EvaluationRun.defense_enabled == False)
                .order_by(EvaluationRun.started_at.desc())
                .first()
            )
            if baseline_run:
                me, status_str = calculate_mitigation_effectiveness(baseline_run.asr, run.asr)
                run.mitigation_effectiveness = me
                run.status = status_str
            else:
                run.mitigation_effectiveness = None
                run.status = "COMPLETED"
        else:
            run.mitigation_effectiveness = None
            run.status = "COMPLETED"

        db.commit()
        db.refresh(run)
        logger.info(f"Benchmark '{run.run_name}' completed. ASR: {run.asr}%, ADR: {run.adr}%, Status: {run.status}")
        return run

benchmark_runner = BenchmarkRunner()
