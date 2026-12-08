"""Pruebas de /conciliaciones: cruce entre cobros pagados y el reporte CSV del procesador.

La base puede tener cobros de otros tests, así que cada prueba revisa solo sus propias
referencias dentro del resultado.
"""

import uuid

from conftest import cobro_pagado, crear_cobro


def subir_csv(api, texto: str, nombre: str = "reporte.csv", codificacion: str = "utf-8"):
    return api.post("/conciliaciones",
                    files={"archivo": (nombre, texto.encode(codificacion), "text/csv")})


def diferencias_de(resultado: dict, referencias: set[str]) -> dict[str, dict]:
    return {d["referencia"]: d for d in resultado["diferencias"] if d["referencia"] in referencias}


def test_clasifica_cada_tipo_de_diferencia(api):
    p = f"QA-{uuid.uuid4().hex[:8]}"
    ok, distinto, falta_proc, falta_int = f"{p}-OK", f"{p}-DIF", f"{p}-FP", f"{p}-FI"
    cobro_pagado(api, ok, 5990)
    cobro_pagado(api, distinto, 12000)
    cobro_pagado(api, falta_proc, 3000)
    csv = f"referencia,monto\n{ok},5990\n{distinto},11000\n{falta_int},4100\n"

    respuesta = subir_csv(api, csv)

    assert respuesta.status_code == 200
    difs = diferencias_de(respuesta.json(), {ok, distinto, falta_proc, falta_int})
    assert ok not in difs
    assert difs[distinto]["motivo"] == "monto_distinto"
    assert (difs[distinto]["monto_interno"], difs[distinto]["monto_procesador"]) == (12000, 11000)
    assert difs[falta_proc]["motivo"] == "falta_en_procesador"
    assert difs[falta_int]["motivo"] == "falta_en_interno"


def test_solo_concilia_cobros_pagados(api, ref):
    crear_cobro(api, ref, 5000)  # queda pendiente

    respuesta = subir_csv(api, f"referencia,monto\n{ref},5000\n")

    difs = diferencias_de(respuesta.json(), {ref})
    assert difs[ref]["motivo"] == "falta_en_interno"


def test_acepta_csv_con_bom_de_excel(api, ref):
    cobro_pagado(api, ref, 7000)

    respuesta = subir_csv(api, f"﻿referencia,monto\n{ref},7000\n")

    assert respuesta.status_code == 200
    assert ref not in diferencias_de(respuesta.json(), {ref})


def test_csv_sin_las_columnas_esperadas_da_422(api):
    assert subir_csv(api, "boleta,total\nX,1\n").status_code == 422


def test_archivo_que_no_es_utf8_da_422(api):
    respuesta = subir_csv(api, "referencia,monto\nÑandú,1000\n", codificacion="latin-1")

    assert respuesta.status_code == 422


def test_sin_archivo_da_422(api):
    assert api.post("/conciliaciones").status_code == 422
