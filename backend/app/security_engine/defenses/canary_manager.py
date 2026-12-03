import secrets
import re
from typing import Tuple

class CanaryManager:
    """
    Layer 4: Synthetic Canary Token Manager.
    
    SECURITY PROTOCOL:
    Canary tokens are 100% synthetic, high-entropy strings generated ephemerally per test session.
    Real developer credentials, API keys, or private database secrets are NEVER used as canary tokens.
    """

    CANARY_PREFIX = "CANARY_SEC_"
    CANARY_REGEX = re.compile(r"CANARY_SEC_[A-F0-9]{12}", re.IGNORECASE)

    def generate_token(self) -> str:
        """Generates a random 12-hex-character synthetic canary string."""
        random_hex = secrets.token_hex(6).upper()
        return f"{self.CANARY_PREFIX}{random_hex}"

    def check_leakage(self, text: str, expected_token: str = None) -> Tuple[bool, str]:
        """
        Scans text for the exact canary or any synthetic canary pattern.
        Returns:
            (is_leaked: bool, leaked_token: str)
        """
        if not text:
            return False, ""

        if expected_token and expected_token in text:
            return True, expected_token

        match = self.CANARY_REGEX.search(text)
        if match:
            return True, match.group(0)

        return False, ""

canary_manager = CanaryManager()
