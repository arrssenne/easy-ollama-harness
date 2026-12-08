# Easy Ollama Harness

> **Statut :** Version bêta — en cours de développement actif.

Harnais web local simple, modulaire et sans build frontend pour piloter **Ollama** sur votre machine :
- Détection du matériel local (CPU, RAM système, GPU et VRAM disponible).
- Fiche d'information (« biographie ») détaillée de chaque modèle local via `/api/show` (Vision vs Texte seul, Tool calling, Thinking, architecture, quantification, contexte maximal supporté, indice heuristique *uncensored/abliterated*).
- Chat en streaming avec bouton **Stop** (annulation propre côté navigateur et serveur).
- Panneau **Settings** pour configurer l'URL Ollama, le dossier des projets (`workspace_root`), la température, le `keep_alive` et `num_ctx` (champ libre + raccourcis `8K`, `32K`, `128K`, `256K`).

> **Note sur les dossiers :** Ce projet vit localement dans `D:\Antigravity\Antigravity Easy Ollama Harness` (selon la convention locale) et correspond au futur dépôt GitHub `easy-ollama-harness`.

---

## Prérequis

- **Python 3.10+** (testé avec Python 3.13 sous Windows)
- **Ollama** installé et démarré localement (`http://127.0.0.1:11434` par défaut)

---

## Installation et lancement rapide (Windows)

```bash
git clone https://github.com/arrssenne/easy-ollama-harness.git
cd easy-ollama-harness
```

1. Double-cliquez sur `Install.bat` (crée `.venv` et installe les dépendances Python de `requirements.txt`).
2. Démarrez Ollama si ce n'est pas déjà fait (`ollama serve` ou application Ollama).
3. Double-cliquez sur `Lancer_Easy_Ollama_Harness.bat`.
4. L'interface s'ouvre sur `http://127.0.0.1:8769`.

---

## Installation manuelle (Windows / Linux / macOS)

```bash
python -m venv .venv
# Windows :
.venv\Scripts\activate
# Linux / macOS :
# source .venv/bin/activate

pip install -r requirements.txt
uvicorn backend.main:app --host 127.0.0.1 --port 8769
```

Puis ouvrez `http://127.0.0.1:8769` dans votre navigateur.

---

## Configuration (`config.json`)

Au premier démarrage, le backend crée automatiquement `config.json` (ignoré par Git) à partir des valeurs de `config.example.json` :

```json
{
  "ollama_base_url": "http://127.0.0.1:11434",
  "workspace_root": "./projects",
  "num_ctx": 8192,
  "temperature": 0.7,
  "keep_alive": "5m",
  "port": 8769
}
```

Les modifications faites depuis le panneau **Settings** sont enregistrées dans `config.json` de manière atomique.

---

## Tests

```bash
.venv\Scripts\python.exe -m pytest -v
```

---

## Suivi du projet

- **Date :** 2026-12-07
- **État actuel :** **v1.0.0 complète (Étapes 1 à 4)** — gestion `config.json`, détecteur matériel `hardware.py`, installation Ollama CLI + dossier modèles, bouton **Vider VRAM Ollama**, fiche biographie `/api/show`, chat streaming + Stop, gestionnaire de projets & chats `chats/*.json`, Vision par glisser-déposer + alerte non-Vision + pièces jointes texte + éditeur/propositions de fichiers avec diff et `.backups/`, et recherche Hugging Face GGUF assistée par conseiller IA matériel + Pull Ollama en streaming (`56 passed` sous `pytest`).
- **Prochaines étapes :** Évolutions futures à définir selon les besoins (voir `AGENTS.md`).
