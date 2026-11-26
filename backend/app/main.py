"""API FastAPI + painel estático.

Endpoints:
  POST /api/readings            recebe leitura (ESP32 ou simulador)
  GET  /api/readings            histórico (filtros: device_id, trial_id, source, since_id, limit)
  GET  /api/status              último estado por dispositivo (+ stale, + previsão ML opcional)
  GET  /api/trials              lista ensaios
  POST /api/trials              cria ensaio (encerra o anterior aberto da mesma origem)
  POST /api/trials/{id}/end     encerra ensaio
  GET  /api/trials/active?source=real|simulated
  GET  /api/export.csv          exporta CSV (mesmos filtros de /api/readings)
  GET  /api/config              limiares do servidor
  GET  /api/health
  GET  /api/model               modelo de ML em uso (coeficientes, origem dos dados)
  GET  /api/trials/{id}/leadtime  antecedência do aviso no ensaio
  GET  /api/leadtime/recent     antecedência dos últimos ensaios
  GET  /api/notifications       avisos para pessoas (Telegram) e situação
  POST /api/notifications/test  envia mensagem de teste
  GET  /                        painel completo
  GET  /explicar                painel explicativo (apresentação)
  POST /api/devicelog           linhas do monitor serial (enviadas pela ponte USB)
  GET  /api/devicelog           últimas linhas do monitor serial
"""
from __future__ import annotations

import csv
import io
import json
import logging
import time
from collections import deque
from logging.handlers import RotatingFileHandler
from typing import Optional

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from . import ml_bridge
from .advisor import assess
from .config import LOG_DIR, SETTINGS, STATIC_DIR
from .db import Database, READING_COLUMNS, utc_now
from .logic import classify, rise_rate_cm_min
from .notifier import Notifier
from .schemas import DeviceLogIn, ReadingIn, TrialIn

try:  # antecedência do aviso (mesmas regras do script ml/lead_time.py)
    from ml.lead_time import trial_lead_time  # noqa: E402  (sys.path ajustado em ml_bridge)
except Exception:  # pragma: no cover
    trial_lead_time = None


# ------------------------------------------------------------------ logging
def _setup_logging() -> logging.Logger:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("nivel")
    if logger.handlers:
        return logger
    logger.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    fh = RotatingFileHandler(LOG_DIR / "backend.log", maxBytes=2_000_000, backupCount=3,
                             encoding="utf-8")
    fh.setFormatter(fmt)
    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    logger.addHandler(fh)
    logger.addHandler(sh)
    return logger


log = _setup_logging()


def _thresholds() -> dict:
    return {"attention_cm": SETTINGS["attention_cm"], "alert_cm": SETTINGS["alert_cm"]}


def create_app(db_path: Optional[str] = None, notifier: Optional[Notifier] = None) -> FastAPI:
    app = FastAPI(title="Monitor de nível de água - bancada", version="1.2.0")
    db = Database(db_path or SETTINGS["db_path"])
    app.state.db = db
    notifier = notifier or Notifier(SETTINGS)
    app.state.notifier = notifier
    log.info("avisos por Telegram: %s", "ativos" if notifier.enabled else "desativados")
    device_log: deque = deque(maxlen=300)   # monitor serial (só em memória)
    app.state.device_log = device_log
    log.info("banco: %s", db.path)

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception):
        log.exception("erro não tratado em %s %s", request.method, request.url.path)
        return JSONResponse(status_code=500, content={"ok": False, "error": "erro interno"})

    # ---------------------------------------------------------------- health
    @app.get("/api/health")
    def health():
        return {"ok": True, "time": utc_now()[0], "counts": db.counts()}

    @app.get("/api/config")
    def config():
        return {"attention_cm": SETTINGS["attention_cm"], "alert_cm": SETTINGS["alert_cm"],
                "stale_after_s": SETTINGS["stale_after_s"],
                "ml_horizon_s": SETTINGS["ml_horizon_s"]}

    # -------------------------------------------------------------- readings
    @app.post("/api/readings", status_code=201)
    def post_reading(reading: ReadingIn):
        iso, epoch = utc_now()
        data = reading.model_dump()
        pings = data.pop("pings_mm", None)
        data["pings"] = json.dumps(pings) if pings is not None else None
        data["via"] = data.get("via") or "wifi"

        # Associação ao ensaio: se o dispositivo não informou, usa o ensaio
        # ativo DA MESMA ORIGEM (real/simulado). Nunca mistura origens.
        trial = None
        if data.get("trial_id"):
            trial = db.get_trial(data["trial_id"])
            if trial is None:
                raise HTTPException(400, f"trial_id desconhecido: {data['trial_id']}")
            if trial["source"] != data["source"]:
                raise HTTPException(400, "origem da leitura difere da origem do ensaio")
        else:
            trial = db.active_trial(data["source"])
            data["trial_id"] = trial["id"] if trial else None

        # Classificação e velocidade do SERVIDOR (independentes do dispositivo)
        data["server_state"] = classify(data["level_cm"], data["quality"],
                                        SETTINGS["attention_cm"], SETTINGS["alert_cm"])
        prev = db.last_valid_reading(data["device_id"], data["boot_session"])
        data["server_rate_cm_min"] = rise_rate_cm_min(
            prev["level_cm"] if prev else None, prev["received_epoch"] if prev else None,
            data["level_cm"], epoch)
        data["received_at"] = iso
        data["received_epoch"] = epoch

        # Previsão recalculada no SERVIDOR (mesmo modelo/features do ESP32),
        # guardada para medir a antecedência do aviso depois.
        # só a MESMA sessão de boot: igual ao ESP32, que perde o histórico ao reiniciar
        window = [r for r in db.recent_window(data["device_id"], epoch - SETTINGS["ml_window_s"] - 5)
                  if r["boot_session"] == data["boot_session"]]
        prediction = ml_bridge.predict(window + [data], epoch, SETTINGS["alert_cm"])
        data["server_prob"] = prediction["probability"]
        data["server_rule"] = None if prediction["rule"] is None else int(prediction["rule"])
        data["server_eta_s"] = prediction["eta_s"]

        rid, inserted = db.insert_reading(data)
        if not inserted:
            log.info("duplicata ignorada device=%s boot=%s seq=%s",
                     data["device_id"], data["boot_session"], data["seq"])
            return JSONResponse(status_code=200, content={
                "ok": True, "duplicate": True, "trial_id": data["trial_id"]})

        if data["quality"] != "ok":
            log.warning("leitura com falha device=%s seq=%s quality=%s", data["device_id"],
                        data["seq"], data["quality"])
        else:
            log.info("leitura device=%s src=%s seq=%s dist=%s nivel=%.1f dev=%s srv=%s",
                     data["device_id"], data["source"], data["seq"], data["distance_mm"],
                     data["level_cm"], data["device_state"], data["server_state"])
        advice = assess(data, prediction, False, _thresholds())
        notifier.handle(data["device_id"], advice, data["source"])
        return {"ok": True, "id": rid, "duplicate": False, "trial_id": data["trial_id"],
                "server_state": data["server_state"], "received_at": iso,
                "advice_level": advice["level"]}

    @app.get("/api/readings")
    def get_readings(device_id: Optional[str] = None, trial_id: Optional[str] = None,
                     source: Optional[str] = None, since_id: Optional[int] = None,
                     limit: int = Query(500, ge=1, le=20000), newest: bool = True):
        if source and source not in ("real", "simulated"):
            raise HTTPException(400, "source deve ser real ou simulated")
        rows = db.query_readings(device_id, trial_id, source, since_id, limit, newest_first=newest)
        return {"ok": True, "count": len(rows), "readings": rows}

    # ---------------------------------------------------------------- status
    @app.get("/api/status")
    def status(with_prediction: bool = True):
        now = time.time()
        devices = []
        for last in db.latest_per_device():
            age = now - last["received_epoch"]
            dev = {
                "device_id": last["device_id"],
                "source": last["source"],
                "last": last,
                "age_s": round(age, 1),
                "stale": age > SETTINGS["stale_after_s"],
                "trial": db.get_trial(last["trial_id"]) if last["trial_id"] else None,
                "prediction": None,
            }
            if with_prediction:
                # previsão no instante da ÚLTIMA leitura (a mesma que foi guardada)
                window = [r for r in db.recent_window(last["device_id"],
                                                      last["received_epoch"] - SETTINGS["ml_window_s"] - 5)
                          if r["boot_session"] == last["boot_session"]]
                dev["prediction"] = ml_bridge.predict(window, last["received_epoch"], SETTINGS["alert_cm"])
            dev["advice"] = assess(last, dev["prediction"], dev["stale"], _thresholds())
            devices.append(dev)
        return {"ok": True, "server_time": utc_now()[0], "stale_after_s": SETTINGS["stale_after_s"],
                "thresholds": _thresholds(), "site_name": SETTINGS["site_name"],
                "notify": {"enabled": notifier.enabled},
                "devices": devices}

    # ------------------------------------------------- monitor serial (USB)
    @app.post("/api/devicelog", status_code=201)
    def post_devicelog(body: DeviceLogIn):
        t = time.time()
        for line in body.lines:
            device_log.append({"t": t, "device_id": body.device_id, "line": line})
        return {"ok": True, "count": len(body.lines)}

    @app.get("/api/devicelog")
    def get_devicelog(limit: int = Query(60, ge=1, le=300)):
        items = list(device_log)[-limit:]
        return {"ok": True, "lines": items, "last_t": items[-1]["t"] if items else None}

    # ------------------------------------------------------ modelo e avisos
    @app.get("/api/model")
    def model():
        return {"ok": True, **ml_bridge.model_info()}

    @app.get("/api/notifications")
    def notifications():
        return {"ok": True, **notifier.status()}

    @app.post("/api/notifications/test")
    def notifications_test():
        return notifier.send_test()

    # ------------------------------------------------- antecedência do aviso
    def _leadtime(trial_id: str) -> Optional[dict]:
        trial = db.get_trial(trial_id)
        if trial is None or trial_lead_time is None:
            return None
        rows = db.trial_readings(trial_id)
        if not rows:
            return {"trial": trial, "result": None}
        thr = ml_bridge.model_info().get("threshold", 0.5)
        warn = {
            "tendencia": lambda i: rows[i]["server_rule"] == 1,
            "ia_servidor": lambda i: rows[i]["server_prob"] is not None and rows[i]["server_prob"] >= thr,
        }
        if any(r.get("prealert") is not None for r in rows):
            warn["ia_esp32"] = lambda i: bool(rows[i]["prealert"])
        return {"trial": trial, "result": trial_lead_time(rows, SETTINGS["alert_cm"], warn)}

    @app.get("/api/trials/{trial_id}/leadtime")
    def trial_leadtime(trial_id: str):
        out = _leadtime(trial_id)
        if out is None:
            raise HTTPException(404, "ensaio não encontrado")
        return {"ok": True, **out}

    @app.get("/api/leadtime/recent")
    def recent_leadtime(limit: int = Query(6, ge=1, le=50)):
        items = [x for x in (_leadtime(t["id"]) for t in db.list_trials(limit)) if x and x["result"]]
        return {"ok": True, "alert_cm": SETTINGS["alert_cm"], "items": items}

    # ---------------------------------------------------------------- trials
    @app.get("/api/trials")
    def list_trials():
        return {"ok": True, "trials": db.list_trials()}

    @app.get("/api/trials/active")
    def active_trial(source: str = Query(..., pattern="^(real|simulated)$")):
        return {"ok": True, "trial": db.active_trial(source)}

    @app.post("/api/trials", status_code=201)
    def create_trial(t: TrialIn):
        trial = db.create_trial(t.name, t.scenario, t.source, t.notes)
        log.info("ensaio criado %s (%s, %s)", trial["id"], t.name, t.source)
        return {"ok": True, "trial": trial}

    @app.post("/api/trials/{trial_id}/end")
    def end_trial(trial_id: str):
        trial = db.end_trial(trial_id)
        if trial is None:
            raise HTTPException(404, "ensaio não encontrado ou já encerrado")
        log.info("ensaio encerrado %s", trial_id)
        return {"ok": True, "trial": trial}

    # ---------------------------------------------------------------- export
    @app.get("/api/export.csv")
    def export_csv(device_id: Optional[str] = None, trial_id: Optional[str] = None,
                   source: Optional[str] = None):
        def gen():
            buf = io.StringIO()
            w = csv.writer(buf, lineterminator="\n")
            w.writerow(READING_COLUMNS)
            yield buf.getvalue(); buf.seek(0); buf.truncate(0)
            for r in db.iter_readings(device_id, trial_id, source):
                w.writerow([r.get(c) for c in READING_COLUMNS])
                yield buf.getvalue(); buf.seek(0); buf.truncate(0)
        name = "leituras" + (f"_{trial_id}" if trial_id else "") + (f"_{source}" if source else "") + ".csv"
        return StreamingResponse(gen(), media_type="text/csv",
                                 headers={"Content-Disposition": f'attachment; filename="{name}"'})

    # ----------------------------------------------------------------- painel
    @app.get("/")
    def index():
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/explicar")
    def explain_page():
        return FileResponse(STATIC_DIR / "explicar.html")

    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
    return app


app = create_app()
