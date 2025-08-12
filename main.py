"""
main.py

Script principal para integração e execução dos módulos do projeto de confiabilidade
no setor elétrico. Este arquivo carrega o sistema elétrico, executa o fluxo de potência
ótimo (OPF), aplica métodos de análise de confiabilidade (enumeração exaustiva,
Monte Carlo sequencial e não sequencial), e por fim gera os relatórios com os resultados.

Fluxo principal:
1. Carregamento dos dados do sistema elétrico
2. Execução do OPF
3. Análises de confiabilidade
4. Geração de relatórios

Autor: Giovani Santiago Junqueira
"""

__author__ = "Giovani Santiago Junqueira"

import logging
from electric_models import build_snapshot
from electric_models.system import FullSystem
from reader import DataLoader , normalizar_fullsystem_para_pu

from copt import ExhaustiveEnum
from monte_carlo import MonteCarlo, MonteCarloConfig

# testar o Fluxo de Potência
from fluxo_potencia_otimo import PyomoSolver
from fluxo_potencia_otimo.handler import extrair_resultados
from crisp.utils import split_config

def configurar_logger():
    """
    Configura o sistema de logging para registrar mensagens no console
    com nível de detalhamento e formato padrão, e armazenar em arquivo.
    """
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)

    # Formatação
    formatter = logging.Formatter('[%(asctime)s] %(levelname)s: %(message)s', datefmt='%H:%M:%S')

    # Handler para o console
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # Handler para arquivo
    file_handler = logging.FileHandler('logs/execucao.log', mode='w')
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

def verificar_sistema(sistema):
    """
    Realiza a verificação estrutural e de integridade do sistema elétrico carregado.

    Essa função checa a presença dos principais componentes do sistema (barras, linhas,
    transformadores, geradores, cargas, déficits e usinas hidrelétricas), emitindo logs de erro
    ou aviso caso algum dado essencial esteja ausente. Ao final, registra um resumo do sistema
    carregado com contagens de elementos por tipo e período.

    Args:
        sistema: Objeto do sistema elétrico contendo os módulos 'power' e 'hydro',
                 normalmente gerado a partir do parser de entrada do modelo.

    Logs:
        - logging.error: Para componentes obrigatórios ausentes.
        - logging.warning: Para ausência de hidrelétricas (não obrigatórias).
        - logging.info: Resumo geral do sistema carregado.
        - logging.debug: Dump completo do objeto sistema (para depuração).

    Returns:
        None
    """
    # Verificações principais
    if not sistema or not sistema.power or not sistema.hydro:
        logging.error("Sistema elétrico mal carregado: 'power' ou 'hydro' ausentes.")
        return

    # Verificações detalhadas
    power = sistema.power
    hydro = sistema.hydro

    if not power.buses:
        logging.error("Dados ausentes: barras não carregadas.")
        return
    else:
        if not power.get_all_generators():
            logging.error("Dados ausentes: geradores não carregados.")
        if not power.get_all_loads():
            logging.error("Dados ausentes: cargas não carregadas.")
        if not power.get_all_deficits():
            logging.error("Dados ausentes: deficits não carregadas.")
    if not power.lines:
        logging.error("Dados ausentes: linhas não carregadas.")
        return

    if not hydro.plants:
        logging.warning("Nenhuma hidrelétrica encontrada no sistema.")

    logging.info(
        "Sistema carregado com sucesso: %d barras, %d linhas, "
        "%d hidrelétricas, %d geradores, %d cargas, %d períodos, %d deficits, %d períodos",
        len(power.buses),
        len(power.lines),
        len(hydro.plants),
        len(power.get_all_generators()),
        len({load.id.split("_t")[0] for load in power.get_all_loads() if load.demand_p > 0}),
        len({load.period for load in power.get_all_loads()}),
        len({deficit.id.split("_t")[0] for deficit in power.get_all_deficits()}),
        len({deficit.period for deficit in power.get_all_deficits()})
    )

    # (Opcional) Debug detalhado
    logging.debug("Sistema completo: %s", sistema)

def main():
    """
    Função principal que coordena a execução do sistema.
    Responsável por carregar os dados, executar análises e gerar relatórios.
    """
    configurar_logger()
    logging.info("Iniciando o sistema de confiabilidade elétrica...")


    # ---------------------------
    # ESCOLHER O CASO AQUI:
    # ---------------------------

    # caso = "DGER_BASE" # Caso Base
    caso = "DGER_MOD" # Caso Modificado


    json_path = "data/artigo.json"


    # === 1. Carregar sistema elétrico ===
    logging.info("Carregando dados do sistema elétrico...")
    loader = DataLoader(json_path, caso=caso)
    sistema: FullSystem = loader.carregar()

    # === 1. Carregando Configuração base para simulação no sistema elétrico
    config = {
        "delta": [1],
        "solver_name": 'glpk', # "glpk", # "highs",
        "deficit": True,
        "transporte": False,
        "fluxo_dc": True,
        "perdas": False,
        "rampa": False,
        "emissao": False
    }
    sistema.set_config(config)
    logging.info("Sistema carregado com sucesso.")
    verificar_sistema(sistema)
    logging.debug("Sistema carregado: %s", sistema )

    # === 2. Métodos de Confiabilidade ===
    # === 2.1 Enumeração exaustiva ===
    logging.info("Executando enumeração exaustiva...")
    copt = ExhaustiveEnum(
        full_system=sistema,
        incluir = ("gerador", "linha"))
    copt.build_n(5)
    copt.indicadores()

   # === 2.2 Monte Carlo Não Sequencial ===
    logging.info("Monte Carlo não sequencial...")
    # config = MonteCarloConfig()
    # resultado, ns = MonteCarlo(sistema, config).simular()
    # print(ns)
    # print(resultado)

    # # === 2. TESTAR FPO ===
    # normalizar_fullsystem_para_pu(sistema)
    # config_modelo, config_solver = split_config(sistema.config)
    # config_solver.get("solver_name", "highs").lower()
    # solver = PyomoSolver(sistema, periodo=0)
    # solver.build(**config_modelo)
    # solver.solve(**config_solver, tee=False)
    # df_result = extrair_resultados(solver, system=sistema)
    # print(df_result)

if __name__ == "__main__":
    main()
