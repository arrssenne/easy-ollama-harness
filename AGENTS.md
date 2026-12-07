# AGENTS.md — Easy Ollama Harness

Document de référence autonome destiné aux assistants IA collaborateurs (**Codex**, **Claude**, **Gemini**, **Kimi**, **Grok**) travaillant sur ce projet.

---

## 1. Objectif et contexte du projet

- **Nom du projet :** Easy Ollama Harness
- **Nom du dépôt GitHub cible :** `easy-ollama-harness`
- **Dossier local Antigravity :** `D:\Antigravity\Antigravity Easy Ollama Harness` (respecte la convention `Antigravity <nom du projet>` de `D:\Antigravity\GEMINI.md` ; peut être poussé tel quel vers un dépôt GitHub `easy-ollama-harness`).
- **But :** Harnais web local simple, transparent et modulaire pour piloter Ollama en local, inspecter le matériel (RAM/VRAM), consulter la fiche technique (« biographie ») des modèles, chatter en streaming avec interruption propre (`Stop`), gérer des projets sur fichiers, manipuler des images Vision / fichiers texte sécurisés, et rechercher des modèles GGUF sur Hugging Face.

---

## 2. Stack imposée (sans Node.js ni build frontend)

- **Backend :** Python 3.10+ + **FastAPI** + **Uvicorn** + **httpx** (client asynchrone unique pour l'API REST d'Ollama et Hugging Face) + **psutil** + **python-multipart**.
- **Frontend :** HTML5, CSS3 et JavaScript vanilla servis directement par FastAPI (`/`, `/static/*`). Aucun bundler, aucun framework JS, aucun `npm`.
- **Stockage :** Fichiers locaux uniquement (`config.json` et sous-dossiers dans `projects/`). **Aucune base de données SQL.**
- **Tests :** `pytest` + `fastapi.testclient.TestClient`.

---

## 3. Arborescence et rôle des fichiers

```text
Antigravity Easy Ollama Harness/   (dépôt Git: easy-ollama-harness)
├── AGENTS.md                      # Ce fichier : architecture, conventions, API et TODO
├── README.md                      # Installation, lancement et suivi du projet
├── requirements.txt               # Dépendances Python
├── config.example.json            # Modèle de configuration suivi par Git
├── config.json                    # Configuration locale (ignorée par Git, créée au démarrage)
├── .gitignore
├── Install.bat                    # Création .venv + installation pip sous Windows
├── Lancer_Easy_Ollama_Harness.bat # Lancement local sur http://127.0.0.1:8769
├── backend/
│   ├── __init__.py
│   ├── config.py                  # Lecture/validation/écriture atomique de config.json
│   ├── hardware.py                # Détection RAM (psutil) + GPU/VRAM (nvidia-smi / rocm-smi / Apple Silicon / fallback)
│   ├── ollama_client.py           # Client HTTPX vers Ollama (/api/version, /api/tags, /api/show, /api/chat stream) + parse_model_bio
│   ├── file_tools.py              # Validation noms de projets, résolution sécurisée de chemins, backups horodatés
│   ├── projects.py                # CRUD projets sous workspace_root (project.json, chats/, files/, .backups/)
│   ├── hf_client.py               # Client API publique Hugging Face (recherche GGUF + indice uncensored + commandes hf.co)
│   └── main.py                    # Application FastAPI, routes /api/* et service du frontend
├── frontend/
│   ├── index.html                 # Interface complète v1.0.0 (Chat, Projets, Fichiers & Vision, Hugging Face, Settings, À propos)
│   ├── style.css                  # Thème sombre violet/vert épuré
│   └── app.js                     # Streaming NDJSON + AbortController, Projets, Vision/fichiers, recherche HF & Pull Ollama
├── projects/
│   └── .gitkeep                   # Répertoire workspace_root par défaut
└── tests/
    ├── __init__.py
    ├── test_config.py
    ├── test_hardware.py
    ├── test_ollama_client.py
    ├── test_file_tools.py
    └── test_api.py
```

---

## 4. Conventions et règles de sécurité impératives

1. **Écoute locale stricte :** Toujours lier Uvicorn sur `127.0.0.1` (port par défaut `8769`), jamais `0.0.0.0` par défaut.
2. **Client Ollama unique via `httpx` :** Ne pas réintroduire le SDK Python `ollama` en parallèle de `httpx`. `httpx.AsyncClient` permet de couper immédiatement la connexion HTTP lors de la déconnexion du client (bouton **Stop**), d'accéder sans filtre à tous les champs récents de `/api/show` (`capabilities`, `model_info`), et d'interroger Hugging Face avec la même pile réseau.
3. **Noms de modèles avec `/` et `:` :** Des noms comme `hf.co/user/repo:Q4_K_M` cassent les path parameters. Toujours passer le nom du modèle en query parameter (`GET /api/models/info?name=...`) ou dans un corps JSON.
4. **Sécurité des fichiers (`backend/file_tools.py`) :**
   - Valider tout chemin relatif via `Path.resolve().is_relative_to(base_dir.resolve())` (jamais `startswith`).
   - Rejeter les noms réservés Windows (`CON`, `PRN`, `AUX`, `NUL`, `COM1`..`COM9`, `LPT1`..`LPT9`), les traversées `..`, et les séparateurs non autorisés dans les noms de projets.
   - Toute écriture/modification de fichier proposée par un LLM (Étape 3) doit passer par un aperçu et une **confirmation explicite de l'utilisateur** dans l'interface.
   - Avant tout écrasement d'un fichier existant, créer une copie horodatée dans `.backups/` (`<nom>.<YYYYMMDD-HHMMSS>.bak`) pour ne jamais écraser les sauvegardes précédentes.
5. **Images Vision :** Toujours retirer le préfixe `data:image/...;base64,` avant d'envoyer le base64 à `/api/chat` d'Ollama (`strip_data_url_prefix`).
6. **Détection « uncensored » / « abliterated » :** Traiter et présenter cette détection dans l'UI comme un **indice heuristique** basé sur le nom, le Modelfile et le system prompt, jamais comme une garantie absolue.
7. **Limites de contexte (`num_ctx`) :**
   - Raccourcis en puissances de 2 exactes : `8K = 8192`, `32K = 32768`, `128K = 131072`, `256K = 262144`.
   - Plage validée : `[512, 2097152]`. Si `num_ctx` dépasse `context_length` du modèle actif, avertir clairement l'utilisateur dans l'UI.
8. **Sous-processus Windows :** `nvidia-smi` doit être lancé sans fenêtre console (`CREATE_NO_WINDOW`) avec un timeout court (`3s`) et un fallback CPU-only gracieux.
9. **Frontend anti-XSS :** Toujours échapper les chaînes utilisateur/modèle avant insertion dans le DOM (aucun `innerHTML` brut sur du contenu non échappé).

---

## 5. Contrats d'API (`backend/main.py`)

### Endpoints implémentés (Étape 1)

| Méthode | Route | Description |
| --- | --- | --- |
| `GET` | `/` | Sert `frontend/index.html` |
| `GET` | `/static/*` | Sert `style.css`, `app.js` et assets statiques |
| `GET` | `/api/health` | Vérifie la connexion à Ollama (`GET /api/version`). Renvoie `{status, ollama_online, ollama_version, ollama_base_url, error}` |
| `GET` | `/api/hardware` | Détecte CPU, RAM (`psutil`) et GPU/VRAM (`nvidia-smi` / `rocm-smi` / Apple Silicon / fallback) |
| `GET` | `/api/settings` | Lit `config.json` (le crée depuis les valeurs par défaut si absent) et retourne aussi `workspace_root_resolved` |
| `PUT` | `/api/settings` | Met à jour partiellement ou totalement `config.json` avec validation (`422` si invalide) |
| `GET` | `/api/ollama/info` | Détecte la version CLI (`ollama --version`), le statut serveur et l'emplacement réel des modèles (`OLLAMA_MODELS`, Registre Windows ou dossier par défaut) |
| `GET` | `/api/models` | Liste les modèles locaux via Ollama `/api/tags` (`503` JSON clair si Ollama hors ligne) |
| `GET` | `/api/models/running` | Liste les modèles actuellement chargés en VRAM via Ollama `/api/ps` |
| `GET` | `/api/models/info?name=...` | Appelle Ollama `/api/show` et renvoie la fiche structurée (`parse_model_bio`) |
| `POST` | `/api/models/unload` | Décharge un modèle de la VRAM (`keep_alive: 0` sur `/api/chat` puis fallback `/api/generate`) |
| `POST` | `/api/models/unload-all` | Décharge tous les modèles actifs dans Ollama (ex. avant de basculer vers ComfyUI) |
| `POST` | `/api/chat` | Streaming NDJSON vers Ollama `/api/chat` avec injection de `project_name` (`system_prompt` du projet si absent), `num_ctx`, `temperature`, `keep_alive`, et annulation à la déconnexion |
| `GET` | `/api/projects` | Liste les projets du `workspace_root` actif |
| `POST` | `/api/projects` | Crée `<workspace_root>/<nom>/` (`project.json`, `chats/`, `files/`, `.backups/`) |
| `GET` | `/api/projects/{name}` | Retourne les métadonnées complètes d'un projet |
| `PUT` | `/api/projects/{name}` | Met à jour `description`, `system_prompt` et `default_model` dans `project.json` |
| `GET` | `/api/projects/{name}/chats` | Liste les résumés des conversations JSON dans `chats/` |
| `POST` | `/api/projects/{name}/chats` | Crée une nouvelle conversation JSON |
| `GET` | `/api/projects/{name}/chats/{chat_id}` | Charge une conversation sauvegardée complète |
| `PUT` | `/api/projects/{name}/chats/{chat_id}` | Sauvegarde les messages (titre auto depuis le 1er message `user`) |
| `DELETE` | `/api/projects/{name}/chats/{chat_id}` | Supprime une conversation sauvegardée |
| `GET` | `/api/projects/{name}/files` | Liste les fichiers dans `files/` et sauvegardes dans `.backups/` |
| `POST` | `/api/projects/{name}/files/read` | Lit un fichier texte UTF-8 dans `files/` (validation `is_relative_to`) |
| `POST` | `/api/projects/{name}/files/preview-write` | Calcule aperçu + diff unifié sans modifier le disque |
| `POST` | `/api/projects/{name}/files/commit-write` | Sauvegarde l'existant dans `.backups/` puis écrit atomiquement dans `files/` |
| `GET` | `/api/hf/search` | Recherche sur Hugging Face (`https://huggingface.co/api/models`, filtres `gguf_only`, `uncensored_only`, `sort`, `limit`) |
| `POST` | `/api/hf/assistant` | Mini-chat conseiller relié à un modèle Ollama local avec contexte matériel RAM/VRAM et résultats HF |
| `POST` | `/api/models/pull` | Téléchargement Ollama (`/api/pull`) en streaming NDJSON |

Format des événements NDJSON émis par `POST /api/chat` :
- `{"type": "token", "content": "...", "thinking": "..."}`
- `{"type": "done", "eval_count": 42, "prompt_eval_count": 15, "total_duration_ms": 812.5, "tokens_per_sec": 51.7}`
- `{"type": "error", "detail": "..."}`

---

## 6. Roadmap & TODO

- [x] **Étape 1 — Fondations, Settings, Matériel, Fiche Modèle & Chat Streaming :**
  - [x] Structure du projet, `AGENTS.md`, `README.md`, `requirements.txt`, `config.example.json`, `.gitignore`, `.bat`
  - [x] `backend/config.py` (validation + écriture atomique)
  - [x] `backend/hardware.py` (RAM + GPU multi-plateforme avec fallback)
  - [x] `backend/ollama_client.py` (streaming annulable + `parse_model_bio` + strip data URL)
  - [x] `backend/file_tools.py` (primitives sécurité chemins + backups horodatés)
  - [x] `backend/main.py` + `frontend/` (sélection modèle, biographie, chat streaming + Stop, modale Settings + matériel)
  - [x] Suite de tests `pytest`
- [x] **Étape 2 — Gestionnaire de Projets & Persistance des Conversations :**
  - [x] CRUD projets sous `<workspace_root>/<projet>/` (`project.json`, `chats/`, `files/`, `.backups/`)
  - [x] `system_prompt` par projet + sauvegarde/chargement/suppression JSON des discussions (`backend/projects.py` + `tests/test_projects.py`)
  - [x] Activation de l'onglet Projets et sauvegarde auto des chats dans le frontend
- [x] **Étape 3 — Vision, Pièces jointes texte & Édition sécurisée avec Backup :**
  - [x] Glisser-déposer d'images (encodage base64) + alerte si modèle non-Vision
  - [x] Attachement de fichiers texte/code (`.txt`, `.md`, `.py`, `.json`, `.csv`, etc.)
  - [x] Proposition d'écriture/modification de fichier dans `files/` avec diff/aperçu, confirmation explicite et backup horodaté dans `.backups/` (`backend/file_tools.py` + onglet `Fichiers & Vision`)
- [x] **Étape 4 — Recherche Hugging Face assistée par LLM & Téléchargement Ollama :**
  - [x] Implémenter `backend/hf_client.py` (`https://huggingface.co/api/models` filtré GGUF)
  - [x] Mini-chat conseiller matériel/modèles dans l'onglet Hugging Face (`POST /api/hf/assistant`)
  - [x] Affichage `ollama run hf.co/...` et bouton `Pull` en streaming via `POST /api/models/pull`
