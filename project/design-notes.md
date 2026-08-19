# Estado del Proyecto — Actualización tras diagnóstico

## Resumen ejecutivo

El diagnóstico original ("la búsqueda plana no puede con la explosión
combinatoria de logística con capacidad limitada") era **parcialmente
correcto pero no era la causa raíz**. Se encontraron y corrigieron **tres
bugs concretos de implementación** en `solver.py`. Después de arreglarlos,
la búsqueda plana (A*) sigue necesitando millones de nodos para converger
a la solución ÓPTIMA en este escenario — confirmando que sí hay una
combinatoria real de fondo — pero un **planificador DFS con backtracking
y orden de prioridad por reglas de dominio** encuentra una solución
VÁLIDA (no necesariamente óptima) en milisegundos, reutilizando el mismo
motor de acciones.

## Bugs encontrados en `solver.py` (código original)

1. **PICKUP y DROP sin restricción real.** El código permitía recoger
   cualquier objeto en cualquier momento y soltar cualquier objeto
   cargado en cualquier zona, sin importar si todavía servía para algo.
   Esto multiplica artificialmente el espacio de estados: el robot podía
   "jugar" con objetos ya inútiles (p. ej. una llave después de abrir su
   puerta) indefinidamente. **Fix:** función `compute_needed_items()` que
   calcula qué objetos siguen sirviendo (llaves de puertas aún cerradas,
   herramientas/materiales de operaciones aún pendientes). PICKUP y DROP
   se podan con reglas *exactas* (no heurísticas) basadas en esto — la
   poda nunca descarta un plan óptimo.

2. **No había A\* real, solo UCS.** El código decía haber migrado a A*
   con heurística admisible, pero el heap solo ordenaba por costo
   acumulado (`g`), sin sumar ninguna heurística (`h`). Se agregó una
   heurística admisible de dos componentes: costo mínimo de interactuar
   pendiente + distancia mínima de viaje (Dijkstra precomputado,
   ignorando el estado de las puertas como relajación válida).

3. **Fuga de memoria: cada nodo de la cola guardaba el plan completo.**
   El código hacía `plan + [accion]` en cada `push` al heap. Con
   millones de nodos en cola, cada uno reteniendo una copia de una lista
   de hasta 50-80 elementos, la memoria crecía como
   `O(nodos × profundidad)` y el proceso terminaba en OOM (`Killed`)
   mucho antes de agotar el presupuesto de nodos/tiempo. **Fix:**
   reconstrucción del plan por punteros a nodo padre (`node_store` +
   `reconstruct_plan()`), memoria `O(nodos)`.

## Conclusión tras arreglar los 3 bugs

Con las correcciones, A* (`solver_fixed.py`) ya no se cuelga por memoria
y explora estados mucho más relevantes (sin basura de PICKUP/DROP
inútiles). Aun así, para converger a la solución **óptima** de este
escenario específico necesita del orden de **millones de nodos** — porque
el problema de fondo (logística con capacidad 3, dos zonas de origen con
4 objetos cada una, 3 zonas de destino) **sí tiene una combinatoria real
de rutas y de qué llevar en cada viaje**. Esto confirma la intuición
original del equipo, aunque la causa técnica exacta era distinta.

## Decisión adoptada

Dado el tiempo de examen, se adopta un enfoque híbrido:

- **`dfs_planner.py`** (recomendado para uso inmediato): búsqueda DFS
  con backtracking, usando el mismo motor de acciones válidas, pero
  explorando en profundidad (memoria `O(profundidad)`, no
  `O(nodos_explorados)`) con una política de prioridad de dominio
  (reparar/activar > abrir puertas > soltar basura > recoger lo
  necesario > recargar si hace falta > moverse hacia lo pendiente).
  Encuentra un plan válido para el escenario de demo en **~4 ms**, con
  costo ~208 (no óptimo, el óptimo real ronda ~105-150 según lo que
  arroje la corrida de referencia).

- **`solver_fixed.py`**: A* corregido, disponible para correrlo en
  background con más tiempo/nodos si se necesita el costo
  verdaderamente óptimo (por ejemplo, para justificar el número en el
  informe). No se recomienda como el camino crítico del examen porque su
  tiempo de convergencia no está acotado de forma predecible para
  escenarios de esta complejidad.

## Próximos pasos sugeridos (si hay tiempo después del examen)

- Afinar la heurística de A* con una cota más fuerte tipo "distancia de
  ida y vuelta mínima por zona de recolección" para acelerar la
  convergencia a la solución óptima.
- Opcionalmente, ejecutar `dfs_planner.py` varias veces con pequeñas
  variaciones en el orden de desempate (p. ej. alternar qué llave/objeto
  se prioriza) y quedarse con el mejor costo de varias corridas — un
  "restart aleatorizado" barato que no requiere rediseñar nada.
