# -*- coding: utf-8 -*-
import tempfile, unittest
from pathlib import Path
import config_manager

class ConfigManagerTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.old=config_manager.CONFIG_FILE
        config_manager.CONFIG_FILE=Path(self.temp.name)/"config.json"
    def tearDown(self):
        config_manager.CONFIG_FILE=self.old
        self.temp.cleanup()
    def test_first_run_defaults_are_persisted(self):
        settings=config_manager.load_settings()
        self.assertEqual(settings["city_name"],"دزفول")
        self.assertTrue(config_manager.CONFIG_FILE.exists())
    def test_invalid_interval_is_rejected(self):
        with self.assertRaises(ValueError):
            config_manager.save_settings({"scrape_interval_minutes":5})
if __name__=="__main__": unittest.main()
