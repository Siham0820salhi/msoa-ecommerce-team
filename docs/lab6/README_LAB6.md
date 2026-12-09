# LAB 6 : images Docker publiées par membre

Chaque membre ajoute ses lignes dans le tableau ci-dessous.

| Membre | Service | Port | Image Docker Hub |
|---|---|---|---|
| Zineb ABRABRI | Orders | 8084 | `zinebabrabri/msoa-orders:1.0` |
| Zineb ABRABRI | API Gateway | 8080 | `zinebabrabri/msoa-gateway:1.0` |

## Zineb ABRABRI : Orders et API Gateway

- Réponses Q4 à Q9 : [orders.md](orders.md) et [gateway.md](gateway.md)
- Dockerfile et `.dockerignore` : dossiers `orders/` et `gateway/`
- Captures de test : `docs/tests/lab6/zineb-*.png`
- Récupérer les images :

```bash
docker pull zinebabrabri/msoa-orders:1.0
docker pull zinebabrabri/msoa-gateway:1.0
```
