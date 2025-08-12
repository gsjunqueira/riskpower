"""
Módulo `model_builder`

Define as funções responsáveis por construir o modelo de despacho elétrico no Pyomo,
de forma modular e sequencial. A construção segue a ordem lógica: conjuntos,
parâmetros, variáveis, restrições e função objetivo.

Esse módulo centraliza toda a lógica de modelagem, isolando as implementações
condicionais por meio de funções auxiliares nos módulos de flags.

Autor: Giovani Santiago Junqueira
"""

__author__ = "Giovani Santiago Junqueira"

from pyomo.environ import (
    Constraint, NonNegativeReals, Objective, Param, Expression,
    Set, Var, minimize, Suffix, Any)
from fluxo_potencia_otimo.flags import (
    aplicar_deficit, aplicar_fluxo_dc, safe_del)

def definir_conjuntos(model, system):
    """
    Define os conjuntos do modelo a partir do sistema fornecido.

    Args:
        model (ConcreteModel): Modelo Pyomo.
        system (FullSystem): Objeto que contém os dados do sistema elétrico.
    """
    model.G = Set(initialize=[g.id for bus in system.power.buses
        for g in bus.generators if g.status and g.type != 'wind'])
    model.W = Set(initialize=[g.id for bus in system.power.buses
        for g in bus.generators if g.status and g.type == 'wind'])
    model.B = Set(initialize=[bus.id for bus in system.power.buses if bus.status])
    ramos_ativos = [
        ramo for ramo in (system.power.lines + system.power.transformers)
        if ramo.status
    ]
    model.L = Set(initialize=[ramo.id for ramo in ramos_ativos])

def definir_parametros(model, system, periodo=None):
    """
    Define os parâmetros do modelo a partir do sistema fornecido.

    Args:
        model (ConcreteModel): Modelo Pyomo.
        system (FullSystem): Objeto que contém os dados do sistema elétrico.
    """

    model.custo = Param(model.G, initialize={g.id: getattr(g, "cost", 0.0)
        for bus in system.power.buses for g in bus.generators if g.status and g.type != 'wind'})
    model.gmin = Param(model.G, initialize={g.id: g.gmin
        for bus in system.power.buses for g in bus.generators if g.status and g.type != 'wind'})
    model.gmax = Param(model.G, initialize={g.id: g.gmax
        for bus in system.power.buses for g in bus.generators if g.status and g.type != 'wind'})
    model.wind = Param(model.W,
        initialize={
            wind.id: wind.get_power_output(periodo)
            for bus in system.power.buses
            for wind in bus.generators
            if wind.status and wind.type == 'wind' and wind.get_power_output(periodo) is not None
        }
    )
    model.demanda = Param(model.B,
        initialize={
            load.bus.id: load.demand_p
            for bus in system.power.buses
            for load in bus.loads
            if load.status and load.period == periodo and load.demand_p is not None
        }
    )
    model.base = Param(initialize=system.power.pb)

    model.bus_wind = Param(
        model.W,
        initialize={g.id: g.bus.id for bus in system.power.buses for g in bus.generators
                    if g.type == 'wind'},
        within=Any
    )

def definir_variaveis(model):
    """
    Define as variáveis de decisão do modelo.

    Args:
        model (ConcreteModel): Modelo Pyomo.
        system (FullSystem): Objeto que contém os dados do sistema elétrico.
    """

    safe_del(model, 'dual')
    safe_del(model, 'P')

    model.Overflow = Var(model.L, domain=NonNegativeReals)
    model.P = Var(model.G, domain=NonNegativeReals, initialize=0.0)
    model.Curtailment = Var(model.W, domain=NonNegativeReals)
    model.dual = Suffix(direction=Suffix.IMPORT)

def definir_restricoes(model, system, periodo=None):
    """
    Define as restrições do modelo de despacho.

    Args:
        model (ConcreteModel): Modelo Pyomo.
        system (FullSystem): Objeto que contém os dados do sistema elétrico.
    """

    def limites_geracao_rule(model, g):
        """
        Restrição de limites inferior e superior de geração para cada gerador e tempo.
        """
        return (model.gmin[g], model.P[g], model.gmax[g])
    model.limites = Constraint(model.G, rule=limites_geracao_rule)


    def curtailed_limit_rule(model, w):
        """
        Restrição de limites do Curtailment.
        """
        return model.Curtailment[w] <= model.wind[w]

    model.CurtailmentLimit = Constraint(model.W, rule=curtailed_limit_rule)

    # Parte associada ao déficit ou geradores fictícios
    model.custo_total = Expression(expr=aplicar_deficit(model, system, periodo=periodo))

    # Aplica lógica condicional de fluxo dc ou transporte se configurada
    aplicar_fluxo_dc(model, system)

def definir_objetivo(model):
    """
    Define a função objetivo do modelo de otimização.

    A função objetivo pondera o custo de geração, a penalidade por emissão e o custo do déficit,
    combinando as expressões previamente definidas nos módulos especializados.

    Args:
        model (ConcreteModel): Modelo Pyomo.
        system (FullSystem): Objeto que contém os dados do sistema elétrico.
    """

    model.objetivo = Objective(
        expr=model.custo_total,
        sense=minimize
    )

def build_model(model, system, periodo=None):
    """
    Esta função constrói o modelo Pyomo de forma modular e ordenada:

    1. Conjuntos
    2. Parâmetros
    3. Variáveis de decisão
    4. Restrições (básicas e condicionais)
    5. Função objetivo (custo de geração, emissão, déficit)

    Todas as dependências são resolvidas na ordem correta para evitar conflitos e omissões.

    Args:
        model (ConcreteModel): Modelo Pyomo.
        system (FullSystem): Objeto com os dados do sistema elétrico.
    """
    definir_conjuntos(model, system)
    definir_parametros(model, system, periodo=periodo)
    definir_variaveis(model)
    definir_restricoes(model, system, periodo=periodo)
    definir_objetivo(model)
