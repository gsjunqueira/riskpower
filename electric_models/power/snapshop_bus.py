"""
Módulo `snapshot_bus`

Este módulo define a estrutura de dados 'SnapshotBus', representando uma barra (bus)
do sistema elétrico em um snapshot de simulação filtrado.

A SnapshotBus contém apenas as cargas e geradores ativos no cenário analisado,
permitindo representações leves e otimizadas para simulações tipo Monte Carlo.

Autor: Giovani Santiago Junqueira
"""

__author__ = "Giovani Santiago Junqueira"

from dataclasses import dataclass
from typing import List, Dict

@dataclass
class SnapshotBus:
    """
    Representa uma barra (bus) no snapshot do sistema elétrico.

    Atributos:
        name (str): Nome da barra.
        loads (List[Dict]): Lista de cargas ativas, com informações essenciais (ex: demanda_p).
        generators (List[Dict]): Lista de geradores ativos (ex: gmax).
        deficits (List[Dict]): Lista de déficits associados à barra (ex: {'amount': MW, 'type':
        'load_shedding'}).
    """
    id: str
    loads: List[Dict]
    generators: List[Dict]
    deficits: List[Dict]
    status: bool = True

    def total_demand(self) -> float:
        """
        Calcula a demanda total ativa das cargas da barra.

        Returns:
            float: Soma das demandas p das cargas.
        """
        return sum(load['demand_p'] for load in self.loads)

    def total_generation_capacity(self) -> float:
        """
        Calcula a capacidade total de geração ativa (gmax) dos geradores da barra.

        Returns:
            float: Soma das capacidades gmax.
        """
        return sum(gen['gmax'] for gen in self.generators)

    def total_deficit(self) -> float:
        """
        Calcula o déficit total da barra somando todos os registros de déficit.

        Returns:
            float: Soma dos valores de déficit.
        """
        return sum(deficit['amount'] for deficit in self.deficits)

    def describe(self):
        """
        Exibe um resumo textual das informações da barra.
        """
        print(f"Bus: {self.id}")
        print(f"  Cargas: {len(self.loads)} | Demanda Total: {self.total_demand()} MW")
        print(f"  Geradores: {len(self.generators)} | "
              f"Capacidade Total: {self.total_generation_capacity()} MW")
        print(f"  Déficit Total: {self.total_deficit()} MW")
