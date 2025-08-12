"""
build_snapshot.py

Este módulo define a função 'build_snapshot', responsável por criar um
SnapshotFullSystem a partir do FullSystem original, filtrando os elementos
ativos conforme o período t e o cenário de falhas fornecido.

Autor: Seu Nome
Data: 2025-08-03
"""

from typing import Dict
from electric_models.system import SnapshotFullSystem
from electric_models.power import SnapshotBus, SnapshotPowerSystem, Load, Deficit, Line
from electric_models.transformers import create_transformer
from electric_models.generation import create_generator


def build_snapshot(fullsystem, t_l: int, t_w: int, elementos_off: Dict) -> SnapshotFullSystem:
    """
    Monta um SnapshotFullSystem a partir do FullSystem original, filtrando
    os elementos conforme o período t e os elementos desativados (falhas).

    Args:
        fullsystem: Objeto FullSystem original.
        t (int): Período de simulação.
        elementos_off (dict): Elementos a desconsiderar, ex:
            {
                'generators': ['G1', 'G3'],
                'lines': ['L2'],
                'transformers': ['T1']
            }

    Returns:
        SnapshotFullSystem: Estrutura filtrada representando o snapshot do sistema.
    """

    snapshot_powersystem = SnapshotPowerSystem(
        buses=[],
        lines=[],
        transformers=[]
    )
    if hasattr(fullsystem, 'power') and fullsystem.power is not None:
        snapshot_buses = []
        if hasattr(fullsystem.power, 'buses') and fullsystem.power.buses:

            for bus in fullsystem.power.buses:
                loads = []
                for load in bus.loads:
                    if load.period == t_l:
                        l_attrs = vars(load).copy()
                        l_attrs['auto_register'] = False
                        loads.append(Load(**l_attrs))
                deficits = []
                for deficit in bus.deficits:
                    if deficit.period == t_l:
                        d_attrs = vars(deficit).copy()
                        d_attrs['auto_register'] = False
                        deficits.append(Deficit(**d_attrs))
                generators = []
                for g in bus.generators:

                    if g.id not in elementos_off.get('generators', []):
                        g_data = extract_constructor_data(g)
                        generators.append(create_generator(g_data))
                        if g.type == 'wind' and t_w in g.power_curve:
                            g_data['power_curve'] = {t_l: g.power_curve[t_w]}
                            generators.append(create_generator(g_data))

                snapshot_buses.append(SnapshotBus(
                    id=bus.id,
                    loads=loads,
                    generators=generators,
                    deficits=deficits
                ))
        snapshot_lines = []
        if hasattr(fullsystem.power, 'lines') and fullsystem.power.lines:
            for line in fullsystem.power.lines:
                if line.id not in elementos_off.get('lines', []):
                    snapshot_lines.append(Line(**vars(line)))
        snapshot_transformers = []
        if hasattr(fullsystem.power, 'transformers') and fullsystem.power.transformers:
            for trafo in fullsystem.power.transformers:
                if trafo.id not in elementos_off.get('transformers', []):
                    snapshot_transformers.append(create_transformer(**vars(trafo)))

        snapshot_powersystem = SnapshotPowerSystem(
            pb = fullsystem.power.pb if hasattr(fullsystem.power, 'pb') else 100.0,
            buses=snapshot_buses,
            lines=snapshot_lines,
            transformers=snapshot_transformers
        )

    snapshot_hydrosystem = fullsystem.hydro

    return SnapshotFullSystem(
        power=snapshot_powersystem,
        hydro=snapshot_hydrosystem,
        config = getattr(fullsystem, 'config', {})
    )

def extract_constructor_data(generator):
    """
    Extrai os parâmetros necessários para reconstruir um gerador via create_generator,
    com base nos atributos definidos no objeto original.

    Args:
        generator: Instância do gerador original.

    Returns:
        dict: Dicionário de parâmetros para create_generator.
    """
    data = {}

    # Atributos Base
    data['id'] = generator.id
    data['bus'] = generator.bus
    data['pg'] = generator.pg
    data['qg'] = generator.qg
    data['gmin'] = generator.gmin
    data['gmax'] = generator.gmax
    data['qmin'] = generator.qmin
    data['qmax'] = generator.qmax
    data['type'] = generator.type
    data['fictitious'] = generator.fictitious
    data['status'] = generator.status

    # Atributos de Confiabilidade
    data['taxa_falha'] = getattr(generator, 'taxa_falha', None)
    data['taxa_falha_transitoria'] = getattr(generator, 'taxa_falha_transitoria', None)
    data['taxa_reparo'] = getattr(generator, 'taxa_reparo', None)
    data['mttr'] = getattr(generator, 'mttr', None)
    data['mttf'] = getattr(generator, 'mttf', None)
    data['for_'] = getattr(generator, 'for_', None)

    # Tipo Hydro
    if generator.type == 'hydro':
        data['productivity'] = getattr(generator, 'productivity', None)
        data['plant'] = getattr(generator, 'plant', None)

    # Tipo Wind
    if generator.type == 'wind':
        data['power_curve'] = getattr(generator, 'power_curve', None)

    # Tipo Thermal + Subtipos (Coal, Nuclear, etc.)
    if generator.type == 'thermal' or hasattr(generator, 'comb'):
        data['a'] = getattr(generator, 'a', None)
        data['b'] = getattr(generator, 'b', None)
        data['c'] = getattr(generator, 'c', None)
        data['ramp_up'] = getattr(generator, 'ramp_up', None)
        data['ramp_down'] = getattr(generator, 'ramp_down', None)
        data['emission'] = getattr(generator, 'emission', None)
        data['mtu'] = getattr(generator, 'mtu', None)
        data['mtd'] = getattr(generator, 'mtd', None)
        data['hot_cost'] = getattr(generator, 'hot_cost', None)
        data['cold_cost'] = getattr(generator, 'cold_cost', None)
        data['htc'] = getattr(generator, 'htc', None)
        data['comb'] = getattr(generator, 'comb', None)
        data['ciclo'] = getattr(generator, 'ciclo', None)

    # Controle de registro
    data['auto_register'] = False

    return data
