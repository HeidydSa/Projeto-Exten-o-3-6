import unittest

from selenium.webdriver.common.by import By

from support import SentinelWebTestCase


class HomeTests(SentinelWebTestCase, unittest.TestCase):
    def test_homepage_opens_login(self):
        self.driver.get(f"{self.base_url}/index.html")
        self.assertEqual(self.driver.title, "Sentinel")
        self.assertTrue(self.driver.find_element(By.ID, "hero-title").is_displayed())

        self.driver.find_element(
            By.CSS_SELECTOR, ".hero-actions a.btn-primary"
        ).click()

        self.assertEqual(
            self.driver.find_element(By.ID, "login-title").text,
            "Acesse sua conta",
        )
