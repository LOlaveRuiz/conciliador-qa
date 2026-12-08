"""Errores reales que encontró esta suite, para que no vuelvan a aparecer.

Los cuatro los encontró Schemathesis generando datos que una persona no habría probado a mano.
"""


def test_un_desde_gigante_no_rompe_la_api(api):
    # Antes: 500. El número no cabe en un BIGINT de PostgreSQL.
    respuesta = api.get("/cobros", params={"desde": 9223372036854775808})

    assert respuesta.status_code == 422


def test_una_referencia_con_caracter_nulo_no_rompe_la_api(api):
    # Antes: 500. PostgreSQL no acepta \u0000 dentro de un texto.
    respuesta = api.post("/cobros", json={"referencia": "ORD\u00001", "monto": 1000},
                         headers={"Idempotency-Key": "key-caracter-nulo-01"})

    assert respuesta.status_code == 422


def test_se_aceptan_referencias_con_tildes(api, ref):
    respuesta = api.post("/cobros", json={"referencia": f"Ñandú-{ref[-6:]}", "monto": 1000},
                         headers={"Idempotency-Key": f"key-{ref}"})

    assert respuesta.status_code == 201


def test_un_monto_booleano_no_crea_un_cobro(api, ref):
    # Antes: 201 con monto 1. Pydantic convertía true en 1 sin avisar.
    respuesta = api.post("/cobros", json={"referencia": ref, "monto": True},
                         headers={"Idempotency-Key": f"key-{ref}"})

    assert respuesta.status_code == 422


def test_un_monto_en_texto_no_se_convierte(api, ref):
    respuesta = api.post("/cobros", json={"referencia": ref, "monto": "5990"},
                         headers={"Idempotency-Key": f"key-{ref}"})

    assert respuesta.status_code == 422


def test_un_csv_mal_formado_da_422_y_no_500(api):
    # Antes: 500. Un retorno de carro suelto hacía fallar al lector de CSV.
    respuesta = api.post("/conciliaciones",
                         files={"archivo": ("r.csv", b"referencia,monto\n\r\x00\r\n", "text/csv")})

    assert respuesta.status_code == 422
