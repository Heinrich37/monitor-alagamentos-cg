"""Testes da versão 1.2: previsão do ESP32 na API, aviso em linguagem
simples, Telegram (com envio falso, sem internet) e antecedência do aviso."""
import json
import time

import pytest
from fastapi.testclient import TestClient

from app.advisor import assess, people_message
from app.main import create_app
from app.notifier import Notifier
from ml.lead_time import summarize, trial_lead_time

TH = {"attention_cm": 8.0, "alert_cm": 12.0}


class FakeSender:
    def __init__(self):
        self.sent = []

    def __call__(self, text):
        self.sent.append(text)


@pytest.fixture()
def env(tmp_path):
    sender = FakeSender()
    notifier = Notifier({"notify_cooldown_s": 0, "notify_simulated": True, "site_name": "teste"},
                        sender=sender, background=False)
    app = create_app(str(tmp_path / "t.db"), notifier=notifier)
    with TestClient(app) as c:
        yield c, sender
    app.state.db.close()


def reading(**over):
    base = {"device_id": "esp32-t", "boot_session": "b1", "trial_id": None, "seq": 1,
            "uptime_ms": 5000, "distance_mm": 250, "level_cm": 5.0, "rate_cm_min": None,
            "quality": "ok", "device_state": "NORMAL", "source": "real", "firmware": "1.2.0",
            "ref_distance_mm": 300, "attention_cm": 8.0, "alert_cm": 12.0,
            "frames_ok": 5, "frames_bad": 0, "rssi": -60}
    base.update(over)
    return base


def fault(**over):
    r = reading(quality="timeout", distance_mm=None, level_cm=None, device_state="FAULT", **over)
    return r


# ------------------------------------------------------------------ API
def test_device_prediction_is_stored(env):
    c, _ = env
    r = c.post("/api/readings", json=reading(device_prob=0.82, prealert=True, eta_s=25))
    assert r.status_code == 201, r.text
    row = c.get("/api/readings").json()["readings"][-1]
    assert row["device_prob"] == pytest.approx(0.82) and row["prealert"] == 1 and row["eta_s"] == 25


def test_fault_cannot_carry_prediction(env):
    c, _ = env
    assert c.post("/api/readings", json=fault(device_prob=0.1)).status_code == 422
    assert c.post("/api/readings", json=fault(prealert=True)).status_code == 422
    assert c.post("/api/readings", json=fault()).status_code == 201


def test_old_firmware_without_prediction_still_accepted(env):
    c, _ = env
    assert c.post("/api/readings", json=reading(firmware="1.1.0")).status_code == 201


def test_status_has_plain_language_advice(env):
    c, _ = env
    c.post("/api/readings", json=reading(level_cm=9.0, distance_mm=210, device_state="ATTENTION"))
    adv = c.get("/api/status").json()["devices"][0]["advice"]
    assert adv["level"] == "atencao" and "9,0 cm" in adv["message"]


def test_prealert_from_device_becomes_advice_and_message(env):
    c, sender = env
    c.post("/api/readings", json=reading(level_cm=10.0, distance_mm=200,
                                         device_prob=0.9, prealert=True, eta_s=20, device_state="ATTENTION"))
    adv = c.get("/api/status").json()["devices"][0]["advice"]
    assert adv["level"] == "pre_alerta"
    assert any("IA no ESP32" in b for b in adv["basis"])
    assert len(sender.sent) == 1 and "PRÉ-ALERTA" in sender.sent[0]


def test_messages_only_on_change_and_recovery(env):
    c, sender = env
    seq = iter(range(1, 100))
    c.post("/api/readings", json=reading(seq=next(seq), level_cm=13.0, distance_mm=170, device_state="ALERT"))
    c.post("/api/readings", json=reading(seq=next(seq), level_cm=13.5, distance_mm=165, device_state="ALERT"))
    assert len(sender.sent) == 1                       # alerta repetido não gera nova mensagem
    c.post("/api/readings", json=reading(seq=next(seq), level_cm=4.0, distance_mm=260))
    c.post("/api/readings", json=reading(seq=next(seq), level_cm=4.0, distance_mm=260))
    assert len(sender.sent) == 1                       # ainda não confirmou a volta ao normal
    c.post("/api/readings", json=reading(seq=next(seq), level_cm=4.0, distance_mm=260))
    assert len(sender.sent) == 2 and "normal" in sender.sent[1].lower()   # 3 normais seguidas


def test_prealert_flicker_does_not_spam(env):
    c, sender = env
    seq = iter(range(1, 100))
    for pre in (True, False, True, False, True):
        c.post("/api/readings", json=reading(seq=next(seq), level_cm=7.0, distance_mm=230,
                                             prealert=pre, device_prob=0.8 if pre else 0.3))
    assert len(sender.sent) == 1 and "PRÉ-ALERTA" in sender.sent[0]


def test_fault_message_says_do_not_trust(env):
    c, sender = env
    c.post("/api/readings", json=fault(seq=1))
    assert not sender.sent                             # 1 leitura ruim isolada não avisa
    c.post("/api/readings", json=fault(seq=2))
    assert sender.sent and "Não use este ponto" in sender.sent[-1]


def test_simulated_messages_are_marked(env):
    c, sender = env
    c.post("/api/readings", json=reading(source="simulated", level_cm=13.0, distance_mm=170, device_state="ALERT"))
    assert sender.sent and sender.sent[-1].startswith("[SIMULAÇÃO")


def test_notifications_endpoint_and_test_message(env):
    c, sender = env
    st = c.get("/api/notifications").json()
    assert st["enabled"] is True
    assert c.post("/api/notifications/test").json()["ok"] is True
    assert "Teste" in sender.sent[-1]


def test_disabled_telegram_never_crashes(tmp_path):
    app = create_app(str(tmp_path / "x.db"), notifier=Notifier({}))
    with TestClient(app) as c:
        r = c.post("/api/readings", json=reading(level_cm=13.0, distance_mm=170, device_state="ALERT"))
        assert r.status_code == 201
        st = c.get("/api/notifications").json()
        assert st["enabled"] is False and "não enviado" in st["recent"][0]["result"]
        assert c.post("/api/notifications/test").json()["ok"] is False
    app.state.db.close()


def test_explain_page_and_model_endpoint(env):
    c, _ = env
    html = c.get("/explicar").text
    assert "<canvas" in html and "cdn." not in html and "https://" not in html
    js = c.get("/static/explicar.js").text
    assert "cdn." not in js and "https://" not in js
    assert c.get("/api/model").json()["ok"] is True


def test_leadtime_endpoint(env):
    c, _ = env
    trial = c.post("/api/trials", json={"name": "subida", "source": "real"}).json()["trial"]
    for i, lv in enumerate([5, 6.5, 8, 9.5, 11, 12.5]):
        c.post("/api/readings", json=reading(seq=i + 1, level_cm=lv, distance_mm=int(300 - lv * 10),
                                             prealert=lv >= 9.5, device_prob=0.9 if lv >= 9.5 else 0.1))
        time.sleep(0.05)
    lt = c.get(f"/api/trials/{trial['id']}/leadtime").json()["result"]
    assert lt["reached_alert"] is True
    assert lt["methods"]["ia_esp32"]["warned"] and lt["methods"]["ia_esp32"]["lead_s"] > 0
    assert c.get("/api/leadtime/recent").json()["items"]


# ------------------------------------------------------------ unidades
def test_assess_priorities():
    last = {"quality": "ok", "level_cm": 13.0, "server_state": "ALERT", "source": "real"}
    assert assess(last, {"prealert": True, "probability": 0.9}, False, TH)["level"] == "alerta"
    assert assess(last, None, True, TH)["level"] == "sem_dados"
    bad = {"quality": "timeout", "level_cm": None, "server_state": "FAULT", "source": "real"}
    assert assess(bad, None, False, TH)["level"] == "falha"


def test_people_message_has_disclaimer():
    adv = assess({"quality": "ok", "level_cm": 13.0, "server_state": "ALERT", "source": "real"}, None, False, TH)
    txt = people_message(adv, "ponto X", simulated=False)
    assert "ponto X" in txt and "não substitui a Defesa Civil" in txt


def test_lead_time_rules():
    rows = [{"received_epoch": float(t), "quality": "ok", "level_cm": lv}
            for t, lv in zip(range(0, 30, 5), [5, 7, 9, 11, 12.5, 13])]
    res = trial_lead_time(rows, 12.0, {"a": lambda i: i >= 2, "b": lambda i: False})
    assert res["t_alert"] == 20.0
    assert res["methods"]["a"]["lead_s"] == 10.0 and res["methods"]["b"]["lead_s"] == 0.0
    calm = [{"received_epoch": float(t), "quality": "ok", "level_cm": 3} for t in range(0, 30, 5)]
    res2 = trial_lead_time(calm, 12.0, {"a": lambda i: i == 3})
    assert res2["methods"]["a"]["false_alarm"] is True
    s = summarize([dict(res, trial_id="1"), dict(res2, trial_id="2")])
    assert s["a"]["false_alarms"] == 1 and s["a"]["lead_mean_s"] == 10.0


# ------------------------------------------------- ponte USB (firmware 1.3)
def test_usb_reading_keeps_raw_pings(env):
    c, _ = env
    r = c.post("/api/readings", json=reading(pings_mm=[251, 250, 0, 249, 252], via="usb"))
    assert r.status_code == 201, r.text
    row = c.get("/api/readings").json()["readings"][-1]
    assert row["via"] == "usb" and json.loads(row["pings"]) == [251, 250, 0, 249, 252]


def test_fault_reading_can_show_raw_pings(env):
    c, _ = env
    assert c.post("/api/readings", json=fault(pings_mm=[0, 0, 0, 812, 0])).status_code == 201


def test_wifi_is_default_and_bad_pings_rejected(env):
    c, _ = env
    c.post("/api/readings", json=reading())
    assert c.get("/api/readings").json()["readings"][-1]["via"] == "wifi"
    assert c.post("/api/readings", json=reading(seq=2, pings_mm=[-5])).status_code == 422


def test_same_reading_by_usb_and_wifi_is_stored_once(env):
    c, _ = env
    assert c.post("/api/readings", json=reading(seq=7)).status_code == 201
    dup = c.post("/api/readings", json=reading(seq=7, via="usb"))
    assert dup.status_code == 200 and dup.json()["duplicate"] is True


def test_device_log_roundtrip(env):
    c, _ = env
    assert c.post("/api/devicelog", json={"device_id": "esp32-t", "lines": ["[wifi] conectando", "x" * 500]}).status_code == 201
    lines = c.get("/api/devicelog").json()["lines"]
    assert lines[0]["line"] == "[wifi] conectando" and len(lines[1]["line"]) == 300
