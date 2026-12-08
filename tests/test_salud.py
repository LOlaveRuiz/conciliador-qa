"""Smoke test: si esto falla, no tiene sentido correr el resto."""

import pytest


@pytest.mark.smoke
def test_la_api_responde(api):
    respuesta = api.get("/salud")

    assert respuesta.status_code == 200
    assert respuesta.json() == {"estado": "ok"}


@pytest.mark.smoke
def test_expone_documentacion_openapi(api):
    respuesta = api.get("/openapi.json")

    assert respuesta.status_code == 200
    rutas = respuesta.json()["paths"]
    for ruta in ["/cobros", "/webhooks/procesador", "/conciliaciones"]:
        assert ruta in rutas
