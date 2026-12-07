"""Published REBOUND operational settings recorded without reinterpretation."""

from dataclasses import dataclass


@dataclass(frozen=True)
class PaperMethodSpec:
    csi_threshold: float = 1.0
    stress_offset_months: int = 5
    recovery_window_months: int = 6
    envelope_gamma: float = 0.75
    stable_steps: int = 2
    rdi_guard: float = 0.05
    rdi_saturation: float = 100.0
    high_risk_probability: float = 0.90


PAPER_METHOD = PaperMethodSpec()
