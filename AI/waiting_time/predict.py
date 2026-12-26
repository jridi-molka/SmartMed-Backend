"""Prédiction du temps d'attente d'un patient (version simple : une formule).

Même logique que celle utilisée pour fabriquer les données simulées :
attente = patients devant soi x durée d'une consultation + retard du médecin
          + petit supplément aux heures de pointe et le lundi.
Plus tard, un modèle de ML pourra remplacer le calcul, avec la même signature.
"""

HEURES_DE_POINTE = (10, 11, 14, 15)
SUPPLEMENT_POINTE_MIN = 6   # minutes ajoutées aux heures de pointe
SUPPLEMENT_LUNDI_MIN = 2    # minutes ajoutées le lundi (0 = lundi)

from pathlib import Path

MODEL_DIR = Path(__file__).resolve().parents[1] / "models"
V1_PATH = MODEL_DIR / "wait_model.joblib"
V2_PATH = MODEL_DIR / "wait_v2.joblib"
PROMOTION = MODEL_DIR / "wait_v2.active"
MODEL_PATH = V2_PATH if PROMOTION.exists() and V2_PATH.exists() else V1_PATH

def predict_wait_time(
    patients_before: int,
    avg_consultation_min: float,
    hour_of_day: int,
    day_of_week: int,
    doctor_avg_delay_min: float,
) -> int:
    """Renvoie l'attente estimée, en minutes."""
    wait = patients_before * avg_consultation_min + doctor_avg_delay_min
    if hour_of_day in HEURES_DE_POINTE:
        wait += SUPPLEMENT_POINTE_MIN
    if day_of_week == 0:
        wait += SUPPLEMENT_LUNDI_MIN
    return round(max(wait, 0))

_bundle = None  # modèle chargé une seule fois ; False = indisponible


def _charger_modele():
    global _bundle
    if _bundle is None:
        try:
            import joblib

            _bundle = joblib.load(MODEL_PATH)
        except Exception:
            _bundle = False
    return _bundle or None


def predict_wait_time_ml(
    patients_before: int,
    avg_consultation_min: float,
    hour_of_day: int,
    day_of_week: int,
    doctor_avg_delay_min: float,
    *, strict: bool = False,
) -> int:
    """Estimation par le modèle ML ; repli sur la formule s'il est indisponible."""
    args = (patients_before, avg_consultation_min, hour_of_day,
            day_of_week, doctor_avg_delay_min)
    bundle = _charger_modele()
    if bundle is None:
        if strict:
            raise RuntimeError("Modèle indisponible")
        return predict_wait_time(*args)
    try:
        import pandas as pd

        ligne = pd.DataFrame([args], columns=bundle["features"])
        return round(max(float(bundle["model"].predict(ligne)[0]), 0))
    except Exception:
        if strict:
            raise
        return predict_wait_time(*args)


if __name__ == "__main__":
    # Exemple : 3 patients devant, consultation de 15 min, 10h, lundi, médecin en retard de 5 min
    print(predict_wait_time(3, 15, 10, 0, 5), "minutes")
    print(predict_wait_time_ml(3, 15, 10, 0, 5), "minutes (modèle ML)")