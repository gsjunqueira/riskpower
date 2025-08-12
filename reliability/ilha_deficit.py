"""
Módulo `ilha_deficit`

Módulo responsável por detectar ilhamento e calcular o déficit de potência por ilha elétrica.

Este utilitário pode ser usado tanto na enumeração exaustiva (COPT) quanto na simulação
de Monte Carlo,
garantindo `ue o fluxo de potência seja resolvido de forma robusta mesmo em topologias fragmentadas.

Funcionalidades principais:
    - Detecta ilhamento elétrico com base na conectividade das barras.
    - Avalia o tipo de isolamento (carga isolada, geração isolada, ambos na mesma barra, etc.).
    - Decide de forma inteligente quando executar o Fluxo de Potência Ótimo (FPO).
    - Usa NetworkX para identificação de componentes conexas (ilhas).
    - Opera sobre uma cópia filtrada do sistema para cada ilha.

Regras adotadas por ilha:
    1. Ilha com apenas cargas → todo o consumo é considerado déficit.
    2. Ilha com apenas geração → geração é desprezada, déficit zero.
    3. Ilha com carga e geração em uma única barra → compara direto.
    4. Ilha com múltiplas barras e ambos → executa o FPO.

Requisitos:
    - O sistema elétrico deve ter os status dos equipamentos atualizados previamente.
    - Deve existir um método `filtrar_por_barras` em `sistema.power`.
    - A função `extrair_resultados` deve retornar um DataFrame com a coluna "tipo"
    contendo "deficit".

Autor: [Seu Nome ou Instituição]
"""

__author__ = "Giovani Santiago Juqnueira"

from copy import copy
import networkx as nx
from fluxo_potencia_otimo import PyomoSolver
from fluxo_potencia_otimo.handler import extrair_resultados
from electric_models.system import FullSystem
from reliability import split_config


def extrair_topologia(sistema: FullSystem) -> nx.Graph:
    """
    Constrói um grafo não direcionado representando a topologia elétrica do sistema.

    Neste grafo:
        - Cada barra do sistema representa um nó.
        - Cada linha de transmissão e transformador ativo representa uma aresta entre as barras
        conectadas.

    Apenas elementos com `status=True` (ativos) são considerados na conectividade.

    Args:
        sistema (FullSystem): Instância do sistema elétrico, com os status dos equipamentos
        atualizados.

    Returns:
        networkx.Graph: Grafo de conectividade elétrica entre barras (componentes conexas indicam
        ilhas).
    """
    grafo = nx.Graph()

    # Adiciona todas as barras como nós
    for barra in sistema.power.buses:
        grafo.add_node(barra.id)

    # Adiciona arestas das linhas ativas
    for linha in sistema.power.lines:
        if linha.status:
            grafo.add_edge(linha.from_bus.id, linha.to_bus.id)

    # Adiciona arestas dos transformadores ativos
    for trafo in sistema.power.transformers:
        if trafo.status:
            grafo.add_edge(trafo.from_bus.id, trafo.to_bus.id)

    return grafo

def avaliar_deficit_por_ilhas(sistema: FullSystem, periodo: int,
                              ilhas_ativas=None) -> tuple[dict[str, float], set[str], int]:
    """
    Avalia o déficit de potência no sistema particionado em ilhas (subsistemas isolados),
    considerando a topologia elétrica e conectividade no período analisado.

    A função detecta ilhamento e decide, para cada ilha elétrica, como calcular o déficit
    de forma eficiente e robusta, evitando erros no fluxo de potência quando há isolamento.

    Estratégias aplicadas por tipo de ilha:
        1. Ilha com apenas cargas → todo o consumo é considerado déficit.
        2. Ilha com apenas geração → geração é desprezada (déficit zero).
        3. Ilha com carga e geração em uma única barra → compara diretamente os valores.
        4. Ilha com múltiplas barras → executa o Fluxo de Potência Ótimo (FPO) apenas nessa ilha.

    Importante:
        - Esta função **não altera o sistema original**. Ela opera sobre versões filtradas por ilha,
          assumindo que o método `sistema.power.filtrar_por_barras(barras, copiar=True)` esteja
          disponível e retorne uma nova instância com os elementos da ilha.

    Args:
        sistema (FullSystem): Sistema completo com falhas aplicadas e status atualizado.
        periodo (int): Período de análise (utilizado para aplicar os perfis de carga e geração).

    Returns:
        float: Déficit total de potência (em MW) somado entre todas as ilhas detectadas.
    """
    grafo = extrair_topologia(sistema)
    ilhas = list(nx.connected_components(grafo))
    config_modelo, config_solver = split_config(sistema.config)
    config_solver.get("solver_name", "highs").lower()

    deficit_por_barra = {}
    novas_ilhas_com_deficit = set()
    avaliado = 0
    for barras_ilha in ilhas:
        barras_ilha = list(barras_ilha)
        id_ilha = frozenset(barras_ilha)

        if ilhas_ativas is not None and id_ilha not in ilhas_ativas:
            continue

        sistema_ilha = copy(sistema)
        sistema_ilha.power = sistema.power.filtrar_por_barras(barras_ilha, copiar=False)
        sistema_ilha.power.filtrar_por_periodo(periodo)

        cargas = [c for c in sistema_ilha.power.get_all_loads()
                  if getattr(c, "period", None) == periodo and c.demand_p > 0]
        ger = sistema_ilha.power.get_all_generators()
        wind_ger = [g for g in ger if g.type == "wind"]
        total_wind = sum(w.get_power_output(periodo) for w in wind_ger)
        total_carga = sum(c.demand_p for c in cargas)
        geradores = [g for g in ger if g.type != "wind"]
        total_geracao = sum(g.gmax for g in geradores if g.status)
        curtailment_bus = {}
        if not cargas and not geradores:
            for b in barras_ilha:
                deficit_por_barra[b] = 0.0
                wind_bus = [w for w in wind_ger if w.bus.id == b]
                if wind_bus:
                    curtailed = sum(w.get_power_output(periodo) for w in wind_bus)
                    curtailment_bus[b] = curtailment_bus.get(b, 0.0) + curtailed * sistema.power.pb
            continue

        elif geradores and not cargas:
            for b in barras_ilha:
                deficit_por_barra[b] = 0.0
                wind_bus = [w for w in wind_ger if w.bus.id == b]
                if wind_bus:
                    curtailed = sum(w.get_power_output(periodo) for w in wind_bus)
                    curtailment_bus[b] = curtailment_bus.get(b, 0.0) + curtailed * sistema.power.pb
            continue

        elif cargas and not geradores:
            if not wind_ger:
                # Caso 1: Não temos nem geração eólica → déficit total das cargas
                for c in cargas:
                    deficit_por_barra[c.bus.id] =  (deficit_por_barra.get(c.bus.id, 0.0)
                                                    + c.demand_p * sistema.power.pb)
                novas_ilhas_com_deficit.add(id_ilha)
            else:
                # Caso 2: Temos geração eólica → precisamos balancear carga vs eólica
                solver = PyomoSolver(sistema_ilha, periodo=periodo)
                solver.build(**config_modelo)
                solver.solve(**config_solver, tee=False)
                avaliado += 1
                df_result = extrair_resultados(solver, system=sistema_ilha)
                deficit_ilha = df_result[df_result["tipo"] == "deficit"]["valor"].sum()
                if deficit_ilha > 1e-4:
                    novas_ilhas_com_deficit.add(id_ilha)
                    df_deficit = df_result[df_result["tipo"] == "deficit"]
                    for _, row in df_deficit.iterrows():
                        deficit_por_barra[row["id"]] = (row["valor"] +
                                                        deficit_por_barra.get(row["id"], 0.0))

        elif len(barras_ilha) == 1:
            # Geração e carga na mesma barra
            deficit = max(total_carga - total_wind - total_geracao, 0) * sistema.power.pb
            deficit_por_barra[barras_ilha[0]] = deficit
            novas_ilhas_com_deficit.add(id_ilha)

        else:
            # Caso geral: roda FPO para avaliar deficit na ilha
            solver = PyomoSolver(sistema_ilha, periodo=periodo)
            solver.build(**config_modelo)
            solver.solve(**config_solver, tee=False)
            avaliado += 1
            df_result = extrair_resultados(solver, system=sistema_ilha)
            deficit_ilha = df_result[df_result["tipo"] == "deficit"]["valor"].sum()
            if deficit_ilha > 1e-4:
                novas_ilhas_com_deficit.add(id_ilha)
                df_deficit = df_result[df_result["tipo"] == "deficit"]
                for _, row in df_deficit.iterrows():
                    deficit_por_barra[row["id"]] = (row["valor"] +
                                                    deficit_por_barra.get(row["id"], 0.0))

    deficit_por_barra["TOTAL"] = sum(v for k, v in deficit_por_barra.items() if k != "sistema")

    return deficit_por_barra, novas_ilhas_com_deficit, avaliado

def avaliar_retorno_por_ilhas(sistema: FullSystem, periodo: int,
                              ilhas_ativas=None) -> tuple[bool, int]:
    """
    Avalia o déficit de potência no sistema particionado em ilhas (subsistemas isolados),
    considerando a topologia elétrica e conectividade no período analisado.

    A função detecta ilhamento e decide, para cada ilha elétrica, como calcular o déficit
    de forma eficiente e robusta, evitando erros no fluxo de potência quando há isolamento.

    Estratégias aplicadas por tipo de ilha:
        1. Ilha com apenas cargas → todo o consumo é considerado déficit.
        2. Ilha com apenas geração → geração é desprezada (déficit zero).
        3. Ilha com carga e geração em uma única barra → compara diretamente os valores.
        4. Ilha com múltiplas barras → executa o Fluxo de Potência Ótimo (FPO) apenas nessa ilha.

    Importante:
        - Esta função **não altera o sistema original**. Ela opera sobre versões filtradas por ilha,
          assumindo que o método `sistema.power.filtrar_por_barras(barras, copiar=True)` esteja
          disponível e retorne uma nova instância com os elementos da ilha.

    Args:
        sistema (FullSystem): Sistema completo com falhas aplicadas e status atualizado.
        periodo (int): Período de análise (utilizado para aplicar os perfis de carga e geração).

    Returns:
        float: Déficit total de potência (em MW) somado entre todas as ilhas detectadas.
    """
    grafo = extrair_topologia(sistema)
    ilhas = list(nx.connected_components(grafo))
    config_modelo, config_solver = split_config(sistema.config)
    config_solver.get("solver_name", "highs").lower()
    cont_fpo = 0
    deficit_por_barra = {}
    novas_ilhas_com_deficit = set()

    for barras_ilha in ilhas:
        barras_ilha = list(barras_ilha)
        id_ilha = frozenset(barras_ilha)

        if ilhas_ativas is not None and id_ilha not in ilhas_ativas:
            continue

        sistema_ilha = copy(sistema)
        sistema_ilha.power = sistema.power.filtrar_por_barras(barras_ilha, copiar=True)
        sistema_ilha.power.filtrar_por_periodo(periodo)

        cargas = [c for c in sistema_ilha.power.get_all_loads()
                  if getattr(c, "period", None) == periodo and c.demand_p > 0]
        ger = sistema_ilha.power.get_all_generators()
        wind_ger = [g for g in ger if g.type == "wind"]
        total_wind = sum(w.get_power_output(periodo) for w in wind_ger)
        total_carga = sum(c.demand_p for c in cargas)
        geradores = [g for g in ger if g.type != "wind"]
        total_geracao = sum(g.gmax for g in geradores if g.status)
        curtailment_bus = {}
        if not cargas and not geradores:
            for b in barras_ilha:
                deficit_por_barra[b] = 0.0
                wind_bus = [w for w in wind_ger if w.bus.id == b]
                if wind_bus:
                    curtailed = sum(w.get_power_output(periodo) for w in wind_bus)
                    curtailment_bus[b] = curtailment_bus.get(b, 0.0) + curtailed * sistema.power.pb
            continue

        elif geradores and not cargas:
            for b in barras_ilha:
                deficit_por_barra[b] = 0.0
                wind_bus = [w for w in wind_ger if w.bus.id == b]
                if wind_bus:
                    curtailed = sum(w.get_power_output(periodo) for w in wind_bus)
                    curtailment_bus[b] = curtailment_bus.get(b, 0.0) + curtailed * sistema.power.pb
            continue

        elif cargas and not geradores:
            if not wind_ger:
                # Caso 1: Não temos nem geração eólica → déficit total das cargas
                for c in cargas:
                    deficit_por_barra[c.bus.id] =  (deficit_por_barra.get(c.bus.id, 0.0)
                                                    + c.demand_p * sistema.power.pb)
                novas_ilhas_com_deficit.add(id_ilha)
            else:
                # Caso 2: Temos geração eólica → precisamos balancear carga vs eólica
                solver = PyomoSolver(sistema_ilha, periodo=periodo)
                solver.build(**config_modelo)
                solver.solve(**config_solver, tee=False)
                avaliado += 1
                df_result = extrair_resultados(solver, system=sistema_ilha)
                deficit_ilha = df_result[df_result["tipo"] == "deficit"]["valor"].sum()
                if deficit_ilha > 1e-8:
                    novas_ilhas_com_deficit.add(id_ilha)
                    df_deficit = df_result[df_result["tipo"] == "deficit"]
                    for _, row in df_deficit.iterrows():
                        deficit_por_barra[row["id"]] = (row["valor"] +
                                                        deficit_por_barra.get(row["id"], 0.0))

        elif len(barras_ilha) == 1:
            # Geração e carga na mesma barra
            deficit = max(total_carga - total_wind - total_geracao, 0) * sistema.power.pb
            deficit_por_barra[barras_ilha[0]] = deficit
            novas_ilhas_com_deficit.add(id_ilha)

        else:
            # Caso geral: roda FPO para avaliar deficit na ilha
            solver = PyomoSolver(sistema_ilha, periodo=periodo)
            solver.build(**config_modelo)
            solver.solve(**config_solver)
            cont_fpo += 1
            df_result = extrair_resultados(solver, system=sistema_ilha)
            deficit_ilha = df_result[df_result["tipo"] == "deficit"]["valor"].sum()
            if deficit_ilha > 1e-8:
                novas_ilhas_com_deficit.add(id_ilha)
                df_deficit = df_result[df_result["tipo"] == "deficit"]
                for _, row in df_deficit.iterrows():
                    deficit_por_barra[row["id"]] = (row["valor"] +
                                                    deficit_por_barra.get(row["id"], 0.0))

    deficit_por_barra["TOTAL"] = sum(v for k, v in deficit_por_barra.items() if k != "sistema")
    retorno = False
    if deficit_por_barra["TOTAL"] == 0 or deficit_por_barra["TOTAL"] is None:
        retorno = True
    return retorno, cont_fpo
