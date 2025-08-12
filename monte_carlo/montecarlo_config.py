"""
Módulo de configuração para simulações de confiabilidade por Monte Carlo.

Este módulo define a classe MonteCarloConfig, que encapsula os parâmetros
de entrada e os critérios de convergência utilizados na avaliação de 
indicadores de confiabilidade, como:

- LOLP: Loss of Load Probability
- EPNS: Expected Power Not Supplied
- LOLE: Loss of Load Expectation
- EENS: Expected Energy Not Supplied
- EIR: Energy Index of Reliability

Os parâmetros de configuração incluem:
- Carga base (em MW)
- Tolerâncias relativas desejadas (%)
- Erros relativos estatísticos alvo (β)
- Número máximo de simulações permitidas

A separação da configuração em uma classe dedicada promove modularidade,
reutilização e clareza no controle das simulações.

Autor: Giovani Santiago Junqueira
"""
# pylint: disable=too-many-instance-attributes, too-few-public-methods, too-many-arguments, too-many-positional-arguments
class MonteCarloConfig:
    """
    Classe de configuração que define os parâmetros de controle
    da simulação de confiabilidade baseada em Monte Carlo.

    Essa configuração inclui:
    - Carga base do sistema (em MW)
    - Tolerâncias relativas (%), que definem a precisão desejada para
      os indicadores de confiabilidade (LOLP, EPNS, LOLE, EENS, EIR)
    - Valores-alvo dos erros relativos (β) para convergência estatística
    - Limite máximo de simulações (ns_max)
    """

    def __init__(
        self,
        carga_base: float = None,
        tol_lolp: float = 1,  # Tolerância (%) para erro relativo do LOLP
        tol_epns: float = 1,  # Tolerância (%) para erro relativo do EPNS
        beta_lolp: float = 0.1, # Erro relativo desejado (β) para LOLP
        beta_epns: float = 0.1, # Erro relativo desejado (β) para EPNS
        ns_max: int = int(1e9),  # Número máximo de simulações permitidas
        seed = None
    ):
        """
        Inicializa os parâmetros de controle para a simulação Monte Carlo.

        Args:
            carga_base (float): Valor base da carga do sistema (MW).
            tol_lolp (float): Tolerância percentual do erro relativo para LOLP.
            tol_epns (float): Tolerância percentual do erro relativo para EPNS.
            tol_lole (float): Tolerância percentual do erro relativo para LOLE.
            tol_eens (float): Tolerância percentual do erro relativo para EENS.
            tol_eir (float): Tolerância percentual do erro relativo para EIR.
            beta_lolp (float): Valor-alvo do erro relativo (β) para o LOLP.
            beta_epns (float): Valor-alvo do erro relativo (β) para o EPNS.
            beta_lole (float): Valor-alvo do erro relativo (β) para o LOLE.
            beta_eens (float): Valor-alvo do erro relativo (β) para o EENS.
            beta_eir (float): Valor-alvo do erro relativo (β) para o EIR.
            ns_max (int): Número máximo de simulações de Monte Carlo.
        """
        self.carga_base = carga_base
        self.tol_lolp = tol_lolp
        self.tol_epns = tol_epns
        self.beta_lolp = beta_lolp
        self.beta_epns = beta_epns
        self.ns_max = ns_max
        self.seed = seed
