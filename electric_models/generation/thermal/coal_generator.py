"""
Módulo `coal_generator`

Define a classe `CoalGenerator`, representando uma unidade termoelétrica movida a carvão mineral.
Herdada de `ThermalGenerator`, esta classe diferencia o tipo de combustível por meio do campo
`comb`.

Autor: Giovani Santiago Junqueira
"""

__author__ = "Giovani Santiago Junqueira"

from dataclasses import dataclass
import warnings
from electric_models.generation.thermal import FuelCostCurve, ThermalGenerator


@dataclass(kw_only=True)
class CoalGenerator(ThermalGenerator):
    """
    Representa um gerador térmico movido a carvão mineral.

    Esta versão utiliza a nova arquitetura com múltiplos combustíveis.
    O combustível principal é automaticamente definido como 'coal',
    com preenchimento de valores padrão se necessário.

    Aplicações:
        - Despacho térmico com discriminação por tipo de combustível.
        - Estudo de emissões atmosféricas e confiabilidade operacional.
    """

    def __post_init__(self):
        """
        Inicializa e valida o gerador de carvão com base em regras explícitas:
        - Só aceita combustível chamado 'coal'.
        - Preenche dados ausentes com valores neutros.
        """
        if "coal" in self.fuels:
            coal = self.fuels["coal"]
            if coal.pmin is None:
                coal.pmin = 0.0
            if coal.qmin is None:
                coal.qmin = 0.0
            if coal.pmax is None or coal.pmax <= 0:
                coal.pmax = 9999
                warnings.warn(f"[{self.id}] pmax não definido para 'coal'. Usando valor "
                              "padrão 9999.", UserWarning)
            if coal.qmax is None or coal.qmax <= 0:
                coal.qmax = 9999
                warnings.warn(f"[{self.id}] qmax não definido para 'coal'. Usando valor "
                              "padrão 9999.", UserWarning)
            if coal.emission is None:
                coal.emission = 0.0
            if coal.cost_curve is None:
                coal.cost_curve = FuelCostCurve(
                    a=0.0, b=0.0, c=0.0,
                    e=0.0, f=0.0,
                    p_min=coal.pmin
                )

        else:
            raise ValueError(f"[{self.id}] CoalGenerator requer que o combustível tenha "
                             "name='coal'.")
        self.add_fuel(coal)
        super().__post_init__()
