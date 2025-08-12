"""
Módulo `biomass_generator`

Define a classe `BiomassGenerator`, que representa uma unidade térmica movida a biomassa,
baseada na arquitetura moderna com múltiplos combustíveis (FuelData, FuelCostCurve).

Autor: Giovani Santiago Junqueira
"""

__author__ = "Giovani Santiago Junqueira"

from dataclasses import dataclass
import warnings
from electric_models.generation.thermal import FuelCostCurve, ThermalGenerator


@dataclass(kw_only=True)
class BiomassGenerator(ThermalGenerator):
    """
    Gerador térmico movido a biomassa.

    Esta versão utiliza a nova arquitetura com múltiplos combustíveis,
    mas por padrão é inicializado apenas com biomassa.

    Aplicações:
        - Análises de emissões com biocombustíveis.
        - Modelagem de fontes renováveis despacháveis.
        - Estudos de confiabilidade com matriz diversificada.
    """

    def __post_init__(self):
        """
        Inicializa e valida o gerador de biomassa com base em regras explícitas:
        - Só aceita combustível chamado 'biomass'.
        - Nenhum preenchimento automático fora desse nome.
        - Preenche dados faltantes somente se o combustível for 'biomass'.
        """

        if "biomass" in self.fuels:
            biomass = self.fuels["biomass"]
            if biomass.pmin is None:
                biomass.pmin = 0.0
            if biomass.qmin is None:
                biomass.qmin = 0.0
            if biomass.pmax is None or biomass.pmax <= 0:
                biomass.pmax = 9999
                warnings.warn(f"[{self.id}] pmax não definido para 'biomass'. Usando valor "
                              "padrão 9999.", UserWarning)
            if biomass.qmax is None or biomass.qmax <= 0:
                biomass.qmax = 9999
                warnings.warn(f"[{self.id}] qmax não definido para 'biomass'. Usando valor "
                              "padrão 9999.", UserWarning)
            if biomass.emission is None:
                biomass.emission = 0.0
            if biomass.cost_curve is None:
                biomass.cost_curve = FuelCostCurve(a=0.0, b=0.0, c=0.0, e=0.0, f=0.0,
                    p_min=biomass.pmin)
        else:
            raise ValueError(f"[{self.id}] BiomassGenerator requer que o combustível tenha "
                             f"name='biomass'.")

        self.add_fuel(biomass)
        super().__post_init__()
