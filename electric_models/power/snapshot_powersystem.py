"""
Módulo `snapshot_powersystem`

Este módulo define a estrutura de dados 'SnapshotPowerSystem', que representa
uma visão filtrada do sistema elétrico (PowerSystem) para um cenário específico.

Ele contém apenas as barras, linhas e transformadores ativos conforme um
snapshot de simulação, permitindo análises rápidas e eficientes sem
copiar estruturas completas do sistema original.

Autor: Giovani Santiago Junqueira
"""

__author__ = "Giovani Santiago Junqueira"

from dataclasses import dataclass
from typing import List, Dict, Optional, TYPE_CHECKING
import copy
from electric_models.power import SnapshotBus

if TYPE_CHECKING:
    from electric_models.power import Bus, Line
    from electric_models.transformers import Transformer

@dataclass
class SnapshotPowerSystem:
    """
    Representa um subconjunto do PowerSystem, filtrado para um snapshot.

    Atributos:
        buses (List[SnapshotBus]): Lista de barras (buses) ativas no snapshot.
        lines (List[Dict]): Lista de linhas ativas, contendo apenas informações essenciais.
        transformers (List[Dict]): Lista de transformadores ativos.
    """
    buses: List[SnapshotBus]
    lines: List[Dict]
    transformers: List[Dict]
    pb: float = 100.0

    def describe(self):
        """
        Exibe um resumo textual do SnapshotPowerSystem para propósitos de análise.
        """
        print("--- Snapshot PowerSystem ---")
        print(f"Barras: {len(self.buses)}")
        print(f"Linhas ativas: {len(self.lines)}")
        print(f"Transformadores ativos: {len(self.transformers)}")

    def get_bus_names(self) -> List[str]:
        """
        Retorna uma lista com os nomes das barras ativas no snapshot.

        Returns:
            List[str]: Nomes das barras.
        """
        return [bus.name for bus in self.buses]

    def get_bus(self, bus_id: str) -> Optional["Bus"]:
        """Retorna a barra com o ID especificado, ou None se não existir."""
        for bus in self.buses:
            if bus.id == bus_id:
                return bus
        return None

    def get_all_generators(self) -> List:
        """Retorna todos os geradores conectados às barras do sistema."""
        return [g for bus in self.buses for g in getattr(bus, 'generators', [])]

    def get_all_loads(self) -> List:
        """Retorna todas as cargas conectadas às barras do sistema."""
        return [l for bus in self.buses for l in getattr(bus, 'loads', [])]

    def get_all_deficits(self) -> List:
        """Retorna todas as cargas conectadas às barras do sistema."""
        return [d for bus in self.buses for d in getattr(bus, 'deficits', [])]

    def get_all_shunts(self) -> List:
        """Retorna todos os elementos shunt conectados às barras do sistema."""
        return [s for bus in self.buses for s in getattr(bus, 'shunts', [])]


    def filtrar_por_barras(self, lista_barras: list[str], copiar: bool = False):
        """
        Filtra as barras do SnapshotPowerSystem mantendo apenas as presentes em lista_barras.
        Também filtra linhas e transformadores associados.

        Args:
            lista_barras (list[str]): Lista de IDs/Nomes das barras a manter.
            copiar (bool): Ignorado no snapshot, já é uma cópia.

        Returns:
            SnapshotPowerSystem: Instância filtrada.
        """
        # Filtra BARRAS
        novas_barras = [bus for bus in self.buses if bus.id in lista_barras]

        # Filtra LINHAS conectadas às barras da ilha
        novas_linhas = [line for line in self.lines
                        if line.from_bus.id in lista_barras and line.to_bus.id in lista_barras]

        # Filtra TRANSFORMADORES conectados às barras da ilha
        novas_transformers = [trafo for trafo in self.transformers
                            if trafo.from_bus.id in lista_barras and trafo.to_bus.id in lista_barras]

        return SnapshotPowerSystem(
            buses=novas_barras,
            lines=novas_linhas,
            transformers=novas_transformers
        )

    def filtrar_por_periodo(self, t: int):
        """
        Filtra os elementos (loads, deficits, wind generators) para manter apenas os do período t.

        Args:
            t (int): Período a ser filtrado.
        """
        for bus in self.buses:
            bus.loads = [load for load in bus.loads if load.period == t]
            bus.deficits = [deficit for deficit in bus.deficits if deficit.period == t]
            # Eólicos (Wind Generators)
            for g in bus.generators:
                if getattr(g, 'type', '') == 'wind' and g.power_curve:
                    if t in g.power_curve:
                        g.power_curve = {t: g.power_curve[t]}
                    else:
                        g.power_curve = {}
