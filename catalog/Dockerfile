# Q4 : image légère, même version de Python que le développement
FROM python:3.11-slim

# Q5c : dossier de travail
WORKDIR /app
ENV PYTHONUNBUFFERED=1 \
    DB_PATH=/data/catalog.db

# Q6 : dépendances AVANT le code, pour profiter du cache des couches
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Q5a : fichiers nécessaires au service
COPY main.py .
# Base de départ : copiée dans /data, puis recopiée dans le volume au premier lancement
COPY catalog.db /data/catalog.db

# Q7a : documentation du port (n'ouvre rien vers l'hôte, voir Q7c)
EXPOSE 8082

# Q7b : 0.0.0.0 obligatoire pour être joignable hors du conteneur
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8082"]