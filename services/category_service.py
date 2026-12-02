"""Logique métier des catégories (tables : categories, books_by_category, books)."""
import uuid

from config.database import get_session


def list_categories():
    lignes = get_session().execute("SELECT * FROM categories")
    return sorted((l._asdict() for l in lignes), key=lambda c: c["name"].lower())


def get_category(category_id):
    ligne = get_session().execute("SELECT * FROM categories WHERE category_id=%s", (category_id,)).one()
    return ligne._asdict() if ligne else None


def count_books(category_id):
    """Nombre de livres d'une catégorie (lecture d'une seule partition)."""
    return get_session().execute(
        "SELECT COUNT(*) FROM books_by_category WHERE category_id=%s", (category_id,)).one()[0]


def _valider_nom(nom, ignorer_id=None):
    if not nom.strip():
        raise ValueError("Le nom de la catégorie est obligatoire.")
    for c in list_categories():
        if c["name"].lower() == nom.strip().lower() and c["category_id"] != ignorer_id:
            raise ValueError("Cette catégorie existe déjà.")


def add_category(name, description=""):
    _valider_nom(name)
    get_session().execute(
        "INSERT INTO categories (category_id, name, description) VALUES (%s, %s, %s)",
        (uuid.uuid4(), name.strip(), description.strip()))


def update_category(category_id, name, description=""):
    _valider_nom(name, ignorer_id=category_id)
    session = get_session()
    session.execute("UPDATE categories SET name=%s, description=%s WHERE category_id=%s",
                    (name.strip(), description.strip(), category_id))
    # Le nom est dupliqué dans books (dénormalisation) : on le met à jour aussi.
    for l in session.execute("SELECT book_id FROM books_by_category WHERE category_id=%s", (category_id,)):
        session.execute("UPDATE books SET category_name=%s WHERE book_id=%s", (name.strip(), l.book_id))


def delete_category(category_id):
    if count_books(category_id) > 0:
        raise ValueError("Suppression impossible : cette catégorie contient encore des livres.")
    get_session().execute("DELETE FROM categories WHERE category_id=%s", (category_id,))
