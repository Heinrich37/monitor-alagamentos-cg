"""Testes de software do backend (sem hardware)."""
import time

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture()
def client(tmp_path):
    app = create_app(str(tmp_path / "test.db"))
    with TestClient(app) as c:
        yield c
    app.state.db.close()


def reading(**over):
    base = {"device_id": "esp32-t", "boot_session": "abcd1234", "trial_id": None, "seq": 1,
            "uptime_ms": 5000, "distance_mm": 250, "level_cm": 5.0, "rate_cm_min": None,
            "quality": "ok", "device_state": "NORMAL", "source": "real", "firmware": "1.0.0",
            "ref_distance_mm": 300, "attention_cm": 8.0, "alert_cm": 12.0,
            "frames_ok": 3, "frames_bad": 0, "rssi": -60}
    base.update(over)
    return base


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["ok"]


def test_post_reading_and_server_classification(client):
    r = client.post("/api/readings", json=reading())
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["ok"] and not body["duplicate"]
    assert body["server_state"] == "NORMAL"
    assert body["received_at"].endswith("+00:00")

    r = client.post("/api/readings", json=reading(seq=2, distance_mm=200, level_cm=10.0, device_state="ATTENTION"))
    assert r.json()["server_state"] == "ATTENTION"
    r = client.post("/api/readings", json=reading(seq=3, distance_mm=170, level_cm=13.0, device_state="ALERT"))
    assert r.json()["server_state"] == "ALERT"


def test_duplicate_rejected(client):
    assert client.post("/api/readings", json=reading()).status_code == 201
    r = client.post("/api/readings", json=reading())
    assert r.status_code == 200 and r.json()["duplicate"] is True
    assert client.get("/api/health").json()["counts"]["total"] == 1
    # mesma seq em OUTRA sessão de boot é aceita
    assert client.post("/api/readings", json=reading(boot_session="ffff0000")).status_code == 201


def test_validation_errors(client):
    # falha de sensor não pode trazer nível
    r = client.post("/api/readings", json=reading(quality="no_frame", level_cm=0.0, distance_mm=None))
    assert r.status_code == 422
    # quality ok exige nível
    r = client.post("/api/readings", json=reading(level_cm=None))
    assert r.status_code == 422
    # origem inválida
    r = client.post("/api/readings", json=reading(source="fake"))
    assert r.status_code == 422
    # JSON inválido
    r = client.post("/api/readings", content=b"{not json", headers={"Content-Type": "application/json"})
    assert r.status_code == 422


def test_fault_is_not_zero_level(client):
    r = client.post("/api/readings", json=reading(quality="bad_checksum", level_cm=None, distance_mm=None,
                                                   device_state="FAULT"))
    assert r.status_code == 201 and r.json()["server_state"] == "FAULT"
    last = client.get("/api/status").json()["devices"][0]["last"]
    assert last["level_cm"] is None and last["server_state"] == "FAULT"


def test_device_state_vs_server_state_independent(client):
    # Dispositivo com limiar diferente diz NORMAL; servidor (alerta 12) diz ALERT.
    r = client.post("/api/readings", json=reading(level_cm=13.0, distance_mm=170, device_state="NORMAL", alert_cm=20.0))
    assert r.json()["server_state"] == "ALERT"
    last = client.get("/api/status").json()["devices"][0]["last"]
    assert last["device_state"] == "NORMAL" and last["server_state"] == "ALERT"


def test_server_rate_uses_received_time(client):
    client.post("/api/readings", json=reading(seq=1, level_cm=5.0, distance_mm=250))
    time.sleep(0.2)
    r = client.post("/api/readings", json=reading(seq=2, level_cm=6.0, distance_mm=240))
    rows = client.get("/api/readings?device_id=esp32-t").json()["readings"]
    rate = rows[-1]["server_rate_cm_min"]
    assert rate is not None and rate > 0   # +1 cm em ~0,2 s => grande e positivo


def test_trials_lifecycle_and_source_separation(client):
    r = client.post("/api/trials", json={"name": "ensaio real 1", "scenario": "subida", "source": "real"})
    assert r.status_code == 201
    real_trial = r.json()["trial"]["id"]
    r = client.post("/api/trials", json={"name": "sim 1", "scenario": "slow_rise", "source": "simulated"})
    sim_trial = r.json()["trial"]["id"]

    # leitura real sem trial_id vai para o ensaio real ativo; simulada para o simulado
    r = client.post("/api/readings", json=reading())
    assert r.json()["trial_id"] == real_trial
    r = client.post("/api/readings", json=reading(device_id="sim-01", source="simulated"))
    assert r.json()["trial_id"] == sim_trial

    # leitura simulada declarando o ensaio real é rejeitada
    r = client.post("/api/readings", json=reading(device_id="sim-01", seq=2, source="simulated", trial_id=real_trial))
    assert r.status_code == 400

    # encerrar
    assert client.post(f"/api/trials/{real_trial}/end").status_code == 200
    assert client.post(f"/api/trials/{real_trial}/end").status_code == 404
    assert client.get("/api/trials/active?source=real").json()["trial"] is None
    # sem ensaio ativo, leitura fica sem ensaio
    r = client.post("/api/readings", json=reading(seq=9))
    assert r.json()["trial_id"] is None

    trials = client.get("/api/trials").json()["trials"]
    assert {t["id"] for t in trials} == {real_trial, sim_trial}
    assert next(t for t in trials if t["id"] == real_trial)["readings"] == 1

    # novo ensaio real encerra automaticamente o anterior aberto
    client.post("/api/trials", json={"name": "r2", "source": "real"})
    client.post("/api/trials", json={"name": "r3", "source": "real"})
    open_real = [t for t in client.get("/api/trials").json()["trials"] if t["source"] == "real" and not t["ended_at"]]
    assert len(open_real) == 1 and open_real[0]["name"] == "r3"


def test_real_and_simulated_kept_separate(client):
    client.post("/api/readings", json=reading())
    client.post("/api/readings", json=reading(device_id="sim-01", source="simulated"))
    counts = client.get("/api/health").json()["counts"]
    assert counts == {"total": 2, "real": 1, "simulated": 1}
    sim = client.get("/api/readings?source=simulated").json()["readings"]
    assert len(sim) == 1 and sim[0]["source"] == "simulated"
    devs = client.get("/api/status").json()["devices"]
    assert {d["device_id"]: d["source"] for d in devs} == {"esp32-t": "real", "sim-01": "simulated"}


def test_stale_detection(client, monkeypatch):
    client.post("/api/readings", json=reading())
    d = client.get("/api/status").json()["devices"][0]
    assert d["stale"] is False
    # simula passagem do tempo
    import app.main as m
    real_time = time.time
    monkeypatch.setattr(m.time, "time", lambda: real_time() + 100)
    d = client.get("/api/status").json()["devices"][0]
    assert d["stale"] is True and d["age_s"] >= 100


def test_export_csv(client):
    client.post("/api/readings", json=reading())
    client.post("/api/readings", json=reading(seq=2, quality="no_frame", level_cm=None, distance_mm=None, device_state="FAULT"))
    r = client.get("/api/export.csv")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    lines = r.text.strip().splitlines()
    assert lines[0].startswith("id,device_id,boot_session,trial_id,seq")
    assert len(lines) == 3
    assert ",no_frame," in lines[2] and ",FAULT," in lines[2]


def test_readings_ordering_by_received_time(client):
    # seq fora de ordem chegando ao servidor: a ordem é a de recebimento,
    # com desempate por boot_session e seq.
    client.post("/api/readings", json=reading(seq=5))
    time.sleep(0.02)   # garante horários de recebimento diferentes no relógio do Windows
    client.post("/api/readings", json=reading(seq=3))
    rows = client.get("/api/readings").json()["readings"]
    assert [r["seq"] for r in rows] == [5, 3]
    assert rows[0]["received_epoch"] <= rows[1]["received_epoch"]


def test_panel_served_without_cdn(client):
    html = client.get("/").text
    assert "<canvas" in html
    js = client.get("/static/app.js").text
    for page in (html, js):
        assert "cdn." not in page and "https://" not in page


def test_status_without_model_still_works(client):
    client.post("/api/readings", json=reading())
    p = client.get("/api/status").json()["devices"][0]["prediction"]
    # modelo pode ou não existir no ambiente; a resposta nunca falha
    assert p is not None and "available" in p


@pytest.mark.parametrize("quality", ["timeout", "unstable"])
def test_hcsr04_fault_qualities(client, quality):
    """HC-SR04 sem eco (timeout) ou com medidas dispersas (unstable) vira FALHA, sem nível."""
    r = client.post("/api/readings", json=reading(quality=quality, level_cm=None, distance_mm=None,
                                                   device_state="FAULT", firmware="1.1.0",
                                                   frames_ok=1, frames_bad=4))
    assert r.status_code == 201, r.text
    assert r.json()["server_state"] == "FAULT"
    # e nunca pode trazer nível junto
    r = client.post("/api/readings", json=reading(seq=2, quality=quality, level_cm=0.0, distance_mm=None,
                                                   device_state="FAULT"))
    assert r.status_code == 422
