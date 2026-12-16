# LAB 6 — Conteneurisation du microservice Analytics (`:8087`)

- **Responsable :** ESSADIKI Ibtissam
- **Image Docker Hub :** `ibtissamessadiki/msoa-analytics:1.0`
- **Port exposé :** `8087`
- **Variables d'environnement configurables :**
  - `KAFKA_BOOTSTRAP_SERVERS` (défaut : `localhost:9092`, en Docker Compose : `kafka:29092`)
  - `ANALYTICS_DB_PATH` / `DB_PATH` (défaut : `/app/data/analytics.db`)
  - `KAFKA_TOPIC` (défaut : `ecommerce.events`), `KAFKA_GROUP_ID` (défaut : `analytics`)

---

## Q4. Environnement d'exécution

- **a. Langage, runtime et dépendances :**
  - Langage : Python `3.11`
  - Dépendances externes (`analytics/requirements.txt`) : `fastapi`, `uvicorn`, `confluent-kafka`.
- **b. Image de base choisie et justification :**
  - `python:3.11-slim` : légère (~150 Mo) et compatible Debian/glibc, permettant d'installer directement les wheels binaires de `confluent-kafka` (qui embarque la bibliothèque native `librdkafka`) sans erreurs de compilation.
- **c. Instruction `FROM` :**
  ```dockerfile
  FROM python:3.11-slim
  ```

---

## Q5. Fichiers de l'application

- **a. Fichiers requis pour exécuter le microservice :**
  - `main.py` et `requirements.txt`. La base SQLite `analytics.db` est initialisée automatiquement au démarrage dans `ANALYTICS_DB_PATH`.
- **b. Fichiers exclus et `.dockerignore` :**
  - Exclusions : `venv/`, `__pycache__/`, `*.pyc`, `*.pyo`, `*.db`, `docker-compose.yml`, `test_producer.py`, `.pytest_cache/`, `.git/`, `.env`, `*.log`.
  - Justification : éviter d'embarquer un environnement virtuel local, des bases de données locales de test (`*.db`), ou des scripts de développement dans l'image de production.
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
  - Les dépendances sont copiées et installées avant `main.py`. Ainsi, lors des mises à jour de la logique métier dans `main.py`, Docker réutilise la couche en cache contenant `fastapi`, `uvicorn` et `confluent-kafka` sans re-télécharger les paquets.
- **c. Instructions correspondantes :**
  ```dockerfile
  COPY requirements.txt .
  RUN pip install --no-cache-dir -r requirements.txt
  COPY main.py .
  ```

---

## Q7. Exécution

- **a. Port déclaré :**
  ```dockerfile
  EXPOSE 8087
  ```
- **b. Commande de lancement :**
  ```dockerfile
  CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8087"]
  ```
- **c. `EXPOSE` suffit-il pour accéder au service depuis la machine hôte ?**
  - **Non.** `EXPOSE` ne publie pas le port vers l'hôte ; il faut mapper le port avec `-p 8087:8087` (ou `ports:` dans `compose.yaml`).

---

## Q8. Optimisation de l'image

- **a. Phase de compilation requise ?**
  - Non, le code applicatif Python est interprété et `confluent-kafka` fournit des wheels précompilés pour `linux/amd64` / `linux/arm64` sur Debian slim.
- **b. Un build multi-étapes réduirait-il la taille ?**
  - Non de manière significative : aucun compilateur n'est installé durant le build et l'ensemble des bibliothèques Python + `librdkafka` est requis à l'exécution. L'optimisation repose sur `python:3.11-slim`, `--no-cache-dir` et `.dockerignore`.

---

## Q9. Construction et validation

- **a. Construction de l'image :**
  ```bash
  docker build -t ibtissamessadiki/msoa-analytics:1.0 ./analytics
  ```
- **b. Lancement d'un conteneur autonome (avec configuration externe) :**
  ```bash
  docker run -d --name test-analytics -p 8087:8087 \
    -e KAFKA_BOOTSTRAP_SERVERS=kafka:29092 \
    -e ANALYTICS_DB_PATH=/app/data/analytics.db \
    ibtissamessadiki/msoa-analytics:1.0
  ```
- **c. Validation des endpoints REST et résilience Kafka :**
  - Logs au démarrage sans Kafka : `[analytics] Kafka not ready (...), retrying in 3s...` (le conteneur reste actif et retente automatiquement la connexion sans crasher).
  - `GET http://localhost:8087/health` -> `{"service": "analytics", "status": "UP"}`
  - `GET http://localhost:8087/api/analytics/summary` -> `{"totalOrders": 0, "cancelledOrders": 0, "totalRevenue": 0.0, ...}`
  - Image publiée sur Docker Hub : `docker push ibtissamessadiki/msoa-analytics:1.0`.