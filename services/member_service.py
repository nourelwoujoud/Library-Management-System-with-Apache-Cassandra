"""Logique métier des adhérents (table : members)."""
import uuid
from datetime import datetime

from config.database import get_session


def list_members():
    lignes = get_session().execute("SELECT * FROM members")
    return sorted((l._asdict() for l in lignes),
                  key=lambda m: (m["last_name"].lower(), m["first_name"].lower()))


def get_member(member_id):
    ligne = get_session().execute("SELECT * FROM members WHERE member_id=%s", (member_id,)).one()
    return ligne._asdict() if ligne else None


def filter_members(membres, terme):
    """Recherche texte (nom, prénom, e-mail) filtrée en Python."""
    terme = terme.strip().lower()
    if not terme:
        return membres
    return [m for m in membres
            if terme in m["first_name"].lower() or terme in m["last_name"].lower()
            or terme in m["email"].lower()]


def _valider(prenom, nom, email, ignorer_id=None):
    if not prenom.strip() or not nom.strip():
        raise ValueError("Le nom et le prénom sont obligatoires.")
    if "@" not in email or "." not in email:
        raise ValueError("Adresse e-mail invalide.")
    for m in list_members():
        if m["email"].lower() == email.strip().lower() and m["member_id"] != ignorer_id:
            raise ValueError("Un adhérent avec cet e-mail existe déjà.")


def add_member(first_name, last_name, email, phone=""):
    _valider(first_name, last_name, email)
    get_session().execute(
        "INSERT INTO members (member_id, first_name, last_name, email, phone, registered_at) "
        "VALUES (%s,%s,%s,%s,%s,%s)",
        (uuid.uuid4(), first_name.strip(), last_name.strip(), email.strip(), phone.strip(),
         datetime.utcnow()))


def update_member(member_id, first_name, last_name, email, phone=""):
    _valider(first_name, last_name, email, ignorer_id=member_id)
    # Les emprunts déjà enregistrés gardent l'ancien nom (copie figée à la date de l'emprunt).
    get_session().execute(
        "UPDATE members SET first_name=%s, last_name=%s, email=%s, phone=%s WHERE member_id=%s",
        (first_name.strip(), last_name.strip(), email.strip(), phone.strip(), member_id))


def delete_member(member_id):
    lignes = get_session().execute(
        "SELECT status FROM borrowings_by_member WHERE member_id=%s", (member_id,))
    if any(l.status == "EN_COURS" for l in lignes):
        raise ValueError("Suppression impossible : cet adhérent a des emprunts en cours.")
    get_session().execute("DELETE FROM members WHERE member_id=%s", (member_id,))
