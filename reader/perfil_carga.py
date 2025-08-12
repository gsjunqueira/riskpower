"""
Módulo perfil_carga

Este módulo fornece a função `carregar_perfil_carga`, que gera uma matriz anual de carga horária
(364 dias x 24 horas) a partir de um arquivo JSON contendo os dados das Tabelas 1, 2 e 3 do sistema
IEEE-RTS (Reliability Test System). O modelo considera variações sazonais, semanais e diárias
de carga, baseando-se em perfis percentuais e em um valor definido de carga de pico anual.

O JSON de entrada deve conter três seções principais:
- "week": carga de pico semanal (% do pico anual) para cada uma das 52 semanas do ano.
- "day_week": fator diário por tipo de dia da semana (% do pico semanal).
- "hour": perfil horário (% do pico diário) para diferentes estações (winter, summer, spring),
          com diferenciação entre dias úteis (wkdy) e fins de semana (wknd), e mapeamento das
          semanas correspondentes a cada estação.

A função retorna uma lista de listas, onde cada item representa um dia do ano, e contém 24 valores
representando a carga horária daquele dia.

Exemplo de uso:
    >>> matriz = carregar_perfil_carga("perfil_carga_rts.json", pico_anual=2850)
    >>> carga_dia_1 = matriz[0]  # lista com 24 valores para o primeiro dia do ano

Autor: Giovani Santiago Junqueira
"""

import json

def perfilcarga(caminho_json: str, pico_anual: float = 1.0) -> list:
    """
    Lê o arquivo JSON contendo as Tabelas 1, 2 e 3 do IEEE-RTS e gera uma lista com
    364 dias, cada um contendo 24 valores de carga horária.

    Args:
        caminho_json (str): Caminho para o arquivo JSON.
        pico_anual (float): Valor do pico anual da carga (ex: 2850 MW). Default = 1.0 (pu).

    Returns:
        list[list[float]]: Lista com 364 listas de 24 valores (carga horária por dia).
    """
    with open(caminho_json, "r", encoding="utf-8") as f:
        dados = json.load(f)

    # Tabela 1: Carga semanal
    semanas = [dados["week"][str(i)] / 100 for i in range(1, 53)]

    # Tabela 2: Fator diário (% do pico semanal)
    fator_dia = {
        "Mon": dados["day_week"]["monday"] / 100,
        "Tue": dados["day_week"]["tuesday"] / 100,
        "Wed": dados["day_week"]["wednesday"] / 100,
        "Thu": dados["day_week"]["thursday"] / 100,
        "Fri": dados["day_week"]["friday"] / 100,
        "Sat": dados["day_week"]["saturday"] / 100,
        "Sun": dados["day_week"]["sunday"] / 100,
    }
    ordem_dias = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

    # Mapeamento de semanas para estação
    mapa_estacoes = {}
    for estacao in ["winter", "summer", "spring"]:
        for semana_str in dados["hour"][estacao]["semanas"]:
            mapa_estacoes[int(semana_str)] = estacao

    resultado = []
    for semana_idx in range(52):
        semana = semana_idx + 1
        fator_semana = semanas[semana_idx]
        estacao = mapa_estacoes.get(semana, "spring")
        perfil = dados["hour"][estacao]

        for i, dia in enumerate(ordem_dias):
            tipo = "wknd" if dia in ["Sat", "Sun"] else "wkdy"
            vetor_24h = [
                pico_anual * fator_semana * fator_dia[dia] * (h / 100)
                for h in perfil[tipo]
            ]
            resultado.append(vetor_24h)

    return resultado
