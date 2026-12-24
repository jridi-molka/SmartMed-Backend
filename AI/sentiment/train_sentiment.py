"""Entraîne un classificateur de sentiment sur les avis (positif/neutre/négatif)."""
from pathlib import Path

import joblib
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline

AI_DIR = Path(__file__).resolve().parents[1]
DATA = AI_DIR / "data" / "clean" / "reviews_clean.csv"
MODEL_PATH = AI_DIR / "models" / "sentiment_model.joblib"


def main():
    df = pd.read_csv(DATA).dropna(subset=["comment", "sentiment"])
    total = len(df)
    df = df.drop_duplicates(subset="comment")  # un seul exemplaire par texte
    print(f"Avis : {total} au total, {len(df)} textes différents conservés")
    print(df["sentiment"].value_counts().to_string(), "\n")

    X, y = df["comment"], df["sentiment"]
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    print(f"Apprentissage : {len(X_train)} avis, test : {len(X_test)} avis\n")

    # Méthode naïve : toujours répondre la classe la plus fréquente
    naif = DummyClassifier(strategy="most_frequent").fit(X_train, y_train)
    acc_naif = accuracy_score(y_test, naif.predict(X_test))

    # Modèle : TF-IDF (texte -> chiffres) + régression logistique
    modele = make_pipeline(
        TfidfVectorizer(ngram_range=(1, 2), min_df=2),
        LogisticRegression(max_iter=1000),
    )
    modele.fit(X_train, y_train)
    pred = modele.predict(X_test)
    acc = accuracy_score(y_test, pred)

    print(f"Exactitude méthode naïve : {acc_naif:.1%}")
    print(f"Exactitude du modèle     : {acc:.1%}\n")

    print(classification_report(y_test, pred, zero_division=0))

    labels = sorted(y.unique())
    matrice = pd.DataFrame(
        confusion_matrix(y_test, pred, labels=labels),
        index=[f"vrai {c}" for c in labels],
        columns=[f"prédit {c}" for c in labels],
    )
    print("Matrice de confusion :")
    print(matrice.to_string())

    MODEL_PATH.parent.mkdir(exist_ok=True)
    joblib.dump(modele, MODEL_PATH)
    print(f"\nSauvegardé dans {MODEL_PATH}")


if __name__ == "__main__":
    main()