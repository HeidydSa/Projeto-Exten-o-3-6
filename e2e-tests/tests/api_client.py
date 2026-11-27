from datetime import datetime
import json
import time
import uuid
from urllib.error import HTTPError
from urllib.request import Request, urlopen


API_BASE_URL = "http://localhost:9000"


def log_event(message):
    timestamp = datetime.now().astimezone().isoformat(timespec="milliseconds")
    print(f"[{timestamp}] {message}", flush=True)


class ApiClient:
    def request(self, path, method="GET", payload=None, token=None):
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        body = json.dumps(payload).encode() if payload is not None else None
        request = Request(
            API_BASE_URL + path,
            data=body,
            headers=headers,
            method=method,
        )
        started = time.monotonic()
        status = "falhou"
        log_event(f"API -> {method} {path}")
        try:
            with urlopen(request, timeout=5) as response:
                content = response.read()
                status = f"HTTP {response.status}"
        except HTTPError as error:
            status = f"HTTP {error.code}"
            message = error.read().decode("utf-8", errors="replace")
            raise RuntimeError(
                f"API {method} {path} returned {error.code}: {message}"
            ) from error
        finally:
            elapsed = time.monotonic() - started
            log_event(
                f"API <- {method} {path}: {status} em {elapsed:.2f}s"
            )
        if not content:
            return None
        return json.loads(content)


class TaskFixture:
    def __init__(self):
        self.api = ApiClient()
        self.email = f"selenium-{uuid.uuid4().hex}@example.test"
        self.password = "SeleniumE2E-2026!"
        self.user_id = None
        self.api_token = None
        self.team_id = None
        self.project_id = None

    def create(self):
        log_event("Criando usuário e equipe temporários para o teste de tarefas.")
        registration = self.api.request(
            "/auth/register",
            method="POST",
            payload={
                "nome": "Selenium",
                "sobrenome": uuid.uuid4().hex[:10],
                "email": self.email,
                "senha": self.password,
                "funcaoId": 3,
                "novaEquipe": {
                    "nome": f"e2e-{uuid.uuid4().hex}",
                    "senha": "SentinelTeam-2026!",
                },
            },
        )
        self.user_id = registration["id"]

        log_event("Autenticando a conta temporária.")
        login = self.api.request(
            "/auth/login",
            method="POST",
            payload={"email": self.email, "senha": self.password},
        )
        self.api_token = login["jwtToken"]
        session = self.api.request("/sessao", token=self.api_token)
        self.team_id = session["equipe"]["id"]
        log_event("Criando projeto temporário.")
        project = self.api.request(
            "/projetos",
            method="POST",
            token=self.api_token,
            payload={
                "titulo": f"Projeto Selenium {uuid.uuid4().hex[:8]}",
                "descricao": "Projeto temporário para teste E2E.",
                "status": "ativo",
            },
        )
        self.project_id = str(project["id"])
        log_event("Dados temporários preparados.")

    def cleanup(self):
        if not self.user_id:
            return
        log_event("Removendo usuário e equipe temporários.")
        errors = []
        if not self.api_token:
            try:
                login = self.api.request(
                    "/auth/login",
                    method="POST",
                    payload={"email": self.email, "senha": self.password},
                )
                self.api_token = login["jwtToken"]
            except Exception as error:
                errors.append(error)
        if self.api_token and not self.team_id:
            try:
                session = self.api.request("/sessao", token=self.api_token)
                self.team_id = session["equipe"]["id"]
            except Exception as error:
                errors.append(error)
        if self.api_token and self.team_id:
            try:
                self.api.request(
                    f"/equipes/{self.team_id}/sair",
                    method="POST",
                    token=self.api_token,
                    payload={"confirmarExclusao": True},
                )
            except Exception as error:
                errors.append(error)
        try:
            self.api.request(
                f"/usuarios/{self.user_id}",
                method="DELETE",
                token=self.api_token,
            )
        except Exception as error:
            errors.append(error)
        if errors:
            raise RuntimeError(
                "Could not clean up the temporary Selenium account: "
                + "; ".join(str(error) for error in errors)
            )
