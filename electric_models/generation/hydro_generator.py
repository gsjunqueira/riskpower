"""
Módulo `hydro_generator`

Implementa a classe `HydroGenerator`, uma especialização de `BaseGenerator` voltada para
geradores hidrelétricos. Permite a futura integração de restrições de volume, afluência,
rampa hidráulica e produção de energia associada.

Autor: Giovani Santiago Junqueira
"""

__author__ = "Giovani Santiago Junqueira"

from dataclasses import dataclass
from typing import TYPE_CHECKING, Optional, Literal
from .base_generator import BaseGenerator

if TYPE_CHECKING:
    from power import Bus
    from hydro import HydroPlant

@dataclass(kw_only=True)
class HydroGenerator(BaseGenerator):
    """
    Representa um gerador hidráulico individual.

    Atributos:
        productivity (float): Produtividade hídrica simplificada (MW/hm³).
        efficiency (float): Eficiência global da turbina (valor entre 0 e 1).
        design_flow (float): Vazão nominal (hm³/h).
        min_flow (float): Vazão mínima operacional (hm³/h).
        max_flow (float): Vazão máxima operacional (hm³/h).
        head (float): Queda bruta utilizada no cálculo (m).
        auto_head_from_plant (bool): Se True, usa queda definida na planta, se disponível.
        plant (HydroPlant): Referência à usina hidráulica à qual pertence.
        type (str): Tipo de gerador, fixo como "hydro".
        auto_register (bool): Se True, adiciona-se automaticamente à barra e usina.
    """

    productivity: Optional[float] = None
    efficiency: Optional[float] = None
    design_flow: Optional[float] = None
    min_flow: Optional[float] = None
    max_flow: Optional[float] = None
    head: Optional[float] = None
    auto_head_from_plant: bool = False
    queda_min: Optional[float] = None
    queda_max: Optional[float] = None
    turbo_type: Optional[Literal["francis", "kaplan", "bulbo", "pelton"]] = None
    curva_eficiencia: Optional[dict[float, float]] = None
    vazao_alocada: Optional[float] = None

    plant: Optional["HydroPlant"] = None
    type: str = "hydro"
    auto_register: bool = True

    def __post_init__(self):
        """
        Inicializa e registra o gerador hidráulico.

        - Registra automaticamente na barra e na planta, se `auto_register=True`
        - Valida parâmetros físicos se definidos.
        """
        super().__post_init__()
        if self.auto_register:
            self.bus.add_generator(self)
            if self.plant:
                self.plant.add_generator(self)

        if self.productivity is not None and self.productivity < 0:
            raise ValueError(f"[{self.id}] 'productivity' deve ser ≥ 0.")
        if self.efficiency is not None and not 0 < self.efficiency <= 1:
            raise ValueError(f"[{self.id}] 'efficiency' deve estar entre 0 e 1.")

        if self.design_flow is not None and self.design_flow <= 0:
            raise ValueError(f"[{self.id}] 'design_flow' deve ser > 0.")
        if self.min_flow is not None and self.min_flow < 0:
            raise ValueError(f"[{self.id}] 'min_flow' deve ser ≥ 0.")
        if self.max_flow is not None and self.max_flow <= 0:
            raise ValueError(f"[{self.id}] 'max_flow' deve ser > 0.")
        if self.min_flow and self.max_flow and self.min_flow > self.max_flow:
            raise ValueError(f"[{self.id}] 'min_flow' não pode ser maior que 'max_flow'.")

        if self.head is not None and self.head <= 0:
            raise ValueError(f"[{self.id}] 'head' deve ser > 0.")
        if self.queda_min is not None and self.queda_min < 0:
            raise ValueError(f"[{self.id}] 'queda_min' deve ser ≥ 0.")
        if self.queda_max is not None and self.queda_max < 0:
            raise ValueError(f"[{self.id}] 'queda_max' deve ser ≥ 0.")
        if self.queda_min and self.queda_max and self.queda_min > self.queda_max:
            raise ValueError(f"[{self.id}] 'queda_min' não pode ser maior que 'queda_max'.")

    def get_power_output(self, period: int) -> float:
        """
        Calcula a potência gerada no período (MW).

        Prioridade:
        1. Se eficiência, vazão e queda estão definidos → usa fórmula física.
        2. Senão, tenta usar produtividade hídrica.
        3. Senão, retorna 0.

        Args:
            period (int): Período de simulação.

        Returns:
            float: Potência (MW).
        """
        if self.plant is None:
            return 0.0

        vazao = (self.vazao_alocada if self.vazao_alocada is not None else
                 self.plant.get_turbined_volume(period))
        if vazao is None:
            return 0.0

        if self.min_flow is not None:
            vazao = max(vazao, self.min_flow)
        if self.max_flow is not None:
            vazao = min(vazao, self.max_flow)

        if self.efficiency and (self.head or self.auto_head_from_plant):
            head = self.get_queda_aplicada(period) or 0.0
            eff = self.interpolar_eficiencia(head) or self.efficiency
            potencia = 9.81 * 1000 * eff * vazao * head / 3600
        elif self.productivity:
            potencia = self.productivity * vazao
        else:
            return 0.0

        if self.gmax is not None:
            potencia = min(potencia, self.gmax)
        if self.gmin is not None:
            potencia = max(potencia, self.gmin)

        return potencia

    def interpolar_eficiencia(self, head: float) -> Optional[float]:
        """
        Interpola a curva de eficiência com base na altura de queda fornecida.

        Args:
            head (float): Altura de queda (m).

        Returns:
            Optional[float]: Eficiência interpolada (entre 0 e 1), ou None se curva ausente.
        """
        if not self.curva_eficiencia or not head:
            return None

        pontos = sorted(self.curva_eficiencia.items())
        heads = [h for h, _ in pontos]

        if head <= heads[0]:
            return self.curva_eficiencia[heads[0]]
        if head >= heads[-1]:
            return self.curva_eficiencia[heads[-1]]

        for i in range(len(pontos) - 1):
            h1, e1 = pontos[i]
            h2, e2 = pontos[i + 1]
            if h1 <= head <= h2:
                return e1 + (e2 - e1) * (head - h1) / (h2 - h1)

        return None

    def get_queda_aplicada(self, period: int) -> Optional[float]:
        """
        Retorna a altura de queda usada no cálculo do gerador.

        Prioridade:
            - `self.head` se definido.
            - `self.plant.get_queda(period)` se `auto_head_from_plant = True`.

        Args:
            period (int): Período de simulação.

        Returns:
            Optional[float]: Altura de queda (m), ou None se não disponível.
        """
        if self.head is not None:
            return self.head
        if self.auto_head_from_plant and self.plant:
            return self.plant.get_queda(period)
        return None

    def __repr__(self):
        """
        Representação textual resumida para debug.

        Returns:
            str: String no formato "<HydroGenerator id=... bus=...>".
        """
        return f"<HydroGenerator id={self.id} bus={self.bus.id}>"

    def get_energy(self, period: int) -> Optional[float]:
        """
        Retorna a energia gerada no período (MWh).

        Args:
            period (int): Índice do período.

        Returns:
            Optional[float]: Energia (MWh), ou None se sem planta ou vazão.
        """
        if not self.plant:
            return None
        vazao = self.plant.get_turbined_volume(period)
        if self.productivity:
            return self.productivity * vazao
        return None

    def get_vazao_utilizada(self, period: int) -> Optional[float]:
        """
        Retorna a vazão efetivamente turbinada pelo gerador no período (hm³).

        Prioridade:
        1. Se eficiência e queda estiverem disponíveis, calcula a partir da potência.
        2. Senão, usa produtividade para estimar a vazão.
        3. Senão, retorna None.

        Args:
            period (int): Índice do período de simulação.

        Returns:
            Optional[float]: Vazão utilizada (hm³), ou None se não puder ser determinada.
        """
        potencia = self.get_power_output(period)
        if potencia == 0.0:
            return 0.0

        head = self.get_queda_aplicada(period)

        if self.efficiency and head:
            vazao = (potencia * 3600) / (9.81 * 1000 * self.efficiency * head)
        elif self.productivity:
            vazao = potencia / self.productivity
        else:
            return None

        if self.min_flow is not None:
            vazao = max(vazao, self.min_flow)
        if self.max_flow is not None:
            vazao = min(vazao, self.max_flow)

        return vazao
