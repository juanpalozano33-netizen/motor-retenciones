"""Estructuras de datos comunes a todos los adaptadores y al motor."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date


@dataclass
class Movimiento:
    """Una línea del libro auxiliar, venga del software que venga."""

    cuenta: str
    fecha: date
    tipo: str          # tipo de comprobante, p. ej. CP
    comprobante: str
    tercero: str
    concepto: str
    debe: float = 0.0
    haber: float = 0.0
    documento: str = ""
    nit_tercero: str = ""

    @property
    def clave(self) -> tuple[str, str]:
        return (self.tipo, self.comprobante)


@dataclass
class Hallazgo:
    """Resultado de revisar una retención (practicada u omitida)."""

    comprobante: str
    tercero: str
    persona: str               # "Jurídica" | "Natural"
    impuesto: str              # "renta" | "iva" | "ica"
    concepto: str              # honorarios, servicios, compras, ...
    cuenta: str
    tarifa: float | None
    base: float | None
    contabilizada: float
    esperada: float | None
    estado: str                # OK | DIFERENCIA | OMISION | REVISAR
    observacion: str = ""
    norma: str = ""

    @property
    def diferencia(self) -> float | None:
        if self.esperada is None:
            return None
        return self.contabilizada - self.esperada

    @property
    def a_declarar(self) -> float:
        """Lo que va al formulario: lo contabilizado, más las omisiones confirmadas."""
        if self.estado == "OMISION" and self.esperada:
            return self.esperada
        return self.contabilizada


@dataclass
class Resultado:
    cliente: str
    periodo: str
    hallazgos: list[Hallazgo] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    autorretenciones: list[dict] = field(default_factory=list)
