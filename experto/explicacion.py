"""Módulo de explicación: responde a «¿por qué?» y «¿por qué me preguntas esto?»."""

from __future__ import annotations

from .base import BaseConocimiento
from .motor import Disparo, Motor, Respuesta, Resultado


def nivel_certeza(fc: float) -> str:
    if fc >= 0.75:
        return "alta"
    if fc >= 0.5:
        return "media"
    return "baja"


def disparos_relevantes(
    base: BaseConocimiento, resultado: Resultado, conclusion: str
) -> list[Disparo]:
    """Reglas que han influido en una conclusión, directa o indirectamente."""
    objetivo = {conclusion}
    relevantes = []
    for d in reversed(resultado.traza):
        if d.regla.conclusion in objetivo:
            relevantes.append(d)
            objetivo |= {v for v, _, _ in d.hechos if v in base.intermedios}
    return relevantes[::-1]


def hechos_relevantes(
    base: BaseConocimiento, resultado: Resultado, conclusion: str
) -> list[tuple[str, float]]:
    """Respuestas del usuario que sostienen una conclusión, sin repetir."""
    vistos: dict[str, float] = {}
    for d in disparos_relevantes(base, resultado, conclusion):
        for variable, valor, certeza in d.hechos:
            if variable in base.preguntas:
                vistos[base.texto_hecho(variable, valor)] = certeza
    return list(vistos.items())


def describir_regla(base: BaseConocimiento, regla) -> str:
    condiciones = " Y ".join(base.texto_condicion(c) for c in regla.condiciones)
    sentido = "" if regla.fc > 0 else "EN CONTRA DE "
    return f"SI {condiciones} ENTONCES {sentido}{base.texto_hecho(regla.conclusion)}"


def motivo_pregunta(
    motor: Motor, respuestas: dict[str, Respuesta], variable: str
) -> list[str]:
    """Diagnósticos que la respuesta a esta pregunta ayudaría a confirmar o descartar."""
    base = motor.base
    viables = motor.reglas_viables(respuestas)
    afectados = {r.conclusion for r in viables if any(c.variable == variable for c in r.condiciones)}
    while True:
        nuevos = {
            r.conclusion for r in viables
            if any(c.variable in afectados for c in r.condiciones)
        } - afectados
        if not nuevos:
            break
        afectados |= nuevos
    return [d.nombre for d in base.diagnosticos.values() if d.id in afectados]
