# Casino Royal Online

Jeu privé de simulation : aucun argent réel, dépôt, retrait ou prix. 1 à 8 appareils, Texas Hold'em à partir de 2 joueurs. Le serveur conserve les salons et les soldes en mémoire, les cartes et bombes cachées ne sont pas envoyées aux autres joueurs. Synchronisation par interrogation HTTP toutes les 850 ms. Le créateur lance les manches collectives et change de jeu ; chaque joueur contrôle ses propres actions. Mines se joue sur des grilles personnelles dans le même salon.

## Démarrer sur un ordinateur

Python 3.10+ est nécessaire. Décompresser le dossier, ouvrir un terminal dans celui-ci et exécuter `python3 server.py` (Windows : `py server.py`). Ouvrir http://localhost:8080 sur cet ordinateur.

Pour rejoindre sur le même Wi-Fi : ouvrir http://ADRESSE-IP-LOCALE:8080 sur chaque appareil. Autoriser le pare-feu si nécessaire. Créer un salon, partager le code. Le lien copié depuis localhost doit être remplacé par l'adresse IP locale pour les autres appareils.

## Jouer sur Internet avec un lien temporaire

Installer cloudflared depuis https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/ . Sur Mac avec Homebrew : `brew install cloudflared`.

1. Laisser `python3 server.py` ouvert dans un terminal.
2. Dans un deuxième terminal, exécuter `cloudflared tunnel --url http://localhost:8080`.
3. Ouvrir l'adresse HTTPS `trycloudflare.com` affichée. Créer un salon et partager le lien d'invitation. Les amis peuvent se connecter depuis d'autres réseaux.

Le lien temporaire cesse de fonctionner si l'ordinateur, le serveur ou le tunnel s'arrête. Ce service de test ne garantit pas une disponibilité permanente. Ne pas exposer d'autres services de l'ordinateur.

## Hébergement de démonstration sur Render

1. Créer un dépôt GitHub (privé si souhaité) et y importer les fichiers de ce dossier, à la racine.
2. Dans https://dashboard.render.com/ créer un Web Service, connecter le dépôt et sélectionner Python et Free (si disponible).
3. Build command : `python -m py_compile server.py`. Start command : `python server.py`. Le serveur utilise automatiquement le port `PORT` fourni par Render.
4. Ouvrir le lien onrender.com fourni, créer un salon, copier et partager le lien d'invitation.

Voir https://render.com/docs/your-first-deploy et https://render.com/docs/free . Le serveur de démonstration est mono-instance. Les salons sont perdus lors d'un redémarrage du serveur et expirent après 24 h sans requête ; les sièges ne sont pas automatiquement libérés en cas de déconnexion. La session de chaque joueur est conservée dans son onglet. Pas de compte, stockage permanent, modération ou protection avancée contre les abus. Ne pas utiliser comme service public d'argent réel.

## Règles retenues

- Blackjack : six jeux, S17, vérification du blackjack, paiement 3:2, assurance, double, quatre mains au maximum après séparation. Une carte par as séparé. Pas d'abandon. Redistribution du sabot sous 156 cartes restantes.
- Roulette : européenne, 37 cases, numéros pleins, chances simples, douzaines et colonnes. Pas de paris à cheval ni d'intersections.
- Mines : 25, 36, 64 ou 100 cases, 1 à N−1 bombes, coefficients calculés à 99 % de RTP théorique.
- Texas Hold'em : no-limit, 2 à 8 joueurs, blindes, pots secondaires, partage, évaluation des mains. Pas de prélèvement ni de tournoi.

Version de démonstration : design et animations simplifiés par rapport au prototype intégré dans ChatGPT. Aucun test réel sur plusieurs téléphones ou déploiement externe n'est inclus.
