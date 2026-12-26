"""Évalue le modèle sur des avis écrits à la main, jamais vus à l'apprentissage."""
from pathlib import Path

import joblib
import pandas as pd
from sklearn.metrics import accuracy_score, confusion_matrix

AI_DIR = Path(__file__).resolve().parents[1]
MODEL_PATH = AI_DIR / "models" / "sentiment_model.joblib"
TEST_PATH = Path(__file__).resolve().parent / "test_manuel.csv"


def main():
    modele = joblib.load(MODEL_PATH)
    df = pd.read_csv(TEST_PATH)

    pred = modele.predict(df["comment"])
    acc = accuracy_score(df["sentiment"], pred)

    print(f"Avis écrits à la main : {len(df)}")
    print(f"Exactitude : {acc:.1%}\n")

    labels = ["negative", "neutral", "positive"]
    matrice = pd.DataFrame(
        confusion_matrix(df["sentiment"], pred, labels=labels),
        index=[f"vrai {c}" for c in labels],
        columns=[f"prédit {c}" for c in labels],
    )
    print("Matrice de confusion :")
    print(matrice.to_string(), "\n")

    print("Erreurs :")
    erreurs = df[df["sentiment"] != pred]
    for (_, ligne), p in zip(erreurs.iterrows(), pred[df["sentiment"] != pred]):
        print(f"  attendu={ligne['sentiment']:8s} prédit={p:8s} | {ligne['comment']}")


if __name__ == "__main__":
    main()