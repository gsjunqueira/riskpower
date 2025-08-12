"""
Módulo `loader`

Responsável por carregar os dados de um sistema elétrico completo a partir de um arquivo JSON
estruturado, e construir um objeto `FullSystem` com instâncias coerentes dos modelos definidos
no pacote `electric_models`.

Autor: Giovani Santiago Junqueira
"""

__author__ = "Giovani Santiago Junqueira"

import re
import json
from pathlib import Path
from typing import Optional
from collections import defaultdict
from electric_models.system import FullSystem
from electric_models.power import PowerSystem, Bus, Line, Deficit, Load
from electric_models.hydro import HydroPlant, HydroSystem
from electric_models.generation import create_generator


class DataLoader:
    """
    Classe para carregar os dados de um sistema elétrico e hidráulico a partir de um arquivo JSON.
    """

    def __init__(self, json_path: str, caso: Optional[str] = "DGER", external_config: Optional[dict] = None):
        """
        Inicializa o carregador com o caminho do arquivo JSON.

        Args:
            json_path (str): Caminho absoluto ou relativo para o arquivo `.json`.
        """
        self.path = Path(json_path)
        self.system: Optional[FullSystem] = None
        if not self.path.exists():
            raise FileNotFoundError(f"Arquivo JSON não encontrado: {self.path}")

        self.data = self._load_json()
        self.pb = 100.
        self.barras = []
        self.mapa_barras = {}
        self.hydro_plants = {}
        self.geradores = []
        self.linhas = []
        self.perfil_carga: Optional[list[list[float]]] = None
        self.external_config = external_config or {}
        self.caso = caso

    def _load_json(self) -> dict:
        """Lê e retorna o conteúdo do arquivo JSON como dicionário."""
        with open(self.path, "r", encoding="utf-8") as f:
            return json.load(f)

    def carregar(self) -> FullSystem:
        """
        Constrói e retorna um objeto `FullSystem` com base nos dados lidos.

        Returns:
            FullSystem: Sistema elétrico e hidráulico completo.
        """
        self._potencia_base()
        self._carregar_barras()
        self._carregar_usinas_hidraulicas()
        self._carregar_geradores()
        self._carregar_linhas()
        self._carregar_cargas()

        power = PowerSystem(
            buses=self.barras,
            lines=self.linhas,
            pb = self.pb
        )
        hydro = HydroSystem(plants=self.hydro_plants)

        self.system = FullSystem(power=power, hydro=hydro)
        self._carregar_deficits(self.data)
        self._garantir_carga_minima()

        return self.system

    def _potencia_base(self) -> float:
        """
        Extrai a potência base (PB) do sistema a partir dos dados JSON fornecidos.

        Args:
            dados (dict): Dicionário lido do arquivo JSON de entrada.
            default (float): Valor padrão da potência base caso não esteja presente nos dados.
            Default = 100.0.
            verbose (bool): Se True, imprime a potência base carregada.

        Returns:
            float: Potência base do sistema em MVA.
        """
        self.pb = self.data.get("PB", 100.)

    def _carregar_barras(self):
        """Instancia e armazena os objetos `Bus` com base nos dados."""
        self.barras = [Bus(**b) for b in self.data.get("DBAR", [])]
        self.mapa_barras = {b.id: b for b in self.barras}

    def _carregar_usinas_hidraulicas(self):
        """Instancia os objetos `HydroPlant` e armazena no dicionário por ID."""
        self.hydro_plants = {
            p["id"]: HydroPlant(**{**p, "generators": []})
            for p in self.data.get("DHIDR", [])
        }

    def _carregar_geradores(self):
        """Instancia os geradores e associa às barras e plantas (quando hidráulicos)."""
        for g in self.data.get(self.caso, []):
            g_data = {**g, "bus": self.mapa_barras[g["bus"]]}

            if g.get("type") == "hydro":
                g_data["plant"] = self.hydro_plants[g["plant"]]

            if g.get("type") == "wind" and "power_curve" in g:
                # Converter chaves para int para garantir acesso correto
                g_data["power_curve"] = {int(k): v for k, v in g["power_curve"].items()}

            self.geradores.append(create_generator(g_data))

    def _carregar_linhas(self):
        """Instancia e armazena os objetos `Line` com base nos dados."""
        self.linhas = [
            Line(
                **{
                    **l,
                    "from_bus": self.mapa_barras[l["from_bus"]],
                    "to_bus": self.mapa_barras[l["to_bus"]],
                }
            )
            for l in self.data.get("DLIN", [])
        ]

    def resumo(self):
        """
        Retorna um resumo textual do sistema carregado, com contagem de barras,
        linhas, transformadores, usinas hidrelétricas e geradores.

        Returns:
            str: Texto formatado com resumo das principais entidades do sistema.
        """
        if not self.system:
            print("⚠️  Nenhum sistema carregado.")
            return

        print("Resumo do sistema carregado:")
        print(f"  Barras:         {len(self.system.power.buses)}")
        print(f"  Linhas:         {len(self.system.power.lines)}")
        print(f"  Geradores:      {len(self.system.power.get_all_generators())}")
        print(f"  Cargas:         {len(self.system.power.get_all_loads())}")
        print(f"  Hidrelétricas:  {len(self.system.hydro.plants)}")

    def _tem_perfil_externo(self) -> bool:
        """
        Lê o perfil_carga do JSON, convertendo as chaves para inteiros (0, 1, ..., N-1).
        """
        perfil = self.data.get("perfil_carga")
        if perfil and isinstance(perfil, dict):
            perfil_ordenado = sorted((int(k), v) for k, v in perfil.items())
            self.perfil_carga = [v for _, v in perfil_ordenado]
            return True
        return False

    def _carregar_cargas(self):
        """
        Carrega as cargas do sistema a partir do campo `DLOAD`.

        O método identifica automaticamente se deve aplicar um perfil externo,
        utilizar blocos com períodos, ou considerar valores fixos.

        Args:
            caminho_perfil (str | None): Caminho do perfil de carga externo, se houver.
        """
        dload = self.data.get("DLOAD", [])
        usar_perfil = self._tem_perfil_externo()

        if isinstance(dload, list) and all(isinstance(grupo, list) for grupo in dload):
            if all("periodo" in carga for grupo in dload for carga in grupo):
                self._carregar_blocos_por_periodo(dload)  # CASO 2
            elif usar_perfil and self.perfil_carga:
                self._carregar_com_perfil(dload)   # CASO 1
            else:
                self._carregar_valor_fixo(dload)  # CASO 3
        else:
            raise ValueError("Formato de DLOAD inválido ou não reconhecido.")

    def _carregar_blocos_por_periodo(self, dload: list):
        """
        Carrega blocos de carga com duração explícita em horas.

        Cada item da lista representa um conjunto de cargas que permanecem ativas
        por `periodo` horas sequenciais. A carga será replicada internamente.
        """
        offset = 0  # deslocamento temporal acumulado

        for grupo in dload:
            duracao_grupo = max(carga["periodo"] for carga in grupo)

            for carga in grupo:
                barra = self.mapa_barras[carga["bus"]]
                potencia = carga["demand_p"]
                for h in range(offset, offset + duracao_grupo):
                    Load(
                        id=carga["id"],
                        bus=barra,
                        demand_p=potencia,
                        period=h
                    )

            offset += duracao_grupo

    def _carregar_com_perfil(self, dload: list):
        """
        Cria instâncias Load variando conforme o perfil_carga (número de períodos flexível).
        """
        perfil = self.perfil_carga  # Lista já ordenada

        for carga in dload[0]:  # Lista de cargas base
            barra = self.mapa_barras[carga["bus"]]
            carga_base = carga["demand_p"]

            for idx, fator in enumerate(perfil, start=0):
                Load(
                    id=f"{carga['id']}_t{idx}",
                    bus=barra,
                    demand_p=fator * carga_base,
                    period=idx
                )

    def _carregar_valor_fixo(self, dload: list):
        """
        Aplica a mesma carga informada para todas as horas.

        Este modo é usado quando não há perfil externo nem duração explícita.
        """
        num_periodos = 1  # ou defina conforme o horizonte
        for grupo in dload:
            for carga in grupo:
                barra = self.mapa_barras[carga["bus"]]
                for h in range(num_periodos):
                    Load(
                        id=carga["id"],
                        bus=barra,
                        demand_p=carga["demand_p"],
                        period=h
                    )

    def _carregar_deficits(self, data: dict):
        """
        Carrega os déficits a partir do JSON (se presentes) ou os gera automaticamente
        com base na carga agregada em cada barra por hora.
        """
        self.system.power.deficits = []

        if "deficits" in data:
            for d in data["deficits"]:
                Deficit(
                    id=d["id"],
                    bus=self.mapa_barras[d["bus"]],
                    period=d["period"],
                    max_deficit=d["limite"],
                    cost=d["custo"]
                )
        else:
            demanda_por_barra_tempo = defaultdict(float)

            for bus in self.system.power.buses:
                for carga in getattr(bus, "loads", []):
                    demanda_por_barra_tempo[(bus.id, carga.period)] += carga.demand_p

            for (bus_id, t), demanda_total in demanda_por_barra_tempo.items():
                Deficit(
                    id=f"CUT_{bus_id}_t{t}",
                    bus=self.mapa_barras[bus_id],
                    period=t,
                    max_deficit=demanda_total,
                    cost=1e6  # custo fixo padrão
                )

    def _garantir_carga_minima(self):
        """
        Garante que todas as barras tenham ao menos uma carga (mesmo que zero) para cada período
        utilizado.
        """
        # Determina todos os períodos existentes no sistema
        periodos = set()
        for bus in self.system.power.buses:
            for carga in getattr(bus, "loads", []):
                periodos.add(carga.period)

        for t in sorted(periodos):
            for bus in self.system.power.buses:
                if not any(carga.period == t for carga in getattr(bus, "loads", [])):
                    Load(id=f"CF_{bus.id}_t{t}", bus=bus, demand_p=0.0, period=t)

    def _pu(self, valor: Optional[float]) -> Optional[float]:
        """
        Converte um valor absoluto (em MW ou MVAr) para unidade por unidade (pu).

        A conversão utiliza a potência base do sistema (`self.pb`). Caso o valor
        seja None, retorna None sem realizar conversão, permitindo uso seguro em
        campos opcionais.

        Fórmula: valor_pu = valor / potência_base

        Args:
            valor (Optional[float]): Valor numérico em MW/MVAr ou None.

        Returns:
            Optional[float]: Valor convertido para pu ou None se entrada for None.
        """
        return valor / self.pb if valor is not None else None

def extrair_numero_id(raw_id: str) -> str:
    """
    Extrai a parte numérica (ou útil) do ID para gerar identificadores consistentes.
    Exemplo: 'G1' → '1', 'E23' → '23', 'H01' → '01'

    Args:
        raw_id (str): Identificador bruto.

    Returns:
        str: Parte numérica extraída do ID.
    """
    match = re.search(r"\d.*", raw_id)
    return match.group() if match else raw_id
