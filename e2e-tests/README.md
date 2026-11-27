# Testes Selenium do Sentinel

Os testes estão separados por fluxo em `tests/test_home.py`,
`tests/test_auth.py` e `tests/test_tasks.py`. O CRUD de tarefas usa Selenium no
site local e chama a API HTTP real do Sentinel, incluindo suas rotas,
controladores e serviços.

A API de teste usa PostgreSQL em memória (PGlite), reiniciado a cada execução.
Assim, os testes não acessam a API publicada nem o Firebase. A conta, equipe,
projeto e tarefas temporários são removidos ao final do teste.

## Requisitos

- Python 3.11 ou superior
- Node.js e npm
- Google Chrome instalado
- Conexão com a internet na primeira execução, para o Selenium Manager obter o
  ChromeDriver compatível. Se o driver já estiver instalado localmente, defina
  `CHROMEDRIVER_PATH` para o caminho do executável.

## Executar no Windows

Instale as dependências da API uma vez, na raiz do repositório:

```powershell
cd api
npm ci
```

Depois execute os testes:

```powershell
cd ..\e2e-tests
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Por padrão, o Chrome abre em uma janela visível. Para demonstrar apenas o CRUD
de tarefas, configure a pausa no arquivo `.env`:

```dotenv
SELENIUM_STEP_DELAY=1.5
```

O valor define quantos segundos o teste pausa entre as principais etapas; ajuste
`1.5` para acelerar ou desacelerar a demonstração. Depois execute o CRUD:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_tasks.py -v
```

O arquivo `.env` é local e ignorado pelo Git. Para executar em modo oculto,
adicione `SELENIUM_HEADLESS=1` a esse arquivo.

O teste de tarefas inicia e encerra automaticamente a API de teste em
`localhost:9000` e um servidor local servindo `WEB/src`. A porta 9000 precisa
estar livre; se outra aplicação estiver nela, o teste aborta sem usá-la.

Get-ChildItem "$env:USERPROFILE\.cache\selenium" -Recurse -Filter chromedriver.exe -ErrorAction SilentlyContinue |
  Select-Object -ExpandProperty FullName