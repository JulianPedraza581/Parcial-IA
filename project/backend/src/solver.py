"""Punto de entrada único para el frontend: mismo nombre de función que el
solver.py original (solve_scenario(scenario_data)) para no tener que
tocar nada del lado del frontend.

Estrategia:
  1. Intentar dfs_planner.solve_dfs() -- rápido (milisegundos), encuentra
     un plan válido pero no necesariamente óptimo.
  2. Si por algún motivo no encuentra nada (no debería pasar en escenarios
     resolubles), cae de respaldo a solver_fixed.solve_scenario() (A*
     corregido), con más tiempo, como último recurso.

Requiere que solver_fixed.py y dfs_planner.py estén en el mismo directorio.
"""

try:
  # Cuando solver.py se importa como parte del paquete (p. ej.
  # "from src.solver import solve_scenario", que es como lo hace uvicorn).
  from . import solver_fixed as _sf
  from . import dfs_planner as _dfs
except ImportError:
  # Cuando solver.py se ejecuta directamente como script suelto
  # (p. ej. "python solver.py scenario.json").
  import solver_fixed as _sf
  import dfs_planner as _dfs


def solve_scenario(scenario_data):
  result = _dfs.solve_dfs(scenario_data, max_steps=200000, time_limit_s=15)

  if result['solution_found']:
    return result

  print('⚠️  DFS no encontró plan, cayendo a A* (solver_fixed) como respaldo...')
  return _sf.solve_scenario(scenario_data, node_limit=2_000_000, time_limit_s=60, weight=3.0)


if __name__ == '__main__':
  import json
  import sys
  import time

  path = sys.argv[1] if len(sys.argv) > 1 else 'scenario.json'
  with open(path, 'r', encoding='utf-8') as f:
    scenario = json.load(f)

  t0 = time.time()
  result = solve_scenario(scenario)
  elapsed = time.time() - t0

  print(f"solution_found={result['solution_found']}")
  print(f"total_cost={result['total_cost']}")
  print(f"steps={len(result['steps'])}")
  print(f'tiempo={elapsed*1000:.2f}ms')
