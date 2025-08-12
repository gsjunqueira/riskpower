"""
Módulo `fluxo_dc`

Modela o fluxo de potência DC com base na diferença angular entre barras.

Define as variáveis de ângulo (theta), calcula o fluxo F como expressão dependente 
de susceptância e diferença angular, e aplica as restrições de fluxo máximo por linha.

Autor: Giovani Santiago Junqueira
"""

__author__ = "Giovani Santiago Junqueira"

from pyomo.environ import Constraint, Expression, Var, Param, Reals, NonNegativeReals, Any
from fluxo_potencia_otimo.flags import safe_del


def aplicar_fluxo_dc(model, system):
    """
    Aplica o modelo de fluxo DC no sistema de despacho.

    - Define a variável `theta` (ângulo por barra).
    - Define `F` como expressão: F = susceptance * (theta_i - theta_j).
    - Aplica restrições de fluxo superior e inferior por linha.

    Args:
        model (ConcreteModel): Modelo Pyomo.
        system (FullSystem): Sistema com dados e configuração.
    """

    ramos_ativos = [
        ramo for ramo in (system.power.lines + system.power.transformers)
        if ramo.status
    ]

    model.susceptance = Param(
        model.L,
        initialize={linha.id: linha.suceptancia for linha in ramos_ativos},
        within=Reals
    )
    model.conductance = Param(
        model.L,
        initialize={linha.id: linha.condutancia for linha in ramos_ativos},
        within=Reals
    )
    model.f_max = Param(
        model.L,
        initialize={linha.id: linha.pmax for linha in ramos_ativos},
        within=NonNegativeReals
    )
    model.de = Param(
        model.L,
        initialize={linha.id: linha.from_bus.id for linha in ramos_ativos},
        within=Any
    )
    model.para = Param(
        model.L,
        initialize={linha.id: linha.to_bus.id for linha in ramos_ativos},
        within=Any
    )

    safe_del(model, 'theta')
    safe_del(model, 'F')

    model.theta = Var(model.B, domain=Reals)

    slack_bus = next(iter(model.B))
    if not model.theta[slack_bus].fixed:
        model.theta[slack_bus].fix(0.0
                                   )
    model.F = Expression(model.L, rule=lambda m, l:
        m.susceptance[l] * (m.theta[m.de[l]] - m.theta[m.para[l]])
    )

    model.restr_fluxo_sup = Constraint(
        model.L, rule=lambda m, l: m.F[l] <= m.f_max[l] + m.Overflow[l]
    )
    model.restr_fluxo_inf = Constraint(
        model.L, rule=lambda m, l: m.F[l] >= -m.f_max[l] - m.Overflow[l]
    )
    def balanco_por_barra(model, b):
        """
        Balanço de potência por barra para fluxo DC.

        Soma geração local, entrada de fluxo, subtrai saída e considera déficit se ativado.
        """
        if b not in model.B:
            return Constraint.Feasible

        geradores = [g.id for g in system.power.get_bus(b).generators if g.id in model.P]
        geracao = sum((model.P[g] for g in geradores), start=0)

        entrada = sum((model.F[l] for l in model.L if model.para[l] == b), start=0)
        saida = sum((model.F[l] for l in model.L if model.de[l] == b), start=0)

        wind = sum(model.wind[w] - model.Curtailment[w] for w in model.W
                   if next(g for g in system.power.get_all_generators() if g.id == w).bus.id == b)
        carga = model.demanda[b] if b in model.demanda else 0
        deficit = (model.Deficit[b] if b in model.D else 0)

        return geracao + entrada - saida + deficit == carga - wind
    safe_del(model, "balanco")
    model.balanco = Constraint(model.B, rule=balanco_por_barra)

    def curtailed_activation_rule(m, w):
        """
        Aplica a modelagem física de Overflow e Curtailment no modelo Pyomo.

        Esta função introduz variáveis de Overflow nas linhas e transformadores ativos do sistema,
        permitindo que o solver relaxe as restrições de fluxo em situações de congestionamento ou
        ilhamento, controlando de forma explícita quando o corte (curtailment) da geração eólica é
        permitido.

        Principais funcionalidades:
            - Cria a variável Overflow[l] associada a cada linha ou transformador ativo.
            - Ajusta as restrições de fluxo DC (superior e inferior) permitindo excesso de fluxo via
            Overflow.
            - Define a restrição CurtailmentActivation, que só libera curtailed da geração eólica
            quando
            existe Overflow em pelo menos uma linha conectada ao barramento da eólica.
            - Garante prioridade física à geração eólica no despacho, sem depender de penalização
            econômica.

        Args:
            model (ConcreteModel): Instância do modelo Pyomo a ser modificado.
            system (FullSystem): Sistema elétrico contendo a topologia e os dados dos equipamentos.
        
        Requisitos:
            - model.L deve estar previamente inicializado com os IDs das linhas e transformadores
            ativos.
            - model.W deve conter os IDs dos geradores eólicos.
            - model.Curtailment deve ser uma variável de decisão para o curtailed de geração eólica.
            - model.de e model.para devem mapear as extremidades (from_bus e to_bus) de cada linha.

        Efeitos:
            - Após chamada desta função, a curtailed da eólica só ocorrerá quando houver limitação
            física
            real (ilha ou fluxo congestionado), assegurando despacho prioritário da geração eólica.
        """
        bus_id = m.bus_wind[w]
        linhas_conectadas = [l for l in model.L if m.de[l] == bus_id or m.para[l] == bus_id]

        # Curtailment permitido apenas se Overflow em alguma linha conectada
        return m.Curtailment[w] <= sum(m.Overflow[l] for l in linhas_conectadas)

    model.CurtailmentActivation = Constraint(model.W, rule=curtailed_activation_rule)
