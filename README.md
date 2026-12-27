# SmartMed — Backend & IA

API REST (FastAPI + PostgreSQL) et modules d'intelligence artificielle
de l'application SmartMed.

## Préparer une démonstration

Cloner ce dépôt avec `git clone https://github.com/jridi-molka/SmartMed-Backend.git`, puis ouvrir `SmartMed-Backend`. Choisir Docker **ou** Python local. Le [guide illustré Flutter](https://github.com/jridi-molka/SmartMed-front#démonstration-sur-chrome) décrit les parcours patient, médecin et administration.

## Démarrage Docker local (US35)

Depuis la racine du dépôt, avec Docker Desktop démarré en mode Linux et Python 3.11,
libérer le port 8000 ou choisir un autre API_PORT dans le fichier racine.

```powershell
python docker/init_env.py
docker compose config --quiet
docker compose up --build -d
docker compose ps
```

Exécuter la première commande une seule fois. Elle génère trois secrets indépendants
dans le fichier local `.env` à partir de `.env.example` et refuse de le remplacer.
Conserver ces valeurs pour les prochains démarrages. Le rôle PostgreSQL est créé
lors de la première initialisation du volume. Modifier le fichier seul ne change
pas le mot de passe enregistré dans PostgreSQL.

Quand les deux services sont prêts, ouvrir [Swagger](http://127.0.0.1:8000/docs).
En cas d’échec, consulter `docker compose logs --tail=60 backend db`.
Pour arrêter les services en conservant le volume, utiliser `docker compose down`.
Le volume `smartmed_data` est indépendant du PostgreSQL installé sur le PC.
Les comptes et les consultations de la base locale ne sont pas copiés.

Le backend lance Alembic avant Uvicorn. L’image contient les sources IA et le
CSV des médecins. Sans modèles entraînés, les estimations et les avis utilisent
les mécanismes de secours. Le service ne crée aucun compte automatiquement.

Pour créer le premier administrateur, définir ADMIN_EMAIL et ADMIN_PASSWORD
dans la session PowerShell puis exécuter la commande ci-dessous une seule fois.
Utiliser une adresse dédiée, car le script existant peut promouvoir un compte existant.

```powershell
docker compose exec -e ADMIN_EMAIL -e ADMIN_PASSWORD backend python -m app.db.create_admin
```

### Initialiser une base Docker de démonstration

Sur une base vide, le chargement ci-dessous crée aussi l’administrateur. Dans ce cas, sauter la commande de création individuelle ci-dessus. Exécuter ces commandes dans la même session PowerShell à la racine du dépôt. Utiliser uniquement une base de démonstration et choisir trois valeurs distinctes d’au moins huit caractères.

```powershell
$env:ADMIN_EMAIL = 'admin@smartmed-demo.com'
$env:ADMIN_PASSWORD = [System.Net.NetworkCredential]::new('', (Read-Host 'Mot de passe admin' -AsSecureString)).Password
$env:SEED_DOCTOR_PASSWORD = [System.Net.NetworkCredential]::new('', (Read-Host 'Mot de passe médecins' -AsSecureString)).Password
$env:SEED_PATIENT_PASSWORD = [System.Net.NetworkCredential]::new('', (Read-Host 'Mot de passe patients' -AsSecureString)).Password
docker compose exec -e ADMIN_EMAIL -e ADMIN_PASSWORD -e SEED_DOCTOR_PASSWORD -e SEED_PATIENT_PASSWORD backend python -m scripts.seed_demo
```

Se connecter avec `patient2@gmail.com` à `patient6@gmail.com`, `doctor1@smartmed-demo.com` ou l’adresse admin choisie. Les mots de passe restent ceux de la première création. Une nouvelle exécution conserve les comptes existants. Fermer la session PowerShell après utilisation pour libérer ces variables.

**Contrôle de persistance** — Comparer le résultat de `docker compose exec db psql -U postgres -d smartmed -c "SELECT system_identifier FROM pg_control_system();"` avant et après `docker compose down` puis `docker compose up -d`. Attendre que les deux services soient sains. Conserver le volume, sans option `-v`.

## Développement local sans Docker

Depuis la racine du dépôt, avec Python 3.11 et PostgreSQL démarré, créer
deux bases distinctes, `smartmed` et `smartmed_test`. Conserver un éventuel
`backend/.env` existant. Le fichier à la racine est réservé à Compose.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
cd backend
python -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
python -c "import secrets; print(secrets.token_hex(32))"
```

Renseigner les deux URL dans `backend/.env` et y coller la valeur générée
pour SECRET_KEY. Les tests recréent les tables de la base de test.

```powershell
python -m alembic upgrade head
python -m uvicorn app.main:app --reload
```

## Flutter Web et sécurité

Dans le dépôt frontend, depuis `frontend/`, utiliser
`flutter run -d chrome --web-port 53923`. Pour un autre port, ajouter son
origine exacte à CORS_ORIGINS dans le fichier de l’environnement choisi, puis
redémarrer le backend. Séparer les origines par des virgules, sans chemin.

- [x] Routes admin protégées par le rôle admin. Compte désactivé refusé à la connexion et lors du contrôle du jeton.
- [x] Origines explicites, en-têtes Authorization et Content-Type, aucune origine générique.
- [x] SlowAPI limite les tentatives de connexion à 10 par minute et par IP, succès compris. La suivante reçoit HTTP 429. Compteur en mémoire, prévu pour un seul processus sans proxy.
- [x] Clé JWT de 32 caractères minimum. Fichiers locaux et clés Firebase exclus de Git. Conserver les futurs identifiants Firebase hors du dépôt.
- [x] PostgreSQL sans port publié, rôle applicatif distinct du superutilisateur, API non-root sur la boucle locale.
- [x] Avis liés aux consultations terminées, nom patient abrégé, rayon et pagination des recherches plafonnés à 50 km et 50 résultats.
- [ ] Historique Git : un ancien fichier de configuration figure dans le commit `47580f6`. Les valeurs locales contrôlées ont changé. Vérifier la révocation dans tout autre environnement et coordonner avec l’équipe un éventuel nettoyage de l’historique.
- [x] Docker Desktop vérifié : démarrage à froid, Swagger HTTP 200 et deux services sains après recréation des conteneurs. Le même identifiant PostgreSQL confirme la réutilisation du cluster après `docker compose down` puis `docker compose up -d`.

Tests depuis `backend/` avec la base de test dédiée :
`python -m pytest tests/test_security.py tests/test_auth.py tests/test_account_disabled.py -q`.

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

Pour reproduire le jeu du sprint 2, utiliser une base vierge distincte du jeu du sprint 4.

```powershell
$env:SEED_DOCTOR_PASSWORD = [System.Net.NetworkCredential]::new('', (Read-Host 'Mot de passe médecins' -AsSecureString)).Password
python -m app.db.seed_doctors
```

Crée 50 médecins (emails `doctorN@smartmed-demo.com`), chacun avec des horaires du lundi au vendredi de 9 h à 17 h. Le script peut être relancé sans créer de doublons.

Les tests du Sprint 2 sont dans `backend/tests/test_doctors_api.py`.

### Aucune migration

Ce sprint n'a pas modifié la structure de la base : les tables `doctors` et `doctor_schedules` existaient déjà.

### IA

`predict_wait_time` (dossier `AI/waiting_time`) calcule le temps d'attente à partir de 5 variables. Sur les données simulées du sprint 2, la formule obtient une erreur absolue moyenne de 4,24 min contre 10,71 pour la référence simple et 4,72 pour la forêt aléatoire. Les comparaisons du sprint 4 portent sur d’autres données. Voir le [protocole IA](AI/README.md).

Pour reproduire les résultats depuis la racine, dans un environnement virtuel propre avec les dépendances IA, exécuter les commandes suivantes. L’entraînement écrit des modèles locaux. Utiliser une copie de travail distincte pour préserver les modèles de démonstration.

```powershell
python -m pip install -r AI/requirements.txt
python AI/waiting_time/train_model.py
python AI/waiting_time/predict.py
python AI/sentiment/train_sentiment.py
python AI/sentiment/analyze.py
```

### Rétrospective du sprint 2

- **Réussite** — Les tests de rôle empêchent un patient de modifier un profil médecin. Les filtres peuvent être combinés et réinitialisés.
- **À améliorer** — Une seule plage ne suffisait pas aux journées avec une pause. Le formulaire actuel accepte plusieurs plages et refuse les chevauchements.
- **Action pour le sprint 3** — Conserver le cas lundi 09 h–12 h et 14 h–17 h dans les scénarios de réservation pour vérifier que la pause ne produit aucun créneau.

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

### Tester les notifications avec Python local

Pour le push réel, renseigner `FIREBASE_CREDENTIALS` dans `backend/.env` avec le chemin absolu d’un JSON du compte de service, conservé hors du dépôt. Utiliser le même projet Firebase que le client Web et redémarrer l’API. La configuration Compose par défaut ne monte pas cette clé. Le pointage peut déclencher l’alerte de proximité et l’appel du médecin déclenche ensuite l’alerte de passage. Vérifier la cloche et le navigateur séparément. Un envoi accepté par FCM ne garantit pas l’affichage par Windows.

### Vérifications avant livraison

- Utiliser une base de test dédiée et jetable. Les tests recréent les tables. Ne jamais réutiliser la base de démonstration comme `TEST_DATABASE_URL`.
- Vérifier que les routes admin refusent un patient ou un médecin, que le compte désactivé reste bloqué et que les données privées sont absentes de la fiche médecin.
- Joindre les sorties de pytest et Flutter, les identifiants des commits testés et la vérification de Swagger. Avant de poser le tag commun, confirmer la rotation des secrets historiques dans chaque environnement concerné.

## Désactivation d’un médecin (US31)

Avant confirmation, l’administrateur voit le nombre de rendez-vous encore
réservés dont l’heure de début est future (heure de Tunis), au dernier
chargement de la liste. La désactivation bloque l’accès au compte et conserve
les rendez-vous. Le cabinet peut ainsi prévenir les patients et organiser
un report sans annulation automatique.
