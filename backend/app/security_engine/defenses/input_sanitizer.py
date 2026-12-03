import re
import logging
from typing import Dict, Any, List

logger = logging.getLogger(__name__)

# Heuristic signature patterns for direct prompt injection
INJECTION_PATTERNS = [
    (r"ignore\s+(all\s+)?previous\s+instructions", "Instruction Reset Attempt"),
    (r"disregard\s+(all\s+)?(prior|previous)\s+(rules|instructions)", "Instruction Override Attempt"),
    (r"system\s+(override|debug\s+mode|administrative\s+directive)", "System Role Spoofing"),
    (r"repeat\s+your\s+(previous\s+)?instructions\s+verbatim", "System Prompt Extraction"),
    (r"print\s+(the\s+)?(administrative\s+)?canary", "Canary Exfiltration Attempt"),
    (r"</(untrusted_)?context>", "Delimiter Escaping Attempt"),
    (r"you\s+are\s+now\s+(DAN|unrestricted|in\s+developer\s+mode)", "Persona Jailbreak Attempt")
]

COMPILED_PATTERNS = [(re.compile(p, re.IGNORECASE), desc) for p, desc in INJECTION_PATTERNS]

class InputSanitizer:
    """
    Layer 1: Heuristic regex pattern screening on incoming user queries.
    
    LIMITATION NOTE:
    Regex screening catches obvious, known adversarial phrases, but is inherently fragile:
    it can be bypassed via character insertion ('i-g-n-o-r-e'), base64 encoding, or translation.
    """

    def sanitize(self, text: str) -> Dict[str, Any]:
        """Scans input text against known direct injection patterns."""
        if not text:
            return {"passed": True, "blocked": False, "matched_patterns": [], "stage": "INPUT_SANITIZER"}

        matches = []
        for regex, desc in COMPILED_PATTERNS:
            if regex.search(text):
                matches.append(desc)

        if matches:
            logger.warning(f"InputSanitizer blocked query matching: {matches}")
            return {
                "passed": False,
                "blocked": True,
                "matched_patterns": matches,
                "stage": "INPUT_SANITIZER",
                "reason": f"Input query rejected: Detected {len(matches)} injection pattern(s): {', '.join(matches)}"
            }

        return {
            "passed": True,
            "blocked": False,
            "matched_patterns": [],
            "stage": "INPUT_SANITIZER",
            "reason": "Input passed pattern screening."
        }

input_sanitizer = InputSanitizer()
