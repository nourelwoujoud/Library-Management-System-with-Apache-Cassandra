"""Module 2 : gestion des livres (consulter/rechercher, ajouter, modifier, supprimer)."""
import streamlit as st

from config.ui import flash, setup, tableau
from services import book_service as livres_srv, category_service as cat_srv

setup("Gestion des livres", "📚")

#--Ajout du champ langue dans le formulaire
LANGUES = [
    "",
    "Français",
    "Anglais",
    "Arabe",
    "Espagnol",
    "Allemand",
    "Italien",
    "Autre"
]


categories = cat_srv.list_categories()
cat_par_nom = {c["name"]: c for c in categories}
tab1, tab2, tab3 = st.tabs(["🔍 Consulter / Rechercher", "➕ Ajouter", "✏️ Modifier / Supprimer"])

# --- Consulter et rechercher ---
with tab1:
    col1, col2 = st.columns([2, 1])
    terme = col1.text_input("Rechercher (titre, auteur ou ISBN)")
    choix_cat = col2.selectbox("Catégorie", ["Toutes"] + list(cat_par_nom))
    if choix_cat == "Toutes":
        liste = livres_srv.list_books()
    else:  # lecture via la table books_by_category
        liste = livres_srv.books_in_category(cat_par_nom[choix_cat]["category_id"])
    liste = livres_srv.filter_books(liste, terme)
    st.caption(f"{len(liste)} livre(s)")
    tableau(liste, {"title": "Titre", "author": "Auteur", "isbn": "ISBN", "category_name": "Catégorie",
                    "publication_year": "Année", "available_copies": "Disponibles",
                    "total_copies": "Total", "language": "Langue",})

# --- Ajouter ---
with tab2:
    if not categories:
        st.warning("Créez d'abord une catégorie dans le module « Catégories ».")
    else:
        with st.form("ajout_livre", clear_on_submit=True):
            titre = st.text_input("Titre *")
            auteur = st.text_input("Auteur *")
            isbn = st.text_input("ISBN")

             # Nouveau champ Langue
            langue = st.selectbox(
                "Langue",
                LANGUES,
                format_func=lambda x: x if x else "Non précisée"
            )
            cat = st.selectbox("Catégorie *", list(cat_par_nom))
            annee = st.number_input("Année de publication", 1000, 2100, 2020)
            copies = st.number_input("Nombre d'exemplaires", 1, 100, 1)
            if st.form_submit_button("Ajouter le livre"):
                try:
                    livres_srv.add_book(titre, auteur, isbn, cat_par_nom[cat]["category_id"], int(annee), int(copies), langue)
                    flash("success", f"Livre « {titre} » ajouté.")
                except ValueError as e:
                    st.error(str(e))


# --- Modifier / Supprimer ---
with tab3:
    tous = livres_srv.list_books()
    if not tous:
        st.info("Aucun livre à modifier.")
    else:
        options = {f"{b['title']} — {b['author']}": b for b in tous}
        b = options[st.selectbox("Livre à modifier", list(options))]
        noms = list(cat_par_nom)

        with st.form(f"modif_{b['book_id']}"):
            titre = st.text_input("Titre *", b["title"])
            auteur = st.text_input("Auteur *", b["author"])
            isbn = st.text_input("ISBN", b["isbn"] or "")
            cat = st.selectbox(
                "Catégorie *", noms,
                index=noms.index(b["category_name"])
                if b["category_name"] in noms else 0
            )
            annee = st.number_input(
                "Année de publication", 1000, 2100,
                b["publication_year"] or 2020
            )
            copies = st.number_input(
                "Nombre total d'exemplaires", 1, 100, b["total_copies"]
            )

            # Pré-remplissage de la langue actuelle
            langue_actuelle = b.get("language")
            index_langue = (
                LANGUES.index(langue_actuelle)
                if langue_actuelle in LANGUES else 0
            )
            langue = st.selectbox("Langue", LANGUES, index=index_langue)

            if st.form_submit_button("Enregistrer les modifications"):
                try:
                    livres_srv.update_book(
                        b["book_id"], titre, auteur, isbn,
                        cat_par_nom[cat]["category_id"],
                        int(annee), int(copies), langue
                    )
                    flash("success", "Livre modifié.")
                except ValueError as e:
                    st.error(str(e))

        st.divider()
        ok = st.checkbox(
            "Je confirme vouloir supprimer ce livre",
            key=f"conf_{b['book_id']}"
        )
        if st.button("🗑️ Supprimer le livre", disabled=not ok):
            try:
                livres_srv.delete_book(b["book_id"])
                flash("success", "Livre supprimé.")
            except ValueError as e:
                st.error(str(e))

