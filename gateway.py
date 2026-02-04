from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import httpx
from typing import List
from datetime import datetime

app = FastAPI(title="TE Demo Factory Gateway")

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
LAT = 49.8728  # Darmstadt approx – change if you want
LON = 8.6512


class Machine(BaseModel):
    id: str
    name: str
    status: str
    temperature_c: float
    vibration_g: float
    humidity_pct: float
    updated_at: str


class CommandRequest(BaseModel):
    action: str  # "start" | "stop" | "reset"


MACHINES_STATE = {
    "press-1": "running",
    "press-2": "stopped",
    "oven-1": "running",
}


async def get_weather_snapshot():
    params = {
        "latitude": LAT,
        "longitude": LON,
        "hourly": "temperature_2m,relativehumidity_2m",
        "current_weather": "true",
        "timezone": "auto",
    }
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(OPEN_METEO_URL, params=params)
        r.raise_for_status()
        data = r.json()
    current = data.get("current_weather", {})
    temp = float(current.get("temperature", 20.0))
    hourly = data.get("hourly", {})
    rh_series = hourly.get("relativehumidity_2m", [50.0])
    humidity = float(rh_series[0]) if rh_series else 50.0
    return temp, humidity


def make_machine(id_: str, temp: float, humidity: float) -> Machine:
    status = MACHINES_STATE.get(id_, "unknown")
    vibration = round(0.01 + (max(temp - 20, 0) * 0.002), 4)
    return Machine(
        id=id_,
        name=id_.replace("-", " ").title(),
        status=status,
        temperature_c=round(temp + (hash(id_) % 3 - 1), 2),
        vibration_g=vibration,
        humidity_pct=round(humidity, 1),
        updated_at=datetime.utcnow().isoformat() + "Z",
    )


@app.get("/machines", response_model=List[Machine])
async def list_machines():
    temp, humidity = await get_weather_snapshot()
    return [
        make_machine("press-1", temp, humidity),
        make_machine("press-2", temp, humidity),
        make_machine("oven-1", temp + 20, humidity),
    ]


@app.get("/machines/{machine_id}", response_model=Machine)
async def get_machine(machine_id: str):
    temp, humidity = await get_weather_snapshot()
    return make_machine(machine_id, temp, humidity)


@app.post("/machines/{machine_id}/command", response_model=Machine)
async def command_machine(machine_id: str, cmd: CommandRequest):
    if cmd.action not in {"start", "stop", "reset"}:
        raise HTTPException(status_code=400, detail="Invalid action")
    if machine_id not in MACHINES_STATE:
        MACHINES_STATE[machine_id] = "stopped"
    if cmd.action == "reset":
        MACHINES_STATE[machine_id] = "stopped"
    else:
        MACHINES_STATE[machine_id] = "running" if cmd.action == "start" else "stopped"
    temp, humidity = await get_weather_snapshot()
    return make_machine(machine_id, temp, humidity)
