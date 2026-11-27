from datetime import date, timedelta
import json
import os
import subprocess
import time
import unittest
from urllib.error import URLError
from urllib.request import urlopen
import uuid

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait

from api_client import ApiClient
from support import REPOSITORY_ROOT, SentinelWebTestCase


API_ROOT = REPOSITORY_ROOT / "api"
API_HEALTH_URL = "http://127.0.0.1:9000/__e2e/health"


class TaskCrudTests(SentinelWebTestCase, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        try:
            cls.api_process = subprocess.Popen(
                ["node", "scripts/e2e-test-server.js"],
                cwd=API_ROOT,
                env={**os.environ, "PORT": "9000"},
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )
            cls.wait_for_api()
        except Exception:
            cls.stop_api_server()
            super().tearDownClass()
            raise

    @classmethod
    def tearDownClass(cls):
        cls.stop_api_server()
        super().tearDownClass()

    @classmethod
    def wait_for_api(cls):
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            return_code = cls.api_process.poll()
            if return_code is not None:
                output = cls.api_process.communicate()[0]
                raise RuntimeError(
                    "The isolated Sentinel API failed to start. "
                    "Run `npm ci` in api/ and ensure port 9000 is available.\n"
                    + output
                )
            try:
                with urlopen(API_HEALTH_URL, timeout=1) as response:
                    health = json.loads(response.read())
                if health.get("service") == "sentinel-e2e-api":
                    return
                raise RuntimeError(
                    "Port 9000 is serving a different application; "
                    "refusing to run tests against it."
                )
            except URLError:
                time.sleep(0.25)
        raise RuntimeError("Timed out while starting the isolated Sentinel API.")

    @classmethod
    def stop_api_server(cls):
        process = getattr(cls, "api_process", None)
        if process is None or process.poll() is not None:
            return
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)

    def setUp(self):
        super().setUp()
        self.api = ApiClient()
        self.api_token = None
        self.user_id = None
        self.team_id = None
        self.email = f"selenium-{uuid.uuid4().hex}@example.test"
        self.password = "SeleniumE2E-2026!"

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
        self.addCleanup(self.cleanup_test_account)

        login = self.api.request(
            "/auth/login",
            method="POST",
            payload={"email": self.email, "senha": self.password},
        )
        self.api_token = login["jwtToken"]
        session = self.api.request("/sessao", token=self.api_token)
        self.team_id = session["equipe"]["id"]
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

    def cleanup_test_account(self):
        if not self.user_id:
            return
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

    def find_task_card(self, title):
        return self.driver.find_element(
            By.XPATH,
            f"//article[contains(@class,'task-card')][.//h4[normalize-space()='{title}']]",
        )

    def test_task_can_be_created_read_updated_and_deleted_via_api(self):
        self.driver.get(f"{self.base_url}/features/login/login.html")
        self.driver.find_element(By.ID, "email").send_keys(self.email)
        self.driver.find_element(By.ID, "senha_login").send_keys(self.password)
        self.driver.find_element(By.ID, "login-btn").click()

        wait = WebDriverWait(self.driver, 15)
        wait.until(EC.url_contains("/features/tarefas/tarefas.html"))
        wait.until(
            lambda driver: driver.find_element(By.ID, "sb-nome").text.strip()
        )
        self.pause_for_demo()

        task_title = f"Tarefa Selenium {uuid.uuid4().hex[:8]}"
        edited_title = f"{task_title} editada"
        self.driver.find_element(By.ID, "create-task-btn").click()
        wait.until(
            EC.visibility_of_element_located((By.ID, "modal-create-task"))
        )
        self.pause_for_demo()
        self.driver.find_element(By.ID, "create-titulo").send_keys(task_title)
        # Native date inputs parse keyboard text using the browser locale.
        self.driver.execute_script(
            "arguments[0].value = arguments[1];"
            "arguments[0].dispatchEvent(new Event('input', { bubbles: true }));"
            "arguments[0].dispatchEvent(new Event('change', { bubbles: true }));",
            self.driver.find_element(By.ID, "create-data"),
            (date.today() + timedelta(days=2)).isoformat(),
        )
        self.driver.find_element(By.ID, "create-economia").send_keys("25.50")
        self.driver.find_element(By.ID, "create-descricao").send_keys(
            "Descrição inicial da tarefa."
        )
        Select(self.driver.find_element(By.ID, "create-responsavel")).select_by_value(
            str(self.user_id)
        )
        Select(self.driver.find_element(By.ID, "create-projeto")).select_by_value(
            self.project_id
        )
        self.driver.find_element(
            By.CSS_SELECTOR, "#modal-create-task button[type='submit']"
        ).click()

        wait.until(
            EC.invisibility_of_element_located((By.ID, "modal-create-task"))
        )
        self.assertTrue(self.find_task_card(task_title).is_displayed())
        self.pause_for_demo()

        self.find_task_card(task_title).find_element(
            By.CSS_SELECTOR, ".btn-edit"
        ).click()
        wait.until(EC.visibility_of_element_located((By.ID, "modal-edit-task")))
        self.pause_for_demo()
        title_input = self.driver.find_element(By.ID, "edit-titulo")
        title_input.clear()
        title_input.send_keys(edited_title)
        description_input = self.driver.find_element(By.ID, "edit-descricao")
        description_input.clear()
        description_input.send_keys("Descrição atualizada da tarefa.")
        economy_input = self.driver.find_element(By.ID, "edit-economia")
        economy_input.clear()
        economy_input.send_keys("75.50")
        self.driver.find_element(
            By.CSS_SELECTOR, "#modal-edit-task button[type='submit']"
        ).click()

        wait.until(EC.invisibility_of_element_located((By.ID, "modal-edit-task")))
        self.assertTrue(self.find_task_card(edited_title).is_displayed())
        self.pause_for_demo()

        self.driver.refresh()
        wait.until(
            lambda _driver: self.find_task_card(edited_title).is_displayed()
        )
        self.pause_for_demo()
        self.find_task_card(edited_title).find_element(
            By.CSS_SELECTOR, ".btn-details"
        ).click()
        wait.until(
            EC.visibility_of_element_located((By.ID, "modal-details-task"))
        )
        self.assertEqual(
            self.driver.find_element(By.ID, "details-descricao").text,
            "Descrição atualizada da tarefa.",
        )
        self.assertIn(
            "75,50",
            self.driver.find_element(By.ID, "details-economia").text,
        )
        self.pause_for_demo()
        self.driver.execute_script("window.closeDetailsModal()")

        delete_button = self.find_task_card(edited_title).find_element(
            By.CSS_SELECTOR, ".btn-delete"
        )
        self.driver.execute_script(
            "arguments[0].scrollIntoView({ block: 'center', behavior: 'instant' });",
            delete_button,
        )
        wait.until(
            lambda driver: driver.execute_script(
                "const button = arguments[0];"
                "const rect = button.getBoundingClientRect();"
                "const hit = document.elementFromPoint("
                "rect.left + rect.width / 2, rect.top + rect.height / 2);"
                "return rect.top >= 0 && rect.bottom <= window.innerHeight && "
                "(hit === button || button.contains(hit));",
                delete_button,
            )
        )
        delete_button.click()
        wait.until(
            EC.visibility_of_element_located((By.ID, "modal-delete-task"))
        )
        self.pause_for_demo()
        self.driver.find_element(By.ID, "confirm-delete-btn").click()
        wait.until(
            EC.invisibility_of_element_located((By.ID, "modal-delete-task"))
        )
        wait.until(
            lambda driver: not driver.find_elements(
                By.CSS_SELECTOR, ".task-card .task-title"
            )
        )
        self.pause_for_demo()

        self.driver.refresh()
        wait.until(
            lambda driver: driver.find_element(By.ID, "kpi-tarefas").text == "0"
            and not driver.find_elements(By.CSS_SELECTOR, ".task-card .task-title")
        )
