"""
Module: `copt_enum`

Module that builds the Capacity Outage Probability Table (COPT) 
through exhaustive enumeration of failure states.

- build: generates all possible equipment failure states.
- classify_states: identifies load loss and total repair rate per state.
- calculate_indicators: computes EPNS, EENS, LOLP, LOLE, EIR, LOLF, and LOLD.

Compatible with deterministic reliability studies and integration with stochastic 
methods such as Monte Carlo simulation and Markov chains.

Author: Giovani Santiago Junqueira
"""

__author__ = "Giovani Santiago Junqueira"

import os
from datetime import datetime
from itertools import combinations
from collections import defaultdict
import gc
import json
from copy import deepcopy
import numpy as np
import pandas as pd
from scipy.stats import binom
from reader import normalizar_fullsystem_para_pu
from electric_models import build_snapshot
from electric_models.system import FullSystem
from reliability import avaliar_deficit_por_ilhas, avaliar_retorno_por_ilhas



class ExhaustiveEnum:
    """
    Class to build the Capacity Outage Probability Table (COPT) based on exhaustive enumeration 
    of equipment failures. Computes power availability, state probabilities, and reliability 
    indicators for static loads or multiple load steps.
    """

    def __init__(self, full_system: FullSystem,
                 incluir=("gerador", "linha", "transformador", "barra")):
        """
        Inicializa a COPT com base no FullSystem, extraindo os tipos desejados.

        Args:
            full_system (FullSystem): Instância completa do sistema.
            incluir (tuple[str]): Tipos a considerar na enumeração.
                                  Ex: ("gerador",), ("gerador", "linha")
            horizonte (int): Duração da simulação (ex: 8760 horas).
        """
        self.full_system = full_system
        self.horizonte = self._horizonte()
        self.equipment_list = self._extrair(full_system, incluir)
        self.mu_map = {eq.get("id") or eq.get("name"): eq.get("mu", 0.0)
                       for eq in self.equipment_list}
        self.carga = self._extrair_cargas(full_system, incluir)
        self.full_results_df = None
        self.grouped_results_df = None
        self.max_disp = None
        self.incluir = incluir
        self.df_estados = None
        self.avaliacao_composta = any(t in incluir for t in ("linha", "barra", "transformador"))
        self.periodos_ordenados: list[tuple[int, float]] = []
        self._contador_fpo = 0
        self._estados_simulados = []
        self._estados_pulados = []
        self._cache_sucesso = {}
        self.carga_simulada = None
        self.cont_fpo_avaliar = 0
        self.cont_fpo_reparo = 0
        self.sistema = full_system
        normalizar_fullsystem_para_pu(self.sistema)


    def _horizonte(self):
        horizonte = 0
        for bus in  self.full_system.power.buses:
            for carga in bus.loads:
                if hasattr(carga, "period") and carga.period is not None:
                    horizonte = max(horizonte, carga.period)
        return horizonte + 1

    def build_n(self, max_failures: int):
        """
        Gera todos os estados com até `max_failures` falhas simultâneas.

        Ideal para avaliações compostas em sistemas médios e grandes,
        substituindo a enumeração completa (build()) quando inviável.

        Args:
            max_failures (int): Máximo de falhas simultâneas a considerar.
                                Ex: 1 para N–1, 2 para N–2, etc.
        """
        equipment = self.equipment_list
        total_units = len(equipment)
        results = []

        # Gera estados com 0 até max_failures falhas
        for k in range(0, max_failures + 1):
            for failed_set in combinations(range(total_units), k):
                # Falhou apenas os índices em failed_set
                failed_names = [equipment[i]["name"] for i in failed_set]
                geradores = [i for i in failed_set if equipment[i].get("tipo") == "gerador"]
                non_generated_power = sum(equipment[i]["power"] for i in geradores)
                capacidade_total = sum(eq["quantity"] * eq["power"]
                       for eq in equipment if eq.get("tipo") == "gerador")
                capacidade_disponivel = capacidade_total - non_generated_power

                prob = 1.0
                for idx, eq in enumerate(equipment):
                    m = eq["quantity"]
                    p = eq["failure_probability"]
                    falhas = 1 if idx in failed_set else 0
                    prob *= binom.pmf(falhas, m, p)

                results.append({
                    **{f'Failure_{eq["name"]}': (1 if i in failed_set else 0)
                    for i, eq in enumerate(equipment)},
                    'Non-generated Power (MW)': non_generated_power,
                    'Available Capacity (MW)': capacidade_disponivel,
                    'Probability (%)': prob * 100,
                    'Failed Equipments': failed_names,
                    'Number of Failures': k
                })

        self.full_results_df = pd.DataFrame(results)
        self.max_disp = self.full_results_df['Available Capacity (MW)'].max()
        return self

    def build_custom(self, falhas_personalizadas: list[tuple[int]]):
        """
        Gera estados personalizados de falha com base em combinações definidas manualmente.
        Ideal para testes pontuais sem rodar todas as combinações.

        Args:
            falhas_personalizadas (list of tuple[int]): Lista de tuplas indicando falhas por
            equipamento. Ex: [(1, 0, 0), (0, 1, 1)] para testar dois estados.
        """
        equipment = self.equipment_list
        results = []

        for combination in falhas_personalizadas:
            non_generated_power = sum(c * eq['power']
                                    for c, eq in zip(combination, equipment)
                                    if eq['tipo'] == 'gerador')

            capacidade_total = sum(eq['quantity'] * eq['power']
                                for eq in equipment if eq['tipo'] == 'gerador')
            capacidade_disponivel = capacidade_total - non_generated_power

            prob = 1.0
            equipamentos_falhados = []
            for c, eq in zip(combination, equipment):
                m = eq["quantity"]
                p = eq["failure_probability"]
                prob *= binom.pmf(c, m, p)
                if c > 0:
                    equipamentos_falhados.append(eq['name'])

            results.append({
                **{f'Failure_{eq["name"]}': c for eq, c in zip(equipment, combination)},
                'Non-generated Power (MW)': non_generated_power,
                'Available Capacity (MW)': capacidade_disponivel,
                'Probability (%)': prob * 100,
                'Failed Equipments': equipamentos_falhados,
                'Number of Failures': sum(combination)
            })

        self.full_results_df = pd.DataFrame(results)
        self.max_disp = self.full_results_df['Available Capacity (MW)'].max()
        return self

    def _sistema_com_falhas(self, falhados: list[str]) -> FullSystem:
        """
        Cria uma cópia do sistema (`FullSystem`) com os elementos especificados desligados.

        Considera apenas os tipos definidos em `self.incluir`, respeitando a definição
        dos equipamentos falháveis feita no construtor.

        Args:
            falhados (list[str]): Lista de IDs dos equipamentos falhados.

        Returns:
            FullSystem: Nova instância do sistema com os elementos falhados desligados.
        """
        sistema_copia = deepcopy(self.full_system)
        normalizar_fullsystem_para_pu(sistema_copia)
        desativado = []
        if "gerador" in self.incluir:
            for g in sistema_copia.power.get_all_generators():
                if g.id in falhados:
                    g.status = False
                    desativado.append(g.id)
        if "linha" in self.incluir:
            for l in sistema_copia.power.lines:
                if l.id in falhados:
                    l.status = False
                    desativado.append(l.id)
        if "transformador" in self.incluir:
            for t in sistema_copia.power.transformers:
                if t.id in falhados:
                    t.status = False
                    desativado.append(t.id)
        if "barra" in self.incluir:
            for b in sistema_copia.power.buses:
                if b.id in falhados:
                    b.status = False
                    desativado.append(b.id)
        print(f"{desativado} - False")
        return sistema_copia

    def _snapshot_com_falhas(self, falhados: list[str], t: int) -> FullSystem:
        """
        Retorna um snapshot do sistema filtrado no tempo `t` e com os equipamentos
        falhados desligados.

        Args:
            falhados (list[str]): Lista de IDs dos equipamentos falhados.
            t (int): Índice do período.

        Returns:
            FullSystem: Snapshot já filtrado e com falhas aplicadas.
        """
        return build_snapshot(
            self.full_system,
            t_l=t,
            t_w=t,
            elementos_off={
                'generators': [id for id in falhados if id.startswith('G')],
                'lines': [id for id in falhados if id.startswith('L')],
                'transformers': [id for id in falhados if id.startswith('T')],
                'buses': [id for id in falhados if id.startswith('B')],
            }
        )

    def indicadores(self):
        """
        Classifica cada estado considerando a carga e os equipamentos falhados.

        - Para avaliação composta:
            * Executa o modelo FPO para cada estado com falha.
            * Usa uma "Chave de Severidade" e "Grupo Topológico" para evitar simulações redundantes.
            * Interrompe a simulação por estado assim que um período não apresenta déficit.
            * Armazena os déficits em uma matriz otimizada.

        - Para avaliação simples:
            * Classifica diretamente com base na capacidade disponível comparada à carga.

        Campos adicionados ao `self.full_results_df`:
            - "Causa Perda": True se houve déficit em algum período
            - "Mu Total": soma das taxas de reparo dos componentes falhados
            - "Chave Severidade": tupla ordenada usada para comparação
            - "Grupo Topológico": string identificando a região afetada (ex: barra ou par de barras)
            - "Deficits por período": dicionário {período: déficit (MW)}
        """
        if self.full_results_df is None:
            raise ValueError("É necessário executar build_n() antes de classificar os estados.")

        df = self.full_results_df.copy()
        self._contador_fpo = 0
        self._estados_simulados = []
        self._estados_pulados = []
        eq_map = {eq.get("id") or eq.get("name"): eq.get("mu", 0.0) for eq in self.equipment_list}
        equipment_dict = {eq.get("id") or eq.get("name"): eq for eq in self.equipment_list}

        def gerar_chave_severidade(falhados):
            """
            Gera uma chave que representa a severidade de um estado de falha.

            Para geradores, codifica como: "gen|bus|gmax".
            Para linhas/transformadores, usa o ID diretamente.

            Retorna uma tupla ordenada decrescentemente para permitir comparação entre severidades.
            """
            chaves = []
            for eq_id in falhados:
                eq = equipment_dict[eq_id]
                if eq.get("tipo") in ("gerador",):
                    chaves.append(f"gen|{eq['bus']}|{eq['power']}")
                else:
                    chaves.append(eq.get("id", eq.get("name")))
            return tuple(sorted(chaves, reverse=True))

        def gerar_grupo_topologico(falhados):
            """
            Gera uma string que identifica o grupo topológico da falha,
            ou seja, quais barras ou elementos locais estão envolvidos.

            Esse agrupamento permite comparar severidades apenas entre falhas com padrão semelhante.
            """
            grupo = set()
            for eq_id in falhados:
                eq = equipment_dict[eq_id]
                tipo = eq.get("tipo")
                if eq.get("tipo") in ("gerador",):
                    grupo.add(eq["bus"])
                elif tipo in ("linha", "transformador"):
                    grupo.add(eq_id)
            return " + ".join(sorted(grupo))

        df["Mu Total"] = df["Failed Equipments"].apply(
            lambda falhados: sum(eq_map.get(nome, 0.0) for nome in falhados)
        )
        df["Chave Severidade"] = df["Failed Equipments"].apply(gerar_chave_severidade)
        df["Grupo Topológico"] = df["Failed Equipments"].apply(gerar_grupo_topologico)
        df["Severidade Numérica"] = df["Non-generated Power (MW)"]

        # Ordena do mais severo para o menos severo, respeitando os grupos
        df = df.sort_values(
            ["Grupo Topológico", "Severidade Numérica"],
            ascending=[True, False]
        ).reset_index(drop=True)

        if getattr(self, "avaliacao_composta", False):
            self.periodos_ordenados = self._carga_total_por_periodo()
            periodos = [t for t, _ in self.periodos_ordenados]
            total = len(df)
            # Inicializa matriz de zeros para todos os déficits
            deficits_array = np.zeros((total, len(periodos)))
            chaves_sem_deficit = {}

            lolp = defaultdict(float)
            epns = defaultdict(float)
            lolf = defaultdict(float)

            for idx, row in df.iterrows():
                grupo = row["Grupo Topológico"]
                chave = row["Chave Severidade"]
                prob = row['Probability (%)'] / 100
                num_periodos_fpo = 0
                # Verifica se já há chave mais severa nesse grupo sem déficit
                if grupo in chaves_sem_deficit:
                    if any(ch >= chave for ch in chaves_sem_deficit[grupo]):
                        df.loc[idx, "Causa Perda"] = False

                        self._estados_pulados.append({
                            "idx": idx,
                            "falhados": falhados,
                            "grupo": grupo,
                            "chave": chave,
                            "motivo": "já testado caso mais severo no grupo"
                        })
                        if idx % 10 == 0 or idx == total - 1:
                            print(f"Estado {idx}/{total} processado ({(idx / total) * 100:.1f}%)")
                            print(f"FPO Avaliar = {self.cont_fpo_avaliar} "
                                  f"Reparar {self.cont_fpo_reparo}")
                        continue

                falhados = row["Failed Equipments"]
                # sistema_copia = self._sistema_com_falhas(falhados)
                sem_deficit = False
                ilhas_ativas = None
                for j, t in enumerate(periodos):
                    if sem_deficit:
                        break
                    # sistema_copia.power.filtrar_por_periodo(t)
                    sistema_copia = self._snapshot_com_falhas(falhados, t)
                    self.carga_simulada = sum(load.demand_p
                                              for load in sistema_copia.power.get_all_loads()
                                              if load.period == t)
                    deficit_total, ilhas_ativas, avaliado = avaliar_deficit_por_ilhas(sistema_copia,
                                                        periodo=t, ilhas_ativas=ilhas_ativas)
                    self.cont_fpo_avaliar += avaliado
                    num_periodos_fpo += 1
                    if deficit_total["TOTAL"] < 1:
                        sem_deficit = True
                    else:
                        for k, v in self._lolp(deficit_total, prob).items():
                            lolp[k] += v
                        for k, v in self._epns(deficit_total, prob).items():
                            epns[k] += v
                        for k, v in self._lolf(deficit_total, falhados, t, prob).items():
                            lolf[k] += v

                    if idx % 10 == 0 or idx == total - 1:
                        print(f"Estado {idx}/{total} processado ({(idx / total) * 100:.1f}%)")
                        print(f"FPO Avaliar = {self.cont_fpo_avaliar} "
                              f"Reparar {self.cont_fpo_reparo}")
                if sem_deficit:
                    chaves_sem_deficit.setdefault(grupo, set()).add(chave)

                self._contador_fpo += 1
                self._estados_simulados.append({
                    "idx": idx,
                    "falhados": falhados,
                    "grupo": grupo,
                    "chave": chave,
                    "periodos_fpo": num_periodos_fpo
                })

                del sistema_copia
                gc.collect()

            df["Deficits por período"] = [
                {t: deficits_array[i, j] for j, t in enumerate(periodos)}
                for i in range(len(df))
            ]
            df["Causa Perda"] = df["Deficits por período"].apply(
                lambda d: any(v > 1e-2 for v in d.values())
            )
        else:
            pass

        lolp = {k: v / self.horizonte for k, v in lolp.items()}
        epns = {k: v / self.horizonte for k, v in epns.items()}
        lolf = {k: v for k, v in lolf.items()}
        lole = self._lole(lolp)
        eens = self._eens(epns)
        eir = self._eir(eens)
        lold = self._lold(lolp, lolf)

        indicadores_resultados = {
            "LOLP": lolp,
            "LOLE": lole,
            "EPNS": epns,
            "EENS": eens,
            "EIR": eir,
            "LOLF": lolf,
            "LOLD": lold
        }

        indicadores = pd.DataFrame(indicadores_resultados).fillna(0.0)
        indicadores = indicadores[["LOLP", "LOLE", "EPNS", "EENS", "EIR", "LOLF", "LOLD"]]

        # Caminho para salvar os resultados
        agora = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        caminho_saida = f"report/sim_{agora}"
        os.makedirs(caminho_saida, exist_ok=True)

        # 1. Salvar o DataFrame completo com todos os resultados (_classify_states)
        caminho_df = os.path.join(caminho_saida, "indicadores.csv")
        indicadores.to_csv(caminho_df, index=True, index_label='Barra')

        # 2. Salvar os estados simulados
        caminho_simulados = os.path.join(caminho_saida, "estados_simulados.json")
        with open(caminho_simulados, "w", encoding="utf-8") as f:
            json.dump(self._estados_simulados, f, indent=2, ensure_ascii=False)

        # 3. Salvar os estados pulados
        caminho_pulados = os.path.join(caminho_saida, "estados_pulados.json")
        with open(caminho_pulados, "w", encoding="utf-8") as f:
            json.dump(self._estados_pulados, f, indent=2, ensure_ascii=False)
        print("✅ Finalizado o método interno _classify_states")

        return indicadores

    # ============ Início Indicadores ============ #

    def _energia_total(self) -> dict[str, float]:
        """
        Calculates total expected energy (MWh) for a given load level
        over the current horizon.

        Args:
            carga (float): Load value in MW.

        Returns:
            float: Total energy in MWh.
        """
        energia = {}
        for bus in self.full_system.power.buses:
            energia[bus.id] = sum(load.demand_p for load in bus.loads)
        energia["sistema"] = sum(energia.values())
        return energia

    def _lolp(self, deficit: dict[str, float], probabilidade: float) -> dict[str, float]:
        """
        Calcula a contribuição para o indicador LOLP (Loss of Load Probability) com base
        no déficit de carga por barra e na probabilidade do estado.

        Args:
            deficit (dict[str, float]): Déficit por barra (em MW) no período.
            probabilidade (float): Probabilidade do estado atual (%).

        Retorna:
            dict[str, float]: LOLP parcial por barra e para o sistema.
        """
        resultado = {}

        for barra, valor in deficit.items():
            if barra != "TOTAL" and valor is not None:
                resultado[barra] = probabilidade
        resultado["sistema"] = probabilidade

        return resultado

    def _epns(self, deficit: dict[str, float], probabilidade: float) -> dict[str, float]:
        """
        Calcula o EPNS (Expected Power Not Supplied) para cada barra e para o sistema.

        Args:
            perdas_por_barra (dict): Dicionário {barra: perda em MW} para um período.
            probabilidade (float): Probabilidade (%) associada ao estado.

        Returns:
            dict[str, float]: EPNS em MW por barra e para o sistema ('sistema').
        """
        epns = {}

        for barra, valor in deficit.items():
            if barra != "TOTAL" and valor is not None:
                epns[barra] = valor * probabilidade
        epns["sistema"] = sum(epns.values())
        return epns

    def _lolf(self, deficit: dict[str, float], falhados, t: int, prob: float,
              ilhas_ativas=None) -> float:
        """
        Calcula o LOLF (Loss of Load Frequency), baseado nos resultados
        do fluxo de potência do método _classify_states.

        Retorna:
            float: Valor do LOLF (%)
        """
        result = {}
        def atualiza_lolf():
            taxa_reparo = self.mu_map.get(eq_id, 0.0)
            has_deficit = False
            for barra, valor in deficit.items():
                if barra != "TOTAL" and valor > 0:
                    result[barra] = result.get(barra, 0.0) + prob * taxa_reparo
                    has_deficit = True
            if has_deficit:
                result["sistema"] = result.get("sistema", 0.0) + prob * taxa_reparo

        def restaura():
            sistema_copia = self._sistema_com_falhas(restaurados)
            sistema_copia.power.filtrar_por_periodo(t)
            teste, repair = avaliar_retorno_por_ilhas(sistema_copia, t, ilhas_ativas)
            self.cont_fpo_reparo += repair
            if teste:
                atualiza_lolf()
                chave_atual = frozenset(restaurados)
                carga_reg = self._cache_sucesso.get(chave_atual, -1)
                self._cache_sucesso[chave_atual] = max(self.carga_simulada, carga_reg)

        for eq_id in falhados:
            restaurados = [e for e in falhados if e != eq_id]
            if self._cache_sucesso:
                condicao = False
                for chave_cache, carga_max in list(self._cache_sucesso.items()):
                    if set(restaurados).issubset(chave_cache) and self.carga_simulada <= carga_max:
                        condicao = True
                if condicao:
                    atualiza_lolf()
                else:
                    restaura()
            else:
                restaura()
        return result

    def _lole(self, lolp: dict[str, float]) -> dict[str, float]:
        """
        Calcula o indicador LOLE (Loss of Load Expectation) com base no LOLP
        e no horizonte total (em horas).

        Args:
            lolp (dict[str, float]): LOLP por barra e para o sistema.

        Retorna:
            dict[str, float]: LOLE por barra e para o sistema (em horas).
        """
        return {k: v * self.horizonte for k, v in lolp.items()}

    def _eens(self, epns: dict[str, float]) -> dict[str, float]:
        """
        Calcula o EENS (Expected Energy Not Supplied) multiplicando o EPNS pelo número de períodos.

        Args:
            epns_por_barra (dict): EPNS por barra e para o sistema.

        Returns:
            dict[str, float]: EENS por barra e para o sistema.
        """
        return {k: v * self.horizonte for k, v in epns.items()}

    def _lold(self, lolp: dict[str, float], lolf: dict[str, float]) -> dict[str, float | None]:
        """
        Calcula o LOLD (Loss of Load Duration) por barra e para o sistema.

        Args:
            lole (dict[str, float]): LOLE (horas por ano) por barra e sistema.
            lolf (dict[str, float]): LOLF (número de ocorrências por ano) por barra e sistema.

        Returns:
            dict[str, float or None]: LOLD (horas por ocorrência) por barra e sistema.
        """
        lold = {}
        for barra in lolp:
            lolp_val = lolp.get(barra, 0.0)
            lolf_val = lolf.get(barra, 0.0)
            lold[barra] = lolp_val / lolf_val if lolf_val > 0 else 0

        return lold

    def _eir(self, eens: dict[str, float]) -> dict[str, float]:
        """
        Calcula o índice EIR (Energy Index of Reliability) para cada barra e para o sistema.

        Args:
            eens (dict[str, float]): Energia esperada não suprida por barra e sistema.

        Returns:
            dict[str, float]: EIR por barra e para o sistema (valores entre 0 e 1).
        """
        energia_total = self._energia_total()  # Deve retornar {'sistema': X, 'bus1': Y, ...}
        eir = {}

        for barra, valor_eens in eens.items():
            energia = energia_total.get(barra, 0.0)
            eir[barra] = 1 - (valor_eens / energia) if energia > 0 else 0.0

        return eir

    # ============ Fim Indicadores ============ #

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

    def _extrair_cargas(self, fs: FullSystem, incluir: tuple[str]
                        ) -> list[tuple[float, float]] | dict[int, list[tuple[str, float, float]]]:
        """
        Extrai as cargas do FullSystem com base na configuração de análise.

        - Caso 1 (fixa): retorna [(carga_total, 1.0)]
        - Caso 2 (com período): retorna [(carga_total, duração)]
        - Caso 3 (perfil): retorna [(carga_total, ocorrências)]
        - Caso composto: retorna {t: [(barra, carga, peso)]}
        """
        cargas = fs.power.get_all_loads()

        if incluir == ("gerador",):
            possui_profile = False
            possui_periodo = False
            agregados_profile: dict[int, float] = {}
            agregados_periodo: dict[int, float] = {}
            carga_fixa_total = 0.0

            for carga in cargas:
                if hasattr(carga, "profile") and isinstance(carga.profile, dict):
                    possui_profile = True
                    for t, (p, _) in carga.profile.items():
                        agregados_profile[t] = agregados_profile.get(t, 0.0) + p

                elif hasattr(carga, "demand_p") and hasattr(carga, "period"):
                    possui_periodo = True
                    t = carga.period
                    agregados_periodo[t] = agregados_periodo.get(t, 0.0) + carga.demand_p

                elif hasattr(carga, "demand_p"):
                    carga_fixa_total += carga.demand_p

            if possui_profile:
                vetor_horario = list(agregados_profile.values())
                contagem: dict[float, int] = {}
                for p in vetor_horario:
                    contagem[p] = contagem.get(p, 0) + 1
                return sorted(contagem.items(), reverse=True)

            elif possui_periodo:
                contagem: dict[float, float] = {}
                for t, p in agregados_periodo.items():
                    contagem[p] = contagem.get(p, 0) + 1.0
                return sorted(contagem.items(), reverse=True)

            else:
                return [(carga_fixa_total, 1.0)]

        detalhado: dict[int, list[tuple[str, float, float]]] = {}

        for carga in cargas:
            if hasattr(carga, "profile") and isinstance(carga.profile, dict):
                for t, (p, prob) in carga.profile.items():
                    detalhado.setdefault(t, []).append((carga.bus.id, p, prob))
            elif hasattr(carga, "demand_p") and hasattr(carga, "period"):
                t = carga.period
                detalhado.setdefault(t, []).append((carga.bus.id, carga.demand_p, 1.0))
            elif hasattr(carga, "demand_p"):
                for t in range(self.horizonte):
                    detalhado.setdefault(t, []).append((carga.bus.id, carga.demand_p, 1.0))

        return detalhado

    def _carga_total_por_periodo(self) -> list[tuple[int, float]]:
        """
        Retorna uma lista [(periodo, carga_total)] ordenada da maior para a menor carga
        total do sistema.

        Utiliza self.full_system para somar as cargas por período.
        """
        carga_por_t = {}

        for carga in self.full_system.power.get_all_loads():
            t = carga.period
            carga_por_t[t] = carga_por_t.get(t, 0.0) + carga.demand_p

        return sorted(carga_por_t.items(), key=lambda x: -x[1])  # ordem decrescente
