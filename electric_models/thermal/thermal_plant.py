"""
Módulo `thermal_plant`

Define a classe `ThermalPlant`, que representa uma Usina Termelétrica (UTE)
como um agrupamento de geradores térmicos (`ThermalGenerator`).

Permite operações agregadas sobre a planta como um todo — soma de potência,
cálculo de custo total e resumo das unidades.

Autor: Giovani Santiago Junqueira
"""

__author__ = "Giovani Santiago Junqueira"

from dataclasses import dataclass, field
from typing import List
from electric_models.generation.thermal import ThermalGenerator


@dataclass
class ThermalPlant:
    """
    Representa uma Usina Termelétrica (UTE), composta por múltiplos geradores térmicos.

    Atributos:
        name (str): Nome identificador da usina (ex: 'UTE Angra').
        generators (List[ThermalGenerator]): Lista de unidades térmicas associadas.

    Aplicações:
        - Organização modular de dados térmicos.
        - Operações agregadas (potência total, custo total, etc.).
        - Interface entre modelagem individual e em nível de planta.
    """

    name: str
    generators: List[ThermalGenerator] = field(default_factory=list)

    def add_generator(self, generator: ThermalGenerator) -> None:
        """
        Adiciona um gerador térmico à usina.

        Args:
            generator (ThermalGenerator): Unidade a ser incorporada.
        """
        self.generators.append(generator)

    def total_power(self) -> float:
        """
        Soma da potência ativa total gerada pela UTE.

        Returns:
            float: Potência ativa total (MW).
        """
        return sum(gen.pg for gen in self.generators)

    def total_reactive_power(self) -> float:
        """
        Soma da potência reativa total gerada pela UTE.

        Returns:
            float: Potência reativa total (MVAr).
        """
        return sum(gen.qg for gen in self.generators)

    def total_cost(self) -> float:
        """
        Custo total da geração atual dos geradores da UTE.

        Returns:
            float: Custo total de operação.
        """
        return sum(gen.compute_cost(gen.pg) for gen in self.generators)

    def summary(self) -> dict:
        """
        Gera um resumo com informações agregadas da UTE.

        Returns:
            dict: Dicionário com dados resumidos.
        """
        return {
            "plant": self.name,
            "units": len(self.generators),
            "total_pg": self.total_power(),
            "total_qg": self.total_reactive_power(),
            "total_cost": self.total_cost(),
        }

    def __repr__(self) -> str:
        """
        Representação resumida da UTE.

        Returns:
            str: String no formato "<ThermalPlant name=... units=...>".
        """
        return f"<ThermalPlant name={self.name} units={len(self.generators)}>"
