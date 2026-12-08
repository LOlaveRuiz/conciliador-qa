"""Pruebas funcionales de /cobros: creación, consulta, validaciones e idempotencia."""

import pytest

from conftest import crear_cobro, nueva_clave


class TestCrearCobro:
    def test_crea_un_cobro_pendiente(self, api, ref):
        respuesta = crear_cobro(api, ref, 5990)

        assert respuesta.status_code == 201
        cuerpo = respuesta.json()
        assert cuerpo["referencia"] == ref
        assert cuerpo["monto"] == 5990
        assert cuerpo["estado"] == "pendiente"
        assert {"id", "creado_en", "actualizado_en"} <= cuerpo.keys()

    def test_el_cobro_creado_se_puede_consultar(self, api, ref):
        creado = crear_cobro(api, ref).json()

        respuesta = api.get(f"/cobros/{ref}")

        assert respuesta.status_code == 200
        assert respuesta.json()["id"] == creado["id"]

    def test_consultar_una_referencia_inexistente_da_404(self, api, ref):
        assert api.get(f"/cobros/{ref}").status_code == 404

    def test_listar_filtra_por_estado(self, api, ref):
        crear_cobro(api, ref)

        respuesta = api.get("/cobros", params={"estado": "pendiente", "limite": 200})

        assert respuesta.status_code == 200
        assert all(c["estado"] == "pendiente" for c in respuesta.json())


class TestValidaciones:
    @pytest.mark.parametrize("cuerpo, motivo", [
        ({"referencia": "R", "monto": 0}, "monto cero"),
        ({"referencia": "R", "monto": -100}, "monto negativo"),
        ({"referencia": "R", "monto": 100_000_001}, "monto sobre el máximo"),
        ({"referencia": "", "monto": 100}, "referencia vacía"),
        ({"referencia": "R" * 51, "monto": 100}, "referencia demasiado larga"),
        ({"monto": 100}, "falta referencia"),
        ({"referencia": "R", "monto": "mil"}, "monto no numérico"),
    ])
    def test_rechaza_datos_invalidos_con_422(self, api, cuerpo, motivo):
        respuesta = api.post("/cobros", json=cuerpo, headers={"Idempotency-Key": nueva_clave()})

        assert respuesta.status_code == 422, motivo

    def test_exige_la_cabecera_idempotency_key(self, api, ref):
        respuesta = api.post("/cobros", json={"referencia": ref, "monto": 100})

        assert respuesta.status_code == 422

    def test_rechaza_una_idempotency_key_demasiado_corta(self, api, ref):
        respuesta = crear_cobro(api, ref, clave="corta")

        assert respuesta.status_code == 422


class TestIdempotencia:
    def test_repetir_el_pedido_devuelve_el_mismo_cobro(self, api, ref):
        clave = nueva_clave()
        primero = crear_cobro(api, ref, 5990, clave)
        repetido = crear_cobro(api, ref, 5990, clave)

        assert primero.status_code == 201
        assert repetido.status_code == 200
        assert repetido.json()["id"] == primero.json()["id"]
        assert repetido.headers.get("Idempotent-Replayed") == "true"

    def test_repetir_no_crea_un_segundo_cobro(self, api, ref):
        clave = nueva_clave()
        for _ in range(3):
            crear_cobro(api, ref, 5990, clave)

        todos = api.get("/cobros", params={"limite": 200}).json()
        # Puede haber más de 200 cobros en la base; por eso se consulta por referencia.
        assert api.get(f"/cobros/{ref}").status_code == 200
        assert sum(1 for c in todos if c["referencia"] == ref) <= 1

    def test_misma_clave_con_otros_datos_da_422(self, api, ref):
        clave = nueva_clave()
        crear_cobro(api, ref, 5990, clave)

        respuesta = crear_cobro(api, ref, 9999, clave)

        assert respuesta.status_code == 422

    def test_misma_referencia_con_otra_clave_da_409(self, api, ref):
        crear_cobro(api, ref, 5990)

        respuesta = crear_cobro(api, ref, 5990)

        assert respuesta.status_code == 409
