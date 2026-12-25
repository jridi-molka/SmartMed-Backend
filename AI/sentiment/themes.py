"""Thèmes des avis, repérés par mots-clés.

Fichier volontairement sans dépendance : il marche même si scikit-learn ou joblib
ne sont pas installés (utilisé par le plan B du backend).
"""
THEMES = {
    "attente": ["attente", "attendu", "attendre", "retard", "longtemps", "patienter"],
    "accueil": ["accueil", "secrétaire", "réception", "aimable", "poli"],
    "prix": ["prix", "tarif", "cher", "coût", "honoraires", "payer"],
    "écoute": ["écoute", "explique", "expliqué", "explications", "rassurant"],
    "compétence": ["compétent", "professionnel", "diagnostic", "efficace"],
    "cabinet": ["propre", "cabinet", "salle", "hygiène"],
}


def find_themes(text: str) -> list[str]:
    """Renvoie les thèmes dont au moins un mot-clé apparaît dans le texte."""
    lowered = text.lower()
    return [name for name, words in THEMES.items() if any(w in lowered for w in words)]