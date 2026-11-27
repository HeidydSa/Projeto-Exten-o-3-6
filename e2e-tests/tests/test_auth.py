import unittest
import uuid

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait

from api_client import ApiClient
from support import SentinelWebTestCase


class AuthTests(SentinelWebTestCase, unittest.TestCase):
    def test_login_rejects_invalid_email(self):
        self.driver.get(f"{self.base_url}/features/login/login.html")
        self.driver.find_element(By.ID, "email").send_keys("email-invalido")
        self.pause_between_fields()
        self.driver.find_element(By.ID, "senha_login").send_keys("senha-teste")
        self.pause_between_fields()
        self.driver.find_element(By.ID, "login-btn").click()

        email_error = WebDriverWait(self.driver, 5).until(
            lambda driver: driver.find_element(By.ID, "email-error").text.strip()
        )
        self.pause_for_demo()
        self.assertTrue(email_error)
        self.assertEqual(
            self.driver.current_url,
            f"{self.base_url}/features/login/login.html",
        )

    def test_login_password_visibility_can_be_toggled(self):
        self.driver.get(f"{self.base_url}/features/login/login.html")
        password = self.driver.find_element(By.ID, "senha_login")
        toggle = self.driver.find_element(
            By.CSS_SELECTOR, "button.toggle-pw[aria-label='Mostrar senha']"
        )

        toggle.click()
        self.pause_for_demo()
        self.assertEqual(password.get_attribute("type"), "text")
        self.assertEqual(toggle.get_attribute("aria-pressed"), "true")

        toggle.click()
        self.pause_for_demo()
        self.assertEqual(password.get_attribute("type"), "password")
        self.assertEqual(toggle.get_attribute("aria-pressed"), "false")

    def test_login_opens_public_registration_form(self):
        self.driver.get(f"{self.base_url}/features/login/login.html")
        self.driver.find_element(
            By.XPATH, "//button[normalize-space()='Cadastrar']"
        ).click()
        self.pause_for_demo()

        self.assertEqual(
            self.driver.find_element(By.ID, "cad-title").text, "Criar conta"
        )
        for field_id in ("nome", "sobrenome", "email", "senha"):
            self.assertTrue(self.driver.find_element(By.ID, field_id).is_displayed())

        roles = Select(self.driver.find_element(By.ID, "funcao-select"))
        WebDriverWait(self.driver, 5).until(lambda _driver: len(roles.options) > 1)
        self.pause_for_demo()
        self.assertIn("Desenvolvedor", [option.text for option in roles.options])

    def test_registration_creates_account_and_logs_in(self):
        email = f"selenium-signup-{uuid.uuid4().hex}@example.test"
        password = "SeleniumSignup-2026!"
        self.driver.get(f"{self.base_url}/features/login/login.html")
        self.driver.find_element(
            By.XPATH, "//button[normalize-space()='Cadastrar']"
        ).click()

        wait = WebDriverWait(self.driver, 10)
        wait.until(EC.url_contains("/features/cadastro/cadastro.html"))
        roles = Select(self.driver.find_element(By.ID, "funcao-select"))
        wait.until(lambda _driver: len(roles.options) > 1)
        self.pause_for_demo()

        self.driver.find_element(By.ID, "nome").send_keys("Selenium")
        self.pause_between_fields()
        self.driver.find_element(By.ID, "sobrenome").send_keys(
            f"Cadastro{uuid.uuid4().hex[:8]}"
        )
        self.pause_between_fields()
        self.driver.find_element(By.ID, "email").send_keys(email)
        self.pause_between_fields()
        self.driver.find_element(By.ID, "senha").send_keys(password)
        self.pause_between_fields()
        roles.select_by_visible_text("Desenvolvedor")
        self.pause_between_fields()
        self.click_in_viewport(
            self.driver.find_element(By.ID, "cadastroButton")
        )

        wait.until(EC.url_contains("/features/tarefas/tarefas.html"))
        self.pause_for_demo()

        api = ApiClient()
        login = api.request(
            "/auth/login",
            method="POST",
            payload={"email": email, "senha": password},
        )
        session = api.request("/sessao", token=login["jwtToken"])
        self.assertEqual(session["email"], email)
        self.assertTrue(session["id"])
