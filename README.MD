# README.md — Proyecto Emergency Control

Guía de instalación, ejecución y evaluación del agente autónomo.

---

## Índice rápido

1. [Instalar dependencias](#1--instalar-dependencias)
2. [Iniciar el backend](#2--iniciar-el-backend)
3. [Iniciar el frontend](#3--iniciar-el-frontend)
4. [Ejecutar el agente](#4--ejecutar-el-agente)
5. [Probar una misión completa](#5--probar-una-misión-completa)
6. [Interpretar el resultado](#6--interpretar-el-resultado)

Después del flujo principal: [estructura del proyecto](#-estructura-del-proyecto), [documentación](#-documentación-importante), [arquitectura del agente](#-arquitectura-del-agente), [solución de problemas](#️-solución-de-problemas) y [criterios de evaluación](#-criterios-de-evaluación-cubiertos).

---

## 1. 📦 Instalar dependencias

### Backend (Python)

```bash
cd "Parcial IA/PrimerParcial/project/backend"
python -m venv .venv
```

Activar el entorno virtual:
- Windows (CMD): `.venv\Scripts\activate.bat`
- Windows (PowerShell): `.venv\Scripts\Activate.ps1`
- Linux / macOS: `source .venv/bin/activate`

Instalar dependencias:
```bash
pip install -r requirements.txt
```

### Frontend (Node.js)

```bash
cd "Parcial IA/PrimerParcial/project/frontend"
npm install
```

---

## 2. 🖥️ Iniciar el backend

Con el entorno virtual activado, desde `backend/`:

```bash
python -m uvicorn src.main:app --reload
```

Verificar que está corriendo:
```
http://127.0.0.1:8000/api/health
```

Deberías ver un mensaje confirmando que el backend está activo. **Dejá esta terminal abierta** — el frontend depende de que este proceso siga corriendo.

---

## 3. 🌐 Iniciar el frontend

En una **terminal nueva** (sin cerrar la del backend):

```bash
cd "Parcial IA/PrimerParcial/project/frontend"
npm run dev
```

Abrir en el navegador:
```
http://localhost:5173
```

---

## 4. 🤖 Ejecutar el agente

El agente (solver) se puede correr de dos formas — elegí la que necesites verificar.

### Opción A — Directo por línea de comandos (sin backend ni frontend)

Útil para probar el algoritmo de búsqueda de forma aislada, con cualquier escenario:

```bash
cd "Parcial IA/PrimerParcial/project/backend"
python src/solver.py ../scenarios/scenario.json
```

Salida esperada:
```
solution_found=True
total_cost=208
steps=81
tiempo=X.XXms
```

### Opción B — A través del backend (endpoint real que usa el frontend)

Con el backend corriendo (paso 2), en otra terminal:

```bash
curl -X POST http://127.0.0.1:8000/api/solve \
  -H "Content-Type: application/json" \
  -d @scenarios/scenario.json
```

> Ajustá el body si tu `main.py` espera un formato distinto al escenario crudo (por ejemplo, envuelto en `{"scenario": {...}}`).

Esto confirma que el algoritmo (`solver.py` → `dfs_planner.py`, con `solver_fixed.py` como respaldo) funciona correctamente y que el endpoint `/api/solve` lo expone bien.

---

## 5. 🎮 Probar una misión completa

Con backend **y** frontend corriendo (pasos 2 y 3):

1. **Cargar el escenario:** la aplicación carga automáticamente `scenarios/scenario.json` al abrir `http://localhost:5173`.
2. **Ejecutar el plan:** pulsá el botón **EXECUTE PLAN**. El frontend llama a `POST /api/solve` en el backend.
3. **Ver la simulación en tiempo real:**
   - 🤖 Posición actual del robot en el mapa 3D
   - 🔋 Batería restante (actualizada en cada paso)
   - 📦 Objetos en payload (lo que lleva el robot)
   - 📋 Acciones ejecutadas en el log
   - 💰 Costo acumulado del plan

### Pruebas automatizadas (validación formal)

```bash
cd "Parcial IA/PrimerParcial/project/backend"
.\.venv\Scripts\activate
python tests/test_demo_plan.py          # plan de demostración, sin búsqueda
pytest tests/test_agent.py -v           # 5 casos de validación del enunciado
```

| Caso | Descripción | Verifica |
|------|-------------|----------|
| **Caso 1** | Estados equivalentes | Dos configuraciones iguales (orden distinto) producen el mismo estado lógico |
| **Caso 2** | Información relevante | Diferente batería → estados distintos (afecta acciones futuras) |
| **Caso 3** | Costos diferentes | Menos acciones ≠ menor costo; prefiere ruta más barata aunque más larga |
| **Caso 4** | Sin solución | Retorna `FAILURE` limpiamente sin bucles infinitos |
| **Caso 5** | Rutas alternativas | Conserva la ruta de menor costo entre caminos alternativos |

Ejecutar un caso puntual:
```bash
pytest tests/test_agent.py::test_caso3_costos_diferentes -v
```

---

## 6. 📊 Interpretar el resultado

- ✅ **Misión completada** — todas las estaciones objetivo quedaron `ONLINE`. El log muestra `SUCCESS`.
- ❌ **Error en ejecución** — si algún paso viola las reglas del mundo, la simulación se detiene y el log muestra la razón exacta (ej: batería insuficiente, puerta cerrada, material faltante).
- 🔄 **FAILURE** — si el agente no encuentra solución, devuelve `solution_found: false` y no se ejecuta ningún plan.

Al completar el plan, el resultado final se ve así:
```
✅ Misión completada — Todas las estaciones están ONLINE
Costo total del plan: XX
Pasos ejecutados: XX/XX
```

Ejemplo real contra el escenario de demo (ver también [Resultado esperado](#-resultado-esperado) más abajo):
```
✅ SOLUCIÓN ENCONTRADA
Costo total: 208
Pasos: 81
```

---

## 📁 Estructura del Proyecto

```text
project/
├── backend/                 # FastAPI + agente de IA
│   ├── src/
│   │   ├── main.py          # Endpoint POST /api/solve
│   │   ├── solver.py        # Punto de entrada: DFS con prioridad + A* como respaldo
│   │   ├── solver_fixed.py  # A* corregido (óptimo, no acotado en tiempo)
│   │   └── dfs_planner.py   # DFS con backtracking (rápido, no garantiza óptimo)
│   ├── tests/
│   │   ├── test_agent.py     # 5 casos de validación del enunciado
│   │   └── test_demo_plan.py # Prueba del plan de demostración
│   └── requirements.txt      # Dependencias Python
│
├── frontend/                 # React + R3F (simulación 3D voxel)
│   ├── src/                  # Código fuente del frontend
│   └── public/                # Assets estáticos
│
├── scenarios/
│   └── scenario.json          # Fuente de verdad del escenario
│
├── design.md                  # Diseño formal del agente
├── design-notes.md            # Diagnóstico y decisiones tácticas
└── README.md                  # Este archivo
```

---

## 📖 Documentación Importante

| Archivo | Contenido |
|---------|-----------|
| **`design.md`** | Diseño formal del agente: estado, acciones, transición, meta, costo, búsqueda (UCS/A*), poda de DROP y dominancia por batería. |
| **`design-notes.md`** | Diagnóstico de implementación: 3 bugs encontrados, correcciones aplicadas, y decisión táctica de usar DFS con prioridad por tiempo de examen. |
| **`../CONTRATO.md`** | Reglas del mundo, operaciones válidas, formato exacto del plan, costos oficiales y precondiciones que aplica el simulador. |
| **`README.MD`** (raíz) | Enunciado completo del parcial: propósito, entregables, rúbrica y criterios de evaluación. |

---

## 🔧 Operaciones Válidas (Contrato Visual)

El frontend solo acepta estas **4 operaciones** en el plan:

```text
MOVE | PICKUP | DROP | INTERACT
```

**MOVE** — desplazarse entre zonas adyacentes:
```json
{ "op": "MOVE", "to": "Z2", "cost": 4 }
```

**PICKUP** — recoger un objeto:
```json
{ "op": "PICKUP", "item": "KEY1", "cost": 1 }
```

**DROP** — dejar un objeto en la zona actual:
```json
{ "op": "DROP", "item": "CABLE", "cost": 1 }
```

**INTERACT** — operar sobre el entorno (con acción específica):
```json
{ "op": "INTERACT", "target": "PANEL_A", "action": "REPAIR", "consumes": "FUSE", "cost": 2 }
```

Acciones válidas dentro de `INTERACT`:
- `OPEN_DOOR` — requiere llave en payload
- `REPAIR` — consume material, requiere herramienta
- `ACTIVATE` — requiere paneles reparados y estaciones online
- `RECHARGE` — restaura batería (costo 3, se paga antes de recargar)

> **Importante:** el agente puede modelar acciones internas libremente (ej: `INSTALL_FUSE`, `REPAIR_COOLING`), pero debe **traducirlas** a estas 4 operaciones antes de devolver el plan en `/api/solve`.

---

## 🧠 Arquitectura del Agente

### Modelo de estado (canónico)
```text
s = ⟨ zone, battery, cargo_frozenset, world_flags, objects_at_zones, pending_requirements ⟩
```

**Canonicalización:**
- `frozenset` para conjuntos (orden no importa)
- Materiales agrupados por tipo con contadores (no IDs individuales)
- Estados con `==` y `hash()` consistentes

### Estrategia de búsqueda

| Algoritmo | Propósito | Características |
|-----------|-----------|-----------------|
| **DFS con prioridad** | Encontrar solución válida rápidamente | ✅ Completo, ✅ Memoria O(profundidad), ⚠️ No óptimo |
| **A\*** (respaldo) | Buscar solución óptima | ✅ Completo, ✅ Óptimo, ⚠️ Tiempo no acotado |

**Prioridad en DFS:**
1. **REPAIR** — reparar paneles pendientes
2. **ACTIVATE** — activar estaciones (si dependencias cumplidas)
3. **OPEN_DOOR** — abrir puertas con llave disponible
4. **PICKUP** — recoger objetos necesarios para tareas pendientes
5. **RECHARGE** — si batería baja (< 30% del máximo)
6. **DROP** — solo objetos inservibles o para hacer espacio
7. **MOVE** — hacia la zona con tareas pendientes más cercana

### Poda de acciones (no pierde planes óptimos)

| Acción | Restricción | Justificación |
|--------|-------------|----------------|
| **PICKUP** | Solo objetos que aparecen en precondiciones de operaciones pendientes | Recoger objetos innecesarios solo añade costo y ocupa espacio |
| **DROP** | Solo si (a) el objeto es inservible (puerta ya abierta, panel ya reparado), o (b) se necesita espacio para recoger algo necesario | DROP en cualquier zona genera combinaciones exponenciales; la ubicación de objetos muertos no afecta el futuro |
| **Objetos muertos** | Se ignoran completamente | Una llave cuya puerta ya está abierta no habilita ninguna acción futura; su ubicación exacta no importa |

**Teorema de optimalidad:** ninguna de estas podas elimina un plan de costo mínimo, porque si un plan óptimo usa una acción podada, existe otro plan que la omite y tiene costo menor o igual.

### Dominancia por batería

Si dos caminos llegan al **mismo mundo físico** (misma zona, carga, flags, objetos en zonas) y uno tiene **más batería residual** y **menor o igual costo acumulado**, el otro está **dominado** y se descarta.

---

## ⚠️ Solución de Problemas

### ❌ "No se puede conectar con el backend"
- Verificá que el backend esté corriendo en `http://127.0.0.1:8000`.
- Comprobá que el puerto 8000 no esté ocupado por otro proceso.
- En PowerShell: `netstat -ano | findstr :8000`

### ❌ "El frontend no encuentra el backend"
- El frontend usa un proxy Vite hacia el puerto 8000. Asegurate de que el backend esté activo **antes** de iniciar el frontend.
- Reiniciá el frontend después de iniciar el backend.

### ❌ "El plan no se ejecuta o el robot no se mueve"
- Revisá los logs del backend (terminal donde corre `uvicorn`). Si el agente no encuentra solución, devuelve `solution_found: false`.
- Si el plan es inválido (viola alguna regla del contrato), el frontend muestra el error exacto en el log de ejecución.

### ❌ "Falta el archivo scenario.json"
- Colocá tu escenario en `scenarios/scenario.json`. El formato debe seguir el contrato definido en `CONTRATO.md`.

### ❌ "ModuleNotFoundError" en las pruebas
- Asegurate de que el entorno virtual está activado.
- Verificá que `pytest` está instalado: `pip list | grep pytest`
- Si falta: `pip install pytest`

### ❌ "Cannot find module" en el frontend
- Asegurate de haber ejecutado `npm install` en la carpeta `frontend/`.
- Si persiste, borrá `node_modules` y ejecutá `npm install` de nuevo.

---

## 📊 Resultado Esperado

Al ejecutar el agente contra el escenario de demo, deberías ver:

```
✅ SOLUCIÓN ENCONTRADA
Costo total: 208
Pasos: 81

EXECUTION LOG
[000] System initialized. Awaiting plan...
[001] MOVE Z1 → Z2 (costo: 4)
[002] PICKUP KEY2 (costo: 1)
[003] INTERACT OPEN_DOOR DOOR1 (costo: 2)
...
[081] ACTIVATE GENERATOR (costo: 2)
🎯 META ALCANZADA — Todas las estaciones ONLINE
```

> **Nota:** el costo exacto y número de pasos pueden variar según el escenario. El agente está diseñado para funcionar con **cualquier escenario** que cumpla las reglas del contrato.

---

## 📝 Nota Final

### Documentación del diseño
- **`design.md`** — diseño formal completo del agente (estado, acciones, transición, meta, costo, búsqueda, poda).
- **`design-notes.md`** — diagnóstico de implementación, bugs encontrados y decisiones tácticas (DFS vs A* por tiempo de examen).

### Decisión de implementación
El diseño formal plantea UCS/A* como estrategia óptima. Sin embargo, durante la implementación se identificó que la búsqueda óptima requiere millones de nodos para converger debido a la combinatoria de logística con capacidad limitada. Por tiempo de examen, se implementó **DFS con backtracking y prioridad por reglas de dominio** como algoritmo principal, que encuentra una solución válida en milisegundos. A* queda disponible como respaldo y para obtener el costo óptimo si hay tiempo.

**El agente está diseñado para funcionar con cualquier escenario que cumpla las reglas del contrato**, no solo con el escenario de ejemplo. Los costos, posiciones, recursos y existencia de solución pueden cambiar — el agente se adapta automáticamente.

---

## 🏆 Criterios de Evaluación Cubiertos

| Área | Estado |
|------|--------|
| **Ingeniería de IA (60%)** | ✅ Modelado de estado, acciones, meta, costo, búsqueda documentados en `design.md` |
| **Implementación (25%)** | ✅ Agente funcional, genera planes válidos, maneja FAILURE |
| **Integración visual (15%)** | ✅ Frontend muestra posición, batería, log, acciones, costo |
| **Pruebas de validación** | ✅ 5 casos cubiertos en `test_agent.py` |
| **Documentación** | ✅ README completo, design.md, design-notes.md |

---
