from fastapi import FastAPI, HTTPException
from datetime import datetime, timezone
import os
import time

app = FastAPI(title="DevPilot Demo Service")
started = time.time()

@app.get("/")
def home():
    return {"service": "DevPilot demo", "status": "healthy"}

@app.get("/health")
def health():
    return {"status": "healthy", "uptime_seconds": round(time.time() - started, 2),
            "timestamp": datetime.now(timezone.utc).isoformat()}

@app.get("/slow")
def slow():
    time.sleep(2)
    return {"status": "slow-response-simulated"}

@app.get("/error")
def error():
    raise HTTPException(status_code=500, detail="Example application error")

@app.get("/info")
def info():
    return {"hostname": os.getenv("HOSTNAME", "local"), "service": "demo-app"}
