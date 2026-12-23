"""Esquemas del razonamiento en formato DOT, para dibujarlos con Graphviz."""

from __future__ import annotations

import json
from textwrap import wrap

from .base import BaseConocimiento
from .explicacion import disparos_relevantes
from .motor import Motor, Respuesta, Resultado

HECHO = 'shape=box style="rounded,filled" fillcolor="#1d2721" color="#4a5a50" fontcolor="#eef2ec"'
REGLA = 'shape=plain fontcolor="#b4c0b6"'
DEDUCCION = 'shape=box style="rounded,filled" fillcolor="#090d0b" color="#ffb238" fontcolor="#ffc566"'
AVERIA = 'shape=box style="rounded,filled" fillcolor="#ffb238" color="#ffb238" fontcolor="#1b1200"'
PASO = HECHO
EN_CONTRA = 'style=dashed color="#ff8f7a"'


def _grafo(lineas: list[str], sentido: str = "LR", separacion: float = 0.18, salto: float = 0.55) -> str:
    cabecera = (
        f'digraph {{ rankdir={sentido} bgcolor="transparent" nodesep={separacion} ranksep={salto} '
        'node [fontname="Archivo, Arial, sans-serif" fontsize=14 margin="0.16,0.09"] '
        'edge [color="#8a9a90" arrowsize=0.7 fontname="Archivo, Arial, sans-serif" '
        'fontsize=12 fontcolor="#b4c0b6"]'
    )
    return "\n".join([cabecera, *lineas, "}"])


def _nodo(clave: str, texto: str, estilo: str, ancho: int = 26) -> str:
    etiqueta = json.dumps("\n".join(wrap(texto, ancho)), ensure_ascii=False)
    return f"{json.dumps(clave)} [label={etiqueta} {estilo}]"


def _flecha(origen: str, destino: str, estilo: str = "") -> str:
    return f"{json.dumps(origen)} -> {json.dumps(destino)} [{estilo}]"


def _estilo(base: BaseConocimiento, clave: str) -> str:
    if clave in base.diagnosticos:
        return AVERIA
    return DEDUCCION if clave in base.intermedios else HECHO


def funcionamiento() -> str:
    """Las piezas del sistema y cómo se pasan la información."""
    return _grafo([
        _nodo("respuestas", "Tus respuestas (base de hechos)", PASO),
        _nodo("reglas", "Reglas SI-ENTONCES (base de conocimiento)", PASO),
        _nodo("motor", "Motor de inferencia", DEDUCCION),
        _nodo("averia", "Avería y certeza", AVERIA),
        _nodo("porque", "Explicación: qué reglas se han usado", PASO),
        _flecha("respuestas", "motor"),
        _flecha("reglas", "motor"),
        _flecha("motor", "respuestas", 'label="siguiente pregunta" constraint=false'),
        _flecha("motor", "averia"),
        _flecha("averia", "porque"),
    ], separacion=0.5)


def mapa(motor: Motor, problema: str) -> str:
    """Qué síntomas llevan a qué averías para un problema principal."""
    base = motor.base
    nodos: dict[str, str] = {}
    flechas: dict[tuple[str, str], str] = {}
    for r in motor.reglas_viables({"problema": Respuesta(problema)}):
        nodos[r.conclusion] = base.texto_hecho(r.conclusion)
        for c in r.condiciones:
            if c.variable == "problema":
                continue
            nodos[c.variable] = (
                base.preguntas[c.variable].hecho if c.variable in base.preguntas
                else base.intermedios[c.variable]
            )
            par = (c.variable, r.conclusion)
            if r.fc > 0:
                flechas[par] = ""
            else:
                flechas.setdefault(par, EN_CONTRA)
    return _grafo([
        *(_nodo(k, t, _estilo(base, k)) for k, t in nodos.items()),
        *(_flecha(a, b, e) for (a, b), e in flechas.items()),
    ])


def razonamiento(base: BaseConocimiento, resultado: Resultado, conclusion: str) -> str:
    """El camino que ha seguido esta consulta: respuestas, reglas y conclusión."""
    lineas = []
    for d in disparos_relevantes(base, resultado, conclusion):
        r = d.regla
        en_contra = "" if r.fc > 0 else EN_CONTRA
        lineas.append(_nodo(r.id, f"{r.id} ({r.fc:+.2f})".replace(".", ","), REGLA))
        lineas.append(_flecha(r.id, r.conclusion, en_contra))
        lineas.append(_nodo(
            r.conclusion,
            f"{base.texto_hecho(r.conclusion)}: {resultado.certezas[r.conclusion] * 100:.0f} %",
            _estilo(base, r.conclusion),
        ))
        for variable, valor, _ in d.hechos:
            if variable == "problema":
                continue
            if variable in base.preguntas:
                lineas.append(_nodo(variable, base.texto_hecho(variable, valor), HECHO, 19))
            lineas.append(_flecha(variable, r.id, en_contra + " arrowhead=none"))
    return _grafo(lineas, sentido="TB", salto=0.3)
