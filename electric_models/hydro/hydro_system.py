"""
Módulo `hydro_system`

Define a classe `HydroSystem`, que representa um sistema composto por múltiplas
usinas hidrelétricas. Permite operações agregadas como despacho hídrico total
e atualização sincronizada dos volumes de reservatórios.

Autor: Giovani Santiago Junqueira
"""

__author__ = "Giovani Santiago Junqueira"

from dataclasses import dataclass, field
from typing import List, Callable
from .hydro_plant import HydroPlant

@dataclass
class HydroSystem:
    """
    Representa um sistema hídrico contendo múltiplas usinas hidrelétricas.

    Atributos:
        plants (List[HydroPlant]): Lista de usinas hidrelétricas no sistema.
    """
    plants: List[HydroPlant] = field(default_factory=list)

    def add_plant(self, plant: HydroPlant):
        """
        Adiciona uma usina ao sistema.

        Args:
            plant (HydroPlant): Instância de usina a ser adicionada.
        """
        self.plants.append(plant)

    def get_total_generation(self, period: int) -> float:
        """
        Soma da geração de todas as usinas no período.

        Args:
            period (int): Período de despacho.

        Returns:
            float: Geração total do sistema hídrico (MW).
        """
        return sum(p.get_total_generation(period) for p in self.plants)

    def update_all_volumes(self, period: int):
        """
        Atualiza o volume dos reservatórios de todas as usinas.

        Args:
            period (int): Período atual.
        """
        for plant in self.plants:
            plant.update_volume(period)

    def get_total_energy_generated(self, periods: List[int]) -> float:
        """
        Calcula a energia gerada no sistema ao longo de vários períodos.

        Args:
            periods (List[int]): Lista de períodos.

        Returns:
            float: Energia total gerada (MWh).
        """
        return sum(
            sum(plant.get_total_generation(p) for p in periods)
            for plant in self.plants
        )

    def get_total_volume(self) -> float:
        """
        Retorna o volume total somado de todos os reservatórios no estado atual.

        Returns:
            float: Volume total (hm³).
        """
        return sum(plant.get_last_volume() for plant in self.plants)

    def apply_policy(self, policy: Callable[[HydroPlant, int], None], period: int):
        """
        Aplica uma política de operação a cada usina no período informado.

        Args:
            policy (Callable): Função que recebe uma usina e o período.
            period (int): Período atual.
        """
        for plant in self.plants:
            policy(plant, period)

    def get_total_vazao_turbinada(self, period: int) -> float:
        """
        Soma da vazão turbinada em todas as usinas no período.

        Args:
            period (int): Período de simulação.

        Returns:
            float: Vazão total (hm³).
        """
        return sum(plant.get_total_vazao_turbinada(period) for plant in self.plants)

    def ligar_cascata(self, montante_id: str, jusante_id: str):
        """
        Define a relação montante-jusante entre duas usinas.

        Args:
            montante_id (str): ID da usina a montante.
            jusante_id (str): ID da usina a jusante.

        Raises:
            ValueError: Se os IDs forem inválidos ou causarem ciclo.
        """
        montante = next((p for p in self.plants if p.id == montante_id), None)
        jusante = next((p for p in self.plants if p.id == jusante_id), None)

        if not montante or not jusante:
            raise ValueError("IDs inválidos de usinas.")

        self._verificar_ciclo(montante, jusante)

        montante.jusante = jusante
        jusante.montante = montante

    def propagar_vazoes(self, period: int):
        """
        Atualiza as afluências das usinas com base nas liberações da montante.

        Para cada usina com `jusante` definida, transmite:
            - turbinação + vertimento

        Args:
            period (int): Período de simulação.
        """
        for plant in self.plants:
            if plant.jusante:
                liberacao = (
                    plant.get_total_vazao_turbinada(period) +
                    (plant.vertimento or 0.0)
                )
                # Afluência natural + contribuição da montante
                atual = plant.jusante.afluencias.get(period, 0.0)
                plant.jusante.afluencias[period] = atual + liberacao

    def _verificar_ciclo(self, origem: HydroPlant, destino: HydroPlant):
        """
        Verifica se a ligação entre usinas causaria um ciclo hidráulico.

        Faz uma busca a partir da usina `destino` em direção à jusante, 
        garantindo que `origem` não apareça novamente no caminho.

        Args:
            origem (HydroPlant): Usina na montante da ligação.
            destino (HydroPlant): Usina na jusante da ligação.

        Raises:
            ValueError: Se for detectado um ciclo hidráulico.
        """
        atual = destino
        while atual:
            if atual == origem:
                raise ValueError(f"Ligação entre {origem.id} e {destino.id} "
                                 "causaria um ciclo hidráulico.")
            atual = getattr(atual, "jusante", None)

    def get_usinas_em_ordem_topologica(self) -> List[HydroPlant]:
        """
        Retorna uma lista de usinas ordenadas topologicamente da montante para a jusante.

        Ideal para garantir que cálculos (como atualização de volumes ou propagação de vazões)
        sejam feitos na ordem correta de escoamento.

        Returns:
            List[HydroPlant]: Lista ordenada de usinas.
        """
        visitado = set()
        ordenadas = []

        def dfs(plant):
            if plant in visitado:
                return
            visitado.add(plant)
            if getattr(plant, "jusante", None):
                dfs(plant.jusante)
            ordenadas.insert(0, plant)

        for plant in self.plants:
            if getattr(plant, "montante", None) is None:
                dfs(plant)

        return ordenadas

    def simulate(self, periods: List[int], policy: Callable[[HydroPlant, int], None]):
        """
        Executa a simulação hidráulica ao longo de múltiplos períodos.

        Para cada período:
            - Aplica a política de operação em cada usina
            - Propaga as vazões da montante para a jusante
            - Atualiza os volumes dos reservatórios

        A execução respeita a ordem topológica das usinas (montante → jusante).

        Args:
            periods (List[int]): Lista de períodos de simulação.
            policy (Callable): Função que define a política de operação por usina e período.
        """
        for period in periods:
            for plant in self.get_usinas_em_ordem_topologica():
                policy(plant, period)
            self.propagar_vazoes(period)
            self.update_all_volumes(period)

    def reset_all(self):
        """
        Restaura o volume e histórico de todas as usinas ao estado inicial.
        """
        for plant in self.plants:
            plant.reset()

    def __repr__(self):
        """
        Representação textual resumida do sistema hídrico.

        Returns:
            str: Lista de identificadores de usinas.
        """
        ids = ", ".join(p.id for p in self.plants)
        return f"<HydroSystem: {ids}>"
