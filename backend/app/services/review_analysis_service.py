"""Pont entre le backend et l'IA des avis (avec plan B si l'IA ne marche pas)."""
import sys
from pathlib import Path
MIN_CONFIDENCE = 0.5   # en dessous, le modèle hésite trop : on se fie à la note
# Même méthode que wait_time_service : on indique à Python où est le dossier AI
AI_DIR = Path(__file__).resolve().parents[3] / "AI"
if str(AI_DIR) not in sys.path:
    sys.path.append(str(AI_DIR))

VALID_SENTIMENTS = {"positive", "neutral", "negative"}


def call_model(text: str) -> dict:
    """Appelle l'IA. L'import est ici pour qu'une erreur d'import soit attrapée."""
    from sentiment.analyze import analyze_review
    return analyze_review(text)


def keyword_themes(text: str) -> list[str]:
    """Thèmes par mots-clés, même sans le modèle (la liste vient de l'IA)."""
    try:
        from sentiment.analyze import THEMES
    except Exception:
        return []
    lowered = text.lower()
    return [name for name, words in THEMES.items() if any(w in lowered for w in words)]


def sentiment_from_rating(rating: int) -> str:
    """Plan B : 4–5 étoiles = positif, 3 = neutre, 1–2 = négatif."""
    if rating >= 4:
        return "positive"
    if rating == 3:
        return "neutral"
    return "negative"


def analyze(text: str | None, rating: int) -> dict:
    """Renvoie {sentiment, score, themes, method} pour un avis."""
    # Pas de commentaire : rien à lire, on se fie à la note
    if not text or not text.strip():
        return {"sentiment": sentiment_from_rating(rating), "score": None,
                "themes": [], "method": "rules"}

    try:
        result = call_model(text)
        if result.get("sentiment") not in VALID_SENTIMENTS:
            raise ValueError("unexpected sentiment")
        if (result.get("score") or 0) < MIN_CONFIDENCE:
            return {"sentiment": sentiment_from_rating(rating), "score": result.get("score"),
                    "themes": result.get("themes", []), "method": "rules"}
        return {"sentiment": result["sentiment"], "score": result.get("score"),
                "themes": result.get("themes", []), "method": "model"}
    except Exception:
        # Modèle absent, import raté, réponse bizarre... : l'appli continue
        return {"sentiment": sentiment_from_rating(rating), "score": None,
                "themes": keyword_themes(text), "method": "rules"}