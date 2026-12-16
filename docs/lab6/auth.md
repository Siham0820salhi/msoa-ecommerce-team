# LAB 6 — Conteneurisation du microservice Auth (`:8081`)

- **Responsable :** ESSADIKI Ibtissam
- **Image Docker Hub :** `ibtissamessadiki/msoa-auth:1.0`
- **Port exposé :** `8081`

---

## Q4. Environnement d'exécution

- **a. Langage, runtime et dépendances :**
  - Langage : Python `3.11`
  - Dépendances externes (`auth/requirements.txt`) : `fastapi`, `uvicorn`, `bcrypt`, `PyJWT`.
- **b. Image de base choisie et justification :**
  - `python:3.11-slim` : offre un bon compromis entre **taille réduite** (~150 Mo contre > 900 Mo pour `python:3.11`) et **compatibilité** (basée sur Debian avec glibc, ce qui permet d'installer directement les wheels binaires de `bcrypt` sans avoir besoin de compiler des dépendances C comme sur Alpine/musl).
- **c. Instruction `FROM` :**
  ```dockerfile
  FROM python:3.11-slim
  ```

---

## Q5. Fichiers de l'application

- **a. Fichiers requis pour exécuter le microservice :**
  - `main.py`, `requirements.txt`, `auth.db` (base SQLite initiale avec l'utilisateur de démonstration), `schema.sql`, `seed.sql`.
- **b. Fichiers exclus et `.dockerignore` :**
  - Exclusions : `venv/`, `__pycache__/`, `*.pyc`, `*.pyo`, `.pytest_cache/`, `.git/`, `.env`, `*.log`.
  - Justification : `venv/` contient des dépendances spécifiques à la machine hôte (Windows) qui alourdiraient inutilement le contexte de build et provoqueraient des incompatibilités Linux dans le conteneur ; `__pycache__/` et `.git/` sont inutiles à l'exécution.
  - Fichier `auth/.dockerignore` créé avec ces exclusions.
- **c. Répertoire de travail dans le conteneur :**
  ```dockerfile
  WORKDIR /app
  ```

---

## Q6. Gestion des dépendances et cache

- **a. Commande d'installation :**
  ```dockerfile
  RUN pip install --no-cache-dir -r requirements.txt
  ```
- **b. Ordre d'installation et justification (Layer Caching) :**
  - Les dépendances doivent être installées **avant** la copie du reste du code source (`COPY requirements.txt .` -> `RUN pip install ...` -> `COPY ...`).
  - Justification : Docker met en cache chaque couche. Tant que `requirements.txt` ne change pas, la couche `RUN pip install` est réutilisée depuis le cache même si `main.py` est modifié, ce qui rend les reconstructions beaucoup plus rapides.
- **c. Instructions correspondantes :**
  ```dockerfile
  COPY requirements.txt .
  RUN pip install --no-cache-dir -r requirements.txt
  COPY main.py schema.sql seed.sql auth.db ./
  ```

---

## Q7. Exécution

- **a. Port déclaré :**
  ```dockerfile
  EXPOSE 8081
  ```
- **b. Commande de lancement :**
  ```dockerfile
  CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8081"]
  ```
  (`--host 0.0.0.0` est indispensable pour écouter sur toutes les interfaces réseau du conteneur et pas uniquement sur `127.0.0.1`).
- **c. `EXPOSE` suffit-il pour accéder au service depuis la machine hôte ?**
  - **Non.** `EXPOSE` sert uniquement de métadonnée/documentation pour indiquer le port écouté par le conteneur. Pour rendre le service accessible depuis l'hôte, il faut explicitement mapper le port au lancement avec `-p 8081:8081` (ou `ports:` dans Docker Compose).

---

## Q8. Optimisation de l'image

- **a. Phase de compilation requise ?**
  - Non, Python est un langage interprété ; le microservice ne nécessite pas de phase de compilation applicative.
- **b. Un build multi-étapes (multi-stage) réduirait-il la taille ?**
  - Le gain serait marginal ici, car `python:3.11-slim` ne contient déjà pas de chaîne de compilation lourde, et les paquets installés via `pip` (`fastapi`, `uvicorn`, `bcrypt`, `PyJWT`) sont tous nécessaires à l'exécution. L'utilisation de `python:3.11-slim`, de `--no-cache-dir` et de `.dockerignore` permet déjà d'obtenir une image légère et optimisée.

---

## Q9. Construction et validation

- **a. Construction de l'image :**
  ```bash
  docker build -t ibtissamessadiki/msoa-auth:1.0 ./auth
  ```
- **b. Lancement d'un conteneur (avec chemin DB configurable) :**
  ```bash
  docker run -d --name test-auth -p 8081:8081 -e AUTH_DB_PATH=/app/auth.db ibtissamessadiki/msoa-auth:1.0
  ```
- **c. Validation des endpoints REST :**
  - `GET http://localhost:8081/health` -> `{"service": "auth", "status": "UP"}`
  - `POST http://localhost:8081/api/auth/login` (`demo@msoa.shop` / `demo123`) -> `200 OK` avec profil `user` et `token` JWT.
  - Image publiée sur Docker Hub : `docker push ibtissamessadiki/msoa-auth:1.0`.