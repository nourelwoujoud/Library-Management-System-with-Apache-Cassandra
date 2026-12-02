"""Module 6 : historique des emprunts (filtres : adhérent, statut, période)."""
import streamlit as st

from config.ui import setup, tableau
from services import borrowing_service as srv, member_service

setup("Historique des emprunts", "🕘")

membres = member_service.list_members()
par_nom = {f"{m['last_name']} {m['first_name']}": m for m in membres}

c1, c2, c3 = st.columns(3)
choix_membre = c1.selectbox("Adhérent", ["Tous"] + list(par_nom))
choix_statut = c2.selectbox("Statut", ["Tous", "En cours", "En retard", "Retourné"])
periode = c3.date_input("Période d'emprunt", value=())

# Un adhérent choisi => table borrowings_by_member, sinon => table borrowings_by_status
if choix_membre != "Tous":
    prets = srv.list_by_member(par_nom[choix_membre]["member_id"])
else:
    prets = srv.list_by_status(srv.STATUT_EN_COURS) + srv.list_by_status(srv.STATUT_RETOURNE)

prets = srv.add_late_info(prets)
for p in prets:
    p["statut_libelle"] = srv.libelle_statut(p)

# Filtres appliqués en Python sur les résultats
if choix_statut != "Tous":
    prets = [p for p in prets if p["statut_libelle"] == choix_statut]
if len(periode) == 2:
    debut, fin = periode
    prets = [p for p in prets if debut <= p["borrow_date"].date() <= fin]

prets.sort(key=lambda p: p["borrow_date"], reverse=True)
st.caption(f"{len(prets)} emprunt(s)")
tableau(prets, {"member_name": "Adhérent", "book_title": "Livre", "borrow_date": "Emprunté le",
                "due_date": "Retour prévu", "return_date": "Retourné le",
                "statut_libelle": "Statut", "jours_retard": "Jours de retard",
                "penalite": "Pénalité (DT)"})
