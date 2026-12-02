"""Module 5 : emprunts, retours, disponibilité et retards."""
import streamlit as st

from config.ui import flash, setup, tableau
from services import book_service, borrowing_service as srv, member_service

setup("Gestion des emprunts", "🔄")

membres = member_service.list_members()
livres = book_service.list_books()
en_cours = srv.add_late_info(srv.list_by_status(srv.STATUT_EN_COURS))
retards = sorted((p for p in en_cours if p["jours_retard"] > 0), key=lambda p: -p["jours_retard"])

# --- Résumé ---
k1, k2, k3 = st.columns(3)
k1.metric("🔄 Emprunts en cours", len(en_cours))
k2.metric("⏰ En retard", len(retards))
k3.metric("💰 Pénalités à régler", f"{sum(p['penalite'] for p in retards):.3f} DT")

st.write("")
tab1, tab2, tab3, tab4 = st.tabs(["📤 Emprunter", "📥 Retourner", "🔎 Disponibilité", "⏰ Retards"])

# --- Emprunter ---
with tab1:
    if not membres or not livres:
        st.warning("Il faut au moins un adhérent et un livre pour enregistrer un emprunt.")
    else:
        st.caption(f"Règles : {srv.MAX_EMPRUNTS} emprunts simultanés maximum par adhérent, "
                   f"prêt de {srv.DUREE_PRET_JOURS} jours par défaut, "
                   f"pénalité de {srv.PENALITE_PAR_JOUR:g} DT par jour de retard.")
        opt_membres = {f"{m['last_name']} {m['first_name']} ({m['email']})": m for m in membres}
        opt_livres = {
            f"{'✅' if b['available_copies'] > 0 else '❌'} {b['title']} — {b['author']} "
            f"[{b['available_copies']}/{b['total_copies']} dispo]": b for b in livres}
        with st.form("emprunt"):
            m = opt_membres[st.selectbox("Adhérent", list(opt_membres))]
            b = opt_livres[st.selectbox("Livre", list(opt_livres))]
            duree = st.number_input("Durée du prêt (jours)", 1, 60, srv.DUREE_PRET_JOURS)
            if st.form_submit_button("Enregistrer l'emprunt"):
                try:  # le service refuse l'emprunt si le livre est indisponible
                    srv.borrow_book(m["member_id"], b["book_id"], int(duree))
                    flash("success", f"Emprunt enregistré : « {b['title']} » pour {m['first_name']} {m['last_name']}.")
                except ValueError as e:
                    st.error(str(e))

# --- Retourner ---
with tab2:
    if not en_cours:
        st.info("Aucun emprunt en cours.", icon="📭")
    else:
        options = {
            f"{'⚠️ ' if p['jours_retard'] else ''}{p['book_title']} — {p['member_name']} "
            f"(retour prévu le {p['due_date']:%d/%m/%Y})": p for p in en_cours}
        p = options[st.selectbox("Emprunt à clôturer", list(options))]

        with st.container(border=True):
            d1, d2, d3 = st.columns(3)
            d1.markdown(f"**Livre**  \n{p['book_title']}")
            d2.markdown(f"**Adhérent**  \n{p['member_name']}")
            d3.markdown(f"**Retour prévu le**  \n{p['due_date']:%d/%m/%Y}")

        # Afficher la pénalité avant de confirmer le retour
        if p["jours_retard"] > 0:
            st.warning(f"{p['jours_retard']} jour(s) de retard : pénalité de {p['penalite']:.3f} DT à régler.", icon="⏰")

        if st.button("Enregistrer le retour", type="primary"):
            try:
                res = srv.return_book(p["member_id"], p["borrow_date"], p["borrowing_id"])
                if res["jours_retard"] > 0:
                    flash("warning",
                          f"Retour de « {p['book_title']} » enregistré avec "
                          f"{res['jours_retard']} jour(s) de retard. "
                          f"Pénalité : {res['penalite']:.3f} DT.")
                else:
                    flash("success", f"Retour enregistré : « {p['book_title']} ». Aucun retard.")
            except ValueError as e:
                st.error(str(e))

# --- Disponibilité ---
with tab3:
    terme = st.text_input("Titre, auteur ou ISBN", key="recherche_dispo", placeholder="Rechercher un livre…")
    resultats = book_service.filter_books(livres, terme)
    for b in resultats:
        b["dispo"] = "✅ Oui" if b["available_copies"] > 0 else "❌ Non"
    st.caption(f"{len(resultats)} livre(s)")
    tableau(resultats, {"title": "Titre", "author": "Auteur", "dispo": "Disponible",
                        "available_copies": "Exemplaires libres", "total_copies": "Total"})

# --- Retards ---
with tab4:
    if retards:
        st.error(f"{len(retards)} emprunt(s) en retard.", icon="⏰")
    else:
        st.success("Aucun retard. 🎉")
    tableau(retards, {"member_name": "Adhérent", "book_title": "Livre", "borrow_date": "Emprunté le",
                      "due_date": "Retour prévu", "jours_retard": "Jours de retard",
                      "penalite": "Pénalité (DT)"})