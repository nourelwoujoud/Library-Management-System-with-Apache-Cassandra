"""Page d'accueil. Lancer avec : streamlit run app.py
Les 6 modules sont dans le dossier pages/ et apparaissent automatiquement dans la sidebar."""
import streamlit as st

from config.ui import setup
from services import book_service, borrowing_service as emprunts, member_service

setup("Gestion de bibliothèque", "📖")

MODULES = [
    ("pages/1_Dashboard.py", "📊", "Tableau de bord", "Chiffres clés et graphiques"),
    ("pages/2_Livres.py", "📚", "Livres", "Ajouter, modifier, supprimer, rechercher"),
    ("pages/3_Categories.py", "🏷️", "Catégories", "Gérer les catégories de livres"),
    ("pages/4_Adherents.py", "👥", "Adhérents", "Inscrire, modifier, supprimer, rechercher"),
    ("pages/5_Emprunts.py", "🔄", "Emprunts", "Emprunter, retourner, disponibilité, retards"),
    ("pages/6_Historique.py", "🕘", "Historique", "Emprunts par adhérent, date et statut"),
]


@st.cache_data(ttl=15, show_spinner=False)
def chiffres():
    """Quelques chiffres pour l'accueil (mis en cache 15 secondes pour ne pas relire Cassandra à chaque clic)."""
    en_cours = emprunts.add_late_info(emprunts.list_by_status(emprunts.STATUT_EN_COURS))
    return {
        "livres": len(book_service.list_books()),
        "adherents": len(member_service.list_members()),
        "en_cours": len(en_cours),
        "retards": sum(1 for p in en_cours if p["jours_retard"] > 0),
    }


try:
    n = chiffres()
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("📚 Livres (titres)", n["livres"])
    k2.metric("👥 Adhérents", n["adherents"])
    k3.metric("🔄 Emprunts en cours", n["en_cours"])
    k4.metric("⏰ En retard", n["retards"])
except Exception:  # l'accueil reste utilisable même si la lecture échoue
    pass

st.markdown("### Modules")
for debut in range(0, len(MODULES), 3):
    colonnes = st.columns(3)
    for col, (page, icone, titre, description) in zip(colonnes, MODULES[debut:debut + 3]):
        with col.container(border=True):
            st.markdown(f"#### {icone} {titre}")
            st.caption(description)
            st.page_link(page, label="Ouvrir", icon="➡️")

st.info("Première utilisation ? Lancez `python seed_massif.py` pour charger des données de test.", icon="💡")