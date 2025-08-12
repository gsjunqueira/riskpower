"""
Módulo que implementa o método de simulação de Monte Carlo para avaliação da
confiabilidade de sistemas elétricos de potência, considerando falhas estocásticas
de unidades geradoras e patamares de carga ponderados por duração.

Autor: Giovani Santiago Junqueira
"""

__author__ = "Giovani Santiago Junqueira"

# pylint: disable=too-few-public-methods,too-many-locals

from datetime import datetime
import os
import random
import logging
from collections import defaultdict
from copy import deepcopy
from math import sqrt

import pandas as pd
from reader import normalizar_fullsystem_para_pu
from electric_models import build_snapshot
from electric_models.system import FullSystem
from monte_carlo import MonteCarloConfig
from reliability import avaliar_deficit_por_ilhas, avaliar_retorno_por_ilhas

class MonteCarlo:
    """
    Classe para simulação de confiabilidade usando o método de Monte Carlo.

    Esta classe realiza sorteios estocásticos de falhas em unidades geradoras,
    aplica patamares de carga ponderados por duração, e calcula os principais
    indicadores de confiabilidade, como LOLP, EPNS, LOLE, EENS e EIR.
    """

    def __init__(self, full_system: FullSystem, config: MonteCarloConfig,
                 incluir=("gerador", "linha", "transformador", "barra")) -> None:
        """
        Inicializa a simulação de Monte Carlo.

        Args:
            unidades (list): Lista de dicionários com 'name', 'power', 'probability', 'quantity'.
            patamares (list of tuple): Lista de tuplas (porcentagem de carga, duração em horas).
            pico (float): Valor da carga máxima (pico) em MW.
            config (MonteCarloConfig): Objeto com parâmetros da simulação.
        """
        self.full_system = full_system
        self.resultados_simulados = {}
        self.config = config
        self.incluir = incluir
        self.periodo = self._inferir_horizonte()
        self.equipment_list = self._extrair(full_system, incluir)
        self.mu_map = {eq.get("id") or eq.get("name"): eq.get("mu", 0.0)
                       for eq in self.equipment_list}
        self._cache_sucesso = {}
        self.carga_simulada = None
        self.falhas = {}
        self.sistema = deepcopy(self.full_system)
        normalizar_fullsystem_para_pu(self.sistema)

    def _inferir_horizonte(self) -> int:
        """
        Determina o horizonte de simulação com base nos períodos das cargas.
        Retorna o maior período encontrado + 1 (para incluir o último índice).
        """
        max_period = 0
        for bus in self.full_system.power.buses:
            for load in bus.loads:
                if load.period is not None:
                    max_period = max(max_period, load.period)

        return max_period + 1

    def _extrair(self, fs: FullSystem, incluir) -> list[dict]:
        """
        Extrai todos os elementos falháveis do FullSystem com base nos tipos
        especificados, convertendo cada objeto em um dicionário compatível
        com a COPT.

        Args:
            fs (FullSystem): Instância do sistema completo, contendo os subsistemas elétrico
            e hidráulico.
            incluir (iterable[str]): Conjunto de tipos a incluir na enumeração.
                                    Pode conter: "gerador", "linha", "transformador", "barra".

        Returns:
            list[dict]: Lista de dicionários contendo os dados dos equipamentos selecionados,
                        cada um com os seguintes campos:
                            - name (str): Identificador do equipamento
                            - tipo (str): Tipo do equipamento ("gerador", "linha", etc.)
                            - quantity (int): Quantidade (fixo como 1)
                            - power (float): Potência ou capacidade associada (MW)
                            - failure_probability (float): FOR (Forced Outage Rate)
                            - mu (float): Taxa de reparo [1/h]
                            - objeto (obj): Referência direta ao objeto original
        """
        equipamentos = []

        if "gerador" in incluir:
            for g in fs.power.get_all_generators():
                if g.id.upper().startswith("GW"):
                    continue
                equipamentos.append({
                    "name": g.id,
                    "bus": g.bus.id,
                    "tipo": "gerador",
                    "quantity": 1,
                    "power": g.gmax,
                    "failure_probability": g.for_,
                    "mu": g.taxa_reparo,
                })

        if "linha" in incluir:
            for l in fs.power.lines:
                equipamentos.append({
                    "name": l.id,
                    "tipo": "linha",
                    "quantity": 1,
                    "power": l.pmax,
                    "failure_probability": l.for_,
                    "mu": l.taxa_reparo,
                })

        if "transformador" in incluir:
            for t in fs.power.transformers:
                equipamentos.append({
                    "name": t.id,
                    "tipo": "transformador",
                    "quantity": 1,
                    "power": getattr(t, "s", 0),
                    "failure_probability": t.for_,
                    "mu": t.taxa_reparo,
                })

        if "barra" in incluir:
            for b in fs.power.buses:
                if b.for_ is not None and b.for_ > 0:
                    equipamentos.append({
                        "name": b.id,
                        "tipo": "barra",
                        "quantity": 1,
                        "power": 0,
                        "failure_probability": b.for_,
                        "mu": b.taxa_reparo,
                    })

        for eq in equipamentos:
            if eq["power"] is None:
                print(f"⚠️ Equipamento {eq['name']} está com power=None")

        return equipamentos

    def _sortear_periodos(self):
        """
        Sorteia um período t_l para a carga e um período t_w para os geradores eólicos
        
        Returns:
            tuple: (t_l, t_w)
        """
        t_l = random.randint(0, self.periodo - 1)
        t_w = random.randint(0, self.periodo - 1)
        return t_l, t_w

    def _sorteio_equipamentos(self) -> dict:
        """
        Sorteia as falhas dos equipamentos (geradores, linhas, transformadores)
        e retorna um conjunto com os IDs dos que falharam.
        """
        falhas = {
            "generators": [],
            "lines": [],
            "transformers": [],
        }
        # Geradores
        for bus in self.full_system.power.buses:
            for gen in bus.generators:
                if gen.type != 'wind':
                    if random.random() < gen.for_:
                        falhas["generators"].append(gen.id)

        # Linhas
        for linha in self.full_system.power.lines:
            if random.random() < linha.for_:
                falhas["lines"].append(linha.id)

        # Transformadores
        for trafo in self.full_system.power.transformers:
            if random.random() < trafo.for_:
                falhas["transformers"].append(trafo.id)
        return falhas

    def _preparar_simulacao(self) -> dict[str, float]:
        """
        Prepara e executa um cenário de simulação Monte Carlo, evitando repetição de cenários
        já simulados.

        Retorna:
            dict[str, float]: Déficit por barra, resultado da simulação.
        """
        t_l, t_w = self._sortear_periodos()
        equip_off = self._sorteio_equipamentos()
        self.falhas = equip_off

        chave = f"t{t_l}"
        for _, lista in equip_off.items():
            if lista:
                chave += "|" + ",".join(sorted(lista))

        if chave in self.resultados_simulados:
            return self.resultados_simulados[chave], None, t_l

        snapshot = build_snapshot(self.sistema, t_l, t_w, elementos_off=equip_off)

        resultado_por_barra, _, _ = avaliar_deficit_por_ilhas(snapshot, periodo=t_l)
        resultado = {
            "deficit_total": resultado_por_barra["TOTAL"],
            "deficit_barras": {k: v for k, v in resultado_por_barra.items() if k != "TOTAL"}
        }

        self.resultados_simulados[chave] = resultado

        return resultado, snapshot, t_l

    def _energia_total(self) -> dict[str, float]:
        """
        Calcula a energia total esperada (MWh) por barra e para o sistema como um todo,
        considerando a demanda ativa (demand_p) ao longo do horizonte.

        Returns:
            dict[str, float]: Dicionário com a energia por barra e o total ("sistema").
        """
        energia_barras = {}
        for bus in self.full_system.power.buses:
            energia_barra = sum(
                carga.demand_p for carga in bus.loads if carga.period is not None
            )
            if energia_barra > 0:
                energia_barras[bus.id] = energia_barra

        energia_total = sum(energia_barras.values())
        energia_barras["sistema"] = energia_total
        return energia_barras

    def simular(self) -> tuple[pd.DataFrame, int]:
        """
        Executa a simulação de Monte Carlo até que os coeficientes de variação (betas)
        dos indicadores estejam dentro das tolerâncias especificadas ou que o número
        máximo de iterações seja atingido.

        Returns:
            pd.DataFrame: DataFrame contendo os indicadores acumulados por iteração.
        """

        ns = 0
        slolp = sepns = slolf = 0.0
        slolp2 = sepns2 = 0.0
        slolp_barra = defaultdict(float)
        sepns_barra = defaultdict(float)
        slolf_barra = defaultdict(float)
        slolp2_barra = defaultdict(float)
        sepns2_barra = defaultdict(float)
        historico = []

        while (
            (self.config.beta_lolp > self.config.tol_lolp / 100
            or self.config.beta_epns > self.config.tol_epns / 100)
            and ns <= self.config.ns_max
        ):
            ns += 1

            resultado, _, periodo = self._preparar_simulacao()

            if resultado["deficit_total"] >= 1e-4:
                aux = self._lolf(resultado, periodo, ilhas_ativas=None)
                slolp += 1
                sepns += resultado["deficit_total"]
                slolf += aux.get('sistema', 0.0)
                slolp2 += 1
                sepns2 +=  resultado["deficit_total"] ** 2
                for barra, deficit in resultado["deficit_barras"].items():
                    if deficit > 0:
                        slolp_barra[barra] += 1
                        sepns_barra[barra] += deficit
                        slolf_barra[barra] += aux.get(barra, 0.0)
                        slolp2_barra[barra] += 1
                        sepns2_barra[barra] += deficit**2
            if ns % 1000 == 0:
                logging.info("FPOs rodados - %d", ns)
            if ns > 150000:
                lolp = slolp / ns
                epns = sepns / ns
                lolf = slolf / ns * self.periodo
                vlolp = (slolp2 - ns * lolp ** 2) / (ns - 1)
                vepns = (sepns2 - ns * epns ** 2) / (ns - 1)
                self.config.beta_lolp = sqrt(vlolp / ns) / lolp if lolp != 0 else 0
                self.config.beta_epns = sqrt(vepns / ns) / epns if epns != 0 else 0

                historico.append({
                    'NS': ns,
                    'LOLP': lolp,
                    'EPNS': epns,
                    'LOLF': lolf,
                    'BETA_LOLP': self.config.beta_lolp,
                    'BETA_EPNS': self.config.beta_epns,
                })

        energia_total = self._energia_total()
        total = {k: historico[-1][k] for k in ('LOLP', 'EPNS', 'LOLF')}
        total["LOLE"] = total["LOLP"] * self.periodo
        total["EENS"] = total["EPNS"] * self.periodo
        total["LOLD"] = total["LOLP"] / total['LOLF'] if total['LOLF'] > 0 else 0
        total["EIR"] = (1 - total["EENS"] / energia_total['sistema']
                        if energia_total['sistema'] != 0 else 0)

        indicadores = {
            "sistema": total
            }

        for barra in sepns_barra:
            lolp_b = slolp_barra[barra] / ns
            epns_b = sepns_barra[barra] / ns
            lole_b = lolp_b * self.periodo
            eens_b = epns_b * self.periodo
            lolf_b = slolf_barra[barra] / ns * self.periodo
            lold_b = lolp_b / lolf_b if lolf_b > 0 else 0
            eir_b = (1 - eens_b / energia_total[barra]
                     if energia_total[barra] != 0 else 0)

            indicadores[barra] = {
                "LOLP": lolp_b,
                "EPNS": epns_b,
                "LOLE": lole_b,
                "EENS": eens_b,
                "EIR": eir_b,
                "LOLF": lolf_b,
                "LOLD": lold_b
            }

        indicadores_mc = pd.DataFrame.from_dict(indicadores, orient='index')
        colunas = ["LOLP", "LOLE", "EPNS", "EENS", "EIR", "LOLF", "LOLD"]
        indicadores_mc = indicadores_mc.fillna(0.0)
        indicadores_mc = indicadores_mc.reindex(columns=colunas)
        agora = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        caminho_saida = f"report/sim_{agora}"
        os.makedirs(caminho_saida, exist_ok=True)
        caminho_df = os.path.join(caminho_saida, "indicadores.csv")
        indicadores_mc.to_csv(caminho_df, index=True, index_label="Barra")

        return indicadores_mc, historico[-1]['NS']


    def _lolf(self, deficit: dict[str, float], t: int,
              ilhas_ativas=None) -> dict[str, float]:
        """
        Calcula o LOLF (Loss of Load Frequency), baseado nos resultados
        do fluxo de potência do método _classify_states.

        Retorna:
            float: Valor do LOLF (%)
        """
        result = {}
        def atualiza_lolf():
            deficit_bus = deficit.get("deficit_barras", {})
            taxa_reparo = self.mu_map.get(eq_id, 0.0)
            for barra, valor in deficit_bus.items():
                if valor > 0:
                    result[barra] = result.get(barra, 0.0) + taxa_reparo
            has_deficit = any(v > 0.0 for v in deficit_bus.values())
            if has_deficit:
                result["sistema"] = result.get("sistema", 0.0) + taxa_reparo

        def repair(falhados: list[str], eq_reparado: str, periodo: int) -> FullSystem:
            """
            Cria um snapshot com as falhas especificadas, exceto o equipamento que foi 'reparado'.

            Args:
                falhados (list[str]): Lista dos IDs de equipamentos originalmente falhados.
                eq_reparado (str): ID do equipamento a ser incluído de volta (reparado).
                periodo (int): Período a ser filtrado no snapshot.

            Returns:
                FullSystem: Snapshot do sistema com o equipamento reparado.
            """
            falhas_atuais = [eq_id for eq_id in falhados if eq_id != eq_reparado]
            snapshot = build_snapshot(self.sistema, periodo, periodo, {
                'generators': [f for f in falhas_atuais if f.startswith("G")],
                'lines': [f for f in falhas_atuais if f.startswith("L")],
                'transformers': [f for f in falhas_atuais if f.startswith("T")],
                'buses': [f for f in falhas_atuais if f.startswith("B")],
            })
            return snapshot

        def restaura():
            sistema = repair(falhados, eq_id, t)
            teste, _ = avaliar_retorno_por_ilhas(sistema, t, ilhas_ativas)
            if teste:
                atualiza_lolf()
                chave_atual = frozenset(restaurados)
                carga_reg = self._cache_sucesso.get(chave_atual)
                if carga_reg is None:
                    self._cache_sucesso[chave_atual] = self.carga_simulada or 0.0
                else:
                    self._cache_sucesso[chave_atual] = max(self.carga_simulada or 0.0, carga_reg)
                # carga_reg = self._cache_sucesso.get(chave_atual, -1)
                # self._cache_sucesso[chave_atual] = max(self.carga_simulada, carga_reg)

        falhados = [eq for lista in self.falhas.values() for eq in lista]
        for eq_id in falhados:
            restaurados = [e for e in falhados if e != eq_id]
            if self._cache_sucesso:
                condicao = False
                for chave_cache, carga_max in list(self._cache_sucesso.items()):
                    if self.carga_simulada is None:
                        carga_simulada = 0.0
                    else:
                        carga_simulada = self.carga_simulada
                    if set(restaurados).issubset(chave_cache) and carga_simulada <= carga_max:
                        condicao = True
                if condicao:
                    atualiza_lolf()
                else:
                    restaura()
            else:
                restaura()
        return result



    # def _snapshot_load(self):
    #     """
    #     Sorteia um período t e retorna uma cópia filtrada do sistema para esse instante.

    #     Returns:
    #         tuple: (sistema_filtrado, t)
    #     """
    #     t = random.randint(0, self.periodo - 1)
    #     sistema = deepcopy(self.sistema)

    #     for bus in sistema.power.buses:
    #         # Filtra apenas as cargas do período com demanda positiva
    #         bus.loads = [load for load in bus.loads if load.period == t and load.demand_p > 0]

    #         # Filtra apenas os déficits do período
    #         bus.deficits = [deficit for deficit in bus.deficits if deficit.period == t]

    #         # # Filtra apendas os geradores eólicos pelo período w_t
    #         # bus.generators = [g for g in bus.generators if g.type == 'wind' ]

    #     return sistema, t


    # def _aplicar_falhas(self, snapshot: FullSystem, falhas: dict) -> None:
    #     """
    #     Aplica o status de falha no snapshot do sistema com base nas IDs fornecidas.
    #     """
    #     # Geradores
    #     for bus in snapshot.power.buses:
    #         for gen in bus.generators:
    #             if gen.id in falhas["geradores"]:
    #                 gen.status = False

    #     # Linhas
    #     for line in snapshot.power.lines:
    #         if line.id in falhas["linhas"]:
    #             line.status = False

    #     # Transformadores
    #     for trafo in snapshot.power.transformers:
    #         if trafo.id in falhas["transformadores"]:
    #             trafo.status = False

    # def _resetar_status(self, sistema: FullSystem):
    #     """
    #     Restaura o status operacional de todos os equipamentos do sistema para ativos (True).

    #     Essa função percorre todos os geradores, linhas de transmissão e transformadores
    #     do sistema e redefine seus atributos `status` para True, garantindo que todos
    #     os componentes estejam disponíveis para uma nova simulação.

    #     Args:
    #         sistema: Instância do sistema elétrico (FullSystem) que será resetada.
    #     """
    #     for g in sistema.power.get_all_generators():
    #         g.status = True
    #     for l in sistema.power.lines:
    #         l.status = True
    #     for t in sistema.power.transformers:
    #         t.status = True
