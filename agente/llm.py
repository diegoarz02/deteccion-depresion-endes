"""Proveedor de modelo de lenguaje del agente.

El agente funciona sin modelo: las plantillas deterministas producen la misma
información con las cifras reales. Este módulo solo decide si hay un proveedor
disponible y lo llama. Hay dos, con este orden de preferencia:

1. Claude, si existe ``ANTHROPIC_API_KEY`` y está instalada ``langchain_anthropic``.
2. Gemini, si existe ``GEMINI_API_KEY``. Se llama por HTTPS con la biblioteca
   estándar, de modo que no añade ninguna dependencia al despliegue.

``LLM_PROVEEDOR`` (``anthropic`` o ``gemini``) fuerza uno de los dos. Que ningún
camino lance una excepción hacia fuera es responsabilidad de quien llama: los
nodos del agente la capturan y caen a la plantilla.
"""

from __future__ import annotations

import json
import logging
import os
import urllib.error
import urllib.request

log = logging.getLogger(__name__)

MODELO_CLAUDE = "claude-sonnet-5"
MODELO_GEMINI = "gemini-3.5-flash-lite"
URL_GEMINI = "https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent"
TIEMPO_MAXIMO_S = 25


def _hay_claude() -> bool:
    if not os.getenv("ANTHROPIC_API_KEY"):
        return False
    try:
        import langchain_anthropic  # noqa: F401
    except ImportError:
        return False
    return True


def _hay_gemini() -> bool:
    return bool(os.getenv("GEMINI_API_KEY"))


def proveedor() -> str | None:
    """Nombre del proveedor que se usaría ahora, o ``None`` si no hay ninguno."""
    forzado = os.getenv("LLM_PROVEEDOR", "").strip().lower()
    if forzado == "gemini":
        return "gemini" if _hay_gemini() else None
    if forzado == "anthropic":
        return "anthropic" if _hay_claude() else None
    if _hay_claude():
        return "anthropic"
    if _hay_gemini():
        return "gemini"
    return None


def _generar_gemini(sistema: str, usuario: str, temperatura: float, max_tokens: int) -> str:
    modelo = os.getenv("GEMINI_MODEL", MODELO_GEMINI)
    cuerpo = {
        "systemInstruction": {"parts": [{"text": sistema}]},
        "contents": [{"role": "user", "parts": [{"text": usuario}]}],
        "generationConfig": {"temperature": temperatura, "maxOutputTokens": max_tokens},
    }
    # La clave va en la cabecera y no en la URL, para que no quede en los
    # registros de acceso de ningún intermediario.
    peticion = urllib.request.Request(
        URL_GEMINI.format(modelo=modelo),
        data=json.dumps(cuerpo).encode("utf-8"),
        headers={"Content-Type": "application/json",
                 "x-goog-api-key": os.environ["GEMINI_API_KEY"]},
        method="POST",
    )
    try:
        with urllib.request.urlopen(peticion, timeout=TIEMPO_MAXIMO_S) as r:
            datos = json.load(r)
    except urllib.error.HTTPError as e:
        # El cuerpo del error no se registra: puede repetir la petición entera.
        raise RuntimeError(f"Gemini respondió {e.code}") from None
    partes = datos["candidates"][0]["content"]["parts"]
    texto = "".join(p.get("text", "") for p in partes).strip()
    if not texto:
        raise RuntimeError("Gemini devolvió una respuesta vacía")
    return texto


def _generar_claude(sistema: str, usuario: str, temperatura: float, max_tokens: int) -> str:
    from langchain_anthropic import ChatAnthropic

    llm = ChatAnthropic(model=MODELO_CLAUDE, temperature=temperatura, max_tokens=max_tokens)
    return llm.invoke([("system", sistema), ("human", usuario)]).content.strip()


def generar(sistema: str, usuario: str, temperatura: float = 0.3,
            max_tokens: int = 700) -> tuple[str, str]:
    """Pide un texto al proveedor disponible. Devuelve ``(texto, proveedor)``."""
    prov = proveedor()
    if prov == "gemini":
        return _generar_gemini(sistema, usuario, temperatura, max_tokens), "gemini"
    if prov == "anthropic":
        return _generar_claude(sistema, usuario, temperatura, max_tokens), "anthropic"
    raise RuntimeError("No hay proveedor de modelo configurado")
