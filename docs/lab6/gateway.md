# LAB 6 : image Docker de l'API Gateway

Zineb ABRABRI. API Gateway, port 8080.

## Fichiers

| Fichier | Rôle |
|---|---|
| `gateway/Dockerfile` | Construction de l'image |
| `gateway/.dockerignore` | Exclut `.env`, `*.db`, `__pycache__`, les scripts `register_all` du contexte de build |
| `gateway/registry.docker.json` | Les 6 services avec leurs noms Compose |
| `gateway/registry.py` | Lecture de ce fichier au démarrage (nouveau) |
| `gateway/requirements.txt` | Versions fixées, pour une image reproductible |

## Choix pour le registre : un fichier de configuration lu au lancement

Le registre est en mémoire : il est vide après chaque démarrage de la gateway. Deux solutions étaient possibles.

| Solution | Avantage | Inconvénient |
|---|---|---|
| Un service Compose qui envoie les `POST /registry/register` | Aucun changement dans la gateway | Un conteneur de plus, un ordre de démarrage à gérer, et rien ne se réenregistre si la gateway redémarre seule |
| **Un fichier lu au lancement (retenu)** | Le registre est rempli à chaque démarrage, y compris après un redémarrage de la gateway seule | Quelques lignes ajoutées dans `registry.py` |

Fonctionnement :

- Si la variable `REGISTRY_FILE` désigne un fichier JSON, `registry.py` charge son contenu dans le registre à l'import, donc à chaque démarrage.
- L'image définit `REGISTRY_FILE=/app/registry.docker.json`.
- Sans cette variable (lancement local du LAB 5), le registre démarre vide comme avant. `register_all.py` et les tests du LAB 5 ne changent pas.
- `POST /registry/register` fonctionne toujours : une adresse peut être remplacée à chaud.
- Pour d'autres adresses sans reconstruire l'image : monter un autre fichier sur `/app/registry.docker.json`.

Contenu de `registry.docker.json` :

| Nom logique | Adresse |
|---|---|
| `auth-service` | `http://auth:8081` |
| `catalog-service` | `http://catalog:8082` |
| `inventory-service` | `http://inventory:8083` |
| `orders-service` | `http://orders:8084` |
| `payments-service` | `http://payments:8085` |
| `shipping-service` | `http://shipping:8086` |

Les hôtes doivent être les noms des services dans `docker-compose.yml`.

## Construire et tester l'image seule

```bash
cd gateway
docker build -t zinebabrabri/msoa-gateway:1.0 .

docker run --rm -d --name gateway-test -p 8080:8080 zinebabrabri/msoa-gateway:1.0
curl http://localhost:8080/health              # {"service":"gateway","status":"UP"}
curl http://localhost:8080/registry/services   # les 6 services, sans aucun POST
curl http://localhost:8080/products            # 503 Service unavailable : Catalog n'est pas lancé, c'est attendu
docker exec gateway-test sh -c "ls -a /app; find /app -name '*.db' -o -name '.env' -o -name __pycache__"
docker stop gateway-test
```

## Publier

Image publiée le 9 décembre 2026 : `zinebabrabri/msoa-gateway:1.0`.

```bash
docker login
docker push zinebabrabri/msoa-gateway:1.0
```

## Point d'attention

Le CORS de la gateway n'autorise que `http://localhost:5173` et `http://127.0.0.1:5173`. Si le frontend est servi sur un autre port dans Compose, il faudra l'ajouter dans `gateway/main.py`.

## Réponses aux questions Q4 à Q9 (API Gateway)

### Q4. Environnement d'exécution

**a. Langage, version et dépendances.**
La gateway est écrite en Python et tourne avec Python 3.13. Elle a trois dépendances, dans `gateway/requirements.txt` :

| Dépendance | Rôle dans la gateway |
|---|---|
| `fastapi` | Routes `/health`, `/registry/*` et route générique de redirection |
| `uvicorn` | Serveur web |
| `httpx` | Transfert des requêtes vers les microservices |

Elle n'a ni base de données ni messagerie. Elle dépend seulement des six microservices vers lesquels elle redirige.

**b. Image de base.**
`python:3.13-slim`, pour les mêmes raisons que pour Orders : même version de Python qu'en développement, dépendances disponibles précompilées, et une taille d'environ 120 à 150 Mo au lieu d'environ 1 Go pour l'image complète. Utiliser la même base pour Orders et la gateway permet aussi à Docker de partager ces couches entre les deux images.

**c. Instruction.**

```dockerfile
FROM python:3.13-slim
```

### Q5. Fichiers de l'application

**a. Fichiers nécessaires à l'exécution.**
- `requirements.txt` ;
- `main.py` : les règles de routage et le proxy ;
- `registry.py` : le registre de services ;
- `registry.docker.json` : les adresses des six services dans le réseau Docker.

**b. Fichiers exclus du contexte de build.**

| Exclu | Pourquoi |
|---|---|
| `.env`, `.env.*` | Configuration locale et secrets éventuels |
| `*.db` | Aucune base ne doit entrer dans une image |
| `__pycache__/`, `*.pyc` | Fichiers générés sur la machine de développement |
| `venv/` | Environnement virtuel local, lourd et propre à la machine |
| `register_all.py`, `register_all.ps1` | Scripts d'enregistrement du LAB 5, lancés depuis la machine hôte. Ils contiennent des adresses `localhost` et ne servent pas dans le conteneur. |
| `README.md`, `.git`, `Dockerfile`, `.dockerignore` | Inutiles à l'exécution |

Le fichier est `gateway/.dockerignore`.

**c. Répertoire de travail.**

```dockerfile
WORKDIR /app
```

### Q6. Dépendances et cache

**a. Commande d'installation.**

```bash
pip install -r requirements.txt
```

**b. Avant ou après la copie du code ?**
Avant. Docker réutilise une couche tant que les fichiers qu'elle copie n'ont pas changé, et reconstruit toutes les couches suivantes dès qu'une couche change. En copiant d'abord `requirements.txt` seul, l'installation reste en cache quand on modifie `main.py` ou `registry.py`.

Les versions sont fixées dans `requirements.txt` (`fastapi==0.115.5`, etc.). Sans cela, deux builds faits à des dates différentes pourraient installer des versions différentes et donner deux images qui ne se comportent pas de la même façon.

**c. Instructions.**

```dockerfile
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY main.py registry.py registry.docker.json ./
```

### Q7. Exécution

**a. Port.**
La gateway écoute sur le port 8080.

```dockerfile
EXPOSE 8080
```

**b. Commande de lancement.**

```dockerfile
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
```

**c. `EXPOSE` suffit-il pour accéder au service depuis la machine hôte ?**
Non. `EXPOSE` documente le port, il ne le publie pas. Il faut `-p 8080:8080` au lancement, ou `ports:` dans Compose.

La gateway est le point d'entrée unique de la plateforme : c'est le service qui doit être publié vers l'extérieur. Les autres microservices peuvent rester joignables seulement à l'intérieur du réseau Docker.

### Q8. Optimisation de l'image

**a. Phase de compilation ?**
Non. Le code Python est interprété et les trois dépendances s'installent sans compilation.

**b. Un build multi-étapes réduirait-il la taille ?**
Non. Il n'y a aucun outil de build à écarter de l'image finale. Une deuxième étape contiendrait exactement le même Python et les mêmes paquets. On garde un Dockerfile à une seule étape. La taille est réduite par l'image `slim`, par `PIP_NO_CACHE_DIR=1` et par le `.dockerignore`.

### Q9. Construction et validation

**a. Construire l'image.**

```bash
cd gateway
docker build -t zinebabrabri/msoa-gateway:1.0 .
```

**b. Lancer un conteneur.**

```bash
docker run -d --name gateway -p 8080:8080 zinebabrabri/msoa-gateway:1.0
```

**c. Tests des endpoints.**

| Test | Commande | Résultat attendu |
|---|---|---|
| Santé | `curl http://localhost:8080/health` | 200, `{"service":"gateway","status":"UP"}` |
| Registre rempli au démarrage | `curl http://localhost:8080/registry/services` | 200, les 6 services avec leurs noms Compose, sans aucun `POST` |
| Enregistrement à chaud | `POST /registry/register` avec un nom et une adresse | 200, l'adresse est remplacée |
| Enregistrement invalide | `POST /registry/register` avec un corps vide | 400 |
| Route inconnue | `curl http://localhost:8080/inconnu` | 404, `No route for /inconnu` |
| Service arrêté | `curl http://localhost:8080/products` avec la gateway seule | 503, `Service unavailable: catalog-service` |
| Image propre | `docker exec gateway sh -c "find /app -name '*.db' -o -name '.env' -o -name __pycache__"` | aucune ligne |
| Redémarrage | `docker restart gateway`, puis relire le registre | les 6 services sont toujours là |

Le test « service arrêté » est normal quand la gateway tourne seule : le routage complet se vérifie dans Compose, avec les six microservices.

Ces tests ont été exécutés le 9 décembre 2026 sur l'image construite (234 Mo). Les tests de santé, de registre, de route inconnue, de service arrêté, d'image propre et de redémarrage donnent le résultat attendu, et le conteneur est déclaré `healthy`. La sortie complète est dans `docs/tests/lab6/zineb-build-tests.txt`. Les deux tests d'enregistrement par `POST` ont été vérifiés hors conteneur seulement.

### Captures (Zineb ABRABRI)

Chaque capture porte mon nom dans le nom du fichier, dans le titre de la fenêtre et dans la dernière ligne affichée.

| Question | Capture |
|---|---|
| Q9a : build de l'image | ![Build de l'image Gateway](../tests/lab6/zineb-gateway-build.png) |
| Q9b et Q9c : conteneur et tests des endpoints | ![Conteneur Gateway et tests](../tests/lab6/zineb-gateway-container-tests.png) |
| Q10a : publication sur Docker Hub | ![Publication sur Docker Hub](../tests/lab6/zineb-dockerhub-push.png) |
