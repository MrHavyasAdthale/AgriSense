import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import advice, ask, demo, devices, health, knowledge, plots, readings
from app.config import get_settings
from app.db import init_db

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    app.state.mqtt = None
    if get_settings().mqtt_enabled:
        from app.services.mqtt_listener import MqttListener

        app.state.mqtt = MqttListener()
        app.state.mqtt.start()
    if get_settings().knowledge_warmup:
        import threading

        from app.services.knowledge import warm_up

        threading.Thread(target=warm_up, daemon=True).start()
    yield
    if app.state.mqtt is not None:
        app.state.mqtt.stop()


app = FastAPI(title="AgriSense API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # demo setting; restrict before any real deployment
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(health.router)
app.include_router(plots.router)
app.include_router(devices.router)
app.include_router(readings.router)
app.include_router(advice.router)
app.include_router(knowledge.router)
app.include_router(ask.router)
app.include_router(demo.router)
