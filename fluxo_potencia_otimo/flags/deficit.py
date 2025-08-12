"""
Módulo `deficit`

Define a modelagem do corte de carga (déficit) no modelo de despacho.

Adiciona variáveis, restrições e expressão de penalidade associadas ao não atendimento.

Autor: Giovani Santiago Junqueira
"""

__author__ = "Giovani Santiago Junqueira"

from pyomo.environ import Constraint, Expression, Param, Var, NonNegativeReals, Set
from fluxo_potencia_otimo.flags import safe_del

def aplicar_deficit(model, system, periodo=None):
    """
    Aplica a modelagem do déficit ao modelo Pyomo.

    Define os parâmetros, variáveis, restrições e a expressão de custo associada ao déficit.

    Args:
        model (ConcreteModel): Modelo Pyomo.
        system (FullSystem): Dados do sistema elétrico.
    """

    model.D = Set(initialize=sorted({d.bus.id for b in system.power.buses
                                     for d in b.deficits if d.period == periodo}))

    model.cost_deficit = Param(
        model.D,
        initialize={
            d.bus.id: d.cost
            for b in system.power.buses
            for d in b.deficits if d.period == periodo
        },
        within=NonNegativeReals,
        default=0.0,
    )

    model.max_deficit = Param(
        model.D,
        initialize={
            d.bus.id: d.max_deficit
            for b in system.power.buses
            for d in b.deficits if d.period == periodo
        },
        within=NonNegativeReals,
        default=0.0,
    )
    safe_del(model, "Deficit")
    model.Deficit = Var(model.D, domain=NonNegativeReals, initialize=0)

    model.limite_deficit = Constraint(
        model.D,
        rule=lambda model, b: model.Deficit[b] <= model.max_deficit[b]
    )


    model.custo_deficit = Expression(
        expr=sum(
            (model.Deficit[b] if b in model.D else 0) * model.cost_deficit[b]
            for b in model.D
        )
    )

    express_1 = model.custo_deficit

    model.custo_base = Expression(
        expr=sum(
            model.P[g] * model.custo[g]
            for g in model.G if not g.startswith("GF")
        )
    )
    express_2 = model.custo_base

    return express_1 + express_2
