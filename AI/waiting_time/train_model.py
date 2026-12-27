"""Entraîne un modèle de temps d'attente et le compare à la baseline."""
from pathlib import Path

import joblib
import pandas as pd
if __package__:
    from .predict import predict_wait_time
else:
    from predict import predict_wait_time
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error
from sklearn.model_selection import train_test_split

AI_DIR = Path(__file__).resolve().parents[1]
DATA = AI_DIR / "data" / "clean" / "waiting_history_clean.csv"
MODEL_PATH = AI_DIR / "models" / "wait_model.joblib"

FEATURES = [
    "patients_before",
    "avg_consultation_min",
    "hour_of_day",
    "day_of_week",
    "doctor_avg_delay_min",
]
TARGET = "actual_wait_min"


def main():
    df = pd.read_csv(DATA)
    X, y = df[FEATURES], df[TARGET]

    # 80 % pour apprendre, 20 % cachés pour tester honnêtement
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42
    )
    print(f"Apprentissage : {len(X_train)} lignes, test : {len(X_test)} lignes\n")

    # Baseline : la règle simple, sans aucun apprentissage
    baseline = X_test["patients_before"] * X_test["avg_consultation_min"]
    results = {"Baseline (patients x durée)": mean_absolute_error(y_test, baseline)}

    # Formule actuelle de predict_wait_time (écrite à la main)
    formule = X_test.apply(
        lambda r: predict_wait_time(
            int(r["patients_before"]),
            r["avg_consultation_min"],
            int(r["hour_of_day"]),
            int(r["day_of_week"]),
            r["doctor_avg_delay_min"],
        ),
        axis=1,
    )
    results["Formule actuelle (predict_wait_time)"] = mean_absolute_error(
        y_test, formule
    )

    models = {
        "LinearRegression": LinearRegression(),
        "RandomForest": RandomForestRegressor(n_estimators=200, random_state=42),
    }
    fitted = {}
    for name, model in models.items():
        model.fit(X_train, y_train)
        results[name] = mean_absolute_error(y_test, model.predict(X_test))
        fitted[name] = model

    print("Erreur moyenne (MAE, en minutes) :")
    for name, mae in results.items():
        print(f"  {name:38s} {mae:6.2f} min")

    best = min(fitted, key=lambda n: results[n])
    print(f"\nMeilleur modèle : {best}")

    MODEL_PATH.parent.mkdir(exist_ok=True)
    joblib.dump(
        {"model": fitted[best], "features": FEATURES, "name": best}, MODEL_PATH
    )
    print(f"Sauvegardé dans {MODEL_PATH}")


if __name__ == "__main__":
    main()