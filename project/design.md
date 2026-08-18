# Diseño del agente

Este documento debe completarse **antes** de la implementación principal del agente.

Use sus propias palabras y notación. No reemplace este archivo por una transcripción
del enunciado. Las subsecciones existen para que no se le olvide una decisión;
usted decide el contenido.

El entorno, según las propiedades vistas en clase, es totalmente observable,
determinista, secuencial, estático, discreto y de agente único. Bajo esas
condiciones la solución es un **plan completo** y el marco correcto es la
búsqueda clásica. Justifique cada componente con ese marco (AIMA, cap. 3).

---

## Estado

### Definición formal

Escriba la tupla de estado. Cada componente debe ser una variable que el robot
necesita para saber qué podrá hacer después.

```text
s = ⟨ zone, battery, cargo_frozenset, world_flags, objects_at_zones, pending_requirements ⟩
```


### Por qué cada variable es necesaria

Criterio de clase (`Applicable`): una variable pertenece al estado **si y solo si**
dos configuraciones que difieran en ella pueden diferir en las acciones legales
futuras o en su resultado.

Pase ese filtro con cada variable. En particular:

- la **batería** forma parte de la situación física (§2.1 del enunciado);
- la **posición de los objetos** no se deduce del escenario inicial si el robot
  puede soltarlos (`DROP`);
- los cambios permanentes (puertas, paneles, estaciones) condicionan el futuro.

zone: Determina qué objetos son accesibles para PICKUP, qué operaciones pueden ejecutarse y hacia dónde puede moverse el robot. Esencial para MOVE, PICKUP, DROP e INTERACT.

battery: Determina si el robot puede realizar acciones con costo energético y permite aplicar dominancia. Sin ella no se puede verificar si hay suficiente energía para un paso.

cargo: Determina qué herramientas, materiales y llaves tiene el robot. Esencial para verificar precondiciones de OPEN_DOOR, REPAIR, y para DROP.

world_flags: Captura cambios permanentes del entorno: puertas abiertas, paneles reparados, estaciones activadas. Las acciones futuras dependen de estos flags.

objects_at_zones: Determina qué objetos hay en cada zona para PICKUP. Los objetos se referencian por ID (llaves, herramientas) o tipo (materiales) según el contrato.

pending_requirements: Guía la búsqueda: solo se generan acciones que avanzan hacia requisitos pendientes. Representa las dependencias que aún deben cumplirse.

### Qué información se deriva y NO se almacena

Peso de la carga, grafo de corredores, costos, capacidad, batería máxima, etc.
Si se puede calcular a partir del estado y de las constantes del escenario, no
es una variable de estado.

(completar)


**Peso de la carga**: Se calcula como `sum(constants.item_weights[item] for item in cargo)`. Almacenarlo sería redundante porque el peso es una propiedad estática del tipo de objeto definida en el escenario. Si dos estados tienen el mismo conjunto de objetos en `cargo`, forzosamente tienen el mismo peso total.

**Grafo de corredores**: Es una propiedad estática del escenario que no cambia durante la ejecución. Las conexiones entre zonas y sus costos son invariantes. Almacenarlo en cada estado sería un desperdicio de memoria.

**Costos de movimiento**: Al igual que el grafo, son constantes del escenario. El costo de ir de Z1 a Z2 nunca varía según el estado del robot.

**Capacidad de transporte máxima**: Es un límite físico del robot definido en el escenario (`cargo_capacity`). La *capacidad restante* se calcula restando el peso actual de la carga de esta constante.

**Batería máxima**: Es una constante física del robot. La batería *actual* sí es estado porque cambia; la máxima no.

**Posición de objetos en zonas**: Se deriva directamente de `objects_at_zones`. Si un objeto no aparece en esa estructura, no está en ninguna zona (está en `cargo` del robot o ha sido consumido).

**Zonas con estaciones de recarga**: Propiedad estática del escenario. Se verifica consultando `constants.charger_zones`.

**Precondiciones, efectos y costos de operaciones**: Son reglas del mundo definidas en el contrato. No son estado, son conocimiento del dominio que el agente usa para generar y evaluar acciones.

**Estado de objetos consumibles**: Se deriva de `objects_at_zones` (si el objeto está en una zona, está disponible; si no está, ha sido recogido o consumido). Las herramientas reutilizables se mantienen en `cargo` o en `objects_at_zones`; los materiales consumibles desaparecen al aplicarse la operación.


### Qué pertenece al historial de búsqueda y no al estado físico

`g(n)`, el padre y la acción que trajo aquí describen *cómo llegó*, no *dónde
está*. Viven en el **Nodo**. Si se meten en el estado, CLOSED no puede reconocer
la misma situación física alcanzada por dos rutas.

(completar)

**`g(n)` (costo acumulado)**: Es una propiedad de la ruta seguida para llegar al estado, no del estado físico en sí. Un mismo estado físico puede ser alcanzado con costo 10 por un camino y con costo 15 por otro; almacenar `g` en el estado haría que CLOSED no pudiera reconocerlos como el mismo estado y perdería la oportunidad de poda por dominancia.

**`parent` (estado padre)**: Describe la secuencia de acciones que llevaron hasta aquí, no la configuración actual del mundo. Pertenece al nodo de búsqueda para reconstruir el plan al final.

**`action` (acción que trajo aquí)**: Igual que `parent`, forma parte de la historia, no de la situación física actual. Dos rutas diferentes pueden llegar al mismo estado físico.

**Profundidad en el árbol de búsqueda**: Es métrica de exploración, no de estado. El robot no necesita saber cuántos pasos ha dado para decidir qué hacer después.

**Conjunto de estados visitados (CLOSED)**: Es un registro del algoritmo de búsqueda, no del mundo físico. El robot no tiene memoria de por dónde ha pasado.

**Plan parcial construido**: Es el resultado de la búsqueda, no parte del estado. Se reconstruye al final siguiendo los punteros `parent`.

**Razón fundamental**: La separación estado vs. nodo es crítica para que CLOSED pueda identificar que dos caminos diferentes han llegado al *mismo mundo físico*. Si el costo acumulado o el padre estuvieran en el estado, dos llegadas idénticas pero con diferente historia serían tratadas como estados distintos, impidiendo la poda y multiplicando exponencialmente el espacio de búsqueda.


### Cuándo dos configuraciones son el mismo estado

Materiales equivalentes por tipo (§2.2): no les ponga ids artificiales.
Estructuras canónicas (conjuntos, contadores) para que `==` y el hash coincidan
con la equivalencia física. Sin eso Graph Search explota.

(completar)

Objetos con ID: Llaves y herramientas se referencian por su id (KEY1, MULTITOOL). Dos objetos con diferente ID son distinguibles aunque sean del mismo tipo. Esto está definido en el contrato.

Materiales por tipo: Los materiales se referencian por su tipo (FUSE, CHIP, CABLE), no por IDs individuales. Dos fusibles son indistinguibles. El contrato confirma que los materiales se referencian por su tipo.

Estructuras canónicas: Usar frozenset para todos los componentes que representan conjuntos. Esto garantiza que dos estados con los mismos elementos pero en diferente orden sean iguales, sean hashable para usar en CLOSED, y que la función hash produzca el mismo valor para configuraciones físicamente equivalentes.

Contadores para materiales: En objects_at_zones, los materiales se representan con cantidad: (Z1, FUSE, 2) en lugar de repetir el mismo tipo.

Consecuencia: Si no se usan estructuras canónicas, el espacio de búsqueda se multiplica factorialmente por todas las permutaciones de objetos idénticos. La canonicalización es parte de la solución de diseño del agente.Objetos con ID: Llaves y herramientas se referencian por su id (KEY1, MULTITOOL). Dos objetos con diferente ID son distinguibles aunque sean del mismo tipo. Esto está definido en el contrato.

Materiales por tipo: Los materiales se referencian por su tipo (FUSE, CHIP, CABLE), no por IDs individuales. Dos fusibles son indistinguibles. El contrato confirma que los materiales se referencian por su tipo.

Estructuras canónicas: Usar frozenset para todos los componentes que representan conjuntos. Esto garantiza que dos estados con los mismos elementos pero en diferente orden sean iguales, sean hashable para usar en CLOSED, y que la función hash produzca el mismo valor para configuraciones físicamente equivalentes.

Contadores para materiales: En objects_at_zones, los materiales se representan con cantidad: (Z1, FUSE, 2) en lugar de repetir el mismo tipo.

Consecuencia: Si no se usan estructuras canónicas, el espacio de búsqueda se multiplica factorialmente por todas las permutaciones de objetos idénticos. La canonicalización es parte de la solución de diseño del agente.

### Relevancia: objetos que ya no cambian el futuro

Los cambios del entorno son **monótonos** (una puerta abierta no se cierra).
Pregúntese: una llave cuya puerta ya está abierta, o una herramienta cuyo panel
ya está reparado, ¿sigue distinguiendo estados si solo cambia *dónde* está en
el suelo? Si no habilita ninguna acción futura, incluirla multiplica el espacio
con permutaciones de objetos muertos. Justifique si las ignora y por qué eso
no pierde el óptimo.

(completar)

Principio: Los cambios del entorno son monótonos según el contrato: una puerta abierta no se cierra, un panel reparado no se daña, una estación activada no se desactiva.

Objetos muertos: Una llave cuya puerta ya está abierta no distingue estados futuros. Si el robot tiene la llave en su cargo o la ha dejado en cualquier zona, el conjunto de acciones legales futuras es exactamente el mismo porque la llave ya no sirve para nada.

Herramienta cuyo panel ya está reparado: Similar a la llave, si una herramienta solo servía para reparar un panel y el panel ya está reparado, tenerla o no tenerla no cambia ninguna acción futura.

Regla de relevancia: Un objeto es relevante si aparece en la precondición de al menos una operación pendiente o aparece en la condición de meta. Si un objeto no aparece en ninguna precondición futura, puede ser ignorado porque su presencia o ausencia no afecta el conjunto de acciones legales futuras.

Justificación de optimalidad: Para cualquier plan óptimo, el momento en que se usa un objeto para habilitar una acción es antes de que esa acción se ejecute. Una vez ejecutada la acción que el objeto habilitaba, el objeto o bien se consume (materiales) o queda como un artefacto sin uso futuro (herramientas reutilizables para una tarea ya completada). Si el objeto no se necesita para ninguna acción futura, su presencia o ausencia no afecta la legalidad ni el costo de ninguna acción subsiguiente. Por lo tanto, eliminarlo del estado no elimina planes óptimos.


## Acciones

Defina las acciones **internas** del agente (nombres libres). Para cada una:
precondiciones, efectos, costo. Toda acción del mundo exige además
`batería ≥ costo`.

Puede usar una tabla:

```text
Acción | Precondiciones | Efectos | Costo
```

(completar)

MOVE(z_from, z_to): Precondiciones: zone == z_from, battery >= cost, z_to en neighbors(z_from), puerta en corredor está OPEN si existe. Efectos: zone := z_to, battery -= cost. Costo: constants.move_costs[(z_from,z_to)].

PICKUP(item): Precondiciones: zone == item.zone, item en objects_at_zones[zone], peso_carga + item.weight <= CARGO_CAPACITY, item en needed_items(pending). Efectos: cargo.add(item), objects_at_zones[zone].remove(item, 1). Costo: constants.action_costs.pickup.

DROP(item): Precondiciones: item en cargo, zone == current_zone, solo si: (1) item no necesario para pasos inmediatos, o (2) zona estratégica para operación futura. Efectos: cargo.remove(item), objects_at_zones[zone].add(item, 1). Costo: constants.action_costs.drop.

INTERACT(action, target, consumes=None): Precondiciones específicas según acción. Efectos específicos según acción. Costo: constants.action_costs.interact (o recharge para RECHARGE).

### Acciones INTERACT según contrato

OPEN_DOOR: Precondiciones: zone en una de las zonas que conecta la puerta, puerta NO OPEN, llave correspondiente en cargo. Efectos: world_flags.add(target_OPEN). Costo: interact.

REPAIR: Precondiciones: zone == panel.zone, panel NO reparado, herramienta requerida en cargo, consumes material en cargo. Efectos: world_flags.add(target_REPAIRED), consumir material. Costo: interact.

ACTIVATE: Precondiciones: zone == station.zone, estación NO ONLINE, dependencias cumplidas (paneles reparados, estaciones ONLINE). Efectos: world_flags.add(target_ONLINE). Costo: interact.

RECHARGE: Precondiciones: zone == charger.zone, battery < max_battery, battery >= cost. Efectos: battery := max_battery. Costo: recharge (se paga antes de recargar).

### `Applicable` interno vs legalidad del contrato

El simulador dice cuándo un paso es **legal**. Su generador de sucesores dice
qué acciones son **relevantes para buscar**. No tienen que ser el mismo conjunto.

El contrato **permite** `DROP` en cualquier zona si el objeto está en la carga.
Si su agente genera ese `DROP` en cada estado con carga, el espacio deja de ser
«5 zonas y unas tareas» y pasa a ser «en cuál de las 5 zonas quedó cada objeto».
Eso no se arregla cambiando `cargo_capacity` ni apagando la batería: el escenario
es la fuente de verdad y el profesor probará otras instancias.

Usted puede (y se espera que) restrinja `DROP` —y cualquier otra acción— a los
casos que un plan **óptimo** podría necesitar. Justifique que ningún plan de
costo mínimo usa una acción que usted dejó de generar.

(completar: en particular, cuándo genera `DROP` y por qué)


El simulador dice cuándo un paso es legal. Mi generador de sucesores dice qué acciones son relevantes para buscar. No tienen que ser el mismo conjunto.

DROP: El contrato permite DROP en cualquier zona si el objeto está en la carga. Mi agente NO genera DROP en cada estado con carga. Solo genera DROP en dos casos: DROP estratégico cuando el objeto se necesita en esa zona específica para una operación futura, y DROP por necesidad de espacio cuando el peso actual impide recoger un objeto necesario.

NO se genera DROP para objetos que no son necesarios para ninguna operación futura, objetos que ya no habilitan acciones futuras, objetos que se pueden mantener en el cargo sin bloquear nada, o DROP en zonas donde el objeto no será útil.

Justificación de optimalidad: Un plan óptimo nunca necesita DROPear un objeto que no bloquea capacidad, se necesita en el futuro, o no tiene utilidad estratégica. Si un objeto no es necesario para ninguna operación futura, su ubicación exacta no afecta el conjunto de acciones legales. DROPearlo solo añade costo. Por lo tanto, restringir DROP a estos casos no elimina planes óptimos.

PICKUP: El contrato permite PICKUP de cualquier objeto en la zona. Mi agente solo genera PICKUP para objetos que son necesarios para alguna operación pendiente o para la meta. Esto evita recoger objetos irrelevantes que solo ocuparían espacio.

---

## Modelo de transición

```text
s  --a-->  s'     solo si a ∈ Applicable(s)
```

`Result` es determinista y parcial. Qué puede cambiar: zona, carga/suelo,
batería, entorno persistente. Qué se preserva. Si canonicaliza el estado tras
una acción, dígalo aquí.

(completar)

Transformación estado -> estado': La función transition recibe el estado, la acción y las constantes. Para MOVE, actualiza zone y resta battery. Para PICKUP, añade el item a cargo y lo remueve de objects_at_zones. Para DROP, remueve el item de cargo y lo añade a objects_at_zones. Para INTERACT OPEN_DOOR, añade la flag target_OPEN. Para INTERACT REPAIR, añade la flag target_REPAIRED y consume el material. Para INTERACT ACTIVATE, añade la flag target_ONLINE. Para INTERACT RECHARGE, restaura battery a max_battery.

Qué puede cambiar: zone cambia con MOVE. battery cambia con todas las acciones y RECHARGE. cargo cambia con PICKUP, DROP y REPAIR. world_flags cambia con INTERACT. objects_at_zones cambia con PICKUP y DROP. pending_requirements cambia con REPAIR y ACTIVATE.

Qué se preserva: Las constantes del escenario siempre accesibles via constants. Las flags del mundo nunca se eliminan. La suma de objetos en cargo + objects_at_zones se conserva excepto por consumo en REPAIR. Los objetos con ID mantienen su identidad.

Canonicalización: Después de cada transición, se aplica canonicalize que convierte todos los conjuntos a frozenset, ordena las tuplas en objects_at_zones, elimina objetos muertos que ya no son relevantes, y agrupa materiales por tipo con contadores.

---

## Prueba de meta

```text
Goal(s) ⟺ …
```

La misión se verifica sobre el **estado final del mundo**, no sobre haber
ejecutado una lista de tareas. ¿Las puertas y los paneles son parte de la meta
o solo medios?

(completar)

Goal(s) si y solo si todas las condiciones de goal están en world_flags, no hay requisitos pendientes, y battery > 0.

Definición formal: is_goal verifica que goal_flags_satisfied = all(cond in flags for cond in constants.goal_conditions), no_pending = len(pending) == 0, y battery_ok = battery > 0. Retorna True solo si las tres condiciones se cumplen.

La misión se verifica sobre el estado final del mundo, no sobre haber ejecutado una lista de pasos. Puertas, paneles y estaciones son medios, no fines en sí mismos, a menos que explícitamente sean condiciones de meta. Abrir una puerta o reparar un panel solo es útil si habilita otras operaciones o contribuye a las condiciones de meta.

Razón: Puede haber múltiples formas de lograr el mismo estado del mundo. La misión es exitosa cuando el mundo está en la configuración deseada, no cuando se ejecutaron ciertas acciones específicas. Esto permite que el plan encuentre la ruta óptima.

---

## Función de costo

```text
g(n) = …
```

Debe ser la suma de los **costos oficiales** del escenario (no el número de
pasos). Explique por qué minimizar pasos no es lo mismo que minimizar costo
en este mundo (hay corredores baratos y caros).

(completar)

g(n) = sum(costo(acción) para cada acción en el camino desde el estado inicial hasta n)

Definición: g(node) = 0 si node.parent es None, de lo contrario node.parent.g + node.action.cost.

Costos oficiales según el contrato: MOVE usa el cost del corredor utilizado en scenario.json. PICKUP usa action_costs.pickup. DROP usa action_costs.drop. INTERACT OPEN_DOOR, REPAIR, ACTIVATE usan action_costs.interact. INTERACT RECHARGE usa action_costs.recharge.

Minimizar pasos NO es lo mismo que minimizar costo en este mundo porque hay corredores baratos y caros, las operaciones tienen costos variables según scenario.json, y RECHARGE tiene costo pero restaura la batería. Por eso g(n) debe ser la suma de los costos oficiales del escenario, no el número de pasos.

Costos no negativos: Todos los costos son >= 0 según scenario.json, lo que garantiza que se cumplen las condiciones para UCS.

---

## Estrategia de búsqueda

Elija una estrategia **vista en clase** y justifíquela con las propiedades
reales del problema (costos heterogéneos, plan de menor costo, espacio finito).

Discuta:

- completitud
- optimalidad (¿la prueba de meta se hace al extraer o al generar?)
- costo de camino
- tiempo y espacio (el `b` peligroso no es el grado del mapa: es cuántos
  `DROP`/`PICKUP` genera por estado)
- cuándo se rompen las garantías (costos 0 o negativos, estados mal
  canonicalizados, OPEN que no se vacía)

Graph Search exige una lista CLOSED sobre estados **canónicos**. Explique cómo
evita reexplorar la misma situación física.

(completar)

Estrategia elegida: UCS (Uniform Cost Search)

Justificación: UCS es completo si el factor de ramificación es finito y los costos son no negativos. UCS es óptimo con costos no negativos, lo cual es crítico porque el enunciado exige minimizar batería consumida. UCS expande en orden de g(n), por lo que el primer nodo meta extraído es el de menor costo. El tiempo y espacio son O(b^(1+floor(C*/epsilon))) y dependen del factor de ramificación, por eso es crítico reducir b con poda de DROP y objetos irrelevantes.

Prueba de meta al extraer: La prueba de meta se hace al extraer el nodo de la frontera, no al generarlo. Esto garantiza que cuando se encuentra una solución, es la de menor costo.

Condiciones bajo las cuales las garantías se cumplen: Costos no negativos (todos >= 0 según scenario.json). Espacio de estados finito (zonas finitas, objetos finitos, batería discreta 0..max_battery). Estados bien canonicalizados. DROP no generado en cada estado. OPEN que se vacía porque el espacio es finito. Sin IDs artificiales para materiales.

Graph Search y CLOSED: Graph Search usa una lista CLOSED sobre estados canónicos. DominanceClosedSet mantiene una lista de estados no dominados. Al añadir un estado, remueve estados dominados por el nuevo y solo lo añade si no está dominado por otro. contains_dominated verifica si existe un estado en CLOSED que domine al estado dado. Esto evita reexplorar la misma situación física.


### Batería como recurso

La batería **sí** va en el estado (§2.1). Eso no implica explorar todos los
paseos que solo gastan energía. Si dos caminos llegan a la **misma**
configuración del mundo (zona, carga, suelo, entorno) y uno trae **más batería
residual** a un **costo menor o igual**, el otro no puede mejorar ningún plan
futuro: está dominado. Tratar cada nivel de batería como un mundo distinto,
sin esa observación, hace que UCS recorra detours inútiles hasta agotar
memoria. Justifique cómo CLOSED aprovecha (o no) esta dominancia.

(completar)

Batería como recurso: La batería sí va en el estado. Sin embargo, eso no implica explorar todos los paseos que solo gastan energía. La dominancia por batería establece que si dos caminos llegan a la misma configuración del mundo y uno trae más batería residual a un costo menor o igual, el otro está dominado. dominates verifica mismo mundo físico (misma zona, cargo, flags, objetos en zonas), mejor o igual batería, y menos requisitos pendientes. CLOSED aprovecha esto descartando estados dominados, evitando explorar detours inútiles.


---

## Formulación y tamaño del espacio (obligatorio)

El mapa visible es pequeño. El espacio de estados **no** lo es, si se formula
mal. Responda con sus palabras:

1. ¿Por qué «5 zonas, ~10 objetos, capacidad 3» puede generar millones de nodos
   en un UCS ingenuo?

Por qué 5 zonas, 10 objetos, capacidad 3 puede generar millones de nodos en un UCS ingenuo: El espacio de estados crece combinatoriamente. Posición de objetos: 5^10 ≈ 9.7 millones. Cargo del robot: combinaciones C(10,1) + C(10,2) + C(10,3) ≈ 175. Estado del robot: 5 zonas × 101 niveles de batería = 505. Total: 5^10 × 175 × 505 ≈ 4.9 mil millones de estados. Con IDs artificiales para materiales sería aún peor.

Total: ≈ 4.9 mil millones de estados posibles
2. ¿Qué papel tiene `DROP` en esa explosión?

Papel de DROP en esa explosión: DROP es el principal culpable porque si se genera en cada estado con carga, cada objeto puede ser dejado en cualquiera de las 5 zonas, creando estados donde los objetos están distribuidos en 5^N combinaciones. Cada PICKUP y DROP puede reubicar objetos, multiplicando las posibilidades. El espacio deja de ser 5 zonas y unas tareas y pasa a ser en cuál de las 5 zonas quedó cada objeto.

3. ¿Qué podas o abstracciones aplicó y por qué **no pierden el óptimo**
   (*sound*)?

Podas aplicadas y por qué no pierden el óptimo: DROP restringido a estratégico o por espacio, PICKUP restringido a objetos necesarios para requisitos pendientes, objetos muertos ignorados si no aparecen en precondiciones futuras, dominancia por batería en CLOSED, y canonicalización con frozensets y materiales por tipo sin IDs. Ninguna de estas podas pierde el óptimo porque si existe un plan que usa una acción podada, existe otro plan igual o mejor que no la usa. Un DROP innecesario se puede eliminar junto con el PICKUP posterior. Un PICKUP innecesario se puede eliminar directamente. Un objeto muerto no afecta acciones futuras. Un estado con menos batería nunca es mejor que uno con más batería en el mismo mundo.


4. ¿Por qué **no** es solución subir la capacidad, bajar las estaciones o
   ignorar la batería?

(completar)

Por qué no es solución subir capacidad, bajar estaciones o ignorar la batería: El enunciado lo prohíbe explícitamente: no se arregla subiendo cargo_capacity en scenario.json ni apagando la batería. El profesor probará instancias distintas con las mismas reglas. Subir capacidad solo oculta el problema de DROP y aumenta la combinatoria. Ignorar la batería viola el enunciado y hace que el plan mejor no minimice el costo real. Cambiar costos a 0 hace que UCS pierda sentido. La solución correcta es reformular el agente para generar solo acciones relevantes.