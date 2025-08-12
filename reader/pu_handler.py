"""
Módulo `pu_handler`

Responsável por converter os dados de potência ativos e limites físicos
de elementos elétricos do sistema para a base de potência (pu),
com base no valor de referência PB (em MVA).

Autor: Giovani Santiago Junqueira
"""

from electric_models.system import FullSystem

def normalizar_fullsystem_para_pu(full: FullSystem) -> None:
    """
    Converte todos os dados de potência ativa e limites de operação
    do sistema para pu, usando a base de potência fornecida.

    Args:
        full (FullSystem): Sistema completo contendo subsistemas elétricos.
        pb (float): Base de potência em MVA. Default é 100.
    """

    pb = full.power.pb

    for bus in full.power.buses:
        # ✅ Normalizar geradores
        for g in bus.generators:
            if hasattr(g, "gmax"):
                g.gmax /= pb
            if hasattr(g, "gmin"):
                g.gmin /= pb
            # ✅ Normalizar curva de potência de geradores eólicos (se existir)
            if hasattr(g, "power_curve") and g.power_curve is not None:
                g.power_curve = {k: v / pb for k, v in g.power_curve.items()}

        # ✅ Normalizar cargas
        for c in bus.loads:
            c.demand_p /= pb

        # ✅ Normalizar deficits
        for d in bus.deficits:
            d.max_deficit /= pb

    # ✅ Normalizar limites de linhas
    for l in full.power.lines:
        l.pmax /= pb

    # ✅ Normalizar limites de transformadores
    for t in full.power.transformers:
        t.pmax /= pb
