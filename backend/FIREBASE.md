# B1 · Notifications Firebase facultatives

Les notifications internes et le badge restent disponibles sans compte Firebase.
Depuis backend, installer les dépendances avec `python -m pip install -r requirements.txt`.
Pour activer les envois, stocker le JSON du compte de service hors des deux
dépôts, puis renseigner le chemin absolu dans backend/.env et redémarrer l’API.

    FIREBASE_CREDENTIALS=C:/chemin/prive/smartmed-firebase-adminsdk.json

Ne jamais partager cette clé, la copier dans Flutter ou dans une image Docker.
Dans un conteneur, monter le fichier en lecture seule et fournir le chemin
interne par variable d’environnement. Sans cette variable, les envois restent désactivés.

Après validation de la transaction de file, la tâche de fond tente un envoi par
appareil. sent_push indique une acceptation par FCM sur au moins un appareil,
sans garantie de réception. Un jeton non enregistré est supprimé. Les autres
erreurs conservent le jeton. Les messages système restent génériques.
La livraison utilise les jetons FCM du contrat N01/N02. La migration vers les
identifiants d’installation FID nécessite une évolution coordonnée des deux clients.

Tests sur base de test dédiée uniquement, depuis backend :

    python -m pytest tests/test_firebase_push.py tests/test_notifications.py tests/test_queue_notifications.py tests/test_appointments.py -q
