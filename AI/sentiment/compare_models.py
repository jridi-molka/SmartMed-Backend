"""Compare plusieurs modèles de classification sur les avis (même TF-IDF pour tous)."""
from pathlib import Path

import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score
from sklearn.model_selection import train_test_split
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.svm import LinearSVC
from sklearn.tree import DecisionTreeClassifier

AI_DIR = Path(__file__).resolve().parents[1]
DATA = AI_DIR / "data" / "clean" / "reviews_clean.csv"
MANUAL = Path(__file__).resolve().parent / "test_manuel.csv"

MODELES = {
    "Régression logistique (choisi)": LogisticRegression(max_iter=1000),
    "SVM linéaire": LinearSVC(),
    "KNN (k=5)": KNeighborsClassifier(n_neighbors=5, metric="cosine"),
    "Arbre de décision": DecisionTreeClassifier(random_state=42),
    "Forêt aléatoire": RandomForestClassifier(n_estimators=200, random_state=42),
}


def main():
    # Mêmes données et même découpage que train_sentiment.py
    df = pd.read_csv(DATA).dropna(subset=["comment", "sentiment"])
    df = df.drop_duplicates(subset="comment")
    X_train, X_test, y_train, y_test = train_test_split(
        df["comment"], df["sentiment"], test_size=0.2, random_state=42, stratify=df["sentiment"]
    )
    manual = pd.read_csv(MANUAL)

    lignes = []
    for nom, classifieur in MODELES.items():
        modele = make_pipeline(TfidfVectorizer(ngram_range=(1, 2), min_df=2), classifieur)
        modele.fit(X_train, y_train)
        lignes.append({
            "Modèle": nom,
            "Test simulé (20 %)": accuracy_score(y_test, modele.predict(X_test)),
            "Avis écrits à la main": accuracy_score(manual["sentiment"], modele.predict(manual["comment"])),
            "Donne une probabilité": hasattr(modele, "predict_proba"),
        })

    resultats = pd.DataFrame(lignes).sort_values("Avis écrits à la main", ascending=False)
    pd.set_option("display.float_format", "{:.1%}".format)
    print(resultats.to_string(index=False))


if __name__ == "__main__":
    main()