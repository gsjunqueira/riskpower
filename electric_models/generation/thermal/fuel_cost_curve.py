"""
Módulo `fuel_cost_curve`

Define a classe FuelCostCurve, que representa a função de custo de geração
associada a um combustível térmico. A função inclui termos quadráticos e,
opcionalmente, o efeito de ponto de válvula (valve-point loading).

Classes:
    FuelCostCurve: Representa a equação de custo de geração térmica.

Autor: Giovani Santiago Junqueira
"""

__author__ = "Giovani Santiago Junqueira"

from dataclasses import dataclass, fields
from typing import Any
from math import sin

@dataclass(frozen=True)
class FuelCostCurve:
    """
    Representa a curva de custo de um combustível com base na potência gerada.

    Custo é modelado como: C(p) = a + b·p + c·p² + |e · sin(f · (Pmin - p))|

    Atributos:
        a, b, c (float): Coeficientes da função quadrática.
        e, f (float): Parâmetros do efeito de ponto de válvula.
        p_min (float): Potência mínima associada ao efeito de ponto de válvula.
    """
    a: float = 0.0
    b: float = 0.0
    c: float = 0.0
    e: float = 0.0
    f: float = 0.0
    p_min: float = 0.0

    def compute(self, p: float) -> float:
        """
        Calcula o custo de geração para uma determinada potência.

        Args:
            p (float): Potência gerada.

        Returns:
            float: Custo de geração.
        """
        base = self.a + self.b * p + self.c * p ** 2
        ripple = abs(self.e * sin(self.f * (self.p_min - p))) if self.e and self.f else 0
        return base + ripple

    @classmethod
    def from_data(cls, data: dict[str, Any], fallback_pmin: float = 0.0) -> "FuelCostCurve":
        """
        Cria uma instância da curva a partir de um dicionário com possíveis parâmetros.
        Campos ausentes são preenchidos com os valores padrão.
        """
        if not isinstance(data, dict):
            raise TypeError("Esperado dicionário como entrada.")

        valid_fields = {f.name for f in fields(cls)}
        filtered_data = {k: v for k, v in data.items() if k in valid_fields}
        if "p_min" not in filtered_data:
            filtered_data["p_min"] = fallback_pmin

        return cls(**filtered_data)
