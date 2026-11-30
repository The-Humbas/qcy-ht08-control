# qcy-ht08-control

[English](README.md) | Português (Brasil)

Utilitário desktop para Windows 10/11 que controla fones QCY HT08 (MeloBuds Pro) localmente via Bluetooth Low Energy (GATT serviço `A001`), sem conta em nuvem nem dependência do aplicativo móvel. Permite alternar modos de cancelamento de ruído (incluindo o modo Anti-Vento), consultar bateria individual por lado, configurar equalizador de 10 bandas, mapear gestos de toque e ajustar parâmetros como LDAC, multiponto e detecção intra-auricular, com interface bilíngue em português e inglês (`EN | PT`).

## Decisões técnicas e arquitetura

O projeto separa o transporte Bluetooth nativo (Python + WinRT) da camada de interface (React 18 + Tailwind CSS renderizada em janela nativa WebView2):

1. **WinRT direto em vez de wrappers BLE genéricos:** no Windows 11, o QCY HT08 mantém o áudio clássico num endereço público e expõe o serviço de controle GATT `0000a001-0000-1000-8000-00805f9b34fb` num endereço BLE `Static Random` separado e não pareado. Bibliotecas multiplataforma baseadas em cache de scan falham quando o fone interrompe os anúncios BLE cerca de 2 minutos após sair do estojo. O módulo `backend/ble_transport.py` resolve isso derivando o endereço BLE a partir do MAC clássico pareado (`(classic | 0x400000000000) + 1`), abrindo a sessão com `BluetoothAddressType.RANDOM` e mantendo `GattSession.maintain_connection = True`.
2. **Ponte local HTTP + Server-Sent Events (`127.0.0.1`):** notificações assíncronas da característica `1002` e leituras de bateria (`0008`) são transmitidas para a interface via SSE (`/api/events`), evitando polling na UI. O servidor valida o cabeçalho `Origin` para aceitar requisições apenas da própria janela local.
3. **WebView2 (`pywebview`) + `pystray`:** utiliza o runtime WebView2 já presente no Windows 10/11 para renderizar a interface compilada pelo Vite sem embutir ~150 MB de Chromium como no Electron, mantendo menu rápido na bandeja do sistema para troca direta de modos ANC.

## Download (Executável Portátil para Windows)

Para usar o aplicativo diretamente sem instalar Python nem Node.js, baixe o `QCY-HT08-Control.exe` na página de [Releases](https://github.com/The-Humbas/qcy-ht08-control/releases) e execute no Windows 10 (1903+) ou Windows 11. Como o binário não utiliza certificado pago de assinatura de código, o Windows SmartScreen pode pedir confirmação na primeira abertura.

## Pré-requisitos (Compilação a partir do código-fonte)

- Windows 10 (1903+) ou Windows 11 com adaptador Bluetooth 4.0+ (suporte a BLE Central Role) e WebView2 Runtime.
- Python 3.11 ou superior.
- Node.js 20 ou superior (necessário para compilar o bundle estático do frontend).

## Execução local

### 1. Instalar dependências e gerar o bundle de interface

```powershell
# Na raiz do repositório: instalar dependências Python
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Compilar o frontend estático consumido pelo backend
cd frontend
npm install
npm run build
cd ..
```

### 2. Iniciar o aplicativo desktop

```powershell
# Com console (útil para depuração)
python -m backend.app

# Sem janela de console (execução normal no Windows)
pythonw launch.pyw
```

> **Nota sobre economia de energia BLE do HT08:** se os fones já estiverem fora do estojo há vários minutos sem nenhum cliente GATT conectado, o rádio BLE do fone entra em repouso mesmo com o áudio conectado. Basta desconectar/reconectar o fone nas configurações Bluetooth do Windows (ou guardá-lo no estojo por 2 segundos e retirar) uma vez; o watcher em segundo plano captura o pacote `0x521C`, conecta automaticamente e mantém o canal acordado durante toda a sessão.

### 3. Modo de desenvolvimento (hot reload da UI)

Para editar a interface com recarregamento instantâneo do Vite apontando para o backend real:

```powershell
# Terminal 1 — sobe apenas a API HTTP/SSE na porta 8765
$env:QCY_BIND_PORT="8765"
python -m backend.app --headless-api

# Terminal 2 — sobe o servidor de desenvolvimento do Vite (proxy /api -> 127.0.0.1:8765)
cd frontend
npm run dev
```

### 4. Testes e verificação estática

```powershell
# Testes unitários do protocolo binário (Python)
python -m unittest discover -s tests -v

# Linter e formatação do frontend (Biome + TypeScript)
cd frontend
npm run check
npx tsc --noEmit
```

### 5. Gerar executável `.exe` portátil

```powershell
pip install pyinstaller
powershell -ExecutionPolicy Bypass -File .\scripts\build-exe.ps1
# Saída: dist\QCY-HT08-Control.exe e dist\SHA256SUMS.txt
```

## Variáveis de ambiente

Copie `.env.example` para `.env` na raiz caso precise alterar o comportamento padrão. Todas possuem valores seguros por omissão:

| Variável | Padrão | Finalidade |
| :--- | :--- | :--- |
| `QCY_BIND_HOST` | `127.0.0.1` | Interface de rede local onde a API HTTP/SSE escuta. Mantenha em loopback. |
| `QCY_BIND_PORT` | `0` | Porta TCP local (`0` aloca uma porta livre automaticamente; use `8765` no modo `npm run dev`). |
| `QCY_BLE_SCAN_SECONDS` | `2.5` | Tempo máximo (segundos) da busca ativa inicial por pacotes `0x521C` na abertura do app. |
| `QCY_GATT_TIMEOUT_SECONDS` | `4.0` | Timeout (segundos) da descoberta de serviços GATT WinRT antes de assumir que o BLE está em repouso. |
| `QCY_CONFIG_DIR` | *(vazio)* | Sobrescreve o diretório onde `config.json` (último endereço conectado e preferência de idioma) é salvo. Por padrão usa `%LOCALAPPDATA%\QCY-HT08-Control`. |

## Estrutura de pastas

```text
qcy-ht08-control/
├── assets/                  # Ícone .ico gerado para a janela nativa e bandeja do sistema
├── backend/                 # Transporte BLE WinRT, protocolo binário A001, servidor SSE e WebView2
│   ├── app.py               # Inicialização da janela desktop, bandeja (pystray) e modo --headless-api
│   ├── ble_transport.py     # Descoberta em 4 níveis, sessão GATT WinRT e reconexão pós-reboot
│   ├── http_bridge.py       # Servidor HTTP/SSE local e roteamento de comandos da interface
│   ├── i18n.py              # Textos em inglês e português para status do backend e bandeja
│   ├── icon_builder.py      # Geração vetorial do ícone do aplicativo via Pillow
│   ├── qcy_protocol.py      # Encoder/decoder dos pacotes 0xFF (ANC, EQ v2, gestos, bateria)
│   └── runtime_env.py       # Leitura tipada de variáveis de ambiente e arquivo .env
├── frontend/                # SPA em React 18, TypeScript, Vite, Tailwind CSS v4 e Phosphor Icons
│   └── src/
│       ├── api/             # Cliente HTTP e assinatura do stream SSE (/api/events)
│       ├── components/      # Componentes de UI reutilizáveis e acessíveis (ARIA / teclado)
│       ├── features/        # Módulos separados por domínio (home, equalizer, gestures, settings)
│       ├── hooks/           # Estado de sessão e persistência de idioma em tempo real
│       ├── i18n/            # Dicionário tipado EN / PT da interface
│       ├── styles/          # Tokens visuais (#FFF9EF / #B69A63) e estilização de inputs nativos
│       └── types/           # Contratos TypeScript espelhados do payload do servidor Python
├── tests/                   # Testes unitários determinísticos dos frames binários do protocolo
└── launch.pyw               # Entry point sem console para atalhos Windows (pythonw.exe)
```

## Estado atual e próximos passos

Validado em hardware real num **QCY MeloBuds Pro (HT08, vendor ID `19786`, firmware `2.0.6`)** em Windows 11:
- Funcionando e testado: descoberta e reconexão GATT, leitura de firmware e bateria L/R, todos os modos de ANC/Transparência/Anti-Vento (`0x17`), detecção intra-auricular (`0x2C`), LDAC (`0x23`), multiponto (`0x24`), modo jogo (`0x09`), modo sono (`0x10`), balanço de canal (`0x16`), auto power-off (`0x14`), presets/EQ customizado de 10 bandas (`0x22` / `000b`), mapeamento de toques (`000d`) e alternância `EN | PT` em tempo real na janela e bandeja.
- **Interface:** a Tela Inicial (`features/home/HomeScreen.tsx`) já está finalizada no sistema visual definitivo; os painéis secundários (`EqualizerPanel`, `GesturesPanel`, `SettingsPanel`) estão funcionais, mas ainda passarão por refinamento visual para igualar a densidade da tela inicial.
- **Limitações conhecidas:** exclusivo para Windows 10/11 devido ao uso direto da API WinRT; modelos QCY baseados em chip JieLi / serviço `A002` (como T13 ANC, N30 e N65) utilizam outro protocolo (RCSP) e não são compatíveis.
- **Próximos passos:** empacotamento em executável único via PyInstaller/Inno Setup para máquinas sem Python instalado e revisão visual das três abas secundárias.

## Referências de protocolo

Nenhum código proprietário, APK ou firmware oficial da QCY foi utilizado. A interoperabilidade do protocolo binário baseia-se em validações no próprio hardware e na documentação aberta mantida pelos projetos comunitários abaixo (todos sob licença MIT):

- [hui1601/Quicky](https://github.com/hui1601/Quicky) — documentação inicial dos opcodes GATT `A001` e catálogo de IDs de modelos.
- [HttpKiwi/OpenQCY](https://github.com/HttpKiwi/OpenQCY) — referência de estrutura dos comandos de ANC, equalizador v2 e gestos do MeloBuds Pro.
- [GiorgioRafael/OpenQCY-Desktop](https://github.com/GiorgioRafael/OpenQCY-Desktop) — referência do formato de detecção de uso (`0x2C`) e comportamento de `GattSession` no Windows 11.

## Licença

Distribuído sob a licença [MIT](LICENSE).
