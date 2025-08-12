"""
Módulo `gas_generator`

Define a classe `GasGenerator`, que representa um gerador térmico a gás natural.
Herdeiro de `ThermalGenerator`, define o tipo de combustível como "gas".

Autor: Giovani Santiago Junqueira
"""

__author__ = "Giovani Santiago Junqueira"

from dataclasses import dataclass
import warnings
from electric_models.generation.thermal import FuelCostCurve, ThermalGenerator


@dataclass(kw_only=True)
class GasGenerator(ThermalGenerator):
    """
    Gerador térmico movido a gás natural.

    Herda todos os atributos de `ThermalGenerator`. O campo `comb` é automaticamente
    definido como `"gas"` para indicar o tipo de combustível.

    Aplicações:
        - Despacho térmico com baixa emissão de CO₂.
        - Análise de confiabilidade em sistemas com geração distribuída.
        - Modelagem de transição energética com térmicas flexíveis.
    """

    def __post_init__(self):
        """
        Inicializa o gerador com tipo de combustível 'gas', preenchendo dados
        faltantes com defaults seguros.

        - Só aceita combustível chamado 'gas'.
        - Preenche `pmin`, `pmax`, `qmin`, `qmax`, `emission` e `cost_curve`, se ausentes.
        - Adiciona o combustível ao dicionário `fuels`.
        - Executa validações padrão da superclasse.
        """
        if "gas" in self.fuels:
            gas = self.fuels["gas"]
            if gas.pmin is None:
                gas.pmin = 0.0
            if gas.qmin is None:
                gas.qmin = 0.0
            if gas.pmax is None or gas.pmax <= 0:
                gas.pmax = 9999
                warnings.warn(f"[{self.id}] pmax não definido para 'gas'. Usando valor "
                              "padrão 9999.", UserWarning)
            if gas.qmax is None or gas.qmax <= 0:
                gas.qmax = 9999
                warnings.warn(f"[{self.id}] qmax não definido para 'gas'. Usando valor "
                              "padrão 9999.", UserWarning)
            if gas.emission is None:
                gas.emission = 0.0
            if gas.cost_curve is None:
                gas.cost_curve = FuelCostCurve(
                    a=0.0, b=0.0, c=0.0, e=0.0, f=0.0, p_min=gas.pmin
                )
        else:
            raise ValueError(f"[{self.id}] GasGenerator requer que o combustível tenha "
                             f"name='gas'.")

        self.comb = "gas"
        self.add_fuel(gas)
        super().__post_init__()
