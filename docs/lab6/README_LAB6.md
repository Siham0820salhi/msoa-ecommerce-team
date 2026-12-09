# LAB 6 : conteneurisation des microservices

Équipe : SALHI Siham, ESSADIKI Ibtissam, ABRABRI Zineb, EL MIR Hassnae

Page d'accueil du rendu : où trouver chaque élément et comment lancer la plateforme.
      
## Documents

| Fichier | Contenu |
|---|---|
| [LAB6_analysis.md](LAB6_analysis.md) | Réponses de l'équipe : partie I (Q1 à Q3), synthèse de la partie II, partie III (Q10 à Q13) |
| [catalog-inventory.md](catalog-inventory.md) | Q4 à Q9 pour Catalog et Inventory (Siham) |
| [orders.md](orders.md) | Q4 à Q9 pour Orders (Zineb) |
| [gateway.md](gateway.md) | Q4 à Q9 pour l'API Gateway (Zineb) |
| à compléter | Q4 à Q9 pour Auth et Analytics (Ibtissam) |
| à compléter | Q4 à Q9 pour Payments et Shipping (Hassnae) |
| `docker-compose.yml` (racine) | Déploiement complet, à partir des images publiées |

## Répartition du travail et images publiées

| Membre | Service | Port | Image Docker Hub | Dockerfile |
|---|---|---|---|---|
| Siham SALHI | Catalog | 8082 | `sihamsalhi/msoa-catalog:1.0` | `catalog/Dockerfile` |
| Siham SALHI | Inventory (REST et gRPC) | 8083 et 50051 | `sihamsalhi/msoa-inventory:1.0` | `inventory/Dockerfile` |
| Zineb ABRABRI | Orders | 8084 | `zinebabrabri/msoa-orders:1.0` | `orders/Dockerfile` |
| Zineb ABRABRI | API Gateway | 8080 | `zinebabrabri/msoa-gateway:1.0` | `gateway/Dockerfile` |
| Ibtissam ESSADIKI | Auth | 8081 | à compléter | à compléter |
| Ibtissam ESSADIKI | Analytics | 8087 | à compléter | à compléter |
| Hassnae EL MIR | Payments | 8085 | à compléter | à compléter |
| Hassnae EL MIR | Shipping | 8086 | à compléter | à compléter |

Siham a aussi préparé le fichier `docker-compose.yml`.

## Lancement

Aucun code source n'est nécessaire : Docker récupère les images sur Docker Hub.

```bash
docker compose config    # vérifie le fichier
docker compose up -d     # télécharge les images manquantes et lance tout
docker compose ps        # état des conteneurs
```

Point d'entrée de la plateforme : `http://localhost:8080` (API Gateway).

| Adresse | Usage |
|---|---|
| `http://localhost:8080` | Toutes les requêtes applicatives |
| `http://localhost:8080/registry/services` | Contenu du registre de services |
| `http://localhost:15672` | Administration de RabbitMQ (démonstration) |
| `http://localhost:8087` | Tableau de bord Analytics (démonstration) |

Arrêt : `docker compose down`. Les données restent dans les volumes. `docker compose down -v` les efface.

## Preuves de tests

Les captures sont dans `docs/tests/lab6/`. Chaque fichier commence par le prénom de la membre qui a fait le test.

| Préfixe | Contenu |
|---|---|
| `siham-*` | Conteneurs Catalog et Inventory (REST et gRPC), dépôts Docker Hub, `docker pull` de ses images et de celles de Zineb, registre de la gateway |
| `zineb-*` | Build et tests des conteneurs Orders et Gateway, publication sur Docker Hub, sortie complète dans `zineb-build-tests.txt` |
| `ibtissam-*` | à compléter |
| `hassnae-*` | à compléter |

## Limites connues

- Les images d'Auth, Analytics, Payments et Shipping ne sont pas encore publiées : leurs noms sont provisoires dans `docker-compose.yml`, qui ne peut donc pas encore démarrer en entier.
- Le déploiement complet (Q13c) reste à valider et à capturer sur la machine d'une membre.
- La gateway reçoit ses adresses deux fois : par son fichier `registry.docker.json` au démarrage, puis par `registry-init`. Les adresses sont identiques, donc sans effet.
- Le CORS de la gateway n'autorise que le frontend sur `localhost:5173`.
