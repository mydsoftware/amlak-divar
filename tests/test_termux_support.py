import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class TermuxSupportTests(unittest.TestCase):
    def test_menu_exposes_market_intelligence_and_buyer_matching(self):
        menu = (ROOT / "run_termux.sh").read_text(encoding="utf-8")
        for marker in ('9) python market_intelligence.py', '10)', '11) python termux_healthcheck.py'):
            self.assertIn(marker, menu)

    def test_installer_uses_configured_pypi_mirror_and_checks_runtime(self):
        installer = (ROOT / "install_termux.sh").read_text(encoding="utf-8")
        termux_requirements = (ROOT / "requirements-termux.txt").read_text(encoding="utf-8")

        self.assertIn("https://mirror-pypi.runflare.com/simple", installer)
        self.assertIn("pip install -r requirements-termux.txt", installer)

        # Pure-Python dependencies are installed through pip from the configured mirror.
        for module in ("jdatetime", "openpyxl"):
            self.assertIn(module, termux_requirements)

        # Native/scientific packages are installed from Termux repositories.
        native_install = next(
            (line for line in installer.splitlines() if "pkg install" in line and "python-numpy" in line),
            "",
        )
        for package in ("python-numpy", "python-pandas", "python-requests"):
            self.assertIn(package, native_install)

    def test_healthcheck_is_available_and_compilable(self):
        self.assertTrue((ROOT / "termux_healthcheck.py").is_file())
        source = (ROOT / "termux_healthcheck.py").read_text(encoding="utf-8")
        compile(source, "termux_healthcheck.py", "exec")


if __name__ == "__main__":
    unittest.main()
