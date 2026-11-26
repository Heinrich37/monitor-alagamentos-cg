"""Inicia o backend escutando em todas as interfaces da rede local.

Uso (na pasta raiz do projeto, com o venv ativado):
    python backend/run.py
    python backend/run.py --port 8000
O painel fica em http://localhost:8000 (no notebook) e o ESP32 envia para
http://<IP-do-notebook>:8000/api/readings
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import uvicorn  # noqa: E402

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="0.0.0.0", help="0.0.0.0 = aceita conexões da rede local")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--reload", action="store_true", help="recarrega ao editar código (dev)")
    a = ap.parse_args()
    uvicorn.run("app.main:app", host=a.host, port=a.port, reload=a.reload, log_level="info")
