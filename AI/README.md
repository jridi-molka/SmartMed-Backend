# SmartMed — Module IA

Ce dossier contient tout ce qui concerne l'intelligence artificielle du projet : données, préparation des données et futurs modèles.

> **Sprint 1** : définir les données et les variables (features), créer des données simulées, les nettoyer, préparer l'architecture.
> **Sprint 2** : premiers modèles (temps d'attente, sentiment des avis), comparés à une méthode simple. Résultats en section 12.
> **Sprint 3** : prédiction du temps d'attente branchée sur la file d'attente.
> **Sprint 4 (actuel)** : analyse des avis intégrée au backend (section 13), puis recommandation de médecins.

---

## 1. Structure du dossier

```
AI/
├── data/
│   ├── generate_data.py   # génère les données simulées (version brute + version de référence)
│   ├── raw/               # données BRUTES simulées, avec anomalies : point de départ du pipeline
│   ├── clean/             # données NETTOYÉES + rapport : sortie du pipeline
│   └── reference/         # version parfaite (vérité terrain), pour vérifier le nettoyage
├── preprocessing/
│   ├── clean_data.py      # nettoyage + création de variables + rapport
│   └── verify_cleaning.py # vérifie le nettoyage en le comparant à reference/
├── variables_study.ipynb  # étude des variables : graphiques, corrélations, conclusions par module
├── recommendation/        # module de recommandation de médecins (Sprint 4)
├── waiting_time/          # module de prédiction du temps d'attente (Sprint 2)
├── sentiment/             # module d'analyse des avis (Sprint 2)
├── requirements.txt       # bibliothèques Python nécessaires
└── README.md              # ce document
```

| Dossier          | Rôle                                                                                 |
| ---------------- | ------------------------------------------------------------------------------------ |
| `data`           | Génère et stocke les jeux de données (brut, propre, référence).                      |
| `preprocessing`  | Transforme les données brutes en données propres et utilisables par les modèles.     |
| `recommendation` | Calcule un score pour proposer les meilleurs médecins à un patient.                  |
| `waiting_time`   | Estime combien de minutes un patient va attendre.                                    |
| `sentiment`      | Détermine si un avis est positif, neutre ou négatif et repère les thèmes récurrents. |

---

## 2. Le pipeline de données

```
generate_data.py ──► raw/ (données brutes, avec anomalies)
                       │
                clean_data.py ──► clean/ (données propres + cleaning_report.txt)
                       │
              verify_cleaning.py ──► comparaison avec reference/ (vérité terrain)
```

### Commandes (depuis le dossier `AI/`, environnement virtuel actif)

```bash
python data/generate_data.py              # 1. crée raw/ et reference/
python preprocessing/clean_data.py        # 2. nettoie raw/ -> clean/ et affiche le rapport
python preprocessing/verify_cleaning.py   # 3. vérifie le résultat
```

### Pourquoi trois dossiers de données ?

- **`raw/`** simule ce que produiront de vrais utilisateurs : des données imparfaites. C'est l'entrée du pipeline.
- **`clean/`** est le résultat du nettoyage. C'est ce que les modèles utiliseront.
- **`reference/`** contient la version parfaite, avant l'injection des anomalies. Elle ne sert **qu'à vérifier** que le nettoyage remet bien les données en état. Elle n'est jamais utilisée pour entraîner un modèle.

### Anomalies injectées volontairement (dans `raw/`)

Le détail exact est dans `data/raw/anomalies_injected.json`. Résumé :

| Fichier                   | Anomalies injectées                                                                                                                                                              |
| ------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `doctors_raw.csv`         | 3 doublons, 4 textes avec espaces superflus                                                                                                                                      |
| `reviews_raw.csv`         | 20 doublons, 10 notes hors de 1 à 5, 10 notes manquantes, 8 commentaires vides, 6 avis sur un médecin inexistant, 15 commentaires avec espaces superflus, 8 sentiments invalides |
| `waiting_history_raw.csv` | 25 doublons, 12 attentes négatives, 8 nombres de patients négatifs, 10 heures impossibles, 5 jours impossibles, 15 valeurs manquantes                                            |

### Résultat du nettoyage

| Fichier         | Lignes brutes | Lignes propres |
| --------------- | ------------- | -------------- |
| doctors         | 53            | 50             |
| reviews         | 1 222         | 1 168          |
| waiting_history | 4 025         | 3 950          |

`clean_data.py` affiche, pour chaque type d'anomalie, le nombre détecté à côté du nombre injecté. `verify_cleaning.py` confirme ensuite que les valeurs conservées sont identiques à la référence.

---

## 3. Vocabulaire

- **Feature (variable)** : une information donnée au modèle pour qu'il prenne sa décision (ex. : nombre de patients dans la file).
- **Cible (target)** : ce que le modèle doit deviner (ex. : le temps d'attente réel en minutes).
- **Dataset** : un tableau de données (un fichier CSV) dont chaque ligne est un exemple.
- **Données simulées (synthétiques)** : données générées par du code, car les vraies données médicales sont confidentielles.
- **Anomalie injectée** : défaut ajouté volontairement aux données simulées pour tester le nettoyage.

---

## 4. Les trois modules et leurs variables

### 4.1 Recommandation de médecins (BF24)

**Question** : quel médecin proposer à ce patient ?

| Feature                | Description                             | Type      | Origine                                              |
| ---------------------- | --------------------------------------- | --------- | ---------------------------------------------------- |
| `specialty`            | Spécialité du médecin                   | catégorie | `doctors`                                            |
| `distance_km`          | Distance entre le patient et le médecin | nombre    | calculée à partir des positions GPS (Sprint suivant) |
| `avg_rating`           | Note moyenne (1 à 5)                    | nombre    | recalculée sur les avis propres                      |
| `reviews_count`        | Nombre d'avis reçus                     | entier    | recalculée sur les avis propres                      |
| `next_available_hours` | Délai avant le prochain créneau libre   | nombre    | fournie par le backend (rendez-vous)                 |
| `avg_wait_minutes`     | Temps d'attente moyen réel du médecin   | nombre    | **créée** par `clean_data.py`                        |

**Sortie** : un score entre 0 et 1 pour chaque médecin. Le plus haut score est proposé en premier.

### 4.2 Prédiction du temps d'attente (BF26)

**Question** : combien de temps vais-je attendre ?

| Feature                | Description                                                                              | Type   | Origine                       |
| ---------------------- | ---------------------------------------------------------------------------------------- | ------ | ----------------------------- |
| `patients_before`      | Nombre de patients avant moi dans la file                                                | entier | `waiting_history`             |
| `avg_consultation_min` | Durée moyenne d'une consultation du médecin                                              | nombre | `waiting_history`             |
| `hour_of_day`          | Heure de la journée (0 à 23)                                                             | entier | `waiting_history`             |
| `day_of_week`          | Jour de la semaine (0 = lundi)                                                           | entier | `waiting_history`             |
| `doctor_avg_delay_min` | Retard moyen du médecin : attente réelle moins (patients devant × durée de consultation) | nombre | **créée** par `clean_data.py` |

**Cible** : `actual_wait_min`, le temps d'attente réel en minutes.

### 4.3 Analyse des avis (BF25)

**Question** : cet avis est-il positif, neutre ou négatif ?

| Donnée    | Description                   | Type   |
| --------- | ----------------------------- | ------ |
| `comment` | Texte de l'avis (en français) | texte  |
| `rating`  | Note donnée (1 à 5)           | entier |

**Cible** : `sentiment` (`positive`, `neutral`, `negative`).
Thèmes à repérer : attente, accueil, prix, qualité des soins, propreté.

---

## 5. Jeux de données (fichiers propres, dans `clean/`)

Les noms de colonnes sont en `snake_case` et doivent rester **identiques** à ceux de la base PostgreSQL (ex. : `doctor_id`, pas `doctorId`).

### `doctors_clean.csv`

| Colonne                | Type           | Exemple          |
| ---------------------- | -------------- | ---------------- |
| `doctor_id`            | entier         | 12               |
| `name`                 | texte          | Dr. Hichem Sassi |
| `specialty`            | texte          | ORL              |
| `latitude`             | nombre         | 36.80650         |
| `longitude`            | nombre         | 10.18150         |
| `avg_consultation_min` | entier         | 20               |
| `avg_rating`           | nombre (1 à 5) | 4.3              |
| `reviews_count`        | entier         | 24               |
| `doctor_avg_delay_min` | nombre         | 12.8             |
| `avg_wait_minutes`     | nombre         | 103.8            |

### `reviews_clean.csv`

| Colonne     | Type           | Exemple                                    |
| ----------- | -------------- | ------------------------------------------ |
| `review_id` | entier         | 301                                        |
| `doctor_id` | entier         | 12                                         |
| `rating`    | entier (1 à 5) | 2                                          |
| `comment`   | texte          | Beaucoup trop d'attente, plus d'une heure. |
| `sentiment` | texte          | negative                                   |

### `waiting_history_clean.csv`

| Colonne                | Type   | Exemple |
| ---------------------- | ------ | ------- |
| `record_id`            | entier | 1050    |
| `doctor_id`            | entier | 12      |
| `patients_before`      | entier | 4       |
| `avg_consultation_min` | entier | 20      |
| `hour_of_day`          | entier | 10      |
| `day_of_week`          | entier | 2       |
| `actual_wait_min`      | nombre | 87.0    |
| `doctor_avg_delay_min` | nombre | 12.8    |

---

## 6. Règles de nettoyage appliquées (`clean_data.py`)

- Supprimer les doublons (ligne strictement identique ; identifiant unique pour les médecins).
- Supprimer les lignes avec valeur manquante essentielle.
- Supprimer les notes hors de 1 à 5, les attentes ou nombres de patients négatifs, les heures hors de 0 à 23, les jours hors de 0 à 6.
- Supprimer les avis sur un médecin qui n'existe pas.
- Corriger les textes (espaces superflus) et recalculer les sentiments invalides à partir de la note.
- Recalculer `avg_rating` et `reviews_count` à partir des avis propres.

---

## 7. Limites (à dire clairement)

- **Les données sont simulées.** Elles suivent des règles que nous avons écrites (ex. : l'attente augmente avec le nombre de patients). Un modèle entraîné dessus retrouvera ces règles : ses scores **ne mesurent pas une performance réelle**.
- **Les anomalies sont injectées volontairement** pour valider le pipeline. Ce ne sont pas de vraies erreurs d'utilisateurs.
- **Les données médicales réelles sont confidentielles** : aucune donnée de patient réel n'est utilisée.
- **Stratégie prévue** : entraîner d'abord sur les données simulées pour valider la chaîne technique, puis évaluer sur de vraies données (avis annotés, jeu public, données collectées par l'application).
- **Les temps d'attente simulés sont longs** (moyenne d'environ 156 min, et 57 % dépassent 2 h) : la simulation représente une file sans rendez-vous, avec jusqu'à 12 patients devant soi.
- **Le lien parfait entre la note et le sentiment est un artefact du générateur** (le sentiment est déduit de la note) : le modèle de sentiment devra être évalué sur de vrais avis.

---

## 8. Datasets publics étudiés

Aucun jeu public ne correspond exactement à notre schéma. Pistes examinées :

| Jeu de données                                                                                           | Intérêt                                                    | Limite                                                                            |
| -------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------- | --------------------------------------------------------------------------------- |
| TUNIZI (commentaires en dialecte tunisien, lettres latines, positif/négatif, environ 9 200 commentaires) | Test d'un modèle de sentiment sur du dialecte tunisien     | Commentaires YouTube, pas médicaux ; pas de classe neutre ; licence non précisée  |
| Medical Appointment No Shows (Kaggle)                                                                    | Vrais rendez-vous médicaux, délais de prise de rendez-vous | Ne contient pas le temps d'attente en salle d'attente (à vérifier avant de citer) |
| `doctor_review` (Hugging Face)                                                                           | Avis sur des médecins                                      | Moins de 1 000 lignes, description incomplète                                     |
| Temps d'attente des urgences (données ouvertes, ex. Irlande du Nord)                                     | Ordres de grandeur réels                                   | Statistiques agrégées, pas des patients individuels                               |

---

## 9. Livrables du Sprint 1

- [x] Features définies pour les 3 modules (ce document)
- [x] Données simulées générées (`data/generate_data.py`)
- [x] Script de nettoyage et rapport (`preprocessing/clean_data.py`)
- [x] Vérification du nettoyage (`preprocessing/verify_cleaning.py`)
- [x] Architecture du module IA (ce document)
- [x] Première étude des variables (`variables_study.ipynb`)
- [ ] Noms de colonnes validés avec l'équipe Backend

---

## 10. Installation

```bash
cd AI
python -m venv venv
source venv/Scripts/activate      # Git Bash sous Windows
# venv\Scripts\activate           # PowerShell / CMD sous Windows
pip install -r requirements.txt
```

## 11. Règles d'équipe

- Ne jamais commiter `venv/`, `.env`, clés ou mots de passe.
- Ne pas modifier un nom de colonne sans prévenir l'équipe Backend.
- Travailler sur la branche `feature/ai-foundation`, puis ouvrir une Pull Request.



## Prédiction du temps d'attente

**Où :** `AI/waiting_time/predict.py`, fonction `predict_wait_time(...)`, qui renvoie l'attente estimée en minutes (entier).

| Variable | Signification | Unité / valeurs | Exemple |
|---|---|---|---|
| `patients_before` | Nombre de patients dans la file avant celui qu'on évalue | entier ≥ 0 | 3 |
| `avg_consultation_min` | Durée moyenne d'une consultation chez ce médecin | minutes | 15 |
| `hour_of_day` | Heure à laquelle le patient arrive | 0 à 23 | 10 |
| `day_of_week` | Jour de la semaine | 0 = lundi … 6 = dimanche | 0 |
| `doctor_avg_delay_min` | Retard moyen habituel de ce médecin | minutes | 5 |

**Exemple :**

    from waiting_time.predict import predict_wait_time
    predict_wait_time(3, 15, 10, 0, 5)   # -> 58

**État actuel :** version simple par formule (patients devant × durée + retard + supplément heures de pointe et lundi). Un modèle de machine learning pourra la remplacer plus tard, avec exactement la même signature : le code appelant n'aura pas à changer.


## 12. Résultats des modèles (Sprint 2)

### 12.1 Temps d'attente

Script : `AI/waiting_time/train_model.py`. Données : `waiting_history_clean.csv`
(3 950 lignes), découpées en 80 % apprentissage (3 160) et 20 % test (790),
`random_state=42`. Mesure : erreur moyenne absolue (MAE), en minutes.

| Méthode | MAE (minutes) |
|---|---|
| Baseline : patients devant × durée moyenne | 10,71 |
| Formule actuelle `predict_wait_time` | **4,24** |
| Régression linéaire | 24,69 |
| Forêt aléatoire (RandomForest) | 4,72 |

À retenir :
- La forêt aléatoire réduit l'erreur de plus de moitié par rapport à la baseline.
- Elle **ne bat pas** la formule actuelle : les données sont simulées avec cette
  même formule (plus un peu de hasard), donc la formule est ici la « vérité ».
  Sur de vraies données, sans formule connue, le modèle serait le plus utile.
- La régression linéaire fait pire que la baseline : l'attente est un produit
  (patients × durée), qu'un modèle linéaire ne sait pas représenter.

Utilisation : `predict_wait_time` (formule) est inchangée. `predict_wait_time_ml`
(même signature) utilise le modèle `AI/models/wait_model.joblib` s'il existe,
sinon retombe sur la formule.

### 12.2 Sentiment des avis

Scripts : `AI/sentiment/train_sentiment.py` et `AI/sentiment/analyze.py`.
Méthode : TF-IDF (mots et paires de mots) + régression logistique, 3 classes
(positive, neutral, negative).

- `reviews_clean.csv` contient 1 168 avis mais seulement **114 textes différents**.
  Un premier découpage au hasard donnait 100 %, faussé par les doublons
  entre apprentissage et test. Les doublons sont retirés avant le découpage.
- Apprentissage : 91 textes, test : 23 textes jamais vus.
- Exactitude : méthode naïve (toujours la classe la plus fréquente) 43,5 %,
  modèle 100 % sur ces 23 textes. Échantillon très petit, avis simulés et
  très marqués : ce chiffre ne prouve pas la qualité sur de vrais avis.
- Test sur 8 avis écrits à la main (négations, avis mélangés) : **7 sur 8**
  bien classés. L'erreur concerne un avis mélangé.
- Évaluation plus large au Sprint 4 sur 30 avis écrits à la main : **66,7 %**
  (voir section 13.1). C'est le chiffre à retenir.

`analyze_review(text)` renvoie `{sentiment, score, themes}`. Le score est la
probabilité de la classe choisie ; les thèmes sont repérés par mots-clés
(attente, accueil, prix, écoute, compétence, cabinet).

### 12.3 Reproduire

```bash
source AI/venv/Scripts/activate
python AI/waiting_time/train_model.py
python AI/waiting_time/predict.py
python AI/sentiment/train_sentiment.py
python AI/sentiment/analyze.py
```

Les modèles entraînés sont enregistrés dans `AI/models/` (fichiers `.joblib`,
non versionnés dans Git).

## 13. Sprint 4 — Analyse des avis intégrée au backend

### 13.1 Évaluation honnête du modèle de sentiment

Le 100 % de la section 12.2 est obtenu sur des avis simulés, générés à partir
de modèles de phrases : le test ressemble trop à l'apprentissage. Pour mesurer
la qualité sur des phrases vraiment nouvelles, on a écrit **30 avis à la main**
(10 positifs, 10 neutres, 10 négatifs), jamais utilisés pour l'apprentissage :
formulations variées, négations (« Je ne recommande pas »), fautes et absence
d'accents, avis mitigés.

| Test | Exactitude |
|---|---|
| Réponse au hasard (3 classes équilibrées) | 33,3 % |
| Modèle, 20 % de test des avis simulés | 100 % |
| **Modèle, 30 avis écrits à la main** | **66,7 %** |

Fichiers : `sentiment/test_manuel.csv` (les 30 avis et leur sentiment) et
`sentiment/evaluate_manual.py` (score, matrice de confusion, liste des erreurs).
Le modèle n'apprend pas sur ces avis : ils servent uniquement à l'évaluer.

Les erreurs portent surtout sur les avis mitigés (« compétent mais l'attente
est longue ») et sur les mots absents des avis d'apprentissage.

### 13.2 Branchement dans le backend

Le backend n'appelle jamais l'IA directement : il passe par un seul fichier,
`backend/app/services/review_analysis_service.py` (le « pont »), comme
`wait_time_service.py` pour le temps d'attente.

```
Patient publie un avis
   → review_service.create_review   (règles : son rendez-vous, terminé, un seul avis)
   → review_analysis_service.analyze(commentaire, note)
   → AI/sentiment/analyze.py : analyze_review(texte)
   → AI/models/sentiment_model.joblib
```

`analyze(text, rating)` renvoie `{sentiment, score, themes, method}`, enregistrés
dans les colonnes `sentiment`, `sentiment_score`, `themes` et `method` de la
table `reviews`, au moment où l'avis est créé.

Le modèle est léger (quelques millisecondes par avis) : l'analyse se fait
directement, sans tâche de fond.

### 13.3 Plan B (l'IA ne bloque jamais l'application)

| Situation | Ce qui est utilisé | `method` |
|---|---|---|
| Commentaire présent, modèle sûr de lui (confiance ≥ 0,5) | Sentiment et thèmes du modèle | `model` |
| Confiance du modèle < 0,5 | Sentiment déduit de la note, thèmes du modèle | `rules` |
| Pas de commentaire | Sentiment déduit de la note, pas de thème | `rules` |
| Modèle absent, import raté, réponse inattendue | Sentiment déduit de la note, thèmes par mots-clés | `rules` |

Sentiment déduit de la note : 4–5 étoiles = positive, 3 = neutral, 1–2 = negative.
Le seuil de confiance est la constante `MIN_CONFIDENCE` du pont.

### 13.4 Analyse des avis déjà en base

Les avis créés avant l'intégration (par exemple les avis de démonstration
insérés en SQL) n'ont pas de sentiment. Depuis le dossier `backend/` :

```bash
python -m app.db.analyze_existing_reviews          # seulement les avis pas encore analysés
python -m app.db.analyze_existing_reviews --all    # tous les avis (après un nouvel entraînement)
```

Le script est rejouable : un second lancement affiche « 0 avis analysés ».

Résultat sur les 149 avis de démonstration : 90 traités par le modèle,
59 par le plan B (pas de commentaire, ou confiance du modèle sous 0,5).
Répartition : 128 positifs, 14 neutres, 7 négatifs, cohérente avec les notes
de démonstration, surtout de 4 et 5 étoiles.

### 13.5 Préparer les modèles après un clone

Les fichiers `.joblib` ne sont pas dans Git. Après un clone, il faut les
recréer une fois, depuis le dossier `AI/` :

```bash
pip install joblib pandas scikit-learn
python sentiment/train_sentiment.py
python sentiment/evaluate_manual.py      # facultatif : vérifier le 66,7 %
```

Le backend utilise le même environnement virtuel : `joblib`, `pandas` et
`scikit-learn` doivent aussi figurer dans `backend/requirements.txt`.
Sans le modèle, l'application fonctionne avec le plan B (`method = rules`).
L'entraînement est reproductible (`random_state=42`) : tout le monde obtient
le même modèle.

### 13.6 Limites

- 91 avis d'apprentissage seulement, tous simulés : le modèle reconnaît mal
  les formulations qu'il n'a jamais vues.
- Les thèmes sont détectés par mots-clés : un mot absent de la liste
  `THEMES` n'est pas reconnu.
- Amélioration prévue : réentraîner avec les vrais avis collectés par
  l'application, puis relancer `analyze_existing_reviews --all`.

### 13.7 Temps d'attente : vrai modèle branché

Au Sprint 4, `wait_time_service.py` appelle `predict_wait_time_ml` (forêt aléatoire,
MAE 4,7 min contre 10,7 pour la baseline). Si `AI/models/wait_model.joblib` n'existe pas,
le service utilise la formule simple et renvoie honnêtement `method = "formula"`.
Pour créer le modèle : `python waiting_time/train_model.py` depuis `AI/`.

### 13.8 Règle d'import depuis le backend

Les ponts du backend ajoutent le dossier `AI/` en tête de `sys.path`, puis importent
**sans** préfixe `AI.` : `from sentiment.analyze import ...`,
`from waiting_time.predict import ...`, `from recommendation.score import ...`.
Avec le préfixe, Python cherche `AI/AI/...` : l'import échoue et le plan B prend la main
sans erreur visible. C'est arrivé deux fois au Sprint 4 ; depuis, chaque plan B écrit un
avertissement dans les logs du serveur (`logger.warning`).

La liste des thèmes est dans `sentiment/themes.py`, un fichier sans dépendance : les thèmes
du plan B fonctionnent même si `joblib` ou `scikit-learn` ne sont pas installés.


## 14. Sprint 4 — Recommandation de médecins (BF24)

### 14.1 Méthode : score pondéré multi-critères

Il n'existe pas encore de données de préférence (quel médecin un patient a choisi
après une recommandation). Un modèle entraîné sur des préférences simulées ne ferait
que réapprendre les règles utilisées pour les simuler. La recommandation utilise donc
un **score pondéré multi-critères**, explicable, dans `recommendation/score.py`
(fonction pure, sans accès à la base).

Chaque critère est ramené entre 0 et 1, multiplié par son poids, puis additionné :

| Critère | Calcul (0 à 1) | Poids |
|---|---|---|
| Distance | 1 − distance / rayon (0 au-delà du rayon) | 0,30 |
| Note | moyenne bayésienne ramenée sur 0–1 : (note − 1) / 4 | 0,30 |
| Disponibilité | créneau libre aujourd'hui ou demain = 1, dans les 7 jours = 0,5, sinon 0 | 0,25 |
| Avis positifs | part d'avis positifs selon le modèle de sentiment (0,5 sans avis) | 0,15 |

**Moyenne bayésienne** : note corrigée = (5 × moyenne de la plateforme + somme des notes)
/ (5 + nombre d'avis). Un médecin noté 5/5 par un seul patient ne passe pas devant un
médecin noté 4,7/5 par 40 patients. La moyenne utilisée est celle de **toute la
plateforme**, fournie par le backend (et non celle des seuls médecins proposés).

Chaque recommandation est accompagnée de raisons lisibles (« à 1,4 km »,
« créneau libre demain », « note 4,6/5 (18 avis) »). À score égal, le plus proche passe
devant.

### 14.2 Évaluation : scénarios écrits à la main

Sans données réelles, l'évaluation repose sur 5 scénarios où le bon choix fait
consensus (`recommendation/scenarios.py`). On compare le score pondéré au tri simple
(note, puis distance) :

| Scénario | Choix attendu | Score pondéré | Tri simple |
|---|---|---|---|
| 5/5 avec 1 avis contre 4,7/5 avec 40 avis | le second | OK | erreur |
| Excellent mais complet contre très bon et libre demain | le second | OK | erreur |
| Tout près mais mal noté contre plus loin et très bien noté | le second | OK | OK |
| Même note, 1 km contre 9 km | le plus proche | OK | OK |
| Nouveau médecin libre aujourd'hui contre médecin moyen complet | le nouveau | OK | erreur |
| **Total** | | **5/5** | **2/5** |

Le premier essai donnait 4/5 : la moyenne bayésienne était calculée sur les seuls
médecins proposés, ce qui annulait son effet. Les scénarios ont permis de corriger ce
défaut.

```bash
python recommendation/scenarios.py      # depuis AI/
```

### 14.3 Branchement dans le backend

`backend/app/services/recommendation_service.py` (le pont) :

1. récupère les candidats avec `nearby_doctors` : médecins proches, validés et actifs,
   avec distance et note ;
2. calcule la part d'avis positifs (une requête groupée sur `reviews`) ;
3. calcule le prochain créneau libre sur 7 jours avec `generate_slots` du Sprint 3
   (horaires et rendez-vous chargés en 2 requêtes, calcul en Python) ;
4. calcule la note moyenne de la plateforme ;
5. appelle `recommend(...)`.

Route : `GET /recommendations?lat=&lon=&specialty=&radius_km=&limit=` (patient
uniquement, rayon ≤ 50 km, au plus 20 résultats). Réponse :
`{"items": [{"doctor", "score", "reasons"}], "method": "score" | "fallback"}`.

**Plan B** (`method = "fallback"`) : tri par note puis distance, écrit dans le backend
lui-même, pour fonctionner même si le dossier `AI/` est introuvable. Il est testé en
simulant une panne du score.

### 14.4 Limites et perspectives

- Les poids sont choisis à la main, pas appris.
- L'évaluation repose sur 5 scénarios : elle prouve un comportement sensé, pas une
  satisfaction réelle des patients.
- **Perspective** : enregistrer les recommandations affichées et les réservations qui
  suivent. Avec ces vraies données, on pourra ajuster les poids (régression
  logistique), puis entraîner un modèle de classement (*learning to rank*), évalué par
  le taux de réservation. Grâce au pont, ce changement ne touche pas le reste de
  l'application : le score deviendrait le plan B.

## 15. Sprint 4 — Réentraînement du temps d’attente (B5)

### Décision du 27 décembre 2026

Sur la base locale du cabinet de démonstration, les deux entrées de file sont
encore en attente. Les rendez-vous du seed ne possèdent pas les horodatages
d’un passage réel. **0 consultation exploitable, 0 paire réelle réservée au test.**
Le candidat Random Forest v2 a été entraîné avec 3 950 lignes simulées et
aucune ligne réelle. Le modèle v1 reste actif en l’absence de preuve de gain.

| Méthode | MAE sur les mêmes arrivées réelles (minutes) |
| --- | --- |
| Formule de la file | Indisponible |
| v1 (wait_model.joblib) | Indisponible |
| v2 (wait_v2.joblib) | Indisponible |

Ces résultats décrivent le relevé initial. **Indisponible ne vaut pas zéro.**
Après collecte, consigner ici le nombre d’arrivées et les trois valeurs produites
par le script. Les scores simulés du sprint 2 restent séparés.

### Reproduire avec le Python du backend

Depuis la racine du dépôt, utiliser le fichier de configuration local du backend
et une base migrée. Pour reconstruire v1 uniquement si son fichier manque :

```powershell
.\.venv\Scripts\Activate.ps1
cd backend
python -m pip install -r requirements.txt
if (!(Test-Path ..\AI\models\wait_model.joblib)) { python ..\AI\waiting_time\train_model.py }
python ..\AI\waiting_time\train_v2.py
```

Le dossier existant `AI/waiting_time/` correspond à `AI/wait_time/` dans le guide.
Le script appelle directement `export_real.py`. Le CSV local
`AI/data/local/waiting_real.csv` ne contient ni identifiants, ni dates exactes,
ni commentaires. Les modèles et ce CSV restent hors Git. Le champ `source`
vaut `real` ou `simulated` dans les données d’apprentissage.

1. Un patient pointe, le médecin démarre puis termine la consultation.
   La cible est le délai entre le pointage et le début, en minutes. Seules les
   consultations terminées avec prédiction et rang enregistrés sont retenues.
2. Les calculs du backend reconstruisent la durée habituelle, le retard et le
   temps déjà écoulé au pointage. La durée déclarée actuelle sert de secours
   si moins de trois consultations du jour étaient terminées. Une modification
   ultérieure de cette durée ou de l’horaire peut donc influencer la relecture.
3. Les 20 % d’arrivées réelles les plus récentes, arrondis au supérieur et
   regroupés en cas d’égalité, sont réservés au test. Seules les consultations
   terminées avant cette coupure complètent les données simulées du sprint 3.
4. La comparaison applique les arrondis de production et le plancher du RDV
   aux trois méthodes. La page B4 rapporte les prédictions enregistrées lors du
   pointage. B5 compare les deux versions hors ligne sur la période de test.
   Un petit échantillon de démonstration ne permet pas de généraliser les scores.

Pour autoriser une bascule locale, relancer avec
`python ..\AI\waiting_time\train_v2.py --deploy`. Uniquement en cas de MAE
réelle strictement inférieure à v1, le script crée le marqueur local
`AI/models/wait_v2.active`. Redémarrer l’API pour relire MODEL_PATH.
Pour revenir à v1, retirer uniquement ce marqueur et redémarrer.
La sélection locale ne modifie pas une image Docker déjà construite.

### B5 — Mesure sur le cabinet de démonstration du 27 décembre 2026

| Méthode | MAE initiale (min) | MAE avec retard robuste (min) |
|---|---:|---:|
| Formule | 1,01 | 1,01 |
| wait_v1 | 14,49 | 9,49 |
| wait_v2 | 11,99 | 9,49 |

Les six consultations terminées ont fourni trois exemples pour compléter
les 3 950 simulations et deux pour le test chronologique. La sixième,
encore en attente à la coupure, ne participe à aucun des deux lots.
V1 reste active car V2 ne fait pas strictement mieux après correction.
La formule obtient la plus petite erreur sur ces deux exemples. Les durées
accélérées et les interruptions de la démo limitent la portée des chiffres.
Une nouvelle série indépendante devra confirmer ces résultats.

Le service et l’export utilisent la même fonction. Sur 30 jours, chaque
écart correspond à l’attente observée moins le nombre de patients devant
soi multiplié par la durée moyenne. Avec moins de trois valeurs, on garde
la moyenne simple (zéro sans historique). Sinon, avant de calculer la
moyenne, on borne les écarts autour de leur médiane avec une marge de
max(5 min, 3 × 1,4826 × MAD). MAD désigne la médiane des écarts absolus
à la médiane. Le minimum de cinq minutes correspond au pas d’affichage.
Cette règle limite aussi les avances extrêmes. Les temps réels restent
intacts en base et dans les cibles du modèle.

En rejouant la file à 03 h 46 puis 03 h 48 avec un patient devant,
le retard estimé passe de 4,19 à 5,66 min au lieu de 9,42 à 38,33 min.
La prédiction V1 arrondie reste à 20 min dans ce scénario.
