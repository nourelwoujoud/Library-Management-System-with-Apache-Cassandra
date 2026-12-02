"""Module 3 : gestion des catégories."""
import streamlit as st

from config.ui import flash, setup, tableau
from services import category_service as srv

setup("Gestion des catégories", "🏷️")

categories = srv.list_categories()
tab1, tab2, tab3 = st.tabs(["📋 Afficher", "➕ Ajouter", "✏️ Modifier / Supprimer"])

with tab1:
    donnees = [{**c, "nb": srv.count_books(c["category_id"])} for c in categories]
    tableau(donnees, {"name": "Catégorie", "description": "Description", "nb": "Nombre de livres"})

with tab2:
    with st.form("ajout_cat", clear_on_submit=True):
        nom = st.text_input("Nom *")
        desc = st.text_area("Description")
        if st.form_submit_button("Ajouter la catégorie"):
            try:
                srv.add_category(nom, desc)
                flash("success", f"Catégorie « {nom} » ajoutée.")
            except ValueError as e:
                st.error(str(e))

with tab3:
    if not categories:
        st.info("Aucune catégorie à modifier.")
    else:
        par_nom = {c["name"]: c for c in categories}
        c = par_nom[st.selectbox("Catégorie", list(par_nom))]
        with st.form(f"modif_cat_{c['category_id']}"):
            nom = st.text_input("Nom *", c["name"])
            desc = st.text_area("Description", c["description"] or "")
            if st.form_submit_button("Enregistrer"):
                try:
                    srv.update_category(c["category_id"], nom, desc)
                    flash("success", "Catégorie modifiée.")
                except ValueError as e:
                    st.error(str(e))
        st.divider()
        ok = st.checkbox("Je confirme vouloir supprimer cette catégorie", key=f"conf_{c['category_id']}")
        if st.button("🗑️ Supprimer la catégorie", disabled=not ok):
            try:
                srv.delete_category(c["category_id"])
                flash("success", "Catégorie supprimée.")
            except ValueError as e:
                st.error(str(e))
