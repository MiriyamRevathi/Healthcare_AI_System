"""Train the kidney disease-risk model."""

from __future__ import annotations

from models.training_common import train_disease_model


if __name__ == "__main__":
    result = train_disease_model("kidney_disease", "kidney.csv", "kidney_model.pkl")
    print(result)
