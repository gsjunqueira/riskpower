"""
Módulo `diesel_generator`

Define a classe `DieselGenerator`, que representa uma usina termoelétrica a óleo diesel.
Essa classe estende `ThermalGenerator` e fixa o campo `comb` como `"diesel"` para
identificar explicitamente o tipo de combustível utilizado.

Autor: Giovani Santiago Junqueira
"""

__author__ = "Giovani Santiago Junqueira"

from dataclasses import dataclass
import warnings
from electric_models.generation.thermal import FuelCostCurve, ThermalGenerator


@dataclass(kw_only=True)
class DieselGenerator(ThermalGenerator):
    """
    Representa um gerador térmico movido a óleo diesel.

    Herda todos os atributos da classe base `ThermalGenerator`,
    fixando o campo `comb = "diesel"` para permitir diferenciação
    por combustível em modelagens de despacho e emissões.

    Aplicações:
        - Sistemas isolados ou de backup
        - Despacho térmico emergencial
        - Análise de emissões e custo por tipo de combustível
    """

    def __post_init__(self):
        """
        Inicializa o gerador como sendo do tipo diesel, validando e preenchendo
        dados faltantes do combustível 'diesel', se necessário.

        - Só aceita combustível com nome 'diesel'.
        - Preenche `pmin`, `pmax`, `qmin`, `qmax`, `emission` e `cost_curve`, se ausentes.
        - Adiciona o combustível ao dicionário `fuels`.
        - Executa validações da superclasse.
        """
        if "diesel" in self.fuels:
            diesel = self.fuels["diesel"]
            if diesel.pmin is None:
                diesel.pmin = 0.0
            if diesel.qmin is None:
                diesel.qmin = 0.0
            if diesel.pmax is None or diesel.pmax <= 0:
                diesel.pmax = 9999
                warnings.warn(f"[{self.id}] pmax não definido para 'diesel'. Usando valor "
                              "padrão 9999.", UserWarning)
            if diesel.qmax is None or diesel.qmax <= 0:
                diesel.qmax = 9999
                warnings.warn(f"[{self.id}] qmax não definido para 'diesel'. Usando valor "
                              "padrão 9999.", UserWarning)
            if diesel.emission is None:
                diesel.emission = 0.0
            if diesel.cost_curve is None:
                diesel.cost_curve = FuelCostCurve(
                    a=0.0, b=0.0, c=0.0, e=0.0, f=0.0, p_min=diesel.pmin
                )
        else:
            raise ValueError(f"[{self.id}] DieselGenerator requer que o combustível tenha "
                             f"name='diesel'.")

        self.comb = "diesel"
        self.add_fuel(diesel)
        super().__post_init__()
