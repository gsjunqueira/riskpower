"""
Pacote `utils`

Este pacote agrupa utilitários diversos utilizados no projeto `power_opt`.
Inclui funções de conversão de resultados, limpeza de diretórios e carregamento
de dados para o modelo de despacho ótimo de energia elétrica.

Módulos incluídos:
- `converter`: conversão de resultados para DataFrame estruturado
- `clean`: script principal para limpeza dos resultados
- `clean_handler`: funções auxiliares de limpeza
- `loader`: carregamento de dados do sistema

Autor: Giovani Santiago Junqueira
"""

__author__ = "Giovani Santiago Junqueira"

from .converter import split_config
from .ilha_deficit import avaliar_deficit_por_ilhas, avaliar_retorno_por_ilhas

__all__ = ["avaliar_deficit_por_ilhas", "avaliar_retorno_por_ilhas", "split_config"]
