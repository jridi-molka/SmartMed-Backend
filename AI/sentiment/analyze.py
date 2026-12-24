"""Analyse d'un avis : sentiment, score de confiance et thèmes."""
from pathlib import Path

import joblib

MODEL_PATH = Path(__file__).resolve().parents[1] / "models" / "sentiment_model.joblib"

# Thèmes repérés par mots-clés (méthode simple et explicable)
THEMES = {
    "attente": ["attente", "attendu", "attendre", "retard", "longtemps", "patienter"],
    "accueil": ["accueil", "secrétaire", "réception", "aimable", "poli"],
    "prix": ["prix", "tarif", "cher", "coût", "honoraires", "payer"],
    "écoute": ["écoute", "explique", "expliqué", "explications", "rassurant"],
    "compétence": ["compétent", "professionnel", "diagnostic", "efficace"],
    "cabinet": ["propre", "cabinet", "salle", "hygiène"],
}

_modele = None


def _charger():
    global _modele
    if _modele is None:
        _modele = joblib.load(MODEL_PATH)
    return _modele


def analyze_review(text: str) -> dict:
    """Renvoie {'sentiment': ..., 'score': ..., 'themes': [...]}."""
    modele = _charger()
    probas = modele.predict_proba([text])[0]
    i = probas.argmax()
    texte = text.lower()
    themes = [
        nom for nom, mots in THEMES.items() if any(mot in texte for mot in mots)
    ]
    return {
        "sentiment": str(modele.classes_[i]),
        "score": round(float(probas[i]), 2),
        "themes": themes,
    }


if __name__ == "__main__":
    exemples = [
        ("Médecin très compétent, je recommande vivement.", "positive"),
        ("Quarante minutes d'attente, c'est inadmissible.", "negative"),
        ("Consultation correcte, rien de spécial.", "neutral"),
        ("Le docteur ne m'a pas écouté et le prix est trop élevé.", "negative"),
        ("Accueil chaleureux et explications claires, merci !", "positive"),
        ("Cabinet propre mais l'attente était longue.", "neutral"),
        ("Je n'ai pas du tout été satisfait de la consultation.", "negative"),
        ("Bon médecin, un peu cher cependant.", "neutral"),
    ]
    bons = 0
    for texte, attendu in exemples:
        r = analyze_review(texte)
        ok = r["sentiment"] == attendu
        bons += ok
        print(f"{'OK ' if ok else 'XX '} attendu={attendu:8s} "
              f"obtenu={r['sentiment']:8s} score={r['score']:.2f} "
              f"thèmes={r['themes']}  | {texte}")
    print(f"\n{bons}/{len(exemples)} avis écrits à la main bien classés")