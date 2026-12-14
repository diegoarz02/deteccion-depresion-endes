"""Pruebas del proveedor de modelo de lenguaje, sin tocar la red."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "agente"))

import llm  # noqa: E402


@pytest.fixture(autouse=True)
def _sin_claves(monkeypatch):
    for k in ("ANTHROPIC_API_KEY", "GEMINI_API_KEY", "LLM_PROVEEDOR"):
        monkeypatch.delenv(k, raising=False)


def test_sin_claves_no_hay_proveedor():
    assert llm.proveedor() is None
    with pytest.raises(RuntimeError):
        llm.generar("sistema", "usuario")


def test_con_clave_de_gemini_se_usa_gemini(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "clave-de-prueba")
    assert llm.proveedor() == "gemini"


def test_proveedor_forzado_sin_su_clave_no_cae_al_otro(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "clave-de-prueba")
    monkeypatch.setenv("LLM_PROVEEDOR", "anthropic")
    assert llm.proveedor() is None


def test_gemini_envia_la_clave_en_cabecera_y_lee_la_respuesta(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "clave-de-prueba")
    capturado = {}

    class Respuesta:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self, *a):
            return json.dumps({"candidates": [{"content": {"parts": [{"text": " Hola. "}]}}]}).encode()

    def falso_urlopen(peticion, timeout):
        capturado["url"] = peticion.full_url
        capturado["clave"] = peticion.get_header("X-goog-api-key")
        capturado["cuerpo"] = json.loads(peticion.data)
        return Respuesta()

    monkeypatch.setattr(llm.urllib.request, "urlopen", falso_urlopen)
    texto, proveedor = llm.generar("sistema", "usuario", temperatura=0.2, max_tokens=100)
    assert (texto, proveedor) == ("Hola.", "gemini")
    assert "clave-de-prueba" not in capturado["url"]
    assert capturado["clave"] == "clave-de-prueba"
    assert capturado["cuerpo"]["systemInstruction"]["parts"][0]["text"] == "sistema"


def test_una_respuesta_vacia_cae_a_error_para_que_el_agente_use_la_plantilla(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "clave-de-prueba")

    class Vacia:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self, *a):
            return json.dumps({"candidates": [{"content": {"parts": [{"text": ""}]}}]}).encode()

    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda p, timeout: Vacia())
    with pytest.raises(RuntimeError):
        llm.generar("s", "u")
