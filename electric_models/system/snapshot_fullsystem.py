"""
Módulo `snapshot_fullsystem`

Este módulo define a estrutura de dados 'SnapshotFullSystem', que representa
uma cópia leve e personalizada do sistema completo (FullSystem) filtrada
para um cenário específico (ex: simulação de Monte Carlo).

O SnapshotFullSystem é composto por um SnapshotPowerSystem (parte elétrica)
e um HydroSystem (parte hidráulica), permitindo simulações independentes
sem a necessidade de realizar deepcopy do sistema original.

Autor: Giovani santiago Junqueira
"""

__author__ = "Giovani Santiago Junqueira"

from dataclasses import dataclass, field
from typing import Optional, Dict
from electric_models.power import SnapshotPowerSystem
from electric_models.hydro import HydroSystem

@dataclass
class SnapshotFullSystem:
    """
    Representa um snapshot leve do FullSystem, filtrado para um cenário específico.

    A estrutura mantém o conceito de FullSystem, mas inclui apenas os elementos
    ativos e filtrados conforme o cenário de simulação (ex: falhas, período t).

    Atributos:
        powersystem (SnapshotPowerSystem): Subconjunto do sistema elétrico filtrado.
        hydrosystem (HydroSystem): Sistema hidráulico (pode ou não ser filtrado).
    """
    power: SnapshotPowerSystem
    hydro: HydroSystem
    config: Optional[Dict] = field(default_factory=dict)

    def describe(self):
        """
        Exibe um resumo textual do SnapshotFullSystem para fins de debug ou análise.
        """
        print("--- Snapshot FullSystem ---")
        print(f"Barras no PowerSystem: {len(self.power.buses)}")
        print(f"Linhas ativas: {len(self.power.lines)}")
        print(f"Transformadores ativos: {len(self.power.transformers)}")
        print("HydroSystem: Mantido conforme o sistema original.")
