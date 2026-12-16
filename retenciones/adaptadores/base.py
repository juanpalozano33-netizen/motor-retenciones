"""Contrato que cumple cada adaptador de software contable.

El motor no sabe de dónde vienen los datos: solo recibe Movimientos y
nombres de cuentas. Para conectar un software nuevo basta con escribir
una clase que implemente estos dos métodos.

Adaptadores previstos:
- archivo_auxiliar_xls: libro auxiliar exportado a Excel (EMPOCABAL hoy).
- api (Siigo, Alegra...): consulta de comprobantes por API REST.
- sql: consulta directa a la base del software, con un usuario de solo lectura.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date

from ..modelos import Movimiento


class AdaptadorContable(ABC):
    @abstractmethod
    def movimientos(self, desde: date, hasta: date) -> list[Movimiento]:
        """Líneas del auxiliar del periodo."""

    @abstractmethod
    def nombres_cuentas(self) -> dict[str, str]:
        """Plan de cuentas: código -> nombre."""
