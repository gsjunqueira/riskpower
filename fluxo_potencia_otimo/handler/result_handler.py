"""
Módulo `result_handler`

Consolida os resultados obtidos nas simulações de despacho ótimo, organiza os
dados em formatos estruturados (DataFrame, CSV) e prepara as saídas conforme
diferentes configurações de cenário e variáveis ativadas.

Autor: Giovani Santiago Junqueira
"""

__author__ = "Giovani Santiago Junqueira"

from collections.abc import Iterable
from pyomo.environ import value
import pandas as pd

def flatten(lista):
    """
    Achata uma lista de listas em uma lista simples.
    Ignora strings e DataFrames, que são iteráveis mas não devem ser expandidos.
    """
    for item in lista:
        if isinstance(item, pd.DataFrame):
            yield item
        elif isinstance(item, Iterable) and not isinstance(item, (str, bytes)):
            yield from flatten(item)
        else:
            raise TypeError(f"Tipo inválido na lista de resultados: {type(item)}")

def extrair_resultados(model, system, elemento_removido="None"):
    """
    Extrai os resultados do modelo Pyomo resolvido e retorna DataFrame com ID único.

    Args:
        model: Instância de PyomoSolver com o modelo resolvido.
        system: Instância FullSystem com dados e configuração.
        execucao (int or str, opcional): Número ou código da execução atual.
        elemento_removido (str): Elemento removido na análise N-1, se houver.

    Returns:
        pd.DataFrame: DataFrame com resultados e identificador único da simulação.
    """
    base = system.power.pb

    resultados = []

    # FOB
    resultados.append({
        "tipo": "FOB",
        "id": "total",
        "tempo": None,
        "valor": value(model.model.objetivo)
    })

    # Geração
    for g in model.model.P:
        resultados.append({
            "tipo": "geracao",
            'id': g,
            "valor": value(model.model.P[g]) * base
        })

    for w in model.model.W:
        resultados.append({
            "tipo": "geracao",
            'id': w,
            "valor": value(model.model.wind[w]) * base
        })

    # Fluxo
    if hasattr(model.model, "F"):
        for l in model.model.F:
            resultados.append({
                "tipo": "fluxo",
                "id": l,
                "valor": value(model.model.F[l]) * base
            })

    # Déficit
    if hasattr(model.model, "Deficit"):
        for b in model.model.Deficit:
            resultados.append({
                "tipo": "deficit",
                "id": b,
                "valor": value(model.model.Deficit[b]) * base
            })

    return pd.DataFrame(resultados)


def salvar_resultados_em_csv(lista_resultados, caminho_csv):
    """
    Salva os resultados de múltiplas simulações em um único CSV consolidado.

    Args:
        lista_resultados (list[pd.DataFrame]): Lista de DataFrames retornados por
        `extrair_resultados`.
        caminho_csv (str): Caminho completo para o arquivo CSV final.
    """
    lista = list(flatten(lista_resultados))
    df_consolidado = pd.concat(lista, ignore_index=True)
    df_consolidado.to_csv(caminho_csv, index=False)
