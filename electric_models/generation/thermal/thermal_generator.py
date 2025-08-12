"""
Módulo `thermal_generator`

Define a nova versão da classe `ThermalGenerator`, capaz de operar com
múltiplos combustíveis. Cada combustível possui seus próprios limites de
operação, curva de custo e parâmetros ambientais.

Esta versão mantém compatibilidade com a arquitetura existente,
herdando de `BaseGenerator` e utilizando `FuelData` e `FuelCostCurve`
para organizar os dados térmicos.

Autor: Giovani Santiago Junqueira
"""

__author__ = "Giovani Santiago Junqueira"

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Optional
from electric_models.generation import BaseGenerator
from electric_models.generation.thermal import FuelData

if TYPE_CHECKING:
    from electric_models.thermal import ThermalPlant

@dataclass(kw_only=True)
class ThermalGenerator(BaseGenerator):
    """
    Representa um gerador térmico com múltiplos combustíveis disponíveis.

    Atributos herdados de BaseGenerator:
        id (str): Identificador do gerador.
        bus (Bus): Instância da barra elétrica associada.
        pg, qg (float): Potência ativa e reativa geradas.
        gmin, gmax, qmin, qmax (float): Limites operacionais ativos/reativos.
        type (str): Tipo do gerador, fixado como "thermal".

    Atributos adicionais:
        fuels (dict[str, FuelData]): Combustíveis disponíveis.
        primary_fuel (Optional[str]): Nome do combustível atualmente ativo.
        ciclo (Optional[str]): Tipo de ciclo térmico ("simple", "combined", etc.).
        mtu, mtd (Optional[int]): Tempo mínimo ligado/desligado (em períodos).
        hot_cost, cold_cost (Optional[float]): Custos de religamento.
        htc (Optional[int]): Horizonte para custo térmico.
        ramp_up, ramp_down (Optional[float]): Restrições de rampa.
        auto_register (bool): Se True, registra automaticamente na barra.
    """

    fuels: dict[str, FuelData] = field(default_factory=dict)
    primary_fuel: Optional[str] = None

    ciclo: Optional[str] = "simple"
    mtu: Optional[int] = None
    mtd: Optional[int] = None
    hot_cost: Optional[float] = None
    cold_cost: Optional[float] = None
    htc: Optional[int] = None

    ramp_up: Optional[float] = None
    ramp_down: Optional[float] = None

    auto_register: bool = True
    type: str = "thermal"
    plant: Optional["ThermalPlant"] = None

    def __post_init__(self):
        """
        Realiza a validação automática do gerador térmico após a criação
        e registra o gerador na barra associada.

        Raises:
            ValueError: Se qualquer parâmetro contínuo for inválido.
        """
        super().__post_init__()

        if self.auto_register:
            self.bus.add_generator(self)
            if self.plant:
                self.plant.add_generator(self)

        # Validação de parâmetros contínuos
        for campo, valor in {
            "ramp_up": self.ramp_up,
            "ramp_down": self.ramp_down,
            "hot_cost": self.hot_cost,
            "cold_cost": self.cold_cost,
        }.items():
            if valor is not None and valor < 0:
                raise ValueError(f"[{self.id}] '{campo}' deve ser ≥ 0.")

        for campo, valor in {
            "mtu": self.mtu,
            "mtd": self.mtd,
            "htc": self.htc,
        }.items():
            if valor is not None and valor < 0:
                raise ValueError(f"[{self.id}] '{campo}' deve ser um inteiro ≥ 0.")

        if self.ciclo not in (None, "simple", "combined"):
            raise ValueError(f"[{self.id}] ciclo deve ser 'simple' ou 'combined'.")

    def add_fuel(self, fuel: FuelData) -> None:
        """
        Adiciona um novo combustível ao gerador.

        Args:
            fuel (FuelData): Objeto representando o combustível.
        """
        self.fuels[fuel.name] = fuel

    def select_fuel_by_power(self, p: float) -> FuelData:
        """
        Seleciona o combustível adequado para operar na potência p.

        Args:
            p (float): Potência ativa solicitada.

        Returns:
            FuelData: Instância do combustível selecionado.
        """
        if not self.fuels:
            raise ValueError(f"[{self.id}] Nenhum combustível disponível.")

        # Candidatos que cobrem a potência
        candidatos = {
            name: fuel for name, fuel in self.fuels.items()
            if fuel.pmin <= p <= fuel.pmax
        }

        if candidatos:
            name, fuel = next(iter(candidatos.items()))
        else:
            # Combustível mais próximo
            name, fuel = min(
                self.fuels.items(),
                key=lambda item: min(abs(p - item[1].pmin), abs(p - item[1].pmax))
            )
            print(f"[{self.id}] Potência {p} fora das faixas definidas. "
                  f"Selecionando combustível mais próximo: '{name}'.")

        # Atualiza limites do gerador dinamicamente
        self.gmin = fuel.pmin
        self.gmax = fuel.pmax
        self.qmin = fuel.qmin
        self.qmax = fuel.qmax

        return fuel

    def compute_cost(self, p: float) -> float:
        """
        Calcula o custo de geração com base na potência `p`,
        usando o combustível apropriado.

        Args:
            p (float): Potência ativa (MW).

        Returns:
            float: Custo total de geração.
        """
        fuel = self.select_fuel_by_power(p)
        return fuel.compute_cost(p)

    def validate_operation(self, p: float, q: float) -> None:
        """
        Valida se os valores P e Q estão dentro dos limites
        do combustível selecionado dinamicamente.

        Args:
            p (float): Potência ativa.
            q (float): Potência reativa.
        """
        fuel = self.select_fuel_by_power(p)
        fuel.validate_operation(p, q)

    def summarize_fuels(self) -> dict[str, dict]:
        """
        Retorna um resumo dos combustíveis cadastrados, incluindo
        limites operacionais e tipo de curva de custo.

        Returns:
            dict[str, dict]: Dicionário com informações dos combustíveis.
        """
        resumo = {}
        for name, fuel in self.fuels.items():
            curve = fuel.cost_curve
            resumo[name] = {
                "pmin": fuel.pmin,
                "pmax": fuel.pmax,
                "qmin": fuel.qmin,
                "qmax": fuel.qmax,
                "curve_eq": f"{curve.a} + {curve.b}·p + {curve.c}·p² + |" +
                            (f"{curve.e}·sin({curve.f}·(pmin - p))|" if curve.e and curve.f else "")
            }
        return resumo

    def __repr__(self):
        """
        Retorna uma representação resumida do gerador térmico.

        Returns:
            str: String no formato "<ThermalGenerator id=... bus=... ciclo=...>".
        """
        return f"<ThermalGenerator id={self.id} bus={self.bus.id} ciclo={self.ciclo}"
