"""Los enlaces de ayuda salen de un solo catálogo y todos son del portal del Estado."""

from __future__ import annotations

import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "agente"))

import recursos  # noqa: E402


def test_todo_enlace_del_catalogo_es_del_portal_del_estado():
    urls = [r["url"] for r in recursos.catalogo()["recursos"] if r.get("url")]
    assert urls
    assert all(u.startswith("https://www.gob.pe/") for u in urls)


def test_los_recursos_con_enlace_lo_muestran_en_el_texto():
    elegidos = recursos.seleccionar(["crisis", "sintomas_depresivos"])
    texto = recursos.formatear(elegidos)
    for r in elegidos:
        assert r["url"] in texto


def test_la_app_solo_enlaza_direcciones_del_catalogo():
    js = (RAIZ / "api" / "web" / "app.js").read_text(encoding="utf-8")
    en_app = set(re.findall(r"url: '(https://[^']+)'", js))
    assert en_app, "la app debería mostrar enlaces"
    assert en_app <= recursos.urls_validas()


def test_el_boletin_enlaza_cada_servicio_del_catalogo():
    html = (RAIZ / "boletin" / "14-cierre.html").read_text(encoding="utf-8")
    for u in recursos.urls_validas():
        assert u in html
