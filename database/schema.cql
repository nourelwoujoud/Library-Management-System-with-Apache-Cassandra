-- Schéma Cassandra de l'application Bibliothèque.
-- Exécuté automatiquement au premier lancement (voir config/database.py).
-- Règle d'or : une table par requête de l'application, pas de JOIN.

-- Réplication : chaque ligne existe en 3 copies (une par nœud du cluster).
-- 'dc1' est le nom du datacenter défini dans docker-compose.yml (CASSANDRA_DC).
CREATE KEYSPACE IF NOT EXISTS bibliotheque
  WITH replication = {'class': 'NetworkTopologyStrategy', 'dc1': 3};

-- Requête : afficher / modifier une catégorie
CREATE TABLE IF NOT EXISTS bibliotheque.categories (
  category_id uuid PRIMARY KEY,
  name text,
  description text
);

-- Requête : lister, rechercher, consulter un livre par son id
CREATE TABLE IF NOT EXISTS bibliotheque.books (
  book_id uuid PRIMARY KEY,
  title text,
  author text,
  isbn text,
  category_id uuid,
  category_name text,
  publication_year int,
  language text,
  total_copies int,
  available_copies int
);

-- Requête : lister les livres d'une catégorie (partition = catégorie, tri par titre)
CREATE TABLE IF NOT EXISTS bibliotheque.books_by_category (
  category_id uuid,
  title text,
  book_id uuid,
  author text,
  PRIMARY KEY ((category_id), title, book_id)
) WITH CLUSTERING ORDER BY (title ASC, book_id ASC);

-- Requête : lister / rechercher / consulter un adhérent
CREATE TABLE IF NOT EXISTS bibliotheque.members (
  member_id uuid PRIMARY KEY,
  first_name text,
  last_name text,
  email text,
  phone text,
  registered_at timestamp
);

-- Requête : historique d'un adhérent (partition = adhérent, emprunts du plus récent au plus ancien)
CREATE TABLE IF NOT EXISTS bibliotheque.borrowings_by_member (
  member_id uuid,
  borrow_date timestamp,
  borrowing_id uuid,
  member_name text,
  book_id uuid,
  book_title text,
  status text,
  due_date timestamp,
  return_date timestamp,
  PRIMARY KEY ((member_id), borrow_date, borrowing_id)
) WITH CLUSTERING ORDER BY (borrow_date DESC, borrowing_id ASC); 

-- Requête : emprunts par statut EN_COURS ou RETOURNE (partition = statut)
CREATE TABLE IF NOT EXISTS bibliotheque.borrowings_by_status (
  status text,
  borrow_date timestamp,
  borrowing_id uuid,
  member_id uuid,
  member_name text,
  book_id uuid,
  book_title text,
  due_date timestamp,
  return_date timestamp,
  PRIMARY KEY ((status), borrow_date, borrowing_id)
) WITH CLUSTERING ORDER BY (borrow_date DESC, borrowing_id ASC);
