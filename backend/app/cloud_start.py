"""Free Render has no pre-deploy command: migrate before serving, one process."""
import os
import subprocess
import sys
from app.core.config import settings


def main():
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True)
    if settings.public_demo:
        from app.database import SessionLocal
        from app.seed_demo import seed_demo
        with SessionLocal() as db:
            seed_demo(db)
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=int(os.environ.get("PORT", "8000")),
                workers=1, access_log=False, proxy_headers=False)


if __name__ == "__main__":
    main()
