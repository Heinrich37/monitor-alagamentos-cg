"""Testes do simulador (payload compatível com o firmware) e integração com a API."""
import random

from fastapi.testclient import TestClient

import simulator as simmod
from app.main import create_app
from app.schemas import ReadingIn


def test_payload_validates_against_api_schema():
    dev = simmod.Device("sim-t", 300, 8.0, 12.0)
    p = dev.build(5.0)
    ReadingIn(**p)                      # não levanta
    assert p["source"] == "simulated" and p["distance_mm"] == 250 and p["level_cm"] == 5.0
    assert p["device_state"] == "NORMAL"


def test_fault_payload_has_no_level():
    dev = simmod.Device("sim-t", 300, 8.0, 12.0)
    p = dev.build(5.0, quality="bad_checksum")
    ReadingIn(**p)
    assert p["level_cm"] is None and p["device_state"] == "FAULT"


def test_out_of_range_detected_like_firmware():
    dev = simmod.Device("sim-t", 300, 8.0, 12.0)
    p = dev.build(-5.0)                  # distância 350 > ref+tol
    assert p["quality"] == "out_of_range" and p["level_cm"] is None


def test_all_scenarios_produce_valid_profiles():
    rng = random.Random(1)
    for sc in simmod.SCENARIOS:
        for t in range(0, 120, 5):
            level, q = simmod.level_profile(sc, t, rng, 3.0, 12.0)
            assert isinstance(level, float) and q in ("ok", "out_of_range", "no_frame", "bad_checksum")


def test_scenario_semantics():
    rng = random.Random(1)
    assert simmod.level_profile("fast_rise", 60, rng, 3.0, 12.0)[0] > 10
    assert simmod.level_profile("fall", 0, rng, 3.0, 12.0)[0] > simmod.level_profile("fall", 100, rng, 3.0, 12.0)[0]
    faults = [simmod.level_profile("sensor_fault", t, rng, 3.0, 12.0)[1] for t in range(60)]
    assert any(q != "ok" for q in faults) and any(q == "ok" for q in faults)


def test_simulator_end_to_end_against_api(tmp_path, monkeypatch):
    """Executa um cenário curto contra a API em memória (TestClient)."""
    app = create_app(str(tmp_path / "t.db"))
    client = TestClient(app)

    def fake_post(url, payload, timeout=3.0):
        path = url.split("8000", 1)[1]
        r = client.post(path, json=payload)
        assert r.status_code in (200, 201), r.text
        return r.status_code, r.json()

    monkeypatch.setattr(simmod, "post", fake_post)
    monkeypatch.setattr(simmod.time, "sleep", lambda s: None)
    rc = simmod.main(["--scenario", "fast_rise", "--duration", "0.5", "--interval", "0", "--seed", "1"])
    assert rc == 0
    rows = client.get("/api/readings?source=simulated").json()["readings"]
    assert rows and all(r["source"] == "simulated" for r in rows)
    trials = client.get("/api/trials").json()["trials"]
    assert len(trials) == 1 and trials[0]["source"] == "simulated" and trials[0]["ended_at"]
    app.state.db.close()
