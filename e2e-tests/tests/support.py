import atexit
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import threading
import time
import unittest
from urllib.error import URLError
from urllib.request import urlopen

from api_client import TaskFixture, log_event
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
WEB_ROOT = REPOSITORY_ROOT / "WEB" / "src"
API_ROOT = REPOSITORY_ROOT / "api"
API_HEALTH_URL = "http://127.0.0.1:9000/__e2e/health"


def load_environment_file(path: Path) -> None:
    if not path.exists():
        return
    lines = path.read_text(encoding="utf-8").splitlines()
    for line_number, line in enumerate(lines, 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, separator, value = line.partition("=")
        if not separator or not key.strip():
            raise ValueError(f"Invalid environment setting in {path}:{line_number}")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        os.environ.setdefault(key.strip(), value)


load_environment_file(Path(__file__).resolve().parents[1] / ".env")

_shared_driver = None
_api_process = None
_task_fixture = None


def start_test_api():
    global _api_process, _task_fixture
    if _api_process is not None:
        return

    started = time.monotonic()
    log_event("Iniciando a API E2E isolada com Node.js e PGlite.")
    _api_process = subprocess.Popen(
        ["node", "scripts/e2e-test-server.js"],
        cwd=API_ROOT,
        env={**os.environ, "PORT": "9000"},
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    atexit.register(stop_test_api)
    try:
        deadline = time.monotonic() + 30
        next_progress_log = time.monotonic() + 2
        log_event("Aguardando a API carregar o schema e ficar pronta.")
        while time.monotonic() < deadline:
            return_code = _api_process.poll()
            if return_code is not None:
                output = _api_process.communicate()[0]
                _api_process = None
                raise RuntimeError(
                    "The isolated Sentinel API failed to start. "
                    "Run `npm ci` in api/ and ensure port 9000 is available.\n"
                    + output
                )
            try:
                with urlopen(API_HEALTH_URL, timeout=1) as response:
                    health = json.loads(response.read())
                if health.get("service") == "sentinel-e2e-api":
                    log_event(
                        "API pronta em "
                        f"{time.monotonic() - started:.2f}s; preparando dados de teste."
                    )
                    _task_fixture = TaskFixture()
                    _task_fixture.create()
                    atexit.register(cleanup_task_fixture)
                    return
                raise RuntimeError(
                    "Port 9000 is serving a different application; "
                    "refusing to run tests against it."
                )
            except URLError:
                time.sleep(0.25)
                if time.monotonic() >= next_progress_log:
                    log_event(
                        "API ainda inicializando "
                        f"({time.monotonic() - started:.1f}s decorridos)."
                    )
                    next_progress_log = time.monotonic() + 2
        raise RuntimeError("Timed out while starting the isolated Sentinel API.")
    except Exception:
        stop_test_api()
        raise


def cleanup_task_fixture():
    if _task_fixture is not None:
        _task_fixture.cleanup()
        log_event("Limpeza dos dados temporários concluída.")


def get_task_fixture():
    if _task_fixture is None:
        raise RuntimeError("The task fixture has not been initialized.")
    return _task_fixture


def stop_test_api():
    process = _api_process
    if process is None or process.poll() is not None:
        return
    log_event("Encerrando a API E2E.")
    process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)
    log_event("API E2E encerrada.")


def get_shared_driver():
    global _shared_driver
    if _shared_driver is None:
        options = webdriver.ChromeOptions()
        options.add_argument("--window-size=1280,900")
        if os.environ.get("SELENIUM_HEADLESS", "").lower() in (
            "1",
            "true",
            "yes",
        ):
            options.add_argument("--headless=new")
        driver_path = os.environ.get("CHROMEDRIVER_PATH")
        service = Service(executable_path=driver_path) if driver_path else Service()
        _shared_driver = webdriver.Chrome(service=service, options=options)
        atexit.register(close_shared_driver)
    return _shared_driver


def close_shared_driver():
    global _shared_driver
    if _shared_driver is not None:
        _shared_driver.quit()
        _shared_driver = None


class SentinelWebTestCase:
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        start_test_api()
        handler = partial(SimpleHTTPRequestHandler, directory=str(WEB_ROOT))
        cls.web_server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        cls.web_server_thread = threading.Thread(
            target=cls.web_server.serve_forever, daemon=True
        )
        cls.web_server_thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.web_server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.web_server.shutdown()
        cls.web_server.server_close()
        cls.web_server_thread.join()
        super().tearDownClass()

    def setUp(self):
        super().setUp()
        try:
            self.demo_delay = float(os.environ.get("SELENIUM_STEP_DELAY", "0"))
        except ValueError as error:
            raise ValueError(
                "SELENIUM_STEP_DELAY must be a non-negative number of seconds."
            ) from error
        if self.demo_delay < 0:
            raise ValueError(
                "SELENIUM_STEP_DELAY must be a non-negative number of seconds."
            )
        try:
            self.field_delay = float(os.environ.get("SELENIUM_FIELD_DELAY", "0"))
        except ValueError as error:
            raise ValueError(
                "SELENIUM_FIELD_DELAY must be a non-negative number of seconds."
            ) from error
        if self.field_delay < 0:
            raise ValueError(
                "SELENIUM_FIELD_DELAY must be a non-negative number of seconds."
            )

        self.driver = get_shared_driver()

    def pause_for_demo(self):
        if self.demo_delay:
            time.sleep(self.demo_delay)

    def pause_between_fields(self):
        if self.field_delay:
            time.sleep(self.field_delay)

    def click_in_viewport(self, element):
        self.driver.execute_script(
            "arguments[0].scrollIntoView({ block: 'center', behavior: 'instant' });",
            element,
        )
        WebDriverWait(self.driver, 10).until(
            lambda driver: driver.execute_script(
                "const button = arguments[0];"
                "const rect = button.getBoundingClientRect();"
                "const hit = document.elementFromPoint("
                "rect.left + rect.width / 2, rect.top + rect.height / 2);"
                "return rect.top >= 0 && rect.bottom <= window.innerHeight && "
                "(hit === button || button.contains(hit));",
                element,
            )
        )
        element.click()

    def tearDown(self):
        super().tearDown()
