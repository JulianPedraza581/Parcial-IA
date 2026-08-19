"""Planificador DFS con backtracking y orden de prioridad por reglas.

A diferencia de A*/UCS (que mantiene una frontera enorme en memoria) y del
planificador voraz puro (que puede ciclar sin memoria de lo ya visitado),
este enfoque:

  - Recorre el árbol en profundidad (memoria O(profundidad), no
    O(nodos_explorados)).
  - En cada estado, ordena los sucesores con la MISMA política de
    prioridad de dominio que el planificador voraz (repara/activa primero,
    abre puertas, etc.) -- así casi siempre "adivina" el camino correcto
    a la primera y apenas necesita retroceder.
  - Lleva un registro de "mejor batería vista por configuración lógica"
    para no repetir estados ya explorados sin posibilidad de progreso
    (evita ciclos como el A<->B que rompía al planificador puramente
    voraz), pero SÍ permite reintentar una configuración si llegamos con
    más batería que la vez anterior (podría desbloquear un camino que
    antes no alcanzaba).

No garantiza costo óptimo, pero encuentra una solución válida rápido si
existe una (y este escenario, según el propio equipo, sí la tiene).
"""

import json
import sys
import time

try:
  from . import solver_fixed as sf
except ImportError:
  import solver_fixed as sf


def order_successors(estado, constants, sucesores):
  needed_items = sf.compute_needed_items(
      estado.pending_requirements, estado.world_flags, constants
  )
  keys_for_closed_doors = {
      key for door_id, key in constants['doors_info'].items()
      if key and not sf._is_door_open(door_id, estado.world_flags)
  }

  def priority(entry):
    a = entry[0]
    if a['op'] == 'INTERACT' and a.get('action') in ('REPAIR', 'ACTIVATE'):
      return (0,)
    if a['op'] == 'INTERACT' and a.get('action') == 'OPEN_DOOR':
      return (1,)
    if a['op'] == 'DROP' and a['item'] not in needed_items:
      return (2,)
    if a['op'] == 'PICKUP':
      is_key_for_door = a['item'] in keys_for_closed_doors
      return (3, 0 if is_key_for_door else 1, a['item'])
    if a['op'] == 'INTERACT' and a.get('action') == 'RECHARGE':
      # Recargar solo si de verdad hace falta (batería < 60%); si no,
      # se pospone por debajo de MOVE para no gastar acciones de más.
      return (5,) if estado.battery < 0.6 * constants['max_battery'] else (8,)
    if a['op'] == 'DROP':
      return (6, a['item'] in keys_for_closed_doors, a['item'])
    if a['op'] == 'MOVE':
      return (7, a['to'])
    return (9,)

  # Si la batería está crítica, priorizamos recargar por encima de todo.
  if estado.battery < 0.25 * constants['max_battery']:
    def priority2(entry):
      a = entry[0]
      if a['op'] == 'INTERACT' and a.get('action') == 'RECHARGE':
        return (-1,)
      return priority(entry)
    return sorted(sucesores, key=priority2)

  return sorted(sucesores, key=priority)


def solve_dfs(scenario_data, max_steps=2000, time_limit_s=30):
  estado_inicial, constants = sf.parse_scenario(scenario_data)

  t_start = time.time()

  # best_battery_seen[config_key] = mejor batería con la que llegamos a
  # esa configuración lógica. Si volvemos a llegar con batería menor o
  # igual, no vale la pena re-explorar (ya lo intentamos con más margen).
  best_battery_seen = {}

  # Pila explícita de DFS: cada frame es (estado, lista_de_sucesores_ordenada, índice, accion_que_nos_trajo)
  stack = []

  def push_frame(estado, accion):
    sucesores = sf.get_applicable_actions(estado, constants)
    sucesores = order_successors(estado, constants, sucesores)
    stack.append({'estado': estado, 'sucesores': sucesores, 'idx': 0, 'accion': accion})

  push_frame(estado_inicial, None)
  best_battery_seen[estado_inicial.config_key()] = estado_inicial.battery

  steps_tried = 0

  def goals_met(estado):
    if not constants['goal_conditions']:
      return True
    return all(
        any(g_flag in f for f in estado.world_flags)
        for g_flag in constants['goal_conditions']
    )

  while stack:
    steps_tried += 1
    if steps_tried > max_steps or (time.time() - t_start) > time_limit_s:
      return {
          'solution_found': False,
          'total_cost': 0,
          'steps': [],
          'message': f'DFS no convergió en {max_steps} pasos / {time_limit_s}s.',
      }

    frame = stack[-1]
    estado = frame['estado']

    if goals_met(estado):
      plan = [f['accion'] for f in stack[1:]]
      total_cost = sum(a['cost'] for a in plan)
      return {
          'solution_found': True,
          'total_cost': total_cost,
          'steps': plan,
          'message': 'Plan generado exitosamente (DFS con backtracking, no garantiza óptimo).',
      }

    if frame['idx'] >= len(frame['sucesores']):
      # Sin más opciones desde aquí: retroceder.
      stack.pop()
      continue

    action_dict, next_state, action_cost = frame['sucesores'][frame['idx']]
    frame['idx'] += 1

    cfg_key = next_state.config_key()
    prev_best = best_battery_seen.get(cfg_key)
    if prev_best is not None and prev_best >= next_state.battery:
      continue  # ya exploramos esto con igual o más batería

    best_battery_seen[cfg_key] = next_state.battery
    push_frame(next_state, action_dict)

  return {
      'solution_found': False,
      'total_cost': 0,
      'steps': [],
      'message': 'DFS agotó todas las opciones: no hay solución posible.',
  }


if __name__ == '__main__':
  path = sys.argv[1] if len(sys.argv) > 1 else 'scenario.json'
  with open(path, 'r', encoding='utf-8') as f:
    scenario = json.load(f)

  t0 = time.time()
  result = solve_dfs(scenario, max_steps=200000, time_limit_s=30)
  elapsed = time.time() - t0

  print(f"solution_found={result['solution_found']}")
  print(f"total_cost={result['total_cost']}")
  print(f"steps={len(result['steps'])}")
  print(f'tiempo={elapsed*1000:.2f}ms')
  print(f"mensaje: {result['message']}")
  print()
  for i, step in enumerate(result['steps'], 1):
    print(f'{i:3d}. {step}')
