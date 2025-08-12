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

from .perfil_carga import perfilcarga
from .loader import DataLoader
from .pu_handler import normalizar_fullsystem_para_pu


__all__ = ["DataLoader", "perfilcarga", "normalizar_fullsystem_para_pu"]
