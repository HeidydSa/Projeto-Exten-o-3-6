from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import threading
import time
import unittest

from selenium import webdriver
from selenium.webdriver.chrome.service import Service


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
WEB_ROOT = REPOSITORY_ROOT / "WEB" / "src"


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


class SentinelWebTestCase:
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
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
        self.driver = webdriver.Chrome(service=service, options=options)

    def pause_for_demo(self):
        if self.demo_delay:
            time.sleep(self.demo_delay)

    def tearDown(self):
        if hasattr(self, "driver"):
            self.driver.quit()
        super().tearDown()
