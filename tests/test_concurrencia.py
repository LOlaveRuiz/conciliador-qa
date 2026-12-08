"""Pruebas de concurrencia: lo que pasa cuando llegan muchos pedidos al mismo tiempo.

Son las pruebas que detectan condiciones de carrera, el error más caro en un sistema de pagos:
cobrar dos veces o procesar dos veces el mismo aviso.
"""

from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest

from conftest import BASE_URL, enviar_evento, nueva_clave

PARALELOS = 25


def _en_paralelo(funcion, veces: int):
    with ThreadPoolExecutor(max_workers=veces) as pool:
        return list(pool.map(lambda _: funcion(), range(veces)))


@pytest.mark.concurrencia
def test_mismo_pedido_en_paralelo_crea_un_solo_cobro(ref):
    clave = nueva_clave()

    def pedir():
        with httpx.Client(base_url=BASE_URL, timeout=30) as c:
            return c.post("/cobros", json={"referencia": ref, "monto": 5990},
                          headers={"Idempotency-Key": clave})

    respuestas = _en_paralelo(pedir, PARALELOS)

    codigos = [r.status_code for r in respuestas]
    assert codigos.count(201) == 1, codigos
    assert set(codigos) <= {200, 201}, codigos
    assert len({r.json()["id"] for r in respuestas}) == 1


@pytest.mark.concurrencia
def test_mismo_webhook_en_paralelo_se_procesa_una_sola_vez(api, ref):
    api.post("/cobros", json={"referencia": ref, "monto": 5990},
             headers={"Idempotency-Key": nueva_clave()})
    evento = f"evt-par-{ref}"

    def avisar():
        with httpx.Client(base_url=BASE_URL, timeout=30) as c:
            return enviar_evento(c, ref, "pago.aprobado", evento_id=evento)

    respuestas = _en_paralelo(avisar, PARALELOS)

    assert all(r.status_code == 200 for r in respuestas), [r.status_code for r in respuestas]
    procesados = [r for r in respuestas if r.json()["procesado"]]
    assert len(procesados) == 1
    assert api.get(f"/cobros/{ref}").json()["estado"] == "pagado"


@pytest.mark.concurrencia
def test_aprobacion_y_rechazo_simultaneos_dejan_un_estado_coherente(api, ref):
    api.post("/cobros", json={"referencia": ref, "monto": 5990},
             headers={"Idempotency-Key": nueva_clave()})

    def avisar(tipo):
        with httpx.Client(base_url=BASE_URL, timeout=30) as c:
            return enviar_evento(c, ref, tipo)

    with ThreadPoolExecutor(max_workers=2) as pool:
        r1, r2 = pool.map(avisar, ["pago.aprobado", "pago.rechazado"])

    # Exactamente uno gana; el otro encuentra una transición inválida.
    assert sorted([r1.status_code, r2.status_code]) == [200, 409]
    assert api.get(f"/cobros/{ref}").json()["estado"] in {"pagado", "rechazado"}
