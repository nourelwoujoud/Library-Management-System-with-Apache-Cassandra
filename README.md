# Application de gestion de bibliothèque

**Technologies :** Python · Streamlit · Apache Cassandra · Pandas · Plotly

Application de gestion de bibliothèque avec une interface entièrement en français et un cluster Cassandra de 3 nœuds, avec réplication des données sur les 3 nœuds.

## 1. Modélisation Cassandra

Le projet utilise le keyspace `bibliotheque`, contenant six tables : `categories`, `books`, `books_by_category`, `members`, `borrowings_by_member` et `borrowings_by_status`.

Cassandra ne supporte pas les JOIN. Les données sont donc dupliquées selon les besoins des requêtes. Les écritures multi-tables utilisent des BATCH et les transactions légères (LWT) permettent de sécuriser la gestion du stock.

## 2. Installation

**Prérequis :** Python 3.10 ou 3.11 et Docker Desktop.

Se placer dans le dossier du projet, puis démarrer le cluster Cassandra :

```bash
cd bibliotheque_app
docker rm -f cassandra          # seulement si l'ancien conteneur « cassandra » existe encore (il occupe le port 9042)
docker compose up -d
docker compose ps
docker exec cassandra1 nodetool status
```

Les nœuds démarrent l'un après l'autre : compter 3 à 5 minutes. Attendre que les trois conteneurs soient `healthy`, puis vérifier que les trois nœuds affichent l'état `UN`. Docker a besoin d'environ 2 Go de RAM ; un conteneur qui s'arrête avec le code 137 manque de mémoire.

Installer les dépendances :

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

## 3. Exécution

Charger les données de test, puis lancer l'application :

```bash
python seed_massif.py
streamlit run app.py
```

Par défaut, `seed_massif.py` crée 5000 livres, 2000 adhérents et 4000 emprunts. Les quantités se règlent avec des options :

```bash
python seed_massif.py --livres 10000 --adherents 3000 --emprunts 8000
```

Le script **ajoute** des données sans rien effacer : le relancer augmente le volume. Pour repartir de zéro, supprimer les données du cluster (voir plus bas).

L'application est accessible sur `http://localhost:8501`. Elle se connecte à `cassandra1` (`127.0.0.1:9042`), qui relaie chaque requête vers le nœud qui détient la donnée.

Pour arrêter le cluster :

```bash
docker compose down
```

Pour supprimer également les données :

```bash
docker compose down -v
```

## 4. Organisation du projet

- `docker-compose.yml` : configuration du cluster Cassandra.
- `app.py` : application principale.
- `config/` : connexion et configuration.
- `database/schema.cql` : création du schéma.
- `services/` : logique métier et requêtes CQL.
- `pages/` : interfaces Streamlit.
- `seed_massif.py` : génération de données de test en grand nombre.

Les pages communiquent avec Cassandra à travers les services, qui centralisent les requêtes CQL.

## 5. Cluster Cassandra : anneau, tokens et réplication

Le cluster est composé de trois nœuds : `cassandra1`, `cassandra2` et `cassandra3`, répartis dans le datacenter `dc1`.

Le nœud `cassandra1` est configuré comme **seed**. Il permet aux autres nœuds de découvrir le cluster grâce au protocole Gossip, qui échange régulièrement les informations sur leur état.

Cassandra utilise le partitionneur **Murmur3** pour transformer chaque clé de partition en un token numérique. Ces tokens sont organisés dans un anneau qui détermine la répartition des données entre les nœuds.

Chaque nœud possède 16 tokens (vnodes), soit 48 tokens au total. Chaque token est la **borne haute** d'un intervalle de l'anneau. Une ligne est stockée sur le nœud dont le token est le **premier supérieur ou égal** au token de sa clé, en tournant dans le sens de l'anneau (après le plus grand token, on revient au plus petit). Comme chaque nœud possède 16 petits intervalles répartis un peu partout, les données et la charge sont équilibrées entre les trois nœuds.

Dans notre application, les livres de la table `books` sont répartis approximativement de manière uniforme grâce à leur clé `book_id` de type UUID. En revanche, `books_by_category` regroupe les livres par catégorie et `borrowings_by_status` possède seulement deux partitions principales.

### Réplication sur N nœuds

Le keyspace `bibliotheque` utilise la stratégie `NetworkTopologyStrategy` avec `'dc1': 3` : le **facteur de réplication (RF)** est de 3. Chaque ligne existe en **3 copies (replicas)** :

1. le premier replica est le nœud qui possède le token de la clé (voir ci-dessus) ;
2. les replicas suivants sont les nœuds suivants sur l'anneau, en choisissant des nœuds de racks différents (`rack1`, `rack2`, `rack3`).

Avec 3 nœuds et RF = 3, **chaque nœud contient toutes les données**. Le RF ne peut pas dépasser le nombre de nœuds utiles : avec N nœuds, on choisit RF entre 1 et N (3 est la valeur usuelle).

**Cohérence.** À chaque lecture ou écriture, l'application demande le niveau `QUORUM` : la majorité des replicas, soit `RF / 2 + 1` (arrondi vers le bas), doit répondre. Avec RF = 3, c'est 2 nœuds sur 3. Comme 2 (lecture) + 2 (écriture) > 3, une lecture voit toujours la dernière écriture. Les transactions légères (LWT) du stock exigent aussi une majorité.

| RF | Quorum | Pannes de nœuds tolérées avec QUORUM |
|---|---|---|
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | **1** |
| 5 | 3 | 2 |

Le niveau se change avec la variable d'environnement `CASSANDRA_CONSISTENCY` (par exemple `ONE`, plus rapide mais moins sûr).

**Keyspace déjà créé avec RF = 1 ?** `CREATE KEYSPACE IF NOT EXISTS` ne modifie pas un keyspace existant. Deux solutions :

```bash
# Solution A : repartir de zéro (efface les données de test)
docker compose down -v
docker compose up -d

# Solution B : conserver les données
docker exec cassandra1 cqlsh -e "ALTER KEYSPACE bibliotheque WITH replication = {'class': 'NetworkTopologyStrategy', 'dc1': 3};"
docker exec cassandra1 nodetool repair bibliotheque
docker exec cassandra2 nodetool repair bibliotheque
docker exec cassandra3 nodetool repair bibliotheque
```

Si la table `books` existe déjà sans la colonne `language`, lancer aussi : `docker exec cassandra1 cqlsh -e "ALTER TABLE bibliotheque.books ADD language text;"`.

## 6. Vérification du cluster et de la réplication

Charger d'abord les données avec `python seed_massif.py` (les écritures sont maintenant faites en 3 copies : le script est un peu plus lent qu'avec un seul nœud).

**Vérifier l'état des nœuds :**

```bash
docker exec cassandra1 nodetool status bibliotheque
```

`UN` signifie que le nœud est actif et fonctionne normalement. La colonne `Owns (effective)` affiche environ **100 %** pour chaque nœud : chacun détient une copie complète des données.

**Vérifier la réplication du keyspace :**

```bash
docker exec cassandra1 cqlsh -e "SELECT keyspace_name, replication FROM system_schema.keyspaces WHERE keyspace_name = 'bibliotheque';"
```

Le résultat doit contenir `NetworkTopologyStrategy` et `'dc1': '3'`.

**Afficher les tokens :**

```bash
docker exec cassandra1 nodetool ring bibliotheque
```

Cette commande affiche une ligne par token (48 au total) avec le nœud propriétaire.

**Identifier les nœuds qui stockent un livre :**

```bash
docker exec cassandra1 cqlsh -e "SELECT book_id, title, token(book_id) FROM bibliotheque.books LIMIT 5;"
```

Puis :

```bash
docker exec cassandra1 nodetool getendpoints bibliotheque books <book_id>
```

Le résultat est maintenant **3 adresses IP** : les trois replicas du livre (à comparer avec la colonne `Address` de `nodetool status`). Le premier replica est celui dont le token, dans `nodetool ring`, est juste au-dessus de `token(book_id)`.

**Compter les livres stockés sur chaque nœud :**

Linux, macOS, Git Bash ou WSL :

```bash
for n in cassandra1 cassandra2 cassandra3; do
  echo "== $n"
  docker exec $n nodetool flush bibliotheque
  docker exec $n nodetool tablestats bibliotheque.books | grep "Number of partitions"
done
```

PowerShell :

```powershell
foreach ($n in "cassandra1","cassandra2","cassandra3") {
  "== $n"
  docker exec $n nodetool flush bibliotheque
  docker exec $n nodetool tablestats bibliotheque.books | Select-String "Number of partitions"
}
```

Avec la réplication, les trois nombres sont proches du **nombre total de livres** (ce sont des estimations), alors qu'avec RF = 1 chaque nœud n'en avait qu'environ un tiers.

**Tester une panne (RF = 3, QUORUM) :**

Ne pas arrêter `cassandra1` : l'application s'y connecte, c'est son point d'entrée. Arrêter `cassandra3` :

```bash
docker stop cassandra3
docker exec cassandra1 nodetool status bibliotheque
```

`cassandra3` passe à l'état `DN`, mais l'application **continue de fonctionner** (consultation, emprunts, retours) : 2 nœuds sur 3 suffisent pour le quorum. Les écritures faites pendant la panne sont gardées pour `cassandra3` et lui sont rejouées à son retour. Pour le redémarrer et resynchroniser :

```bash
docker start cassandra3
docker exec cassandra3 nodetool repair bibliotheque
```

Pour voir la limite du quorum, arrêter aussi `cassandra2` : il ne reste qu'un seul nœud sur 3, le quorum (2) n'est plus atteint et l'application affiche une erreur *Unavailable*. Redémarrer ensuite `cassandra2` et `cassandra3` (`docker start cassandra2 cassandra3`).

**Conclusion :** ce projet permet de pratiquer la modélisation NoSQL, le fonctionnement d'un cluster Cassandra, le Gossip, les tokens, les vnodes, la réplication et les niveaux de cohérence.