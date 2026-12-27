# SmartMed — Backend & IA

API REST (FastAPI + PostgreSQL) et modules d'intelligence artificielle
de l'application SmartMed.

## Prérequis

- Python (Python 3.11.5)
- PostgreSQL installé et démarré

## Installation

```bash
git clone <URL-DU-DEPOT>
cd <NOM-DU-DOSSIER>
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

## Configuration

Copiez `.env.example` en `.env`, puis remplissez les valeurs
(base de données, clé secrète JWT). **Ne commitez jamais `.env`.**

## Lancer l'API

```bash
cd backend
uvicorn app.main:app --reload
```

- Swagger : http://localhost:8000/docs
- Pour tester depuis un téléphone : ajouter `--host 0.0.0.0`

## Structure

| Dossier | Rôle |
|---|---|
| `app/api/routes/` | endpoints (auth, users...) |
| `app/schemas/` | formats d'entrée et de sortie (Pydantic) |
| `app/models/` | tables SQLAlchemy |
| `app/services/` | logique métier |
| `app/core/` | configuration, sécurité (JWT) |
| `AI/` | modules IA (recommandation, avis, temps d'attente) |

## Contrat API

Tout changement d'endpoint ou de champ est annoncé au Frontend
**avant** le merge. Swagger doit rester à jour.

## Tests

```bash
pytest
```


## Sprint 2 : recherche et gestion des médecins

Un médecin gère son profil et ses horaires. Un patient cherche un médecin et consulte sa fiche.

### Routes `/doctors`

| Méthode | Route | Accès | Rôle |
|---|---|---|---|
| GET | `/doctors/specialties` | connecté | Liste des spécialités |
| GET | `/doctors` | connecté | Recherche : `specialty`, `city`, `name`, `skip`, `limit` |
| POST | `/doctors/me` | médecin | Crée son profil (409 s'il existe déjà) |
| GET | `/doctors/me` | médecin | Lit son profil (404 s'il n'existe pas) |
| PUT | `/doctors/me` | médecin | Modifie son profil (seuls les champs envoyés changent) |
| GET | `/doctors/me/schedule` | médecin | Lit ses horaires |
| PUT | `/doctors/me/schedule` | médecin | Remplace toute la semaine |
| GET | `/doctors/{id}` | connecté | Fiche d'un médecin (404 s'il n'existe pas) |
| GET | `/doctors/{id}/schedule` | connecté | Horaires d'un médecin |

Codes d'erreur : 401 sans token, 403 si le rôle ne convient pas, 404 introuvable, 409 profil déjà existant, 422 données invalides (jour de 0 à 6, début avant fin, pas de chevauchement).

### Données de démonstration

Depuis `backend/`, avec le venv actif :

```bash
SEED_DOCTOR_PASSWORD=123456 python -m app.db.seed_doctors
```

Crée 50 médecins (emails `doctorN@smartmed-demo.com`), chacun avec des horaires du lundi au vendredi de 9 h à 17 h. Le script peut être relancé sans créer de doublons.

Les tests du Sprint 2 sont dans `backend/tests/test_doctors_api.py` (38 tests ; 132 tests au total sur le projet).

### Aucune migration

Ce sprint n'a pas modifié la structure de la base : les tables `doctors` et `doctor_schedules` existaient déjà.

### IA

`predict_wait_time` (dossier `AI/waiting_time`) calcule le temps d'attente à partir de 5 variables. Le modèle d'apprentissage est prévu au Sprint 4.








## Règles Git

- Ne jamais développer sur `main`.
- Une branche par fonctionnalité : `feature/backend-...`
- Une Pull Request par fonctionnalité, avec tests.
- Aucun secret dans Git.
## Démonstration locale du sprint 4

Depuis le dossier backend, après les migrations, lancer `python -m scripts.seed_demo`.
Sur une base vide, renseigner ADMIN_EMAIL et ADMIN_PASSWORD dans le fichier .env
et définir SEED_PATIENT_PASSWORD et SEED_DOCTOR_PASSWORD dans le terminal
(8 caractères minimum). Ne jamais publier ces valeurs.

Le script réutilise les comptes de démonstration et conserve les mots de passe.
Il complète les positions manquantes de 15 médecins, crée des rendez-vous fictifs
sur 30 jours selon les horaires disponibles et ajoute des avis variés dont deux
contradictions pour la modération. Relancer le même jour ne crée pas de doublons.
Les réservations du jour dépendent des plages ouvertes. Les coordonnées sont
simulées. Aucune mesure d’attente ni prédiction IA n’est fabriquée.

Pour démontrer la MAE, utiliser le backend B4, faire pointer un patient du jour
avec le modèle disponible puis commencer sa consultation depuis le compte médecin.
## Désactivation d’un médecin (US31)

Avant confirmation, l’administrateur voit le nombre de rendez-vous encore
réservés dont l’heure de début est future (heure de Tunis), au dernier
chargement de la liste. La désactivation bloque l’accès au compte et conserve
les rendez-vous. Le cabinet peut ainsi prévenir les patients et organiser
un report sans annulation automatique.
