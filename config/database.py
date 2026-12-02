"""Connexion à Apache Cassandra (une seule session partagée par toute l'application)."""
import os
from pathlib import Path

from cassandra import ConsistencyLevel
from cassandra.cluster import Cluster
from cassandra.policies import WhiteListRoundRobinPolicy

KEYSPACE = "bibliotheque"
_session = None  # session unique, créée au premier appel


def _executer_schema(session):
    """Lit database/schema.cql et exécute chaque instruction (IF NOT EXISTS => sans danger)."""
    chemin = Path(__file__).resolve().parent.parent / "database" / "schema.cql"
    lignes = [l for l in chemin.read_text(encoding="utf-8").splitlines()
              if not l.strip().startswith("--")]
    for instruction in "\n".join(lignes).split(";"):
        if instruction.strip():
            session.execute(instruction)


def get_session():
    """Retourne la session Cassandra (la crée et initialise le schéma si besoin)."""
    global _session
    if _session is None:
        hote = os.getenv("CASSANDRA_HOST", "127.0.0.1")
        port = int(os.getenv("CASSANDRA_PORT", "9042"))
        options = {}
        if os.getenv("CASSANDRA_TOUS_LES_NOEUDS") != "1":
            # Cluster Docker (docker-compose.yml) : seul cassandra1 est joignable depuis la machine
            # hôte, les autres nœuds annoncent des IP internes à Docker. On n'utilise donc que le
            # point de contact ; cassandra1 joue le rôle de coordinateur et relaie vers les autres.
            # Mettre CASSANDRA_TOUS_LES_NOEUDS=1 si tous les nœuds sont joignables depuis l'application.
            options["load_balancing_policy"] = WhiteListRoundRobinPolicy([hote])
        session = Cluster([hote], port=port, **options).connect()
        # Cohérence : avec 3 copies par ligne, QUORUM exige la réponse de 2 nœuds sur 3 (lecture et
        # écriture) : on lit toujours la dernière valeur et on tolère la panne d'un nœud.
        # Modifiable avec CASSANDRA_CONSISTENCY (ONE, QUORUM, ALL...).
        niveau = os.getenv("CASSANDRA_CONSISTENCY", "QUORUM").upper()
        if niveau not in ConsistencyLevel.name_to_value:
            raise ValueError(f"CASSANDRA_CONSISTENCY invalide : {niveau}")
        session.default_consistency_level = ConsistencyLevel.name_to_value[niveau]
        _executer_schema(session)
        session.set_keyspace(KEYSPACE)
        _session = session
    return _session