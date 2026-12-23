"""Motor de inferencia. No contiene ningún conocimiento sobre coches.

- Hacia delante: de las respuestas a los diagnósticos, con factores de certeza.
- Hacia atrás: de los diagnósticos aún posibles a la siguiente pregunta útil.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .base import BaseConocimiento, Condicion, Regla

UMBRAL_ACTIVACION = 0.2
UMBRAL_DIAGNOSTICO = 0.3
DESCONOCIDO = "desconocido"


@dataclass(frozen=True)
class Respuesta:
    valor: str
    certeza: float = 1.0


@dataclass(frozen=True)
class Disparo:
    """Una regla aplicada: con qué hechos y qué efecto tuvo."""

    orden: int
    regla: Regla
    hechos: tuple[tuple[str, str, float], ...]
    fc_condiciones: float
    fc_aportado: float
    fc_antes: float
    fc_despues: float


@dataclass
class Resultado:
    certezas: dict[str, float] = field(default_factory=dict)
    traza: list[Disparo] = field(default_factory=list)
    diagnosticos: list[tuple[str, float]] = field(default_factory=list)


def combinar(a: float, b: float) -> float:
    """Combina dos certezas sobre la misma conclusión (modelo de MYCIN)."""
    if a >= 0 and b >= 0:
        return a + b * (1 - a)
    if a < 0 and b < 0:
        return a + b * (1 + a)
    return (a + b) / (1 - min(abs(a), abs(b)))


class Motor:
    def __init__(self, base: BaseConocimiento):
        self.base = base

    def inferir(self, respuestas: dict[str, Respuesta]) -> Resultado:
        """Encadenamiento hacia delante hasta que no quede ninguna regla aplicable."""
        resultado = Resultado()
        pendientes = list(self.base.reglas)
        while True:
            conflicto = []
            for regla in pendientes:
                hechos = self._evaluar(regla, respuestas, resultado.certezas)
                if hechos is not None:
                    conflicto.append((regla, hechos))
            if not conflicto:
                break
            regla, hechos = min(conflicto, key=lambda par: self._prioridad(par[0]))
            pendientes.remove(regla)
            self._disparar(regla, hechos, resultado)

        resultado.diagnosticos = sorted(
            (
                (d, resultado.certezas[d])
                for d in self.base.diagnosticos
                if resultado.certezas.get(d, 0) >= UMBRAL_DIAGNOSTICO
            ),
            key=lambda par: -par[1],
        )
        return resultado

    def _prioridad(self, regla: Regla):
        """Resolución de conflictos: nivel, especificidad, certeza e identificador.

        El nivel va primero para que una deducción intermedia tenga su certeza
        definitiva antes de que otra regla la utilice.
        """
        return (
            self.base.niveles[regla.id],
            -len(regla.condiciones),
            -abs(regla.fc),
            regla.id,
        )

    def _evaluar(self, regla, respuestas, certezas):
        hechos = []
        for c in regla.condiciones:
            if c.variable in self.base.intermedios:
                valor, certeza = "si", certezas.get(c.variable, 0)
            else:
                r = respuestas.get(c.variable)
                if r is None or r.valor not in c.valores:
                    return None
                valor, certeza = r.valor, r.certeza
            if certeza < UMBRAL_ACTIVACION:
                return None
            hechos.append((c.variable, valor, certeza))
        return tuple(hechos)

    @staticmethod
    def _disparar(regla: Regla, hechos, resultado: Resultado) -> None:
        fc_condiciones = min(certeza for _, _, certeza in hechos)
        aportado = fc_condiciones * regla.fc
        antes = resultado.certezas.get(regla.conclusion, 0.0)
        despues = combinar(antes, aportado)
        resultado.certezas[regla.conclusion] = despues
        resultado.traza.append(
            Disparo(
                len(resultado.traza) + 1, regla, hechos,
                fc_condiciones, aportado, antes, despues,
            )
        )

    def reglas_viables(self, respuestas: dict[str, Respuesta]) -> list[Regla]:
        """Reglas que todavía podrían contribuir a algún diagnóstico."""
        viables = [
            r for r in self.base.reglas
            if not any(self._contradice(c, respuestas) for c in r.condiciones)
        ]
        while True:
            deducibles = {r.conclusion for r in viables if r.fc > 0}
            necesarios = {c.variable for r in viables for c in r.condiciones}
            quedan = [
                r for r in viables
                if all(
                    c.variable not in self.base.intermedios or c.variable in deducibles
                    for c in r.condiciones
                )
                and (r.conclusion in self.base.diagnosticos or r.conclusion in necesarios)
            ]
            if len(quedan) == len(viables):
                return quedan
            viables = quedan

    @staticmethod
    def _contradice(c: Condicion, respuestas: dict[str, Respuesta]) -> bool:
        r = respuestas.get(c.variable)
        return r is not None and r.valor not in c.valores

    def siguiente_pregunta(self, respuestas: dict[str, Respuesta]) -> str | None:
        """Encadenamiento hacia atrás: primera pregunta que aún puede aportar algo."""
        utiles = {
            c.variable for r in self.reglas_viables(respuestas) for c in r.condiciones
        }
        for variable in self.base.preguntas:
            if variable in utiles and variable not in respuestas:
                return variable
        return None
