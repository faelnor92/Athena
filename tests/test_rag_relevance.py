"""Garde de PERTINENCE du RAG : un top-k renvoie toujours k documents, même sans rapport
avec la demande. Sans garde, « fais-moi le briefing » ramenait le document le moins loin
de la base (un vieux contenu) et le modèle le ressortait comme s'il était demandé.

Embedder factice DÉTERMINISTE (aucun réseau) mais RÉALISTE : une composante commune à tous
les textes (comme bge-m3, dont les similarités sont « tassées » vers le haut) + des
composantes thématiques.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

_LEXIQUES = [
    ("sport", {"pompes", "tractions", "squat", "calisthenie", "seance", "musculation"}),
    ("roman", {"roman", "prologue", "chapitre", "personnage", "intrigue"}),
    ("code", {"python", "fonction", "bug", "commit", "refactor"}),
    ("maison", {"courses", "pain", "garage", "recette", "crepes", "horaires"}),
    ("jour", {"briefing", "agenda", "meteo", "rendez", "journee"}),
]


class _FakeEF:
    """Vecteur = [biais commun] + une dimension par thème (mots présents), + jitter stable."""

    def __call__(self, input):  # noqa: A002 — nom imposé par chromadb
        return [self._vec(t) for t in input]

    @staticmethod
    def _vec(text):
        mots = set(re.findall(r"[a-z]+", str(text).lower()))
        v = [1.0]
        for i, (_nom, lex) in enumerate(_LEXIQUES):
            hits = len(mots & lex)
            jitter = ((hash(f"{i}:{text}") % 100) / 100.0) * 0.05  # bruit stable, faible
            v.append(3.0 * hits + jitter)
        return v

    # chromadb 1.x appelle embed_documents/embed_query ; 0.5.x se contente de __call__.
    def embed_documents(self, input):  # noqa: A002
        return self(input)

    def embed_query(self, input):  # noqa: A002
        return self(input)

    def name(self):  # chromadb peut interroger le nom de l'EF
        return "fake-ef"


_DOCS = [
    ("sport", "Programme de calisthenie : pompes, tractions, squat, 3 seances par semaine"),
    ("sport", "Progression pompes semaine 2 : 4 series, musculation au poids du corps"),
    ("sport", "Seance du soir : tractions lestees et squat bulgare"),
    ("roman", "Prologue du roman : le personnage principal quitte la cite"),
    ("roman", "Chapitre 3 : l intrigue se noue autour du personnage secondaire"),
    ("roman", "Notes d intrigue pour le roman, arc du chapitre final"),
    ("code", "Fonction python de tri, corriger le bug avant le commit"),
    ("code", "Refactor du module : extraire la fonction et couvrir par un test python"),
    ("code", "Commit de la correction du bug de parsing"),
    ("maison", "Liste de courses : pain, lait, cafe"),
    ("maison", "Adresse du garage et ses horaires d ouverture"),
    ("maison", "Recette de pate a crepes pour six personnes"),
]


def _memoire(tmp_path):
    from core.memory import SemanticMemory
    sm = SemanticMemory(db_path=str(tmp_path / "chroma"))
    coll = sm.client.get_or_create_collection(name="test_rag_coll", embedding_function=_FakeEF())
    coll.add(documents=[d for _s, d in _DOCS],
             metadatas=[{"source": s, "ts": 0} for s, _d in _DOCS],
             ids=[f"d{i}" for i in range(len(_DOCS))])
    sm._coll = lambda: coll  # la résolution par utilisateur ne nous intéresse pas ici
    return sm


def test_requete_hors_sujet_n_injecte_rien(tmp_path):
    """« fais-moi le briefing » : aucun document de la base ne parle de ça → le garde doit
    tout élaguer (mieux vaut ZÉRO extrait qu'un vieux programme de calisthénie)."""
    sm = _memoire(tmp_path)
    q = "fais moi le briefing du jour avec l agenda et la meteo"

    sans_garde = sm.search(q, limit=2, relevance_gate=False)
    assert len(sans_garde) == 2, "sans garde, le top-k renvoie toujours k documents"

    avec_garde = sm.search(q, limit=2, relevance_gate=True)
    assert avec_garde == [], f"extraits hors sujet injectés malgré le garde : {avec_garde}"
    print("OK: requête hors sujet → aucun extrait injecté (au lieu de 2)")


def test_requete_pertinente_passe_le_garde(tmp_path):
    """Le garde ne doit pas casser le RAG : une vraie question sur un sujet PRÉSENT en
    mémoire ramène bien les extraits correspondants."""
    sm = _memoire(tmp_path)
    res = sm.search_scored("rappelle moi mes series de pompes et tractions",
                           limit=2, relevance_gate=True)
    assert res, "le garde élague des extraits pourtant pertinents"
    assert all(r["source"] == "sport" for r in res), f"mauvais extraits : {res}"
    print(f"OK: requête pertinente → {len(res)} extrait(s) conservé(s)")


def test_garde_desactivable(tmp_path, monkeypatch):
    """RAG_RELEVANCE_SIGMA=0 rétablit l'ancien comportement (aucun filtrage)."""
    monkeypatch.setenv("RAG_RELEVANCE_SIGMA", "0")
    sm = _memoire(tmp_path)
    res = sm.search("fais moi le briefing du jour", limit=2, relevance_gate=True)
    assert len(res) == 2, "sigma=0 doit désactiver le garde"
    print("OK: garde désactivable par RAG_RELEVANCE_SIGMA=0")


def test_base_trop_petite_pas_de_filtrage(tmp_path):
    """Moins de 8 documents : impossible de calibrer → on n'élague rien (pas de faux négatif
    sur une mémoire quasi vide)."""
    from core.memory import SemanticMemory
    sm = SemanticMemory(db_path=str(tmp_path / "chroma2"))
    coll = sm.client.get_or_create_collection(name="petite_coll", embedding_function=_FakeEF())
    coll.add(documents=["Programme de calisthenie : pompes et tractions"],
             metadatas=[{"source": "sport", "ts": 0}], ids=["x1"])
    sm._coll = lambda: coll
    res = sm.search("fais moi le briefing du jour", limit=2, relevance_gate=True)
    assert len(res) == 1, "base trop petite : ne pas filtrer"
    print("OK: base trop petite → pas de calibrage, pas de filtrage")


if __name__ == "__main__":
    import tempfile
    from pathlib import Path

    class _MP:
        def setenv(self, k, v):
            os.environ[k] = v

    with tempfile.TemporaryDirectory() as d:
        test_requete_hors_sujet_n_injecte_rien(Path(d))
    with tempfile.TemporaryDirectory() as d:
        test_requete_pertinente_passe_le_garde(Path(d))
    with tempfile.TemporaryDirectory() as d:
        test_garde_desactivable(Path(d), _MP())
        os.environ.pop("RAG_RELEVANCE_SIGMA", None)
    with tempfile.TemporaryDirectory() as d:
        test_base_trop_petite_pas_de_filtrage(Path(d))
