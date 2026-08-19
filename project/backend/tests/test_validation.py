import pytest
from src.solver import Estado, solve_scenario

# ---------------------------------------------------------------------------
# CASO 1: Estados equivalentes
# ---------------------------------------------------------------------------
def test_caso1_estados_equivalentes():
    """Dos configuraciones físicamente equivalentes deben producir el mismo estado lógico."""
    # Mismas herramientas e ítems pero generados en distinto orden o historial
    e1 = Estado(
        zone='Z1', battery=80,
        cargo=['KEY_A', 'FUSE'],
        world_flags=['DOOR_1_OPEN'],
        objects_at_zones=[('Z2', 'CABLE')],
        pending_requirements=['REQ_REPAIR']
    )
    e2 = Estado(
        zone='Z1', battery=80,
        cargo=['FUSE', 'KEY_A'],  # Orden del inventario invertido
        world_flags=['DOOR_1_OPEN'],
        objects_at_zones=[('Z2', 'CABLE')],
        pending_requirements=['REQ_REPAIR']
    )

    assert e1 == e2, "Estados equivalentes deben responder True al operator =="
    assert hash(e1) == hash(e2), "Estados equivalentes deben generar el mismo valor Hash"


# ---------------------------------------------------------------------------
# CASO 2: Información relevante
# ---------------------------------------------------------------------------
def test_caso2_informacion_relevante():
    """Dos configuraciones que difieran en variables que cambien el futuro deben mantenerse distintas."""
    # Dos situaciones idénticas pero con nivel de batería distinto
    e1 = Estado(zone='Z1', battery=100, cargo=['KEY_A'], world_flags=[], objects_at_zones=[], pending_requirements=['REQ1'])
    e2 = Estado(zone='Z1', battery=10, cargo=['KEY_A'], world_flags=[], objects_at_zones=[], pending_requirements=['REQ1'])

    assert e1 != e2, "Diferente batería puede alterar acciones futuras (no son el mismo estado)"
    assert hash(e1) != hash(e2)


# ---------------------------------------------------------------------------
# CASO 3: Costos diferentes (Menos pasos != Menor costo)
# ---------------------------------------------------------------------------
def test_caso3_costos_diferentes():
    """Demuestra que la solución de menor costo acumulado no es la de menos acciones."""
    scenario_costos = {
        "constants": {
            "graph": {
                "Base": {"Zona_Directa": 100, "A": 5},  # Ruta directa costosa vs ruta larga barata
                "A": {"B": 5},
                "B": {"Zona_Directa": 5}
            },
            "goal_conditions": {"LLAGAR_A_DESTINO"},
            "action_costs": {"interact": 1},
            "item_weights": {},
            "cargo_capacity": 2,
            "max_battery": 150,
            "operations": [
                {"id": "REQ1", "zone": "Zona_Directa", "tools": [], "materials": [], "required_flags": [], "add_flags": ["LLAGAR_A_DESTINO"], "contract_action_name": "ACTIVATE", "target_id": "ST1"}
            ]
        },
        "initial_state": {
            "zone": "Base", "battery": 150, "cargo": [], "world_flags": [], "objects_at_zones": [], "pending_requirements": ["REQ1"]
        }
    }

    res = solve_scenario(scenario_costos)
    
    assert res["status"] == "SUCCESS"
    # La ruta directa toma 2 pasos (MOVE + INTERACT) pero cuesta 101.
    # La ruta por A->B toma 4 pasos (MOVE, MOVE, MOVE + INTERACT) pero cuesta 16.
    assert res["total_cost"] == 16, f"UCS debió elegir el camino de menor costo (16), pero eligió costo {res['total_cost']}"
    assert len(res["plan"]) == 4, "Debería haber preferido la ruta de más pasos porque su costo acumulado g(n) es menor"


# ---------------------------------------------------------------------------
# CASO 4: Sin solución (Misión Imposible)
# ---------------------------------------------------------------------------
def test_caso4_sin_solucion():
    """El agente debe terminar de forma limpia retornando FAILURE si la meta no es alcanzable."""
    scenario_bloqueado = {
        "constants": {
            "graph": {"Base": {"A": 10}},
            "goal_conditions": {"PANEL_REPARADO"},
            "action_costs": {"interact": 5},
            "item_weights": {},
            "cargo_capacity": 2,
            "max_battery": 100,
            "operations": [
                # Operación requiere llave que no existe en el mapa
                {"id": "REQ_IMP", "zone": "A", "tools": ["LLAVE_INEXISTENTE"], "materials": [], "required_flags": [], "add_flags": ["PANEL_REPARADO"], "contract_action_name": "REPAIR", "target_id": "P1"}
            ]
        },
        "initial_state": {
            "zone": "Base", "battery": 100, "cargo": [], "world_flags": [], "objects_at_zones": [], "pending_requirements": ["REQ_IMP"]
        }
    }

    res = solve_scenario(scenario_bloqueado)
    
    assert res["status"] == "FAILURE", "Debe retornar 'FAILURE' sin quedarse atrapado en bucles infinitos"
    assert res["plan"] == []


# ---------------------------------------------------------------------------
# CASO 5: Rutas alternativas (Manejo de CLOSED y dominancia)
# ---------------------------------------------------------------------------
def test_caso5_rutas_alternativas():
    """Probar que cuando hay múltiples rutas al mismo estado, conserva la de menor costo."""
    scenario_rutas = {
        "constants": {
            "graph": {
                "Base": {"X": 20, "Y": 5},
                "Y": {"X": 5}
            },
            "goal_conditions": {"META_ALCANZADA"},
            "action_costs": {"interact": 1},
            "item_weights": {},
            "cargo_capacity": 2,
            "max_battery": 100,
            "operations": [
                {"id": "REQ1", "zone": "X", "tools": [], "materials": [], "required_flags": [], "add_flags": ["META_ALCANZADA"], "contract_action_name": "ACTIVATE", "target_id": "ST1"}
            ]
        },
        "initial_state": {
            "zone": "Base", "battery": 100, "cargo": [], "world_flags": [], "objects_at_zones": [], "pending_requirements": ["REQ1"]
        }
    }

    res = solve_scenario(scenario_rutas)
    
    assert res["status"] == "SUCCESS"
    # Base -> X cuesta 20. Base -> Y -> X cuesta 10.
    assert res["total_cost"] == 11, "UCS debió conservar la llegada a X con costo 10 (+1 de la interacción)"