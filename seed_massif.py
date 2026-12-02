"""Génération massive de données pour démontrer Cassandra.

Usage (depuis le dossier du projet) :
    python seed_massif.py                                   # 5000 livres, 2000 adhérents, 4000 emprunts
    python seed_massif.py --livres 10000 --adherents 3000 --emprunts 8000

Principes :
- Requêtes PRÉPARÉES (analysées une seule fois par Cassandra, puis réutilisées).
- Écritures CONCURRENTES (execute_concurrent) : c'est là que Cassandra est rapide.
- COHÉRENCE : tout est calculé en mémoire AVANT d'écrire, puis
    * livre + books_by_category sont écrits dans un même BATCH,
    * chaque emprunt est écrit dans borrowings_by_member + borrowings_by_status dans un même BATCH,
    * available_copies est écrit directement avec sa valeur finale (total - emprunts en cours).
- Les emprunts ne concernent que les livres et adhérents générés ici, donc le stock
  des données déjà présentes n'est pas modifié. Le script AJOUTE des données (il n'efface rien).
"""
import argparse
import random
import time
import uuid
from datetime import datetime, timedelta

from cassandra.concurrent import execute_concurrent, execute_concurrent_with_args
from cassandra.query import BatchStatement

from config.database import get_session
from services import category_service

LANGUES = ["Français", "Anglais", "Arabe", "Espagnol", "Allemand", "Italien", "Autre", "Non précisée"]
PRENOMS = [
    "Feriel", "Nour el woujoud", "Yassine", "Rania", "Mehdi", "Ines", "Karim", "Lina", "Omar", "Mariem",
    "Aymen", "Nour", "Hamza", "Salma", "Walid", "Hajer", "Fares", "Yasmine", "Slim", "Emna",
    "Ahmed", "Mouna", "Mohamed", "Amina", "Anis", "Aya", "Bilel", "Dorra", "Eya", "Fedi",
    "Ghassen", "Hiba", "Ilyes", "Jihen", "Kais", "Leila", "Malek", "Nesrine", "Oussama", "Rahma",
    "Seif", "Tarek", "Wassim", "Yosra", "Zied", "Abir", "Chaima", "Marwa", "Sami", "Nabil",
    "Rim", "Sana", "Nizar", "Houssem", "Sofiene", "Meriem", "Youssef", "Khalil", "Fatma", "Asma"
]
NOMS = [
    "Ghaouari", "Boujemaa", "Gharbi", "Mansour", "Jaziri", "Hamdi", "Bouzid", "Ayari", "Khelifi",
    "Chaabane", "Dridi", "Maatoug", "Sassi", "Baccouche", "Nasri", "Mejri", "Ferchichi", "Zouari",
    "Ben Ali", "Ben Amor", "Ben Youssef", "Ben Ahmed", "Bouazizi", "Chatti", "Kammoun", "Karray",
    "Kassab", "Lassoued", "Mahfoudh", "Marzouki", "Masmoudi", "Mellouli", "Mhenni", "Mokni",
    "Nabli", "Ouertani", "Riahi", "Saidi", "Salhi", "Sfar", "Slimane", "Tounsi", "Toumi", "Zribi",
    "Abid", "Aouadi", "Ayed", "Brahmi", "Chebbi", "Dhaouadi", "Feki", "Haddad", "Jebali", "Khlifi",
    "Maalej", "Mami", "Mrad", "Rekik", "Sahli", "Zayani"
]
SUJETS = ["Introduction à", "Les secrets de", "Histoire de", "Manuel de", "Guide pratique de",
          "Les fondements de", "Voyage au cœur de", "L'art de"]
THEMES = ["la Tunisie", "l'astronomie", "la programmation", "la cuisine méditerranéenne", "l'économie",
          "la philosophie", "la biologie marine", "l'intelligence artificielle", "la poésie arabe",
          "les mathématiques", "la géologie", "l'architecture", "la musique", "le droit",
          "la psychologie", "le cinéma"]
CATEGORIES_PAR_DEFAUT = ["Roman", "Science-fiction", "Informatique", "Histoire", "Sciences", "Jeunesse"]


def ecrire(session, operations, nom):
    """Exécute une liste de (statement, paramètres) en parallèle et affiche le débit."""
    debut = time.time()
    execute_concurrent(session, operations, concurrency=50, raise_on_first_error=True)
    duree = max(time.time() - debut, 0.001)
    print(f"  ✔ {nom} : {len(operations)} écritures en {duree:.1f} s ({len(operations) / duree:.0f}/s)")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--livres", type=int, default=5000)
    parser.add_argument("--adherents", type=int, default=2000)
    parser.add_argument("--emprunts", type=int, default=4000)
    args = parser.parse_args()

    random.seed()
    session = get_session()
    session.default_timeout = 60

    # --- Requêtes préparées (une seule fois) ---
    ins_livre = session.prepare(
        "INSERT INTO books (book_id, title, author, isbn, category_id, category_name, "
        "publication_year, total_copies, available_copies, language) VALUES (?,?,?,?,?,?,?,?,?,?)")
    ins_livre_cat = session.prepare(
        "INSERT INTO books_by_category (category_id, title, book_id, author) VALUES (?,?,?,?)")
    ins_membre = session.prepare(
        "INSERT INTO members (member_id, first_name, last_name, email, phone, registered_at) "
        "VALUES (?,?,?,?,?,?)")
    # Deux variantes par table d'emprunts : sans return_date pour les emprunts en cours
    # (insérer un null créerait un « tombstone » inutile dans Cassandra).
    cols = "borrowing_id, book_id, book_title, member_name, due_date"
    ins_bm_en_cours = session.prepare(
        "INSERT INTO borrowings_by_member (member_id, borrow_date, " + cols + ", status) VALUES (?,?,?,?,?,?,?,?)")
    ins_bm_retourne = session.prepare(
        "INSERT INTO borrowings_by_member (member_id, borrow_date, " + cols + ", status, return_date) "
        "VALUES (?,?,?,?,?,?,?,?,?)")
    ins_bs_en_cours = session.prepare(
        "INSERT INTO borrowings_by_status (member_id, borrow_date, " + cols + ", status) VALUES (?,?,?,?,?,?,?,?)")
    ins_bs_retourne = session.prepare(
        "INSERT INTO borrowings_by_status (member_id, borrow_date, " + cols + ", status, return_date) "
        "VALUES (?,?,?,?,?,?,?,?,?)")

    # --- Catégories (on réutilise celles qui existent) ---
    if not category_service.list_categories():
        for nom in CATEGORIES_PAR_DEFAUT:
            category_service.add_category(nom, "Catégorie de démonstration")
    categories = category_service.list_categories()

    maintenant = datetime.utcnow().replace(microsecond=0)

    # --- 1. Génération EN MÉMOIRE des livres et des adhérents ---
    print("Génération des données en mémoire...")
    livres = []
    # Répartition volontairement déséquilibrée : deux catégories dominent.
    # Les autres catégories se partagent le reste.
    poids_categories = []
    for categorie in categories:
        nom_categorie = categorie["name"].strip().casefold()
        if nom_categorie == "roman":
            poids_categories.append(40)
        elif nom_categorie in {"science-fiction", "science fiction", "sciencefiction"}:
            poids_categories.append(30)
        else:
            poids_categories.append(30 / max(len(categories) - 2, 1))

    for i in range(args.livres):
        total = random.randint(1, 5)
        livres.append({
            "id": uuid.uuid4(), "cat": random.choices(categories, weights=poids_categories, k=1)[0], "total": total, "dispo": total,
            "title": f"{random.choice(SUJETS)} {random.choice(THEMES)} (tome {random.randint(1, 9)}) #{i + 1}",
            "author": f"{random.choice(PRENOMS)} {random.choice(NOMS)}",
            "isbn": f"978-9973-{i:06d}-{uuid.uuid4().hex[:4]}",
            "year": random.randint(1950, 2025), "lang": random.choice(LANGUES)})
    membres = []
    combinaisons_noms = [(prenom, nom) for prenom in PRENOMS for nom in NOMS]
    if args.adherents > len(combinaisons_noms):
        raise SystemExit(
            f"Impossible de créer {args.adherents} adhérents avec des noms complets uniques. "
            f"Maximum disponible : {len(combinaisons_noms)}."
        )
    random.shuffle(combinaisons_noms)
    for i, (prenom, nom) in enumerate(combinaisons_noms[:args.adherents]):
        membres.append({
            "id": uuid.uuid4(), "prenom": prenom, "nom": nom,
            "name": f"{prenom} {nom}",
            "email": f"{prenom.lower()}.{nom.lower().replace(' ', '')}.{i}.{uuid.uuid4().hex[:4]}@mail.tn",
            "tel": f"2{random.randint(1000000, 9999999)}",
            "inscrit": maintenant - timedelta(days=random.randint(0, 730))})

    # --- 2. Génération des emprunts (en gardant le stock cohérent) ---
    nb_en_cours = int(args.emprunts * 0.3)         # 30 % en cours, 70 % retournés
    nb_retournes = args.emprunts - nb_en_cours
    if nb_en_cours > sum(l["total"] for l in livres):
        raise SystemExit("Pas assez d'exemplaires pour ce nombre d'emprunts en cours.")
    prets = []
    paires_en_cours = set()
    while len(prets) < nb_en_cours:
        l, m = random.choice(livres), random.choice(membres)
        if l["dispo"] == 0 or (m["id"], l["id"]) in paires_en_cours:
            continue  # indisponible, ou cet adhérent a déjà ce livre en cours
        l["dispo"] -= 1                             # le stock suit chaque emprunt en cours
        paires_en_cours.add((m["id"], l["id"]))
        debut = maintenant - timedelta(days=random.randint(0, 40), hours=random.randint(0, 23))
        prets.append({"m": m, "l": l, "debut": debut, "retour": None})   # certains seront en retard
    for _ in range(nb_retournes):
        l, m = random.choice(livres), random.choice(membres)
        debut = maintenant - timedelta(days=random.randint(30, 365), hours=random.randint(0, 23))
        prets.append({"m": m, "l": l, "debut": debut,
                      "retour": debut + timedelta(days=random.randint(3, 25))})  # > 14 j = retard

    # --- 3. Écritures préparées et concurrentes ---
    print("Écriture dans Cassandra...")
    ops = []
    for l in livres:  # livre + books_by_category dans un même BATCH (dispo = valeur finale)
        batch = BatchStatement()
        batch.add(ins_livre, (l["id"], l["title"], l["author"], l["isbn"], l["cat"]["category_id"],
                              l["cat"]["name"], l["year"], l["total"], l["dispo"], l["lang"]))
        batch.add(ins_livre_cat, (l["cat"]["category_id"], l["title"], l["id"], l["author"]))
        ops.append((batch, None))
    ecrire(session, ops, f"{len(livres)} livres (books + books_by_category)")

    ecrire(session, [(ins_membre, (m["id"], m["prenom"], m["nom"], m["email"], m["tel"], m["inscrit"]))
                     for m in membres], f"{len(membres)} adhérents (members)")

    ops = []
    for p in prets:  # chaque emprunt : les 2 tables dans un même BATCH
        m, l, pid = p["m"], p["l"], uuid.uuid4()
        echeance = p["debut"] + timedelta(days=14)
        base = (m["id"], p["debut"], pid, l["id"], l["title"], m["name"], echeance)
        batch = BatchStatement()
        if p["retour"] is None:
            batch.add(ins_bm_en_cours, base + ("EN_COURS",))
            batch.add(ins_bs_en_cours, base + ("EN_COURS",))
        else:
            batch.add(ins_bm_retourne, base + ("RETOURNE", p["retour"]))
            batch.add(ins_bs_retourne, base + ("RETOURNE", p["retour"]))
        ops.append((batch, None))
    ecrire(session, ops, f"{len(prets)} emprunts (borrowings_by_member + borrowings_by_status)")

    # --- 4. Vérification de cohérence ---
    print("Vérification de la cohérence...")
    ids_livres = {l["id"] for l in livres}
    lignes = [r for r in session.execute("SELECT book_id, total_copies, available_copies FROM books")
              if r.book_id in ids_livres]
    manque_stock = sum(r.total_copies - r.available_copies for r in lignes)
    ok_livres = len(lignes) == len(livres)

    sel_membre = session.prepare("SELECT status FROM borrowings_by_member WHERE member_id=?")
    resultats = execute_concurrent_with_args(session, sel_membre, [(m["id"],) for m in membres],
                                             concurrency=50)
    statuts_par_membre = [r.status for ok, rows in resultats if ok for r in rows]
    en_cours_bm = statuts_par_membre.count("EN_COURS")
    ids_membres = {m["id"] for m in membres}
    en_cours_bs = sum(1 for r in session.execute(
        "SELECT member_id FROM borrowings_by_status WHERE status='EN_COURS'") if r.member_id in ids_membres)

    print(f"  Livres retrouvés                      : {len(lignes)} / {len(livres)}  {'✔' if ok_livres else '✘'}")
    print(f"  Emprunts dans borrowings_by_member    : {len(statuts_par_membre)} / {len(prets)}  "
          f"{'✔' if len(statuts_par_membre) == len(prets) else '✘'}")
    print(f"  EN_COURS : by_member={en_cours_bm}, by_status={en_cours_bs}, "
          f"exemplaires manquants en stock={manque_stock}  "
          f"{'✔' if en_cours_bm == en_cours_bs == manque_stock == nb_en_cours else '✘'}")
    print("Terminé. Lancez l'application : streamlit run app.py")


if __name__ == "__main__":
    main()
