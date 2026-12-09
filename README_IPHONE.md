# CryptoPilot AI — installation depuis un iPhone

## Le principe
Un iPhone ne peut pas héberger facilement le serveur Python de cette application. On va donc publier le prototype sur Streamlit Community Cloud : l'application tournera sur Internet et tu l'ouvriras dans Safari, comme un site web.

**Cette version reste une simulation :**
- données publiques de marché Kraken ;
- actualisation automatique toutes les 5 minutes lorsque l'application est ouverte ;
- aucun compte Kraken connecté ;
- aucune clé API à saisir ;
- aucun achat ni vente réel.

## Ce qu'il te faut
- un compte GitHub ;
- un compte Streamlit Community Cloud ;
- Safari sur ton iPhone.

Le code sera visible dans le dépôt GitHub si tu utilises un dépôt public. Ne mets jamais de mot de passe, clé API, document personnel ou donnée bancaire dans ce projet.

## Étape 1 — créer le dépôt GitHub
1. Dans Safari, ouvre https://github.com et crée un compte ou connecte-toi.
2. Appuie sur **New repository**.
3. Nomme-le `cryptopilot-ai`.
4. Pour cette première version, choisis **Public** (Streamlit Community Cloud gratuit s'appuie sur un dépôt public).
5. Valide **Create repository**.

## Étape 2 — ajouter les fichiers depuis l'iPhone
1. Ouvre le dépôt que tu viens de créer.
2. Choisis **Add file**, puis **Upload files**.
3. Depuis l'app Fichiers de l'iPhone, ouvre le ZIP CryptoPilot AI et décompresse-le.
4. Dans le dossier `cryptopilot_ai_v1`, sélectionne et téléverse les fichiers et dossiers du projet :
   - `app.py`
   - `requirements.txt`
   - le dossier `.streamlit` (avec `config.toml`)
5. Ajoute aussi `README.md` si tu le souhaites, puis valide **Commit changes**.

Important : `app.py` et `requirements.txt` doivent être à la racine du dépôt, pas dans un sous-dossier supplémentaire.

## Étape 3 — publier l'application
1. Dans Safari, ouvre https://share.streamlit.io
2. Connecte-toi avec GitHub et autorise la connexion.
3. Appuie sur **Create app**.
4. Sélectionne le dépôt `cryptopilot-ai`, la branche `main` et le fichier principal `app.py`.
5. Lance le déploiement. La première installation peut prendre quelques minutes.
6. Quand Streamlit affiche l'adresse de l'application, ouvre-la dans Safari.

## Étape 4 — l'ajouter à l'écran d'accueil
Dans Safari, sur la page CryptoPilot AI :
1. Appuie sur le bouton **Partager**.
2. Choisis **Sur l'écran d'accueil**.
3. Appuie sur **Ajouter**.

Tu auras alors une icône CryptoPilot AI sur ton iPhone.

## À savoir
- Le tableau de bord se met à jour toutes les 5 minutes pendant qu'il est ouvert. iOS peut suspendre l'actualisation lorsque Safari est en arrière-plan ou que l'iPhone est verrouillé.
- L'hébergement gratuit peut mettre l'application en veille après une période d'inactivité ; il suffit généralement de la rouvrir.
- Le portefeuille fictif de 100 € est un affichage de départ : cette V1 ne permet pas encore d'enregistrer des achats/ventes simulés. Cette fonction devra être ajoutée dans une prochaine version.
- Les signaux techniques ne prédisent pas l'avenir et ne garantissent aucun bénéfice. Teste d'abord sans argent réel.

## Dépannage rapide
- Si Streamlit ne trouve pas `app.py`, vérifie qu'il est à la racine du dépôt.
- Si une dépendance manque, vérifie que `requirements.txt` est bien présent à la racine.
- Si l'application ne démarre pas, ouvre les **Logs** dans Streamlit et copie le message d'erreur (sans information privée) pour demander de l'aide.
