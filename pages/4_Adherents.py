"""Module 4 : gestion des adhérents."""
import streamlit as st

from config.ui import flash, setup, tableau
from services import member_service as srv

setup("Gestion des adhérents", "👥")

tab1, tab2, tab3 = st.tabs(["🔍 Liste / Recherche", "➕ Inscription", "✏️ Modifier / Supprimer"])

with tab1:
    terme = st.text_input("Rechercher (nom, prénom ou e-mail)")
    liste = srv.filter_members(srv.list_members(), terme)
    st.caption(f"{len(liste)} adhérent(s)")
    tableau(liste, {"last_name": "Nom", "first_name": "Prénom", "email": "E-mail",
                    "phone": "Téléphone", "registered_at": "Inscrit le"})

with tab2:
    with st.form("inscription", clear_on_submit=True):
        prenom = st.text_input("Prénom *")
        nom = st.text_input("Nom *")
        email = st.text_input("E-mail *")
        tel = st.text_input("Téléphone")
        if st.form_submit_button("Inscrire l'adhérent"):
            try:
                srv.add_member(prenom, nom, email, tel)
                flash("success", f"{prenom} {nom} est inscrit(e).")
            except ValueError as e:
                st.error(str(e))

with tab3:
    membres = srv.list_members()
    if not membres:
        st.info("Aucun adhérent à modifier.")
    else:
        options = {f"{m['last_name']} {m['first_name']} ({m['email']})": m for m in membres}
        m = options[st.selectbox("Adhérent", list(options))]
        with st.form(f"modif_{m['member_id']}"):
            prenom = st.text_input("Prénom *", m["first_name"])
            nom = st.text_input("Nom *", m["last_name"])
            email = st.text_input("E-mail *", m["email"])
            tel = st.text_input("Téléphone", m["phone"] or "")
            if st.form_submit_button("Enregistrer"):
                try:
                    srv.update_member(m["member_id"], prenom, nom, email, tel)
                    flash("success", "Adhérent modifié.")
                except ValueError as e:
                    st.error(str(e))
        st.divider()
        ok = st.checkbox("Je confirme vouloir supprimer cet adhérent", key=f"conf_{m['member_id']}")
        if st.button("🗑️ Supprimer l'adhérent", disabled=not ok):
            try:
                srv.delete_member(m["member_id"])
                flash("success", "Adhérent supprimé.")
            except ValueError as e:
                st.error(str(e))
