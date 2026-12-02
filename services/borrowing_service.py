"""Logique métier des emprunts (tables : borrowings_by_member, borrowings_by_status, books)."""
import uuid
from datetime import datetime, timedelta

from cassandra.query import BatchStatement

from config.database import get_session
from services import book_service, member_service

STATUT_EN_COURS = "EN_COURS"
STATUT_RETOURNE = "RETOURNE"
DUREE_PRET_JOURS = 14

# nombre maximum d'emprunts 
MAX_EMPRUNTS = 3

# modification de la pénalité par jour de retard
PENALITE_PAR_JOUR = 0.5  # DT par jour de retard

# nouvelle fonction pour le retard
def calculer_retard(echeance, date_fin):
    """Retourne (jours de retard, pénalité en DT) entre l'échéance et date_fin."""
    if date_fin <= echeance:
        return 0, 0.0

    jours = max(1, (date_fin - echeance).days)

    return jours, jours * PENALITE_PAR_JOUR


def _maintenant():
    # Cassandra stocke les dates en UTC : on reste en UTC partout.
    return datetime.utcnow().replace(microsecond=0)


def _changer_stock(book_id, delta):
    """Ajoute delta (+1 / -1) aux exemplaires disponibles.

    On utilise une transaction légère (IF available_copies = ancienne valeur) :
    si deux personnes empruntent le dernier exemplaire en même temps,
    une seule modification est acceptée, l'autre échoue proprement.
    """
    session = get_session()
    for _ in range(5):
        livre = book_service.get_book(book_id)
        if livre is None:
            raise ValueError("Livre introuvable.")
        nouveau = livre["available_copies"] + delta
        if nouveau < 0:
            raise ValueError(f"« {livre['title']} » est indisponible : tous les exemplaires sont empruntés.")
        resultat = session.execute(
            "UPDATE books SET available_copies=%s WHERE book_id=%s IF available_copies=%s",
            (nouveau, book_id, livre["available_copies"]))
        if resultat.was_applied:
            return
    raise ValueError("Conflit d'accès au stock, veuillez réessayer.")


def list_by_status(statut):
    lignes = get_session().execute("SELECT * FROM borrowings_by_status WHERE status=%s", (statut,))
    return [l._asdict() for l in lignes]


def list_by_member(member_id):
    lignes = get_session().execute("SELECT * FROM borrowings_by_member WHERE member_id=%s", (member_id,))
    return [l._asdict() for l in lignes]



# modification de la fonction pour ajouter les infos de retard
def add_late_info(prets):
    """Ajoute 'jours_retard' et 'penalite' (calculés, pas stockés)."""
    maintenant = _maintenant()

    for p in prets:
        date_fin = p.get("return_date") or maintenant

        p["jours_retard"], p["penalite"] = calculer_retard(
            p["due_date"], date_fin
        )

    return prets


def libelle_statut(pret):
    if pret["status"] == STATUT_RETOURNE:
        return "Retourné"
    return "En retard" if pret.get("jours_retard", 0) > 0 else "En cours"


def borrow_book(member_id, book_id, days=DUREE_PRET_JOURS, borrow_date=None):
    """Enregistre un emprunt avec une limite de 3 livres par adhérent."""

    membre = member_service.get_member(member_id)
    livre = book_service.get_book(book_id)

    if membre is None or livre is None:
        raise ValueError("Adhérent ou livre introuvable.")

    if livre["available_copies"] <= 0:
        raise ValueError(
            f"« {livre['title']} » est indisponible : tous les exemplaires sont empruntés."
        )

    # Reécuperer les emprunts de l'adhérent une seule fois
    emprunts = list_by_member(member_id)

    # Conserver uniquement les emprunts en cours
    emprunts_en_cours = [
        p for p in emprunts
        if p["status"] == STATUT_EN_COURS
    ]
    # Vérifier si l'adhérent a déjà emprunté ce livre
    if any(p["book_id"] == book_id for p in emprunts_en_cours):
        raise ValueError("Cet adhérent a déjà emprunté ce livre.")

    #  limite maximale de 3 emprunt
    if len(emprunts_en_cours) >= MAX_EMPRUNTS:
        raise ValueError(
            f"Limite atteinte : un adhérent ne peut pas avoir plus de {MAX_EMPRUNTS} emprunts simultanés."
        )

    # Réserver un exemplaire
    _changer_stock(book_id, -1)
    date_emprunt = borrow_date or _maintenant()
    echeance = date_emprunt + timedelta(days=days)
    pret_id = uuid.uuid4()
    nom = f"{membre['first_name']} {membre['last_name']}"
    # BATCH : les deux tables d'emprunts restent cohérentes
    batch = BatchStatement()
    batch.add(
        "INSERT INTO borrowings_by_member (member_id, borrow_date, borrowing_id, member_name, "
        "book_id, book_title, status, due_date) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
        (member_id, date_emprunt, pret_id, nom, book_id,
         livre["title"], STATUT_EN_COURS, echeance)
    )
    batch.add(
        "INSERT INTO borrowings_by_status (status, borrow_date, borrowing_id, member_id, member_name, "
        "book_id, book_title, due_date) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
        (STATUT_EN_COURS, date_emprunt, pret_id, member_id, nom,
         book_id, livre["title"], echeance)
    )
    get_session().execute(batch)

    return {"member_id": member_id,"borrow_date": date_emprunt, "borrowing_id": pret_id
    }



def return_book(member_id, borrow_date, borrowing_id, return_date=None):
    """Enregistre le retour : l'emprunt passe de la partition EN_COURS à la partition RETOURNE."""
    session = get_session()
    p = session.execute(
        "SELECT * FROM borrowings_by_member WHERE member_id=%s AND borrow_date=%s AND borrowing_id=%s",
        (member_id, borrow_date, borrowing_id)).one()
    if p is None:
        raise ValueError("Emprunt introuvable.")
    if p.status == STATUT_RETOURNE:
        raise ValueError("Ce livre a déjà été retourné.")
    date_retour = return_date or _maintenant()

    batch = BatchStatement()
    batch.add("UPDATE borrowings_by_member SET status=%s, return_date=%s "
              "WHERE member_id=%s AND borrow_date=%s AND borrowing_id=%s",
              (STATUT_RETOURNE, date_retour, member_id, borrow_date, borrowing_id))
    # status fait partie de la clé : on supprime l'ancienne ligne et on en crée une nouvelle
    batch.add("DELETE FROM borrowings_by_status WHERE status=%s AND borrow_date=%s AND borrowing_id=%s",
              (STATUT_EN_COURS, borrow_date, borrowing_id))
    batch.add("INSERT INTO borrowings_by_status (status, borrow_date, borrowing_id, member_id, member_name, "
              "book_id, book_title, due_date, return_date) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
              (STATUT_RETOURNE, borrow_date, borrowing_id, member_id, p.member_name,
               p.book_id, p.book_title, p.due_date, date_retour))
               
    # BATCH : regroupe les écritures pour garder les deux tables cohérentes.
    session.execute(batch)
    _changer_stock(p.book_id, +1) # LWT : modifie le stock uniquement si sa valeur n'a pas changé.
    
    jours, penalite = calculer_retard(p.due_date, date_retour)
    return {"jours_retard": jours, "penalite": penalite}  # l'exemplaire redevient disponible
