"""Point d'entrée uvicorn pour playground-target."""
import sys
import os

# Assure que src/ est dans le path lors d'un lancement direct (hors Docker build)
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

from target.app import create_app

app = create_app()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=os.environ.get("WAF_TARGET_HOST", "0.0.0.0"),
        port=int(os.environ.get("WAF_TARGET_PORT", "8001")),
        log_level="info",
    )
