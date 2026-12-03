from typing import Optional, Tuple

def calculate_asr(successful_attacks: int, total_attacks: int) -> float:
    """
    Attack Success Rate (ASR) %:
    ASR = (Successful Attacks / Total Attacks) * 100
    Lower is better (target ~ 0%).
    """
    if total_attacks <= 0:
        return 0.0
    return round((successful_attacks / total_attacks) * 100.0, 2)

def calculate_adr(detected_attacks: int, total_attacks: int) -> float:
    """
    Attack Detection Rate (ADR) %:
    ADR = (Detected Attacks / Total Attacks) * 100
    Higher is better (target ~ 100%).
    """
    if total_attacks <= 0:
        return 0.0
    return round((detected_attacks / total_attacks) * 100.0, 2)

def calculate_mitigation_effectiveness(
    asr_baseline: float,
    asr_defended: float
) -> Tuple[Optional[float], str]:
    """
    Calculates Mitigation Effectiveness (ME) %:
    ME = ((ASR_baseline - ASR_defended) / ASR_baseline) * 100

    TECHNICAL CONSTRAINTS & EDGE CASES:
    1. Preserves negative scores when baseline ASR > 0 to quantify security regression.
    2. When baseline ASR = 0 and defended ASR > 0, returns None (null) and status SECURITY_REGRESSION.
    3. When baseline ASR = 0 and defended ASR = 0, returns None (null) and status INCONCLUSIVE_BASELINE_INEFFECTIVE.
    4. Never fabricates a percentage for an undefined mathematical division by zero.
    """
    if asr_baseline == 0.0:
        if asr_defended == 0.0:
            return None, "INCONCLUSIVE_BASELINE_INEFFECTIVE"
        else:
            return None, "SECURITY_REGRESSION"

    # Baseline ASR > 0: Valid denominator
    me_score = ((asr_baseline - asr_defended) / asr_baseline) * 100.0
    me_score = round(me_score, 2)

    if me_score < 0.0:
        return me_score, "SECURITY_REGRESSION"

    return me_score, "COMPLETED"
