"""B5 : entraîner un candidat et comparer les trois méthodes sur les mêmes arrivées."""
import argparse
import math

if __package__:
    from .export_real import export
else:
    from export_real import export

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error

from app.services.wait_time_service import MAX_WAIT_MIN, round_to_5
from waiting_time.predict import PROMOTION, V1_PATH, V2_PATH
from waiting_time.train_model import DATA, FEATURES, TARGET


def split_real(real):
    if real.empty:
        return real, real
    # Même heure de pointage => même groupe. Exclure les cibles encore inconnues.
    n = math.ceil(len(real) / 5)
    cutoff = real["arrival"].sort_values().iloc[-n]
    train = real[(real.arrival < cutoff) & (real.finished < cutoff)]
    return train, real[real.arrival >= cutoff]


def estimates(bundle, test):
    if list(bundle["features"]) != FEATURES:
        raise ValueError("Variables du modèle incompatibles")
    output = []
    for value, floor in zip(bundle["model"].predict(test[FEATURES]), test.floor_min):
        if not math.isfinite(value):
            raise ValueError("Prédiction non finie")
        minutes = round(max(float(value), 0))
        if minutes > MAX_WAIT_MIN:
            raise ValueError("Prédiction hors limites")
        output.append(max(floor, round_to_5(minutes)))
    return output


def evaluate(test, v1, v2):
    if test.empty:
        return {}
    return {
        "formula": mean_absolute_error(test[TARGET], test.formula_min),
        "v1": mean_absolute_error(test[TARGET], estimates(v1, test)),
        "v2": mean_absolute_error(test[TARGET], estimates(v2, test)),
    }


def wins(scores):
    return bool(scores) and scores["v2"] < scores["v1"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--deploy", action="store_true", help="Activer v2 si sa MAE réelle est inférieure")
    args = parser.parse_args()
    real = export()
    train, test = split_real(real)
    simulated = pd.read_csv(DATA).assign(source="simulated")
    cols = FEATURES + [TARGET, "source"]
    parts = [simulated[cols]]
    if not train.empty:
        parts.append(train[cols])
    data = pd.concat(parts, ignore_index=True)
    print(f"Apprentissage : {len(simulated)} simulées, {len(train)} réelles. Test réel : {len(test)}")
    model = RandomForestRegressor(n_estimators=200, random_state=42, n_jobs=1)
    model.fit(data[FEATURES], data[TARGET])
    candidate = {"model": model, "features": FEATURES, "name": "wait_v2",
                 "sources": data.source.value_counts().to_dict()}
    if not test.empty and not V1_PATH.exists():
        raise FileNotFoundError("Créer v1 avec train_model.py avant la comparaison.")
    scores = evaluate(test, joblib.load(V1_PATH) if not test.empty else None, candidate)
    print("MAE en minutes :", scores or "indisponible, aucune paire réelle de test")
    V2_PATH.parent.mkdir(parents=True, exist_ok=True)
    if PROMOTION.exists() and not (args.deploy and wins(scores)):
        print("V2 déjà active : son fichier reste intact.")
        return
    tmp = V2_PATH.with_suffix(".tmp")
    joblib.dump(candidate, tmp, compress=3)
    tmp.replace(V2_PATH)
    if args.deploy and wins(scores):
        PROMOTION.write_text("wait_v2\n", encoding="utf-8")
        print("V2 sélectionnée. Redémarrer le backend.")
    else:
        print("V1 conservée. V2 reste candidate.")


if __name__ == "__main__":
    main()
