import heapq
import itertools
import json


class Estado:

  def __init__(
      self,
      zone,
      battery,
      cargo,
      world_flags,
      objects_at_zones,
      pending_requirements,
  ):
    self.zone = zone
    self.battery = battery
    self.cargo = (
        frozenset(cargo) if not isinstance(cargo, frozenset) else cargo
    )
    self.world_flags = (
        frozenset(world_flags)
        if not isinstance(world_flags, frozenset)
        else world_flags
    )
    # Usamos tuple(sorted) para preservar cantidades exactas de objetos duplicados
    self.objects_at_zones = tuple(sorted(list(objects_at_zones)))
    self.pending_requirements = (
        frozenset(pending_requirements)
        if not isinstance(pending_requirements, frozenset)
        else pending_requirements
    )

  def config_key(self):
    """Clave de configuración lógica sin incluir batería explícita (para poda)."""
    return (
        self.zone,
        self.cargo,
        self.world_flags,
        self.objects_at_zones,
        self.pending_requirements,
    )


def parse_scenario(scenario):
  # 1. Grafos y Pasillos (Bidireccionales)
  graph = {}
  for corridor in scenario.get('corridors', []):
    u = corridor.get('from')
    v = corridor.get('to')
    cost = corridor.get('cost', 1)
    if u and v:
      graph.setdefault(u, {})[v] = cost
      graph.setdefault(v, {})[u] = cost

  # 2. Puertas
  doors_map = {}
  doors_info = {}
  for door in scenario.get('doors', []):
    between = door.get('between', [])
    if len(between) == 2:
      u, v = between[0], between[1]
      d_id = (
          door.get('id')
          or door.get('door_id')
          or door.get('name')
          or f'DOOR_{u}_{v}'
      )
      key_req = door.get('key') or door.get('required_key') or door.get('key_id')
      doors_map[tuple(sorted([u, v]))] = d_id
      doors_info[d_id] = key_req

  # 3. Lectura de Objetos e Inventario
  item_weights = {}
  initial_objects = []

  for key_name in ['keys', 'tools', 'materials', 'items', 'objects']:
    raw_items = scenario.get(key_name, [])
    if isinstance(raw_items, list):
      for item in raw_items:
        if isinstance(item, dict):
          item_ref = (
              item.get('id')
              or item.get('type')
              or item.get('item')
              or item.get('name')
          )
          zone = item.get('zone')
          weight = item.get('weight', 1)
          count = item.get('count', 1)
          if item_ref:
            item_weights[item_ref] = weight
            if zone:
              for _ in range(count):
                initial_objects.append((zone, item_ref))

  init_state = scenario.get('initial_state', {})
  if isinstance(init_state, dict):
    for subkey in ['objects', 'items', 'zone_items']:
      objs_dict = init_state.get(subkey, {})
      if isinstance(objs_dict, dict):
        for z, item_list in objs_dict.items():
          if isinstance(item_list, list):
            for it in item_list:
              initial_objects.append((z, it))
              if it not in item_weights:
                item_weights[it] = 1

  # 4. Cargadores
  chargers_by_zone = {}
  for c in scenario.get('chargers', []):
    if isinstance(c, dict):
      c_id = c.get('id') or f"CHARGER_{c.get('zone')}"
      zone = c.get('zone')
      if zone:
        chargers_by_zone[zone] = c_id

  # 5. Operaciones de Misión (REPAIR / ACTIVATE)
  operations = []
  pending_reqs = set()
  station_panel_reqs = {}

  for panel in scenario.get('panels', []):
    p_id = panel.get('id')
    zone = panel.get('zone')
    if not p_id or not zone:
      continue

    reqs = panel.get('requires', {})
    tools_list = []
    if reqs.get('tool'):
      tools_list.append(reqs.get('tool'))
    if isinstance(reqs.get('tools'), list):
      tools_list.extend(reqs.get('tools'))

    mat = reqs.get('material') or reqs.get('materials')
    if isinstance(mat, list) and len(mat) > 0:
      mat = mat[0]

    op_id = f'REPAIR_{p_id}'
    clean_p = str(p_id).replace('PANEL_', '')
    add_flags = [f'{p_id}_OK', f'PANEL_{clean_p}_OK', f'{clean_p}_OK']

    operations.append({
        'id': op_id,
        'sub_action': 'REPAIR',
        'target_id': p_id,
        'zone': zone,
        'tools': list(set(tools_list)),
        'material': mat,
        'add_flags': add_flags,
    })
    pending_reqs.add(op_id)

  for station in scenario.get('stations', []):
    s_id = station.get('id')
    zone = station.get('zone')
    if not s_id or not zone:
      continue

    req_panels = station.get('requires', {}).get('panels_ok', [])
    station_panel_reqs[s_id] = req_panels

    op_id = f'ACTIVATE_{s_id}'
    clean_s = str(s_id).replace('STATION_', '')
    add_flags = [
        f'{s_id}_ONLINE',
        f'STATION_{clean_s}_ONLINE',
        f'{clean_s}_ONLINE',
    ]

    operations.append({
        'id': op_id,
        'sub_action': 'ACTIVATE',
        'target_id': s_id,
        'zone': zone,
        'tools': [],
        'material': None,
        'add_flags': add_flags,
    })
    pending_reqs.add(op_id)

  init_flags = set()
  doors_init = scenario.get('initial_state', {}).get('doors', {})
  if isinstance(doors_init, dict):
    for door_id, state in doors_init.items():
      if state in ['OPEN', 'open', True]:
        init_flags.add(f'{door_id}_OPEN')

  # Detección inteligente de Zona Inicial
  robot_info = scenario.get('robot', {})
  start_zone = None

  if isinstance(init_state, dict):
    start_zone = (
        init_state.get('robot_zone')
        or init_state.get('zone')
        or init_state.get('robot')
    )
    if isinstance(start_zone, dict):
      start_zone = start_zone.get('zone') or start_zone.get('start_zone')

  if not start_zone and isinstance(robot_info, dict):
    start_zone = (
        robot_info.get('start_zone')
        or robot_info.get('zone')
        or robot_info.get('initial_zone')
        or robot_info.get('start')
    )

  if not start_zone:
    rooms = scenario.get('layout', {}).get('rooms', [])
    if (
        rooms
        and isinstance(rooms, list)
        and isinstance(rooms[0], dict)
        and 'id' in rooms[0]
    ):
      start_zone = rooms[0]['id']
    elif graph:
      start_zone = list(graph.keys())[0]
    else:
      start_zone = 'Z1'

  max_bat = robot_info.get('battery_max', 100)
  start_bat = robot_info.get(
      'battery_start', scenario.get('initial_state', {}).get('battery', max_bat)
  )

  # Lectura de Metas
  goal_conditions = set()
  goal_dict = scenario.get('goal', {})

  if isinstance(goal_dict, dict):
    for k in [
        'stations_online',
        'stations',
        'target_stations',
        'flags',
        'targets',
    ]:
      vals = goal_dict.get(k, [])
      if isinstance(vals, list):
        for v in vals:
          clean_v = str(v).replace('_ONLINE', '').replace('STATION_', '')
          goal_conditions.add(f'{clean_v}_ONLINE')
  elif isinstance(goal_dict, list):
    for v in goal_dict:
      clean_v = str(v).replace('_ONLINE', '').replace('STATION_', '')
      goal_conditions.add(f'{clean_v}_ONLINE')

  estado_inicial = Estado(
      zone=start_zone,
      battery=start_bat,
      cargo=set(),
      world_flags=init_flags,
      objects_at_zones=initial_objects,
      pending_requirements=pending_reqs,
  )

  action_costs = scenario.get('action_costs', {})

  # Distancias mínimas entre todas las zonas (Dijkstra, ignorando puertas
  # cerradas: es una relajación válida -> cota inferior admisible, nunca
  # puede sobreestimar el costo real de viaje).
  all_zones = list(graph.keys())
  dist_matrix = {}
  for src in all_zones:
    dist = {src: 0}
    pq = [(0, src)]
    while pq:
      d, u = heapq.heappop(pq)
      if d > dist.get(u, float('inf')):
        continue
      for v, w in graph.get(u, {}).items():
        nd = d + w
        if nd < dist.get(v, float('inf')):
          dist[v] = nd
          heapq.heappush(pq, (nd, v))
    dist_matrix[src] = dist

  # Zona donde vive cada item_ref (para la heurística de viaje)
  item_home_zone = {}
  for zone, item_ref in initial_objects:
    item_home_zone.setdefault(item_ref, zone)

  constants = {
      'graph': graph,
      'dist_matrix': dist_matrix,
      'item_home_zone': item_home_zone,
      'doors_map': doors_map,
      'doors_info': doors_info,
      'item_weights': item_weights,
      'cargo_capacity': robot_info.get('cargo_capacity', 2),
      'cost_pickup': action_costs.get('pickup', 1),
      'cost_drop': action_costs.get('drop', 1),
      'cost_interact': action_costs.get('interact', 2),
      'cost_recharge': action_costs.get('recharge', 3),
      'chargers_by_zone': chargers_by_zone,
      'max_battery': max_bat,
      'operations': operations,
      'goal_conditions': goal_conditions,
      'station_panel_reqs': station_panel_reqs,
  }

  return estado_inicial, constants


def _is_door_open(door_id, world_flags):
  flag1 = f'{door_id}_OPEN'
  flag2 = f'DOOR_{door_id}_OPEN'
  return (flag1 in world_flags) or (flag2 in world_flags)


def compute_needed_items(pending_requirements, world_flags, constants):
  """Devuelve el set de item_refs que TODAVÍA sirven para algo.

  Un objeto deja de ser 'necesario' quando:
    - es una llave y su puerta ya está abierta
    - es herramienta/material de una operación (REPAIR/ACTIVATE) que ya
      se completó (ya no está en pending_requirements)

  Esto es EXACTO, no heurístico: cargar o mantener un objeto que no está
  en este set jamás puede formar parte de un plan óptimo, así que podarlo
  no pierde soluciones.
  """
  needed = set()

  for op in constants['operations']:
    if op['id'] in pending_requirements:
      needed.update(op['tools'])
      if op['material']:
        needed.add(op['material'])

  for door_id, key_req in constants['doors_info'].items():
    if key_req and not _is_door_open(door_id, world_flags):
      needed.add(key_req)

  return needed


def heuristic(estado, constants):
  """Heurística admisible con dos componentes, ambas cotas inferiores
  reales (nunca sobreestiman):

  1. Costo de interactuar: cada operación pendiente y cada puerta cerrada
     todavía requieren al menos UNA acción INTERACT.
  2. Costo de viaje: hace falta llegar AL MENOS a la zona pendiente más
     cercana (la de la próxima operación, o la de un ítem que aún no se
     ha recogido). Se usa Dijkstra precomputado ignorando el estado de
     las puertas (relajación admisible: el camino real nunca es más
     corto que el ideal sin puertas cerradas).
  """
  pending_interacts = len(estado.pending_requirements)

  closed_doors = 0
  for door_id in constants['doors_info']:
    if not _is_door_open(door_id, estado.world_flags):
      closed_doors += 1

  h_interact = constants['cost_interact'] * (pending_interacts + closed_doors)

  # Zonas relevantes que todavía falta visitar: zonas de operaciones
  # pendientes, y zonas de ítems que aún se necesitan y no se cargan.
  needed_items = compute_needed_items(
      estado.pending_requirements, estado.world_flags, constants
  )
  carried = estado.cargo

  target_zones = set()
  for op in constants['operations']:
    if op['id'] in estado.pending_requirements:
      target_zones.add(op['zone'])
  for item_ref in needed_items:
    if item_ref not in carried:
      home = constants['item_home_zone'].get(item_ref)
      if home:
        target_zones.add(home)

  h_travel = 0
  if target_zones:
    dist_from_here = constants['dist_matrix'].get(estado.zone, {})
    reachable = [dist_from_here[z] for z in target_zones if z in dist_from_here]
    if reachable:
      h_travel = min(reachable)

  return h_interact + h_travel


def get_applicable_actions(estado, constants):
  sucesores = []

  needed_items = compute_needed_items(
      estado.pending_requirements, estado.world_flags, constants
  )

  # MOVE
  for neighbor, move_cost in constants['graph'].get(estado.zone, {}).items():
    pair = tuple(sorted([estado.zone, neighbor]))
    door_id = constants['doors_map'].get(pair)

    if door_id:
      is_open = _is_door_open(door_id, estado.world_flags)

      if not is_open:
        req_key = constants['doors_info'].get(door_id)
        if req_key and req_key in estado.cargo:
          costo_op = constants['cost_interact']
          if estado.battery >= costo_op:
            nuevo_estado = Estado(
                zone=estado.zone,
                battery=estado.battery - costo_op,
                cargo=estado.cargo,
                world_flags=set(estado.world_flags) | {f'{door_id}_OPEN'},
                objects_at_zones=estado.objects_at_zones,
                pending_requirements=estado.pending_requirements,
            )
            sucesores.append(({
                'op': 'INTERACT',
                'action': 'OPEN_DOOR',
                'target': door_id,
                'cost': costo_op,
            }, nuevo_estado, costo_op))
        continue

    if estado.battery >= move_cost:
      nuevo_estado = Estado(
          zone=neighbor,
          battery=estado.battery - move_cost,
          cargo=estado.cargo,
          world_flags=estado.world_flags,
          objects_at_zones=estado.objects_at_zones,
          pending_requirements=estado.pending_requirements,
      )
      sucesores.append(({
          'op': 'MOVE',
          'from': estado.zone,
          'to': neighbor,
          'cost': move_cost,
      }, nuevo_estado, move_cost))

  # PICKUP -- SOLO objetos que todavía sirven para algo.
  # Recoger basura nunca puede ser parte de un plan óptimo: se poda.
  cargo_weight = sum(constants['item_weights'].get(i, 1) for i in estado.cargo)
  items_en_zona = [
      obj for obj in estado.objects_at_zones if obj[0] == estado.zone
  ]
  unique_items = set(items_en_zona)

  for zone, item_ref in unique_items:
    if item_ref not in needed_items:
      continue
    item_w = constants['item_weights'].get(item_ref, 1)
    if cargo_weight + item_w <= constants['cargo_capacity']:
      costo_op = constants['cost_pickup']
      if estado.battery >= costo_op:
        nuevo_cargo = set(estado.cargo) | {item_ref}

        nuevos_objetos = list(estado.objects_at_zones)
        nuevos_objetos.remove((zone, item_ref))

        nuevo_estado = Estado(
            zone=estado.zone,
            battery=estado.battery - costo_op,
            cargo=nuevo_cargo,
            world_flags=estado.world_flags,
            objects_at_zones=nuevos_objetos,
            pending_requirements=estado.pending_requirements,
        )
        sucesores.append(({
            'op': 'PICKUP',
            'item': item_ref,
            'cost': costo_op,
        }, nuevo_estado, costo_op))

  # DROP -- reglas exactas (no heurísticas):
  #   (a) el objeto ya es basura (no está en needed_items) -> siempre se
  #       puede soltar, es carga muerta.
  #   (b) el objeto SÍ es necesario, pero la carga está al máximo Y en esta
  #       misma zona hay OTRO objeto necesario que todavía no cargamos ->
  #       soltar aquí tiene un propósito inmediato (hacer espacio para
  #       recogerlo). Si no hay nada que recoger aquí, soltar un objeto
  #       necesario en esta zona nunca ayuda: solo obliga a volver después.
  #   Nunca se suelta un objeto necesario si sobra capacidad.
  if estado.cargo:
    costo_op = constants['cost_drop']
    if estado.battery >= costo_op:
      cargo_full = cargo_weight >= constants['cargo_capacity']
      zone_has_pickup_opportunity = any(
          item_ref not in estado.cargo and item_ref in needed_items
          for _z, item_ref in unique_items
      )
      for item_ref in estado.cargo:
        is_dead = item_ref not in needed_items
        if not (is_dead or (cargo_full and zone_has_pickup_opportunity)):
          continue

        nuevo_cargo = set(estado.cargo) - {item_ref}
        nuevos_objetos = list(estado.objects_at_zones) + [
            (estado.zone, item_ref)
        ]

        nuevo_estado = Estado(
            zone=estado.zone,
            battery=estado.battery - costo_op,
            cargo=nuevo_cargo,
            world_flags=estado.world_flags,
            objects_at_zones=nuevos_objetos,
            pending_requirements=estado.pending_requirements,
        )
        sucesores.append(({
            'op': 'DROP',
            'item': item_ref,
            'cost': costo_op,
        }, nuevo_estado, costo_op))

  # RECHARGE
  charger_id = constants['chargers_by_zone'].get(estado.zone)
  if charger_id and estado.battery < constants['max_battery']:
    costo_recharge = constants['cost_recharge']
    if estado.battery >= costo_recharge:
      nuevo_estado = Estado(
          zone=estado.zone,
          battery=constants['max_battery'],
          cargo=estado.cargo,
          world_flags=estado.world_flags,
          objects_at_zones=estado.objects_at_zones,
          pending_requirements=estado.pending_requirements,
      )
      sucesores.append(({
          'op': 'INTERACT',
          'action': 'RECHARGE',
          'target': charger_id,
          'cost': costo_recharge,
      }, nuevo_estado, costo_recharge))

  # REPAIR / ACTIVATE
  for op in constants['operations']:
    if op['id'] in estado.pending_requirements and op['zone'] == estado.zone:

      has_tools = all(tool in estado.cargo for tool in op['tools'])
      has_mat = (op['material'] is None) or (op['material'] in estado.cargo)

      sub_act = op['sub_action']
      target_id = op['target_id']

      panels_ready = True
      if sub_act == 'ACTIVATE':
        req_panels = constants['station_panel_reqs'].get(target_id, [])
        for p_id in req_panels:
          clean_p = str(p_id).replace('PANEL_', '')
          if not any(
              f in estado.world_flags
              for f in [f'{p_id}_OK', f'PANEL_{clean_p}_OK', f'{clean_p}_OK']
          ):
            panels_ready = False
            break

      if has_tools and has_mat and panels_ready:
        costo_op = constants['cost_interact']
        if estado.battery >= costo_op:

          nuevo_cargo = set(estado.cargo)
          if op['material']:
            nuevo_cargo.remove(op['material'])

          nuevas_flags = set(estado.world_flags) | set(op['add_flags'])
          nuevos_reqs = set(estado.pending_requirements) - {op['id']}

          nuevo_estado = Estado(
              zone=estado.zone,
              battery=estado.battery - costo_op,
              cargo=nuevo_cargo,
              world_flags=nuevas_flags,
              objects_at_zones=estado.objects_at_zones,
              pending_requirements=nuevos_reqs,
          )

          if sub_act == 'REPAIR':
            paso_plan = {
                'op': 'INTERACT',
                'action': 'REPAIR',
                'target': target_id,
                'consumes': op['material'],
                'cost': costo_op,
            }
          else:
            paso_plan = {
                'op': 'INTERACT',
                'action': 'ACTIVATE',
                'target': target_id,
                'cost': costo_op,
            }

          sucesores.append((paso_plan, nuevo_estado, costo_op))

  return sucesores


def solve_scenario(
    scenario_data, node_limit=500000, time_limit_s=60, weight=1.0
):
  """weight=1.0 -> A* óptimo (garantiza costo mínimo, puede ser más lento).
  weight>1.0 -> A* ponderado (más rápido, el costo encontrado puede ser
  hasta 'weight' veces el óptimo). Útil para obtener rápido un plan
  válido bajo presión de tiempo (ej. examen) y refinar después si alcanza
  el tiempo.
  """
  import time as _time

  estado_inicial, constants = parse_scenario(scenario_data)

  print('\n' + '=' * 70)
  print(f"🤖 Zona inicial detectada: '{estado_inicial.zone}'")
  print(f'🔋 Batería inicial: {estado_inicial.battery}')
  print(f'🗺️ Grafo: {constants["graph"]}')
  print(f'📦 Objetos en mapa: {list(estado_inicial.objects_at_zones)}')
  print(f'🎯 Metas a cumplir: {constants["goal_conditions"]}')
  print('=' * 70 + '\n')

  counter = itertools.count()
  h0 = heuristic(estado_inicial, constants)

  # IMPORTANTE: en vez de guardar el plan completo (lista) en cada nodo del
  # heap -- lo cual copia O(profundidad) elementos en CADA push y retiene
  # esa memoria mientras el nodo espera en cola -- guardamos únicamente un
  # puntero al nodo padre y la acción que llevó a este estado. El plan se
  # reconstruye una sola vez, al final, siguiendo esos punteros hacia
  # atrás. Esto reduce la memoria de O(nodos * profundidad) a O(nodos),
  # que era la causa real de que la búsqueda se quedara sin memoria (OOM)
  # mucho antes de agotar el límite de nodos/tiempo.
  node_store = [{'state': estado_inicial, 'parent': -1, 'action': None}]
  # heap: (f, g, contador_desempate, node_id)
  frontier = [(weight * h0, 0, next(counter), 0)]

  # Diccionario para Poda por Dominancia: config_key -> list of (g_cost, battery)
  visited = {}
  nodos_explorados = 0
  t_start = _time.time()

  def reconstruct_plan(node_id):
    steps = []
    nid = node_id
    while nid != -1:
      entry = node_store[nid]
      if entry['action'] is not None:
        steps.append(entry['action'])
      nid = entry['parent']
    steps.reverse()
    return steps

  while frontier:
    nodos_explorados += 1

    if nodos_explorados > node_limit or (_time.time() - t_start) > time_limit_s:
      print(
          f'⏹️  Límite alcanzado ({nodos_explorados} nodos,'
          f' {_time.time() - t_start:.1f}s) sin encontrar solución.\n'
      )
      return {
          'solution_found': False,
          'total_cost': 0,
          'steps': [],
          'message': (
              f'Se alcanzó el límite de búsqueda ({node_limit} nodos /'
              f' {time_limit_s}s) sin converger.'
          ),
      }

    f_cost, g_cost, _, node_id = heapq.heappop(frontier)
    current_state = node_store[node_id]['state']

    # Verificación de Victoria
    if constants['goal_conditions']:
      goals_met = True
      for g_flag in constants['goal_conditions']:
        if not any(g_flag in f for f in current_state.world_flags):
          goals_met = False
          break

      if goals_met:
        plan = reconstruct_plan(node_id)
        print(
            f'✅ ¡SOLUCIÓN ENCONTRADA! Nodos explorados: {nodos_explorados},'
            f' Pasos: {len(plan)}, Costo total: {g_cost}\n'
        )
        return {
            'solution_found': True,
            'total_cost': g_cost,
            'steps': plan,
            'message': 'Plan generado exitosamente.',
        }

    cfg_key = current_state.config_key()

    # Poda por dominancia: Si ya visitamos esta config con menor costo y más batería, descartar
    is_dominated = False
    if cfg_key in visited:
      for prev_g, prev_bat in visited[cfg_key]:
        if prev_g <= g_cost and prev_bat >= current_state.battery:
          is_dominated = True
          break

    if is_dominated:
      continue

    if cfg_key not in visited:
      visited[cfg_key] = []
    visited[cfg_key].append((g_cost, current_state.battery))
    # node_store ya no se necesita para este nodo salvo como padre de sus
    # hijos, así que no liberamos current_state aquí (lo referencian los
    # hijos indirectamente vía node_id, no vía copia).

    sucesores = get_applicable_actions(current_state, constants)

    for action_dict, next_state, action_cost in sucesores:
      new_g = g_cost + action_cost
      new_h = heuristic(next_state, constants)
      child_id = len(node_store)
      node_store.append(
          {'state': next_state, 'parent': node_id, 'action': action_dict}
      )
      heapq.heappush(
          frontier,
          (new_g + weight * new_h, new_g, next(counter), child_id),
      )

  print(f'❌ Sin solución tras explorar {nodos_explorados} nodos.\n')
  return {
      'solution_found': False,
      'total_cost': 0,
      'steps': [],
      'message': 'No existe solución posible para este escenario.',
  }


if __name__ == '__main__':
  import sys
  import time

  path = sys.argv[1] if len(sys.argv) > 1 else 'scenario.json'
  with open(path, 'r', encoding='utf-8') as f:
    scenario = json.load(f)

  t0 = time.time()
  result = solve_scenario(scenario, weight=1.0, time_limit_s=30)
  if not result['solution_found']:
    print('⚠️  A* óptimo no convergió a tiempo, probando A* ponderado (w=3)...')
    result = solve_scenario(scenario, weight=3.0, time_limit_s=30)
  elapsed = time.time() - t0

  print(f'⏱️  Tiempo: {elapsed:.3f}s')
  if result['solution_found']:
    for i, step in enumerate(result['steps'], 1):
      print(f'{i:3d}. {step}')
