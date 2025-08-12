"""
Módulo `power_system`

Contém a classe `PowerSystem`, que encapsula a topologia do sistema elétrico,
incluindo suas barras, linhas, transformadores, cargas, geradores e elementos shunt.

Autor: Giovani Santiago Junqueira
"""

__author__ = "Giovani Santiago Junqueira"

from dataclasses import dataclass, field
from typing import List, Optional, TYPE_CHECKING
import copy

if TYPE_CHECKING:
    from electric_models.power import Bus, Line
    from electric_models.transformers import Transformer

@dataclass
class PowerSystem:
    """
    Representa um sistema elétrico de potência completo.

    Atributos:
        buses (List[Bus]): Lista de barras do sistema.
        lines (List[Line]): Lista de linhas de transmissão.
        transformers (List[Transformer]): Lista de transformadores.
        pb (float): Potência base do sistema em MVA (default = 100.0).
    """
    buses: List["Bus"] = field(default_factory=list)
    lines: List["Line"] = field(default_factory=list)
    transformers: List["Transformer"] = field(default_factory=list)
    pb: float = 100.0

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

    def add_bus(self, bus: "Bus"):
        """Adiciona uma barra ao sistema, se ainda não estiver presente."""
        if bus not in self.buses:
            self.buses.append(bus)

    def add_line(self, line: "Line"):
        """Adiciona uma linha de transmissão ao sistema."""
        self.lines.append(line)

    def add_transformer(self, transformer: "Transformer"):
        """Adiciona um transformador ao sistema."""
        self.transformers.append(transformer)

    def filtrar_por_periodo(self, t: int):
        """
        Aplica filtros de período sobre todos os elementos (geradores, cargas etc.)
        das barras do sistema, conforme o período `t`.

        Args:
            t (int): Período a ser filtrado.
        """
        for bus in self.buses:
            # Filtrar cargas com perfil horário
            for load in bus.loads:
                if hasattr(load, "profile") and isinstance(load.profile, dict):
                    if t in load.profile:
                        load.demand_p = load.profile[t][0]  # (valor, peso)
                    else:
                        load.demand_p = 0.0
            # Filtrar geradores com perfil (se houver)
            for g in bus.generators:
                if hasattr(g, "profile") and isinstance(g.profile, dict):
                    if t in g.profile:
                        g.gmax = g.profile[t]
                elif hasattr(g, "power_curve") and isinstance(g.power_curve, dict):
                    if t in g.power_curve:
                        g.gmax = g.power_curve[t]

    def filtrar_por_barras(self, lista_barras: List[str],
                           copiar: bool = False) -> Optional["PowerSystem"]:
        """
        Filtra o sistema para manter apenas os elementos associados às barras especificadas.

        Se `copiar=True`, retorna uma nova instância filtrada. Caso contrário, modifica o objeto
        atual.

        Args:
            lista_barras (List[str]): Lista de IDs das barras a serem mantidas.
            copiar (bool): Se True, retorna um novo PowerSystem; senão, modifica o atual.

        Returns:
            PowerSystem | None: Nova instância filtrada se `copiar=True`; senão, None.
        """

        if copiar:
            novo = PowerSystem(pb=self.pb)

            # Copiar apenas as barras desejadas
            novo.buses = [copy.copy(bus) for bus in self.buses if bus.id in lista_barras]

            # Elementos internos das barras
            for bus in novo.buses:
                bus.loads = [copy.copy(l) for l in getattr(bus, "loads", [])]
                bus.generators = [copy.copy(g) for g in getattr(bus, "generators", [])]
                bus.deficits = [copy.copy(d) for d in getattr(bus, "deficits", [])]
                bus.shunts = [copy.copy(s) for s in getattr(bus, "shunts", [])]

            # Linhas e trafos conectados às barras
            novo.lines = [
                copy.copy(line) for line in self.lines
                if str(line.from_bus.id) in lista_barras and str(line.to_bus.id) in lista_barras
            ]
            novo.transformers = [
                copy.copy(t) for t in self.transformers
                if t.from_bus.id in lista_barras and t.to_bus.id in lista_barras
            ]
            return novo

        else:
            self.buses = [bus for bus in self.buses if bus.id in lista_barras]
            self.lines = [
                line for line in self.lines
                if line.from_bus.id in lista_barras and line.to_bus.id in lista_barras
            ]
            self.transformers = [
                t for t in self.transformers
                if t.from_bus.id in lista_barras and t.to_bus.id in lista_barras
            ]
            for bus in self.buses:
                bus.loads = [l for l in getattr(bus, "loads", [])]
                bus.generators = [g for g in getattr(bus, "generators", [])]
                bus.deficits = [d for d in getattr(bus, "deficits", [])]
                bus.shunts = [s for s in getattr(bus, "shunts", [])]
            return None

    def get_period(self, t_l: int, t_w: int):
        """
        Retorna uma cópia profunda do sistema, contendo apenas os dados do período `t`.
        
        Args:
            t (int): Período a ser filtrado.
            
        Returns:
            Copia do sistema filtrada.
        """
        # Cria uma cópia profunda do sistema
        sistema_copy = copy.deepcopy(self)

        for bus in sistema_copy.buses:
            # Filtrar cargas
            for load in bus.loads:
                if hasattr(load, "profile") and isinstance(load.profile, dict):
                    if t_l in load.profile:
                        load.demand_p = load.profile[t_l][0]
                    else:
                        load.demand_p = 0.0
                    del load.profile  # Remove o perfil da cópia

            # Filtrar geradores
            for g in bus.generators:
                if hasattr(g, "profile") and isinstance(g.profile, dict):
                    if t_l in g.profile:
                        g.gmax = g.profile[t_l]
                    else:
                        g.gmax = 0.0
                    del g.profile
                elif hasattr(g, "power_curve") and isinstance(g.power_curve, dict):
                    if t_w in g.power_curve:
                        g.gmax = g.power_curve[t_w]
                    else:
                        g.gmax = 0.0
                    del g.power_curve

        return sistema_copy
