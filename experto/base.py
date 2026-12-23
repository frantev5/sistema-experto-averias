"""Carga y verificación de la base de conocimiento.

El conocimiento vive en `conocimiento/*.json`. Este módulo lo convierte en
objetos y comprueba que sea coherente antes de que el motor lo use.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

CARPETA = Path(__file__).resolve().parent.parent / "conocimiento"
GRAVEDADES = ("parar", "pronto", "revisar", "normal")
BOOLEANOS = {"si": "Sí", "no": "No"}


class ErrorConocimiento(ValueError):
    """La base de conocimiento contiene una incoherencia."""


@dataclass(frozen=True)
class Condicion:
    variable: str
    valores: tuple[str, ...]


@dataclass(frozen=True)
class Regla:
    id: str
    condiciones: tuple[Condicion, ...]
    conclusion: str
    fc: float
    explicacion: str
    fuentes: tuple[str, ...]


@dataclass(frozen=True)
class Pregunta:
    id: str
    texto: str
    hecho: str
    opciones: dict[str, str]
    ayuda: str = ""
    booleana: bool = False


@dataclass(frozen=True)
class Diagnostico:
    id: str
    nombre: str
    descripcion: str
    gravedad: str
    accion: str


@dataclass(frozen=True)
class BaseConocimiento:
    preguntas: dict[str, Pregunta]
    intermedios: dict[str, str]
    diagnosticos: dict[str, Diagnostico]
    reglas: tuple[Regla, ...]
    fuentes: dict[str, dict]
    niveles: dict[str, int] = field(default_factory=dict)

    def texto_hecho(self, variable: str, valor: str = "si") -> str:
        """Expresa un hecho en lenguaje natural."""
        if variable in self.intermedios:
            return self.intermedios[variable]
        if variable in self.diagnosticos:
            return self.diagnosticos[variable].nombre
        pregunta = self.preguntas[variable]
        return f"{pregunta.hecho}: {pregunta.opciones[valor].lower()}"

    def texto_condicion(self, condicion: Condicion) -> str:
        if condicion.variable in self.intermedios:
            return self.intermedios[condicion.variable]
        pregunta = self.preguntas[condicion.variable]
        opciones = " o ".join(pregunta.opciones[v].lower() for v in condicion.valores)
        return f"{pregunta.hecho}: {opciones}"


def _leer(carpeta: Path, nombre: str):
    return json.loads((carpeta / nombre).read_text(encoding="utf-8"))


def _condicion(variable: str, valor) -> Condicion:
    valores = tuple(valor) if isinstance(valor, list) else (valor,)
    return Condicion(variable, valores)


def cargar(carpeta: Path = CARPETA) -> BaseConocimiento:
    preguntas = {}
    for p in _leer(carpeta, "preguntas.json"):
        booleana = "opciones" not in p
        preguntas[p["id"]] = Pregunta(
            id=p["id"],
            texto=p["texto"],
            hecho=p["hecho"],
            opciones=BOOLEANOS if booleana else p["opciones"],
            ayuda=p.get("ayuda", ""),
            booleana=booleana,
        )

    conclusiones = _leer(carpeta, "conclusiones.json")
    diagnosticos = {
        clave: Diagnostico(id=clave, **datos)
        for clave, datos in conclusiones["diagnosticos"].items()
    }
    reglas = tuple(
        Regla(
            id=r["id"],
            condiciones=tuple(_condicion(k, v) for k, v in r["si"].items()),
            conclusion=r["entonces"],
            fc=r["fc"],
            explicacion=r["explicacion"],
            fuentes=tuple(r["fuentes"]),
        )
        for r in _leer(carpeta, "reglas.json")
    )
    base = BaseConocimiento(
        preguntas=preguntas,
        intermedios=conclusiones["intermedios"],
        diagnosticos=diagnosticos,
        reglas=reglas,
        fuentes=_leer(carpeta, "fuentes.json"),
    )
    verificar(base)
    base.niveles.update(calcular_niveles(base))
    return base


def verificar(base: BaseConocimiento) -> None:
    """Detecta referencias rotas, duplicados y reglas redundantes."""
    ids: set[str] = set()
    firmas: dict[tuple, str] = {}
    for r in base.reglas:
        if r.id in ids:
            raise ErrorConocimiento(f"Identificador de regla repetido: {r.id}")
        ids.add(r.id)
        if not r.condiciones:
            raise ErrorConocimiento(f"{r.id}: no tiene condiciones")
        if not -1 < r.fc < 1 or r.fc == 0:
            raise ErrorConocimiento(f"{r.id}: factor de certeza fuera de rango")
        if r.conclusion not in base.intermedios and r.conclusion not in base.diagnosticos:
            raise ErrorConocimiento(f"{r.id}: conclusión desconocida '{r.conclusion}'")
        for c in r.condiciones:
            if c.variable in base.intermedios:
                validos = {"si"}
            elif c.variable in base.preguntas:
                validos = set(base.preguntas[c.variable].opciones)
            else:
                raise ErrorConocimiento(f"{r.id}: hecho desconocido '{c.variable}'")
            if not set(c.valores) <= validos:
                raise ErrorConocimiento(f"{r.id}: valor no válido en '{c.variable}'")
        for f in r.fuentes:
            if f not in base.fuentes:
                raise ErrorConocimiento(f"{r.id}: fuente desconocida '{f}'")
        firma = (frozenset(r.condiciones), r.conclusion)
        if firma in firmas:
            raise ErrorConocimiento(f"{r.id} repite la regla {firmas[firma]}")
        firmas[firma] = r.id

    for d in base.diagnosticos.values():
        if d.gravedad not in GRAVEDADES:
            raise ErrorConocimiento(f"{d.id}: gravedad desconocida '{d.gravedad}'")

    concluidas = {r.conclusion for r in base.reglas}
    usadas = {c.variable for r in base.reglas for c in r.condiciones}
    sueltos = (set(base.intermedios) | set(base.diagnosticos)) - concluidas
    sueltos |= (set(base.intermedios) | set(base.preguntas)) - usadas
    if sueltos:
        raise ErrorConocimiento(f"Elementos que ninguna regla usa: {sorted(sueltos)}")


def calcular_niveles(base: BaseConocimiento) -> dict[str, int]:
    """Nivel de cada regla: 1 si solo usa síntomas, más alto si usa deducciones.

    Lanza un error si las reglas forman un ciclo.
    """
    productoras: dict[str, list[Regla]] = {}
    for r in base.reglas:
        productoras.setdefault(r.conclusion, []).append(r)
    niveles: dict[str, int] = {}
    en_curso: set[str] = set()

    def nivel(regla: Regla) -> int:
        if regla.id in niveles:
            return niveles[regla.id]
        if regla.id in en_curso:
            raise ErrorConocimiento(f"Ciclo de inferencia en {regla.id}")
        en_curso.add(regla.id)
        previos = [
            nivel(p)
            for c in regla.condiciones
            if c.variable in base.intermedios
            for p in productoras[c.variable]
        ]
        en_curso.remove(regla.id)
        niveles[regla.id] = 1 + max(previos, default=0)
        return niveles[regla.id]

    for r in base.reglas:
        nivel(r)
    return niveles
