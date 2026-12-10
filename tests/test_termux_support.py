import re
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


    def test_termux_user_facing_cli_text_is_finglish(self):
        ui_files = (
            "run_termux.sh",
            "install_termux.sh",
            "termux_healthcheck.py",
            "scrape_dezful.py",
            "campaign_manager.py",
            "campaign_engine.py",
            "automation_manager.py",
            "automation_engine.py",
            "market_report.py",
            "market_intelligence.py",
            "campaign_reports.py",
            "mobile_dashboard.py",
        )
        visible_line = re.compile(
            r"(?<!window\\.)print\\(|input\\(|say\\(|read -r -p|echo |"
            r"ArgumentParser\(|help=|raise (?:ValueError|RuntimeError)"
        )
        persian = re.compile(r"[\u0600-\u06FF]")
        for filename in ui_files:
            source = (ROOT / filename).read_text(encoding="utf-8")
            for number, line in enumerate(source.splitlines(), start=1):
                if visible_line.search(line):
                    self.assertIsNone(
                        persian.search(line),
                        f"{filename}:{number} contains non-Finglish CLI text: {line}",
                    )

    def test_termux_menu_uses_finglish_labels(self):
        menu = (ROOT / "run_termux.sh").read_text(encoding="utf-8")
        for label in (
            "entekhab:",
            "estekhraj agahi haye Dezful",
            "khorooj",
        ):
            self.assertIn(label, menu)
        installer = (ROOT / "install_termux.sh").read_text(encoding="utf-8")
        self.assertIn("beroozrasani makhazan Termux", installer)


if __name__ == "__main__":
    unittest.main()
