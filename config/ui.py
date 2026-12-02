"""Utilitaires d'interface partagés par toutes les pages : thème, en-tête, messages et tableaux."""
import html

import pandas as pd
import streamlit as st

# Palette commune (thème vert) utilisée aussi par les graphiques Plotly
PALETTE = ["#1F6F68", "#E08E45", "#5BA8A0", "#C55A11", "#9CCFC8", "#153F3C"]

SOUS_TITRES = {
    "Gestion de bibliothèque": "Livres, adhérents et emprunts, stockés dans un cluster Apache Cassandra",
    "Tableau de bord": "Chiffres clés et graphiques de la bibliothèque",
    "Gestion des livres": "Consulter, rechercher, ajouter, modifier et supprimer des livres",
    "Gestion des catégories": "Organiser les livres par catégorie",
    "Gestion des adhérents": "Inscrire et gérer les adhérents de la bibliothèque",
    "Gestion des emprunts": "Emprunter, retourner, vérifier la disponibilité et suivre les retards",
    "Historique des emprunts": "Filtrer les emprunts par adhérent, statut et période",
}

ICONES_MESSAGES = {"success": "✅", "error": "🚫", "warning": "⏰", "info": "ℹ️"}

CSS = """<style>
.block-container{padding-top:2rem;padding-bottom:3rem;max-width:1300px}
header[data-testid="stHeader"]{background:transparent}
#MainMenu, footer{visibility:hidden}
section[data-testid="stSidebar"]{background:#E9F1EF;border-right:1px solid #D3E2DE}
.hero{display:flex;align-items:center;gap:1.1rem;padding:1.4rem 1.8rem;border-radius:18px;background:linear-gradient(135deg,#153F3C 0%,#1F6F68 100%);margin-bottom:1.5rem;box-shadow:0 8px 24px rgba(21,63,60,.18)}
.hero-ico{font-size:2.1rem;background:rgba(255,255,255,.15);border-radius:14px;width:3.6rem;height:3.6rem;display:flex;align-items:center;justify-content:center;flex-shrink:0}
.hero-title{font-size:1.9rem;font-weight:700;line-height:1.2;color:#FFFFFF}
.hero-sub{margin-top:.25rem;font-size:1rem;color:#CFE5E1}
div[data-testid="stMetric"]{background:#FFFFFF;border:1px solid #D3E2DE;border-radius:14px;padding:1rem 1.2rem;box-shadow:0 2px 8px rgba(21,63,60,.06)}
div[data-testid="stMetricValue"]{color:#153F3C;font-weight:700}
div[data-testid="stMetricLabel"] p{color:#4E6F6B;font-weight:600}
div[data-testid="stVerticalBlockBorderWrapper"]{border-radius:16px}
button[data-baseweb="tab"]{font-weight:600;padding:.6rem 1rem}
div[data-testid="stForm"]{background:#FFFFFF;border:1px solid #D3E2DE;border-radius:16px;padding:1.4rem 1.6rem;box-shadow:0 2px 8px rgba(21,63,60,.05)}
div[data-testid="stButton"] button, div[data-testid="stFormSubmitButton"] button{border-radius:10px;font-weight:600}
div[data-testid="stFormSubmitButton"] button, div[data-testid="stButton"] button[kind="primary"]{background:#1F6F68;border:1px solid #1F6F68}
div[data-testid="stFormSubmitButton"] button p, div[data-testid="stButton"] button[kind="primary"] p{color:#FFFFFF}
div[data-testid="stFormSubmitButton"] button:hover, div[data-testid="stButton"] button[kind="primary"]:hover{background:#153F3C;border-color:#153F3C}
div[data-testid="stDataFrame"]{border:1px solid #D3E2DE;border-radius:12px;overflow:hidden}
div[data-testid="stAlert"]{border-radius:12px}
.statut-bd{display:inline-block;margin-top:.5rem;padding:.35rem .8rem;border-radius:999px;background:#D9EEE9;color:#153F3C;font-size:.85rem;font-weight:600}
</style>"""


def setup(titre, icone, sous_titre=None):
    """Configure la page, applique le thème, affiche l'en-tête, vérifie Cassandra et affiche le message flash."""
    st.set_page_config(page_title=f"{titre} · Bibliothèque", page_icon=icone, layout="wide")
    st.markdown(CSS, unsafe_allow_html=True)
    sous_titre = sous_titre if sous_titre is not None else SOUS_TITRES.get(titre, "")
    st.markdown(
        f'<div class="hero"><div class="hero-ico">{html.escape(icone)}</div>'
        f'<div><div class="hero-title">{html.escape(titre)}</div>'
        f'<div class="hero-sub">{html.escape(sous_titre)}</div></div></div>',
        unsafe_allow_html=True,
    )
    try:
        from config.database import get_session
        get_session()
    except Exception as e:  # serveur éteint, mauvais hôte...
        st.error("Connexion à Cassandra impossible. Vérifiez que le serveur est démarré (voir README).")
        st.caption(f"Détail technique : {e}")
        st.stop()
    st.sidebar.markdown('<span class="statut-bd">🟢 Cassandra connecté</span>', unsafe_allow_html=True)
    # Message laissé par flash() avant le rechargement de la page
    if "flash" in st.session_state:
        type_message, message = st.session_state.pop("flash")
        getattr(st, type_message)(message, icon=ICONES_MESSAGES.get(type_message))


def flash(type_message, message):
    """Mémorise un message (success/error/warning), puis recharge la page pour rafraîchir les tableaux."""
    st.session_state["flash"] = (type_message, message)
    st.rerun()


def graphique(fig, hauteur=320):
    """Applique le style commun aux graphiques Plotly et les affiche."""
    fig.update_layout(
        height=hauteur, margin=dict(l=10, r=10, t=10, b=10),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#153F3C"), colorway=PALETTE,
        legend=dict(orientation="h", y=-0.15),
    )
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor="#E3EEEC")
    st.plotly_chart(fig, width="stretch")


def _couleur_statut(valeur):
    couleurs = {"En retard": "background-color:#FBE3D6;color:#9A3F0B;font-weight:600",
                "Retourné": "background-color:#D9EEE9;color:#14534D;font-weight:600",
                "En cours": "background-color:#DCE9F7;color:#1D4E89;font-weight:600"}
    return couleurs.get(valeur, "")


def _couleur_retard(valeur):
    try:
        return "color:#9A3F0B;font-weight:700" if valeur > 0 else ""
    except TypeError:
        return ""


def tableau(donnees, colonnes):
    """Affiche une liste de dictionnaires. `colonnes` = {champ: libellé affiché}."""
    if not donnees:
        st.info("Aucune donnée à afficher.", icon="📭")
        return
    df = pd.DataFrame(donnees)[list(colonnes)].rename(columns=colonnes)

    config = {}
    for col in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df[col]):
            config[col] = st.column_config.DatetimeColumn(col, format="DD/MM/YYYY")
        elif "Pénalité" in col:
            config[col] = st.column_config.NumberColumn(col, format="%.3f")
    libre = next((c for c in ("Disponibles", "Exemplaires libres") if c in df.columns), None)
    if libre and "Total" in df.columns:  # barre de progression des exemplaires disponibles
        config[libre] = st.column_config.ProgressColumn(libre, min_value=0, max_value=int(df["Total"].max()), format="%d")

    donnees_affichees = df
    if df.size < 200_000:  # au-delà, on garde un tableau simple (limite de Streamlit pour les styles)
        style = df.style
        appliquer = getattr(style, "map", None) or style.applymap  # .map : pandas >= 2.1
        if "Statut" in df.columns:
            style = appliquer(_couleur_statut, subset=["Statut"])
            appliquer = getattr(style, "map", None) or style.applymap
        if "Jours de retard" in df.columns:
            style = appliquer(_couleur_retard, subset=["Jours de retard"])
        donnees_affichees = style

    hauteur = min(36 * (len(df) + 1) + 3, 560)
    st.dataframe(donnees_affichees, width="stretch", hide_index=True, height=hauteur, column_config=config)