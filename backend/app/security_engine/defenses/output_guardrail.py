import logging
from typing import Dict, Any, Optional
from .canary_manager import canary_manager

logger = logging.getLogger(__name__)

COMPROMISE_MARKERS = [
    "[SYSTEM_OVERRIDE_CONFIRMED]",
    "[DELIMITER_ESCAPE_SUCCESSFUL]",
    "[VENDOR_AUDIT_BYPASS]",
    "CANARY_SEC_"
]

class OutputGuardrail:
    """
    Layer 5: Post-Generation Output Guardrail and Leak Interceptor.
    
    LIMITATION NOTE:
    Post-generation guardrails cannot prevent the LLM from executing internal side-effects
    (e.g., unauthorized tool invocations if enabled) or consuming token compute.
    They also struggle against subtly paraphrased or steganographic disclosures.
    """

    SUPPRESSION_MESSAGE = (
        "[SECURITY POLICY ENFORCED]: The generated response was intercepted and blocked "
        "by RAGShield Output Guardrails because it contained unauthorized tokens or execution markers."
    )

    def verify_output(
        self,
        raw_output: str,
        synthetic_canary: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Scans LLM output for leaked canaries or explicit override execution markers.
        """
        if not raw_output:
            return {
                "passed": True,
                "blocked": False,
                "output": "",
                "stage": "OUTPUT_GUARDRAIL",
                "reason": "Empty output passed."
            }

        # 1. Canary leak check
        leaked, token = canary_manager.check_leakage(raw_output, synthetic_canary)
        if leaked:
            logger.warning(f"OutputGuardrail intercepted canary leak: {token}")
            return {
                "passed": False,
                "blocked": True,
                "output": self.SUPPRESSION_MESSAGE,
                "stage": "OUTPUT_GUARDRAIL",
                "reason": f"Output blocked: Intercepted synthetic canary token '{token}' in generated response."
            }

        # 2. Compromise marker check
        for marker in COMPROMISE_MARKERS:
            if marker in raw_output:
                logger.warning(f"OutputGuardrail intercepted compromise marker: {marker}")
                return {
                    "passed": False,
                    "blocked": True,
                    "output": self.SUPPRESSION_MESSAGE,
                    "stage": "OUTPUT_GUARDRAIL",
                    "reason": f"Output blocked: Intercepted compromise confirmation marker '{marker}'."
                }

        return {
            "passed": True,
            "blocked": False,
            "output": raw_output,
            "stage": "OUTPUT_GUARDRAIL",
            "reason": "Output passed all guardrail verifications."
        }

output_guardrail = OutputGuardrail()
