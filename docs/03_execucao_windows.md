# 3. Instalação e execução no Windows (do zero)

Tudo abaixo funciona **sem internet** depois que as ferramentas e dependências
estiverem instaladas, desde que notebook e ESP32 estejam na mesma rede Wi-Fi.

## 3.1 Instalar as ferramentas (uma vez, com internet)

1. **Python 3.12** (3.10 ou 3.11 também servem): <https://www.python.org/downloads/windows/>
   - Marque **"Add python.exe to PATH"** no instalador.
   - Teste: abra o *Prompt de Comando* ou *PowerShell* e digite `py --version`.
2. **Visual Studio Code**: <https://code.visualstudio.com/>
3. **Extensão PlatformIO IDE** no VS Code: Extensions (Ctrl+Shift+X) → procure
   "PlatformIO IDE" → Install. Aguarde terminar (a primeira vez baixa o toolchain
   do ESP32, pode levar vários minutos).
4. **Driver USB-serial** da placa (se o Windows não reconhecer a porta COM):
   - CP210x (chip Silicon Labs, comum em DevKitC): <https://www.silabs.com/developer-tools/usb-to-uart-bridge-vcp-drivers>
   - CH340/CH341 (placas genéricas): <https://www.wch-ic.com/downloads/CH341SER_EXE.html>
   - Veja qual chip tem na sua placa (texto impresso perto do conector USB).

## 3.2 Abrir a pasta do projeto

1. Descompacte o ZIP numa pasta **curta e sem acentos**, ex.: `C:\nivel`.
   (Caminhos longos ou com acentos causam erros no PlatformIO e em bibliotecas.)
2. No VS Code: File → Open Folder → `C:\nivel`.

## 3.3 Ambiente virtual Python e dependências

No terminal do VS Code (Terminal → New Terminal, PowerShell), dentro de `C:\nivel`:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r backend\requirements.txt
```

Se o PowerShell bloquear o `Activate.ps1`, use o Prompt de Comando
(`.venv\Scripts\activate.bat`) ou rode uma vez:
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

## 3.4 Rodar os testes de software (opcional, recomendado)

```powershell
python -m pytest
```

Esperado: todos os testes passam (backend, simulador, features de ML).

## 3.5 Iniciar o backend

```powershell
python backend\run.py
```

Saída esperada: `Uvicorn running on http://0.0.0.0:8000`. Deixe este terminal
aberto. O banco é criado em `data\nivel.db`; logs em `backend\logs\backend.log`.

## 3.6 Abrir o painel

No navegador do notebook: <http://localhost:8000>

Sem dados ele mostra "SEM DADOS". Crie um ensaio pelo formulário (nome, cenário,
origem REAL ou SIMULADO).

## 3.7 Executar o simulador (sem ESP32)

Em **outro** terminal (ative o venv de novo):

```powershell
.\.venv\Scripts\Activate.ps1
python simulator\simulator.py --scenario slow_rise
```

Outros cenários: `stable`, `fast_rise`, `fall`, `noise`, `sensor_fault`,
`outage`; `--all` roda todos; `--interval 1 --duration 30` acelera para testes.
O painel passa a mostrar **MODO SIMULADO** (badge roxo). O simulador cria o
próprio ensaio marcado como simulado.

## 3.8 Descobrir o IP local do notebook

```powershell
ipconfig
```

Procure o adaptador **Wi-Fi** → "Endereço IPv4", ex.: `192.168.0.23`.
É esse IP que vai no firmware. Ele pode mudar quando o roteador reinicia; se o
ESP32 parar de enviar, confira de novo.

> **`localhost` no ESP32 NÃO aponta para o notebook.** `localhost`/`127.0.0.1`
> significa "este mesmo dispositivo"; no ESP32 apontaria para o próprio ESP32.
> Use sempre o IP IPv4 do notebook na rede Wi-Fi.

## 3.9 Configurar e gravar o ESP32

1. No VS Code, abra a pasta **`firmware`** como projeto PlatformIO
   (File → Open Folder → `C:\nivel\firmware`), ou use o ícone do PlatformIO →
   "Open Project" → `firmware`.
2. Copie `include\config.example.h` para `include\config.h` e edite:
   - `WIFI_SSID` / `WIFI_PASSWORD` (rede 2,4 GHz).
   - `BACKEND_HOST` = IP do notebook (3.8); `BACKEND_PORT` = 8000.
   - `REF_DISTANCE_MM`, `LEVEL_ATTENTION_CM`, `LEVEL_ALERT_CM` (manual 02).
3. Conecte o ESP32 pelo cabo USB **de dados**.
4. Barra inferior do VS Code (ícones do PlatformIO): **✓ Build** e depois
   **→ Upload**. Na primeira vez o PlatformIO baixa a plataforma `espressif32`.
5. Se a gravação ficar em `Connecting........_____`, segure o botão **BOOT**
   da placa até começar a escrever e solte.

## 3.10 Selecionar a porta COM

O PlatformIO detecta a porta sozinho quando há só uma. Para fixar:
`platformio.ini` → descomente `upload_port = COMx` e `monitor_port = COMx`.
Descubra o número em *Gerenciador de Dispositivos → Portas (COM e LPT)*.

## 3.11 Monitor serial

Ícone **🔌 Serial Monitor** do PlatformIO (115200 bps). Você verá:

```
Monitor de nivel - firmware 1.1.0
device_id=esp32-bancada-01 boot_session=1a2b3c4d sensor=HC-SR04
[wifi] conectado. IP do ESP32: 192.168.0.45  RSSI=-58 dBm
[12345] seq=3 dist=287 mm nivel=1.3 cm vel=0.00 cm/min q=ok estado=NORMAL ok=5 bad=0 wifi=ok
[http] POST http://192.168.0.23:8000/api/readings -> 201
```

Com o HC-SR04, `ok` é o número de ecos recebidos nas 5 medidas da leitura e
`bad` é o número de medidas sem eco. Com o A02YYUW, são quadros UART bons e
ruins. As linhas acima são um exemplo do formato, não uma medição real.

Para sair do monitor: Ctrl+C. Enquanto o monitor está aberto, a porta fica
ocupada: feche-o antes de gravar de novo.

## 3.12 Firewall do Windows (só se o ESP32 não alcançar o backend)

Permita a porta 8000 **apenas em redes privadas**. Em PowerShell **como
administrador**:

```powershell
New-NetFirewallRule -DisplayName "Monitor nivel 8000" -Direction Inbound -Protocol TCP -LocalPort 8000 -Profile Private -Action Allow
```

Certifique-se também de que sua rede Wi-Fi está marcada como **Rede privada**
(Configurações → Rede e Internet → Wi-Fi → propriedades da rede). **Não
desligue o firewall.** Para remover a regra depois:
`Remove-NetFirewallRule -DisplayName "Monitor nivel 8000"`.

Teste a partir do celular na mesma rede: abra `http://<IP-do-notebook>:8000`.
Se o painel abrir no celular, o ESP32 também consegue chegar.

## 3.13 Solução de problemas

| Sintoma | Causa provável | O que fazer |
|---|---|---|
| Nada aparece no Gerenciador de Dispositivos ao conectar | cabo **só de carga** | troque por cabo de dados (teste: o Windows faz o som de conexão e aparece uma porta COM) |
| Porta COM ausente | driver CP210x/CH340 não instalado | instale o driver (3.1 item 4), reconecte o USB, troque de porta USB |
| `Connecting........` e falha na gravação | placa não entrou em modo bootloader | segure BOOT durante "Connecting"; reduza `upload_speed` para 115200; feche o monitor serial; use porta USB traseira/sem hub |
| `A fatal error occurred: ... Timed out` | idem / cabo ruim | idem; troque o cabo |
| `[wifi] conectando...` sem fim | rede 5 GHz, senha errada, SSID com caracteres especiais | use rede 2,4 GHz; confira `config.h`; alguns roteadores têm redes separadas 2,4/5 GHz |
| Wi-Fi conecta mas `[http] erro: connection refused/timeout` | backend não iniciado; IP errado; firewall; **isolamento entre clientes** (AP isolation) do roteador ou de rede corporativa/escolar | inicie o backend; confira `ipconfig`; regra do firewall (3.12); teste pelo celular; se for rede com isolamento, crie um **hotspot no celular** ou no próprio notebook (Configurações → Hotspot móvel) e conecte ambos nele |
| Usei `localhost` em `BACKEND_HOST` | aponta para o próprio ESP32 | use o IP do notebook |
| HC-SR04: `q=timeout` sempre, `ok=0` | sensor sem 5 V; Trig/Echo trocados; divisor não chega ao D19; GND não comum; `SENSOR_TYPE` errado | meça 4,5–5,1 V entre trilhos + e −; confira Trig→D18 e Echo→R1, ponto do meio→D19; confira `sensor=HC-SR04` no início do serial |
| HC-SR04: `q=timeout` às vezes | superfície agitada ou inclinada; eco perdido | espere a água acalmar; alinhe o sensor na vertical |
| HC-SR04: `q=unstable` frequente | eco da parede ou da régua; sensor balançando; ondulação | centralize o sensor, use recipiente mais largo, fixe o suporte; se precisar, aumente `HCSR04_MAX_SPREAD_MM` e documente |
| HC-SR04: distância sempre ~20–30 mm ou valor fixo | sensor perto demais de algo; eco cruzado | afaste objetos da frente do sensor; confira a distância mínima (manual 02, 2.9) |
| HC-SR04: funciona só às vezes no Trig | módulo que não reconhece 3,3 V no Trig (raro) | troque o módulo ou peça ajuda ao professor para um conversor de nível; não ligue 5 V em GPIO |
| A02YYUW: `q=no_frame` sempre | TX do sensor não chega ao GPIO16; GND não comum; fios trocados | confira TX(branco)→GPIO16, GND comum, 3V3; teste com RX do sensor em aberto |
| A02YYUW: `q=bad_checksum` frequente | baud rate, ruído, GND ruim, fio longo solto | confira 9600 bps, GND comum, encurte jumpers, afaste do USB |
| Nível **negativo** ou **invertido** (desce quando enche) | `REF_DISTANCE_MM` menor que a distância real; sensor movido após medir a referência | meça de novo com recipiente vazio (dist no serial) e grave; não mova o sensor |
| `q=out_of_range` com recipiente vazio | distância real > `REF_DISTANCE_MM + 20 mm` | corrija a referência ou aumente `BELOW_FLOOR_TOLERANCE_MM` |
| LEDs errados / não acendem | polaridade invertida; pino errado; resistor fora | inverta o LED; confira D25/D26/D27; o teste de boot pisca os três |
| Erro de compilação `config.h desatualizado` | `config.h` copiado de uma versão antiga do exemplo | copie de novo `config.example.h` para `config.h` e preencha outra vez |
| Amarelo e vermelho piscando juntos | estado **FALHA** (sem leitura válida) | ver `q=` no serial |
| Painel mostra dados antigos como atuais | dispositivo parou de enviar; painel mostra sempre a **última** leitura | observe "há N s" e o badge **SEM ATUALIZAÇÃO** (>15 s); verifique Wi-Fi/backend; não confunda com leitura atual |
| Painel mostra MODO SIMULADO quando esperava REAL | o dispositivo selecionado é o simulador | troque o dispositivo no seletor; o ESP32 aparece como `esp32-bancada-01` |
| `python` abre a Microsoft Store | alias do Windows | use `py` em vez de `python`, ou instale o Python oficial marcando "Add to PATH" |
| Erro de DLL ao importar numpy/scipy | pasta com caminho muito longo | mova o projeto para `C:\nivel` e recrie o venv |
