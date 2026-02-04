"""
title: Factory Status Pipeline
author: you
version: 0.1
requirements: httpx
"""

import httpx
from typing import List, Dict, Any


class Pipeline:
    def __init__(self):
        self.type = "chat"
        self.name = "Factory Status Pipeline"
        self.config = {}

    async def on_startup(self):
        print("Factory Status Pipeline started")

    async def on_shutdown(self):
        print("Factory Status Pipeline stopped")

    async def invoke_gateway(self, text: str) -> str:
        text_l = text.lower()
        base = "http://host.docker.internal:8000"

        async with httpx.AsyncClient(timeout=10) as client:
            if "list" in text_l and "machine" in text_l:
                r = await client.get(f"{base}/machines")
                r.raise_for_status()
                machines = r.json()
                lines = []
                for m in machines:
                    lines.append(
                        f"{m['id']}: status={m['status']}, "
                        f"temp={m['temperature_c']}°C, vib={m['vibration_g']}g"
                    )
                return "Current machines:\n" + "\n".join(lines)

            machine_id = "press-1"
            if "press-2" in text_l:
                machine_id = "press-2"
            elif "oven-1" in text_l:
                machine_id = "oven-1"

            r = await client.get(f"{base}/machines/{machine_id}")
            r.raise_for_status()
            m = r.json()
            return (
                f"Machine {m['id']} ({m['name']}) is {m['status']}.\n"
                f"Temperature: {m['temperature_c']} °C, "
                f"Vibration: {m['vibration_g']} g, "
                f"Humidity: {m['humidity_pct']} %, "
                f"Last update: {m['updated_at']}."
            )

    async def __call__(
        self,
        body: Dict[str, Any],
        model: str,
        messages: List[Dict[str, str]],
        **kwargs,
    ) -> Dict[str, Any]:
        user_msgs = [m["content"] for m in messages if m["role"] == "user"]
        text = user_msgs[-1] if user_msgs else ""
        reply = await self.invoke_gateway(text)
        return {
            "id": "factory-pipeline-1",
            "object": "chat.completion",
            "model": model,
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": reply},
                    "finish_reason": "stop",
                }
            ],
        }
