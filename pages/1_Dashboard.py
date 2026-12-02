"""Module 1 : tableau de bord (chiffres clés + graphiques Plotly)."""
import pandas as pd
import plotly.express as px
import streamlit as st

from config.ui import PALETTE, graphique, setup
from services import book_service, borrowing_service as emprunts, member_service

setup("Tableau de bord", "📊")

livres = book_service.list_books()
membres = member_service.list_members()
en_cours = emprunts.add_late_info(emprunts.list_by_status(emprunts.STATUT_EN_COURS))
retournes = emprunts.list_by_status(emprunts.STATUT_RETOURNE)
retards = [p for p in en_cours if p["jours_retard"] > 0]

total = sum(b["total_copies"] for b in livres)
dispo = sum(b["available_copies"] for b in livres)

# --- Chiffres clés ---
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("📚 Livres (titres)", len(livres))
c2.metric("👥 Adhérents", len(membres))
c3.metric("✅ Exemplaires disponibles", f"{dispo} / {total}")
c4.metric("🔄 Emprunts en cours", len(en_cours))
c5.metric("⏰ Emprunts en retard", len(retards))

if retards:
    penalites = sum(p["penalite"] for p in retards)
    st.warning(f"{len(retards)} emprunt(s) en retard, pénalités cumulées : {penalites:.3f} DT. "
               "Détail dans le module « Emprunts », onglet Retards.", icon="⏰")

st.write("")

# --- Graphiques ---
g1, g2 = st.columns(2)
with g1.container(border=True):
    st.markdown("**Livres par catégorie**")
    if livres:
        df = pd.DataFrame(livres).groupby("category_name").size().reset_index(name="Livres")
        fig = px.bar(df, x="category_name", y="Livres", labels={"category_name": "Catégorie"},
                     color_discrete_sequence=[PALETTE[0]], text_auto=True)
        graphique(fig)
    else:
        st.info("Aucun livre enregistré.")
with g2.container(border=True):
    st.markdown("**Disponibilité des exemplaires**")
    if total:
        df = pd.DataFrame({"État": ["Disponibles", "Empruntés"], "Exemplaires": [dispo, total - dispo]})
        fig = px.pie(df, names="État", values="Exemplaires", hole=0.55,
                     color="État", color_discrete_map={"Disponibles": PALETTE[0], "Empruntés": PALETTE[1]})
        graphique(fig)
    else:
        st.info("Aucun exemplaire enregistré.")

g3, g4 = st.columns(2)
tous = en_cours + retournes
with g3.container(border=True):
    st.markdown("**Emprunts par mois**")
    if tous:
        df = pd.DataFrame(tous)
        df["Mois"] = pd.to_datetime(df["borrow_date"]).dt.strftime("%Y-%m")
        df = df.groupby("Mois").size().reset_index(name="Emprunts")
        fig = px.line(df, x="Mois", y="Emprunts", markers=True, color_discrete_sequence=[PALETTE[0]])
        graphique(fig)
    else:
        st.info("Aucun emprunt enregistré.")
with g4.container(border=True):
    st.markdown("**Livres les plus empruntés**")
    if tous:
        df = pd.DataFrame(tous).groupby("book_title").size().reset_index(name="Emprunts")
        df = df.sort_values("Emprunts", ascending=False).head(5).sort_values("Emprunts")
        fig = px.bar(df, x="Emprunts", y="book_title", orientation="h", labels={"book_title": "Livre"},
                     color_discrete_sequence=[PALETTE[1]], text_auto=True)
        graphique(fig)
    else:
        st.info("Aucun emprunt enregistré.")