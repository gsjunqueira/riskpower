"""
Módulo `oil_generator`

Define a classe `OilGenerator`, especializada em representar usinas térmicas a óleo
combustível pesado (BPF). Estende `ThermalGenerator` fixando `comb = "oil"` para
diferenciar o tipo de combustível utilizado.

Observação:
    O termo "oil" refere-se aqui ao óleo combustível pesado (BPF), amplamente
    utilizado em grandes termelétricas a vapor ou motores estacionários. Não
    se trata de óleo Diesel automotivo, que seria tratado em outra classe específica.

Autor: Giovani Santiago Junqueira
"""

__author__ = "Giovani Santiago Junqueira"

from dataclasses import dataclass
from electric_models.generation import ThermalGenerator


@dataclass(kw_only=True)
class OilGenerator(ThermalGenerator):
    """
    Gerador térmico movido a óleo combustível pesado (BPF).

    Herda todos os atributos de `ThermalGenerator`, fixando `comb = "oil"`.

    Aplicações:
        - Modelagem de despacho térmico com diferentes combustíveis.
        - Cálculo de emissões, desempenho e custos por tipo de combustível.
    """

    def __post_init__(self):
        """
        Inicializa o gerador com o tipo de combustível 'oil' e registra na barra.

        - Define `comb` como "oil".
        - Realiza a validação padrão da classe base.
        """
        self.comb = "oil"
        super().__post_init__()

# Modificação Futura

# """
# Módulo `oil_generator`

# Define a classe `OilGenerator`, especializada em representar usinas térmicas a óleo
# combustível pesado (BPF). Estende `ThermalGenerator` fixando `comb = "oil"` para
# diferenciar o tipo de combustível utilizado.

# Observação:
#     O termo "oil" refere-se aqui ao óleo combustível pesado (BPF), amplamente
#     utilizado em grandes termelétricas a vapor ou motores estacionários. Não
#     se trata de óleo Diesel automotivo, que seria tratado em outra classe específica.

# Autor: Giovani Santiago Junqueira
# """

# __author__ = "Giovani Santiago Junqueira"

# from dataclasses import dataclass
# import warnings
# from electric_models.generation.thermal import FuelCostCurve, ThermalGenerator


# @dataclass(kw_only=True)
# class OilGenerator(ThermalGenerator):
#     """
#     Gerador térmico movido a óleo combustível pesado (BPF).

#     Herda todos os atributos de `ThermalGenerator`, fixando `comb = "oil"`.

#     Aplicações:
#         - Modelagem de despacho térmico com diferentes combustíveis.
#         - Cálculo de emissões, desempenho e custos por tipo de combustível.
#     """

#     def __post_init__(self):
#         """
#         Inicializa o gerador com o tipo de combustível 'oil' e completa dados padrão.

#         - Define `comb = "oil"`.
#         - Preenche atributos ausentes do combustível com valores padrão.
#         - Registra na barra elétrica e valida atributos via super().
#         """
#         self.comb = "oil"

#         if "oil" in self.fuels:
#             oil = self.fuels["oil"]

#             if oil.pmin is None:
#                 oil.pmin = 0.0
#             if oil.qmin is None:
#                 oil.qmin = 0.0

#             if oil.pmax is None or oil.pmax <= 0:
#                 oil.pmax = 9999
#                 warnings.warn(f"[{self.id}] pmax não definido para 'oil'. Usando valor padrão 9999.", UserWarning)

#             if oil.qmax is None or oil.qmax <= 0:
#                 oil.qmax = 9999
#                 warnings.warn(f"[{self.id}] qmax não definido para 'oil'. Usando valor padrão 9999.", UserWarning)

#             if oil.emission is None:
#                 oil.emission = 0.0

#             if oil.cost_curve is None:
#                 oil.cost_curve = FuelCostCurve(
#                     a=0.0, b=0.0, c=0.0,
#                     e=0.0, f=0.0,
#                     p_min=oil.pmin
#                 )

#         else:
#             raise ValueError(f"[{self.id}] OilGenerator requer que o combustível tenha name='oil'.")

#         self.add_fuel(oil)
#         super().__post_init__()
