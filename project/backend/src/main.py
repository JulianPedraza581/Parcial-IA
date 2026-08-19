from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import json
import os

# Importamos el solver real
from src.solver import solve_scenario

app = FastAPI(title="Emergency Control API", version="1.0.0")

# Habilitar CORS para que el frontend en React (puerto 5173) pueda consumir la API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/api/health")
def health_check():
    return {"status": "ok", "message": "Emergency Control API está activa"}

@app.post("/api/solve")
def solve(scenario_data: dict):
    try:
        result = solve_scenario(scenario_data)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error resolviendo el escenario: {str(e)}")

if __name__ == "__main__":
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)