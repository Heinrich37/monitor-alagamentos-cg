"""Ponte USB: lê o ESP32 pelo cabo e entrega as leituras ao backend.

Serve para ver tudo no painel MESMO SEM Wi-Fi no ESP32:
  * cada linha "@JSON {...}" que o firmware (1.3.0+) escreve no cabo vira um
    POST /api/readings, igual ao que o ESP32 faria pelo Wi-Fi;
  * as outras linhas (o "monitor serial") vão para /api/devicelog e aparecem
    no painel /explicar.

Se o ESP32 também estiver no Wi-Fi, a mesma leitura chega duas vezes; o
backend reconhece a repetição (mesmo dispositivo + sessão + seq) e ignora.

IMPORTANTE: enquanto esta ponte estiver aberta, a porta COM fica ocupada.
Para GRAVAR o ESP32 (Upload no VS Code) ou abrir o Serial Monitor do VS Code,
feche esta janela antes.

Uso (raiz do projeto):
    .venv\\Scripts\\python.exe backend\\serial_bridge.py            # acha a porta sozinho
    .venv\\Scripts\\python.exe backend\\serial_bridge.py --port COM6
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request

try:
    import serial
    from serial.tools import list_ports
except ImportError:  # pragma: no cover
    print("[ponte] falta o pacote pyserial. Rode instalar.bat de novo.")
    sys.exit(1)

# Fabricantes dos chips USB-serial comuns em placas ESP32
KNOWN_VIDS = {0x1A86: "WCH (CH9102/CH340)", 0x10C4: "Silicon Labs (CP210x)", 0x0403: "FTDI"}


def find_port() -> str | None:
    for p in list_ports.comports():
        if p.vid in KNOWN_VIDS:
            return p.device
        desc = (p.description or "").upper()
        if any(k in desc for k in ("CH910", "CH34", "CP210", "USB-SERIAL", "USB SERIAL")):
            return p.device
    return None


def post(url: str, payload: dict, timeout: float = 3.0) -> int:
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"),
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status
    except urllib.error.HTTPError as exc:
        return exc.code


def run(args) -> None:
    base = args.url.rstrip("/")
    device_id = None
    while True:
        port = args.port or find_port()
        if not port:
            print("[ponte] ESP32 não encontrado no USB. Conecte o cabo... (tentando de novo)")
            time.sleep(3)
            continue
        ser = serial.Serial()
        ser.port, ser.baudrate, ser.timeout = port, args.baud, 0.5
        ser.dtr = False   # não reinicia a placa ao abrir a porta
        ser.rts = False
        try:
            ser.open()
        except serial.SerialException as exc:
            print(f"[ponte] não consegui abrir {port}: {exc}")
            print("        (o VS Code está gravando ou com o Serial Monitor aberto? feche-o)")
            time.sleep(3)
            continue
        print(f"[ponte] lendo o ESP32 em {port}. Painel: {base}/explicar  (Ctrl+C para sair)")
        pending: list[str] = []
        last_flush = time.time()
        try:
            while True:
                raw = ser.readline()
                if raw:
                    line = raw.decode("utf-8", "replace").rstrip()
                    if line.startswith("@JSON "):
                        try:
                            payload = json.loads(line[6:])
                        except json.JSONDecodeError:
                            pending.append("[ponte] linha JSON incompleta descartada")
                        else:
                            payload["via"] = "usb"
                            device_id = payload.get("device_id", device_id)
                            try:
                                code = post(base + "/api/readings", payload)
                                status = {200: "repetida (já veio pelo Wi-Fi)", 201: "ok"}.get(code, f"HTTP {code}")
                            except (urllib.error.URLError, OSError):
                                status = "backend fora do ar"
                            print(f"[ponte] seq={payload.get('seq')} nivel={payload.get('level_cm')} "
                                  f"q={payload.get('quality')} -> {status}")
                    elif line:
                        pending.append(line)
                if pending and (time.time() - last_flush > 1.0 or len(pending) >= 40):
                    try:
                        post(base + "/api/devicelog", {"device_id": device_id, "lines": pending[-100:]})
                    except (urllib.error.URLError, OSError):
                        pass
                    pending.clear()
                    last_flush = time.time()
        except serial.SerialException as exc:
            print(f"[ponte] conexão USB perdida ({exc}). Tentando reconectar...")
        finally:
            try:
                ser.close()
            except Exception:  # pragma: no cover
                pass
        time.sleep(2)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", default=None, help="porta COM (padrão: descobre sozinho)")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--url", default="http://127.0.0.1:8000")
    args = ap.parse_args(argv)
    try:
        run(args)
    except KeyboardInterrupt:
        print("\n[ponte] encerrada")
    return 0


if __name__ == "__main__":
    sys.exit(main())
