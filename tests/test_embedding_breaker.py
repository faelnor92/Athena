"""Disjoncteur de l'endpoint d'embedding (core/memory).

Vérifie que, quand l'endpoint HTTP d'embedding échoue, le disjoncteur s'ouvre après quelques
échecs et que les appels SUIVANTS échouent VITE — sans toucher au réseau — au lieu de payer le
timeout à chaque fois (le RAG arrière-plan appelle l'embedding sur le chemin chaud du swarm).
"""
import os
from unittest import mock

import pytest

import core.memory as memory


def _fresh_ef():
    """Instance d'embedding HTTP + état de disjoncteur remis à zéro."""
    memory._emb_record_success()  # reset propre
    return memory._HttpEmbeddingFunction("http://embed.invalid/v1", "", "bge-m3")


def test_disjoncteur_ouvre_apres_n_echecs_et_fail_fast():
    os.environ["EMBEDDING_HEALTH_FAILS"] = "3"
    os.environ["EMBEDDING_HEALTH_COOLDOWN"] = "60"
    ef = _fresh_ef()

    calls = {"n": 0}

    def boom(*a, **k):
        calls["n"] += 1
        raise ConnectionError("endpoint injoignable")

    try:
        with mock.patch("requests.post", side_effect=boom):
            # 3 échecs consécutifs → chacun tente le réseau puis enregistre l'échec.
            for _ in range(3):
                with pytest.raises(Exception):
                    ef._embed(["coucou"])
            assert calls["n"] == 3, "les 3 premiers appels doivent tenter le réseau"

            # Disjoncteur désormais OUVERT : le 4e appel échoue SANS toucher au réseau.
            with pytest.raises(memory._EmbeddingUnavailable):
                ef._embed(["encore"])
            assert calls["n"] == 3, "le disjoncteur ouvert ne doit PAS refaire d'appel réseau"
    finally:
        memory._emb_record_success()  # nettoyage de l'état global partagé


def test_succes_referme_le_disjoncteur():
    ef = _fresh_ef()
    memory._emb_record_failure(RuntimeError("x"))
    memory._emb_record_failure(RuntimeError("x"))
    assert memory.embedding_health()["fails"] == 2
    memory._emb_record_success()
    assert memory.embedding_health()["fails"] == 0
    assert memory._emb_available() is True
    _ = ef  # instance utilisée pour valider la construction
