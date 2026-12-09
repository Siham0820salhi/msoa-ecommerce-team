# LAB 6 : analyse

Équipe : SALHI Siham, ESSADIKI Ibtissam, ABRABRI Zineb, EL MIR Hassnae

## Q1. Une machine virtuelle par microservice résout-elle les difficultés de déploiement ?

En partie. Une VM contient le système d'exploitation, le runtime et les dépendances : on obtient un environnement reproductible, isolé, qui ne dépend plus de l'installation manuelle sur le serveur. Mais cette solution reste lourde, et les difficultés de ressources apparaissent dès que le nombre de services croît.

## Q2. Limites de l'approche

| Critère | Machine virtuelle |
|---|---|
| Ressources | Chaque VM embarque un système d'exploitation complet : plusieurs Go de disque et de mémoire par service, même pour un petit service Python. Avec 9 services et leurs instances, le matériel limité est vite saturé |
| Démarrage | Démarrer un système d'exploitation prend des dizaines de secondes à plusieurs minutes |
| Scalabilité | Ajouter une instance revient à lancer une VM entière, lentement et en consommant beaucoup. Le matériel limité plafonne le nombre d'instances |
| Maintenance | Chaque VM a un système à mettre à jour et à sécuriser |

## Q3. Approche alternative : les conteneurs

Un conteneur isole un processus (espace de noms, groupes de contrôle) mais **partage le noyau de la machine hôte**. Il embarque seulement l'application et ses dépendances, pas un système d'exploitation complet.

| Critère | VM | Conteneur |
|---|---|---|
| Isolation | Forte (matérielle) | Suffisante pour des services applicatifs, par processus |
| Portabilité | Image volumineuse | Image légère et identique partout où Docker tourne |
| Taille | Go | Dizaines à centaines de Mo (ici, `python:3.11-slim`) |
| Démarrage | Minutes | Secondes |
| Densité | Faible | Élevée : beaucoup d'instances sur le même matériel |

Choix : **Docker**, avec **Docker Compose** pour déployer l'ensemble. Il préserve l'isolation et la portabilité demandées, tout en réduisant fortement les ressources consommées. Limite à reconnaître : l'isolation est moins forte que celle d'une VM, car le noyau est partagé.