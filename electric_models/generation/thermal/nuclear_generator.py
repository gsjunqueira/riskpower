"""
Módulo `nuclear_generator`

Define a classe `NuclearGenerator`, especializada para modelar usinas térmicas
movidas a combustível nuclear. Estende `ThermalGenerator` com restrições
operacionais características desse tipo de usina.

Autor: Giovani Santiago Junqueira
"""

__author__ = "Giovani Santiago Junqueira"

from dataclasses import dataclass
import warnings
from electric_models.generation.thermal import FuelCostCurve, ThermalGenerator

@dataclass(kw_only=True)
class NuclearGenerator(ThermalGenerator):
    """
    Representa um gerador térmico do tipo nuclear.

    Atributos herdados de `ThermalGenerator`.

    Comportamento adicional:
        - Define automaticamente `comb = "nuclear"`.
        - Se `mtu` (mínimo tempo ligado) não for fornecido, assume um valor alto padrão.
    
    Aplicações:
        - Despacho térmico com rigidez de operação.
        - Simulações de confiabilidade (alta disponibilidade).
        - Avaliações de planejamento de longo prazo com base base.
    """

    def __post_init__(self):
        """
        Inicializa o gerador nuclear com tipo de combustível e restrições típicas.

        - Só aceita combustível chamado 'nuclear'.
        - Preenche `pmin`, `pmax`, `qmin`, `qmax`, `emission`, `cost_curve` se ausentes.
        - Define `comb = "nuclear"`.
        - Define `mtu = 720` se ausente (30 dias ligados).
        - Define `mtd = 0` por padrão.
        - Ignora parâmetros de partida (hot_cost, cold_cost, htc).
        - Registra o gerador na barra.
        """
        if "nuclear" in self.fuels:
            nuclear = self.fuels["nuclear"]
            if nuclear.pmin is None:
                nuclear.pmin = 0.0
            if nuclear.qmin is None:
                nuclear.qmin = 0.0
            if nuclear.pmax is None or nuclear.pmax <= 0:
                nuclear.pmax = 9999
                warnings.warn(f"[{self.id}] pmax não definido para 'nuclear'. Usando valor "
                              "padrão 9999.", UserWarning)
            if nuclear.qmax is None or nuclear.qmax <= 0:
                nuclear.qmax = 9999
                warnings.warn(f"[{self.id}] qmax não definido para 'nuclear'. Usando valor "
                              "padrão 9999.", UserWarning)
            if nuclear.emission is None:
                nuclear.emission = 0.0
            if nuclear.cost_curve is None:
                nuclear.cost_curve = FuelCostCurve(
                    a=0.0, b=0.0, c=0.0, e=0.0, f=0.0, p_min=nuclear.pmin
                )
        else:
            raise ValueError(f"[{self.id}] NuclearGenerator requer que o combustível tenha "
                             f"name='nuclear'.")

        self.comb = "nuclear"
        self.add_fuel(nuclear)

        # Configurações específicas
        if self.mtu is None:
            self.mtu = 720  # 30 dias
        if self.mtd is None:
            self.mtd = 0

        self.hot_cost = None
        self.cold_cost = None
        self.htc = None

        super().__post_init__()
