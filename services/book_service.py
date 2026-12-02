"""Logique métier des livres (tables : books et books_by_category)."""
import uuid

from cassandra.query import BatchStatement, ValueSequence

from config.database import get_session
from services import category_service


def list_books():
    lignes = get_session().execute("SELECT * FROM books")
    return sorted((l._asdict() for l in lignes), key=lambda b: b["title"].lower())


def get_book(book_id):
    ligne = get_session().execute("SELECT * FROM books WHERE book_id=%s", (book_id,)).one()
    return ligne._asdict() if ligne else None


def books_in_category(category_id):
    """Livres d'une catégorie : on lit books_by_category puis on récupère les fiches dans books."""
    session = get_session()
    ids = [l.book_id for l in session.execute(
        "SELECT book_id FROM books_by_category WHERE category_id=%s", (category_id,))]
    if not ids:
        return []
    lignes = session.execute("SELECT * FROM books WHERE book_id IN %s", (ValueSequence(ids),))
    return sorted((l._asdict() for l in lignes), key=lambda b: b["title"].lower())


def filter_books(livres, terme):
    """Recherche texte (titre, auteur, ISBN). Cassandra n'a pas de LIKE : on filtre en Python."""
    terme = terme.strip().lower()
    if not terme:
        return livres
    return [b for b in livres
            if terme in b["title"].lower() or terme in b["author"].lower()
            or terme in (b["isbn"] or "").lower()]


def _valider(titre, auteur, exemplaires):
    if not titre.strip() or not auteur.strip():
        raise ValueError("Le titre et l'auteur sont obligatoires.")
    if exemplaires < 1:
        raise ValueError("Il faut au moins un exemplaire.")


def add_book(title, author, isbn, category_id, year, copies, language=""):
    _valider(title, author, copies)

    categorie = category_service.get_category(category_id)
    if categorie is None:
        raise ValueError("Catégorie introuvable.")
    if isbn.strip() and any(b["isbn"] == isbn.strip() for b in list_books()):
        raise ValueError("Un livre avec cet ISBN existe déjà.")
    book_id = uuid.uuid4()
    batch = BatchStatement()
    batch.add(
        "INSERT INTO books (book_id, title, author, isbn, category_id, "
        "category_name, publication_year, language, total_copies, available_copies) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
        (
            book_id,
            title.strip(),
            author.strip(),
            isbn.strip(),
            category_id,
            categorie["name"],
            year,
            language,
            copies,
            copies
        )
    )
    batch.add(
        "INSERT INTO books_by_category (category_id, title, book_id, author) "
        "VALUES (%s,%s,%s,%s)",
        (category_id, title.strip(), book_id, author.strip())
    )

    get_session().execute(batch)

    return book_id


def update_book(book_id, title, author, isbn, category_id, year, total_copies,
                language="Non précisée"):
    _valider(title, author, total_copies)
    ancien = get_book(book_id)
    categorie = category_service.get_category(category_id)
    if ancien is None or categorie is None:
        raise ValueError("Livre ou catégorie introuvable.")
    empruntes = ancien["total_copies"] - ancien["available_copies"]
    if total_copies < empruntes:
        raise ValueError(f"Impossible : {empruntes} exemplaire(s) sont actuellement empruntés.")
    batch = BatchStatement()
    batch.add("DELETE FROM books_by_category WHERE category_id=%s AND title=%s AND book_id=%s",
              (ancien["category_id"], ancien["title"], book_id))
    batch.add("UPDATE books SET title=%s, author=%s, isbn=%s, category_id=%s, category_name=%s, "
              "publication_year=%s, total_copies=%s, available_copies=%s, language=%s "
              "WHERE book_id=%s",
              (title.strip(), author.strip(), isbn.strip(), category_id, categorie["name"],
               year, total_copies, total_copies - empruntes, language, book_id))
    batch.add("INSERT INTO books_by_category (category_id, title, book_id, author) VALUES (%s,%s,%s,%s)",
              (category_id, title.strip(), book_id, author.strip()))
    get_session().execute(batch)


def delete_book(book_id):
    livre = get_book(book_id)
    if livre is None:
        raise ValueError("Livre introuvable.")
    if livre["available_copies"] < livre["total_copies"]:
        raise ValueError("Suppression impossible : des exemplaires sont actuellement empruntés.")
    batch = BatchStatement()
    batch.add("DELETE FROM books_by_category WHERE category_id=%s AND title=%s AND book_id=%s",
              (livre["category_id"], livre["title"], book_id))
    batch.add("DELETE FROM books WHERE book_id=%s", (book_id,))
    get_session().execute(batch)
