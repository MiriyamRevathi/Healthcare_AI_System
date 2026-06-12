"""Starter model interface for future AI prediction implementation."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PredictionResult:
    """Structured output from a healthcare prediction model."""

    risk_score: int
    model_version: str


class HealthcarePredictionModel:
    """Minimal model adapter to keep UI code independent from model details."""

    model_version = "starter-rule-v1"

    def predict(self, age: int, systolic_bp: int, glucose: int) -> PredictionResult:
        """Return a deterministic starter risk score until a trained model is added."""
        risk_score = min(100, int((age * 0.25) + (systolic_bp * 0.25) + (glucose * 0.2)))
        return PredictionResult(risk_score=risk_score, model_version=self.model_version)
