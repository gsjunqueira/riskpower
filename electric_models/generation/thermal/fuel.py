"""
Módulo `fuel`

Define a classe `FuelData`, que representa os dados técnicos e operacionais
de um combustível utilizado por geradores térmicos. Cada combustível possui
seus próprios limites de operação, curva de custo, e parâmetros ambientais.

Autor: Giovani Santiago Junqueira
"""

__author__ = "Giovani Santiago Junqueira"

from dataclasses import dataclass, field
from typing import Optional, Any
import warnings
from electric_models.generation.thermal import FuelCostCurve

@dataclass(kw_only=True)
class FuelData:
    """
    Representa um combustível com características técnicas completas.

    Atributos:
        name (str): Nome do combustível (ex: 'diesel', 'gas', 'biomass').
        pmin (float): Potência ativa mínima permitida (MW).
        pmax (float): Potência ativa máxima permitida (MW).
        qmin (float): Potência reativa mínima permitida (MVAr).
        qmax (float): Potência reativa máxima permitida (MVAr).
        cost_curve (FuelCostCurve): Curva de custo associada ao combustível.
        emission (Optional[float]): Emissão específica (ex: kg CO₂/MWh).
    """

    name: str
    pmin: Optional[float] = None
    pmax: float = None
    qmin: float = None
    qmax: float = None
    cost_curve: Optional[FuelCostCurve] = None
    curve_params: dict[str, Any] = field(default_factory=dict)
    emission: Optional[float] = None

    def validate_operation(self, p: float, q: float) -> None:
        """
        Verifica se os valores de potência ativa e reativa estão dentro dos limites permitidos.

        Args:
            p (float): Potência ativa (MW).
            q (float): Potência reativa (MVAr).

        Raises:
            ValueError: Se qualquer valor estiver fora dos limites definidos.
        """
        if not self.pmin <= p <= self.pmax:
            raise ValueError(f"Potência ativa {p:.2f} MW fora dos limites "
                             f"[{self.pmin}, {self.pmax}] MW.")
        if not self.qmin <= q <= self.qmax:
            raise ValueError(f"Potência reativa {q:.2f} MVAr fora dos limites "
                             f"[{self.qmin}, {self.qmax}] MVAr.")

    def compute_cost(self, p: float) -> float:
        """
        Calcula o custo de geração associado à potência ativa fornecida.

        Args:
            p (float): Potência ativa (MW).

        Returns:
            float: Custo de geração (monetário).

        Raises:
            ValueError: Se `p` estiver fora dos limites permitidos.
        """
        if not self.pmin <= p <= self.pmax:
            raise ValueError(f"Potência ativa {p:.2f} MW fora dos limites "
                             f"[{self.pmin}, {self.pmax}] MW.")
        return self.cost_curve.compute(p)

    def __post_init__(self):
        """
        Inicializa os campos ausentes com valores padrão seguros, evitando falhas
        por comparação com None durante as operações do modelo.

        Regras de preenchimento:
        - `pmin`: default 0.0, se não informado.
        - `pmax`: default 9999.0, se não informado. Um alerta é emitido.
        - `qmin` e `qmax`: default 0.0, independentemente do tipo de fluxo (DC ou AC).
        - `cost_curve`: instanciada automaticamente via `curve_params`, se não fornecida.

        Nota:
            Valores preenchidos automaticamente são assumidos como operacionais,
            mas recomenda-se revisão nos casos em que `pmax` ou curva de custo forem
            definidos por default.
        """
        if self.pmin is None:
            self.pmin = 0.0
        if self.pmax is None:
            self.pmax = 9999.0
            warnings.warn(f"[{self.name}] 'pmax' não definido. Valor padrão 9999.0 será "
                          f"utilizado.", UserWarning)
        if self.qmin is None:
            self.qmin = 0.0
        if self.qmax is None:
            self.qmax = 0.0
        if self.cost_curve is not None and self.curve_params:
            warnings.warn(f"[{self.name}] 'cost_curve' informado diretamente. 'curve_params' "
                          f"será ignorado.", UserWarning)
        if self.cost_curve is None:
            self.cost_curve = FuelCostCurve.from_data(self.curve_params,
                                                      fallback_pmin=self.pmin or 0.0)
