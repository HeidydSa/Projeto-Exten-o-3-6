from datetime import date, timedelta
import unittest
import uuid

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait

from support import SentinelWebTestCase, get_task_fixture


class TaskCrudTests(SentinelWebTestCase, unittest.TestCase):
    def setUp(self):
        super().setUp()
        fixture = get_task_fixture()
        self.api = fixture.api
        self.api_token = fixture.api_token
        self.user_id = fixture.user_id
        self.team_id = fixture.team_id
        self.email = fixture.email
        self.password = fixture.password
        self.project_id = fixture.project_id

    def find_task_card(self, title):
        return self.driver.find_element(
            By.XPATH,
            f"//article[contains(@class,'task-card')][.//h4[normalize-space()='{title}']]",
        )

    def test_task_can_be_created_read_updated_and_deleted_via_api(self):
        self.driver.get(f"{self.base_url}/features/login/login.html")
        self.driver.find_element(By.ID, "email").send_keys(self.email)
        self.pause_between_fields()
        self.driver.find_element(By.ID, "senha_login").send_keys(self.password)
        self.pause_between_fields()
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
        self.pause_between_fields()
        # Native date inputs parse keyboard text using the browser locale.
        self.driver.execute_script(
            "arguments[0].value = arguments[1];"
            "arguments[0].dispatchEvent(new Event('input', { bubbles: true }));"
            "arguments[0].dispatchEvent(new Event('change', { bubbles: true }));",
            self.driver.find_element(By.ID, "create-data"),
            (date.today() + timedelta(days=2)).isoformat(),
        )
        self.pause_between_fields()
        self.driver.find_element(By.ID, "create-economia").send_keys("25.50")
        self.pause_between_fields()
        self.driver.find_element(By.ID, "create-descricao").send_keys(
            "Descrição inicial da tarefa."
        )
        self.pause_between_fields()
        Select(self.driver.find_element(By.ID, "create-responsavel")).select_by_value(
            str(self.user_id)
        )
        self.pause_between_fields()
        Select(self.driver.find_element(By.ID, "create-projeto")).select_by_value(
            self.project_id
        )
        self.pause_between_fields()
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
        self.pause_between_fields()
        description_input = self.driver.find_element(By.ID, "edit-descricao")
        description_input.clear()
        description_input.send_keys("Descrição atualizada da tarefa.")
        self.pause_between_fields()
        economy_input = self.driver.find_element(By.ID, "edit-economia")
        economy_input.clear()
        economy_input.send_keys("75.50")
        self.pause_between_fields()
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
