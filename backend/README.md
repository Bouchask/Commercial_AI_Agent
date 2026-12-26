# Démarrage local, API et rôles

Exécuter les commandes depuis la racine du dépôt. Utiliser Python 3.12 et Node.js 22.12+ ou une version plus récente compatible avec Vite.

## Première installation sur macOS ou Linux

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements.txt
npm --prefix frontend ci
python -m backend.scripts.setup_local --email commercial@example.com --role SALES
```

La dernière commande crée [backend/.env](.env.example) à partir du modèle si le fichier manque, génère une clé JWT aléatoire, initialise les tables SQLite et le catalogue, puis demande un mot de passe de 12 à 256 caractères. Elle conserve les fichiers et comptes existants. Sans option, elle crée uniquement le fichier de configuration manquant. Pour un autre rôle, relancer avec une autre adresse et `--role ADMIN` ou `--role AGENT`. Le script de création de comptes est limité à SQLite en développement. Éviter l'ancien `init_db.py` qui crée un compte à mot de passe fixe.

## Démarrage

Terminal 1, API Flask sur la boucle locale uniquement

```bash
source .venv/bin/activate
python -m flask --app backend.run:app run --host 127.0.0.1 --port 5001 --no-reload
```

Terminal 2, interface React et vérification de la base

```bash
curl -fsS http://127.0.0.1:5001/health
npm --prefix frontend run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Ouvrir http://127.0.0.1:5173 et saisir les identifiants choisis. Arrêter chaque processus avec Ctrl+C. La base `local-dev.db` est relative au répertoire de lancement. Flask crée les tables manquantes. Le script historique `run.sh` tente aussi d’installer Ollama et de télécharger plusieurs modèles.

## Configuration

[Modèle backend](.env.example) · [Modèle frontend](../frontend/.env.example) · [Configuration Python](config/settings.py)

Les variables exportées par le processus ont priorité sur `backend/.env`. Redémarrer le backend après modification. Garder uniquement les clés du modèle dans ce fichier car Pydantic refuse les champs inconnus. Le port se passe sur la ligne de commande. Utiliser un secret JWT persistant et distinct par environnement. Pour PostgreSQL, renseigner `DATABASE_URL=postgresql://user:password@localhost:5432/commercial_ai` avec les vraies valeurs. Changer cette URL ne transfère pas les données SQLite.

Le frontend fonctionne sans fichier local. Vite transmet `/api` à `http://127.0.0.1:5001`. Pour une autre cible, définir `BACKEND_URL` dans `frontend/.env.local`. Pour une API séparée, adapter `VITE_API_URL`, `VITE_GOOGLE_CLIENT_ID` si nécessaire et `CORS_ORIGINS`. Les variables VITE sont publiques. Conserver tous les secrets côté backend.

### Services externes

La connexion par mot de passe et les routes métier fonctionnent sans clé externe. Le chat nécessite un fournisseur de modèles. Le [routeur](llm/router.py) sélectionne dans cet ordre les options disponibles.

1. **Groq** si `LLM_PROVIDER=groq` et `GROQ_API_KEY` est renseignée. Adapter `GROQ_MODEL` et `GROQ_FAST_MODEL` aux modèles disponibles sur le compte. Les valeurs du modèle de configuration reprennent celles du code.
2. **OpenRouter** si `OPENROUTER_API_KEY` est renseignée. Remplacer les six identifiants de modèles Ollama par ceux du fournisseur.
3. **Ollama** par défaut. Installer Ollama, lancer `ollama serve` si le service est arrêté, puis `ollama pull qwen3:8b` dans un autre terminal. Pour les entrées visuelles, ajouter `ollama pull qwen3-vl:8b`. Vérifier avec `ollama list`. Laisser les clés cloud vides pour rester en local.

| Fonction | Configuration |
|---|---|
| Connexion Google | Client OAuth Web, origine JavaScript correspondant exactement à l’interface, par exemple `http://127.0.0.1:5173`. Définir `GOOGLE_CLIENT_ID` et `GOOGLE_CLIENT_SECRET`. Le frontend utilise un code OAuth en fenêtre contextuelle. |
| Sheets, Calendar et Gmail | Activer Google Sheets API, Google Calendar API et Gmail API. Le code demande `openid email profile` et les autorisations Google `spreadsheets`, `calendar`, `gmail.send`. Le backend vérifie la présence des trois familles d’autorisations à la connexion. |
| E-mail sans Gmail OAuth | Renseigner `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME` et `SMTP_PASSWORD`. En l’absence de Gmail et d’identifiants SMTP, l’envoi est simulé. |
| PDF | Le service LaTeX essaie Docker avec TeX Live, puis `pdflatex`. Le modèle local désactive la compilation en ligne, qui transmettrait le document à un service tiers. Sur Vercel ce service est requis par le code actuel. |

## Routes HTTP

Base locale `http://127.0.0.1:5001`. Envoyer du JSON en POST. Les routes publiques sont `GET /health`, `GET /api/auth/google/config`, `POST /api/auth/google` avec `code`, `POST /api/login` avec `email` et `password`, et `GET /api/meet/<meet_id>`. La connexion par mot de passe renvoie un JWT valable 24 heures. Les routes suivantes demandent `Authorization: Bearer <token>`.

| Méthode et chemin | Données ou fonction |
|---|---|
| POST /api/chat | `{"prompt":"Liste mes clients"}`, puis ajouter `thread_id` avec l’identifiant retourné pour continuer |
| POST /api/process | `{"user_input":"Liste mes clients"}` |
| POST /api/approve | `execution_id`, `step_id` correspondant au champ `step` reçu, `approved` booléen et éventuellement `arguments` |
| GET /api/conversations | Conversations du compte |
| GET /api/conversations/<thread_id>/history | Historique du fil |
| GET /api/user/spreadsheet et /api/user/spreadsheet/data | Feuille Google et données |
| GET /api/documents/<filename> | Document |
| GET, POST /api/clients | Création avec `name`, facultativement `email`, `phone`, `address` |
| GET, POST /api/services | Création avec `code`, `name`, `unit_price` |
| GET, POST /api/quotes | Exemple de création `{"client_id":1,"items":[{"service_id":1,"quantity":2,"unit_price":500,"tax_rate":20}]}` |
| GET, POST /api/invoices | Création avec `quote_id` ou `invoice_number`, `client_id`, `items` |
| POST /api/quotes/<id>/send | Préparer l’envoi du devis |
| GET /api/agents | Liste des agents |
| GET, POST /api/assignments | Création avec `agent_id` et `client_id` |
| GET /api/toolcalls/pending | Appels en attente |
| POST /api/toolcalls/<id>/approve | Approuver un appel du dashboard |

Pour tester sans afficher de mot de passe ni de JWT, lancer ce bloc avec le backend actif depuis la racine.

```bash
.venv/bin/python - <<'PY'
from getpass import getpass
import requests
api = "http://127.0.0.1:5001/api"
login = requests.post(api+"/login", json={"email":"commercial@example.com","password":getpass()}, timeout=10)
login.raise_for_status()
headers = {"Authorization": "Bearer " + login.json()["token"]}
clients = requests.get(api+"/clients", headers=headers, timeout=10)
clients.raise_for_status()
print(clients.json())
PY
```

## Rôles appliqués

| Rôle | Accès observé dans le code |
|---|---|
| ADMIN | Écriture sur le dashboard et accès étendu aux clients, devis, factures et appels en attente. |
| SALES | Rôle attribué aux nouveaux comptes Google. Écriture sur le dashboard, avec filtrage des clients et documents commerciaux par propriétaire. |
| AGENT | Lecture des routes authentifiées selon leurs filtres et liste de ses propres affectations. Les POST métier du dashboard lui sont refusés. |

Les routes de chat, de traitement et d’approbation conversationnelle vérifient le JWT et la propriété du fil, sans restriction ADMIN/SALES. **AGENT ne constitue donc pas un rôle global de lecture seule.** Une affectation ne transfère pas la propriété d’un client. Voir [authentification](api/auth.py), [dashboard](api/dashboard.py) et [orchestration](agents/langgraph_orchestrator.py).

## Vérifications

```bash
.venv/bin/python -m pytest backend/tests -q
npm --prefix frontend run build
npm --prefix frontend run lint
```
