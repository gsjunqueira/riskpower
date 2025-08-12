"""
:module: flags
:summary: Pacote de controle condicional de lógica por flags.
:author: Giovani Santiago Junqueira

Este pacote agrupa funções que implementam lógicas condicionais no modelo
de otimização, ativadas por flags configuradas no sistema.

Inclui:
- Restrições de rampa
- Modelagem de déficit
- Termos de emissão de CO₂
- Transporte de energia (balanço de potência)
- Fluxo de potência DC
- Iterações de cálculo e redistribuição de perdas elétricas
"""

__author__ = "Giovani Santiago Junqueira"

from .utils import flag_ativa, safe_del

from .deficit import aplicar_deficit
from .fluxo_dc import aplicar_fluxo_dc

__all__ = [
    "aplicar_deficit",
    "aplicar_fluxo_dc",
    "flag_ativa",
    "safe_del"
]
