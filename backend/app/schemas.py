"""Modelos Pydantic (validação da API)."""
from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

Source = Literal["real", "simulated"]
Quality = Literal["ok", "no_frame", "bad_checksum", "out_of_range", "timeout", "unstable", "simulated_fault"]
DeviceState = Literal["NORMAL", "ATTENTION", "ALERT", "FAULT"]


class ReadingIn(BaseModel):
    device_id: str = Field(min_length=1, max_length=64)
    boot_session: str = Field(min_length=1, max_length=64)
    trial_id: Optional[str] = Field(default=None, max_length=64)
    seq: int = Field(ge=0)
    uptime_ms: int = Field(ge=0)
    distance_mm: Optional[int] = Field(default=None, ge=0, le=10000)
    level_cm: Optional[float] = Field(default=None, ge=-50, le=500)
    rate_cm_min: Optional[float] = Field(default=None, ge=-10000, le=10000)
    quality: Quality
    device_state: DeviceState
    source: Source
    firmware: Optional[str] = Field(default=None, max_length=32)
    ref_distance_mm: Optional[int] = Field(default=None, ge=0, le=10000)
    attention_cm: Optional[float] = None
    alert_cm: Optional[float] = None
    frames_ok: Optional[int] = Field(default=None, ge=0)
    frames_bad: Optional[int] = Field(default=None, ge=0)
    rssi: Optional[int] = None
    # Previsão feita NO ESP32 (firmware >= 1.2.0). Ausente/null = sem previsão.
    device_prob: Optional[float] = Field(default=None, ge=0, le=1)
    prealert: Optional[bool] = None
    eta_s: Optional[float] = Field(default=None, ge=0, le=86400)
    # Medidas brutas do HC-SR04 nesta leitura (mm; 0 = sem eco), antes da mediana
    pings_mm: Optional[List[int]] = Field(default=None, max_length=16)
    # Por onde a leitura chegou: "usb" quando veio pela ponte serial
    via: Optional[Literal["wifi", "usb"]] = None

    @field_validator("pings_mm")
    @classmethod
    def _pings_range(cls, v):
        if v is not None and any(x < 0 or x > 10000 for x in v):
            raise ValueError("pings_mm fora da faixa 0-10000")
        return v

    @field_validator("device_id", "boot_session", "trial_id")
    @classmethod
    def _no_control_chars(cls, v):
        if v is not None and any(ord(c) < 32 for c in v):
            raise ValueError("caracteres de controle não são permitidos")
        return v

    @model_validator(mode="after")
    def _consistency(self):
        if self.quality == "ok":
            if self.level_cm is None or self.distance_mm is None:
                raise ValueError("quality=ok exige distance_mm e level_cm")
        else:
            # Leitura com falha NÃO pode se passar por nível válido.
            if self.level_cm is not None:
                raise ValueError("leitura com falha não pode informar level_cm")
            # Sem nível não existe previsão: falha nunca vira "risco baixo".
            if self.device_prob is not None or self.prealert or self.eta_s is not None:
                raise ValueError("leitura com falha não pode trazer previsão")
        if self.quality != "ok" and self.device_state != "FAULT":
            # permitido: o firmware mantém o último estado por 1 leitura ruim
            # isolada; registramos, mas o server_state será FAULT.
            pass
        return self


class TrialIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    scenario: str = Field(default="", max_length=120)
    source: Source
    notes: str = Field(default="", max_length=2000)


class TrialOut(BaseModel):
    id: str
    name: str
    scenario: str
    source: Source
    notes: str
    started_at: str
    ended_at: Optional[str]
    readings: int = 0


class DeviceLogIn(BaseModel):
    """Linhas de texto do monitor serial do ESP32, enviadas pela ponte USB."""
    device_id: Optional[str] = Field(default=None, max_length=64)
    lines: List[str] = Field(max_length=100)

    @field_validator("lines")
    @classmethod
    def _clip(cls, v):
        return [line[:300] for line in v]
