"""Regression checks for browser installer sequencing; no real apt operations."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts' / 'install-browser.sh'
WORKFLOW = ROOT / '.github' / 'workflows' / 'release-live-acceptance.yml'

class BrowserInstallerTests(unittest.TestCase):
    def run_installer(self, source, dep_exit, download_failures):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            log = root / 'calls'
            fake = {
                'python': '''#!/bin/bash
set -eu
echo "$*" >> "$CALL_LOG"
case "$*" in
  "-m playwright install-deps chromium") exit "$DEP_EXIT";;
  "-m playwright install chromium")
    count=$(grep -c '^-m playwright install chromium$' "$CALL_LOG")
    if (( count <= DOWNLOAD_FAILURES )); then exit 1; fi
    exit 0;;
  *) exit 97;;
esac
''',
                'timeout': '#!/bin/bash\nshift 2\nexec "$@"\n',
                'sleep': '#!/bin/bash\nexit 0\n',
            }
            for name, body in fake.items():
                p = root / name
                p.write_text(body)
                p.chmod(0o755)
            env = dict(os.environ, PATH=f'{root}:{os.environ["PATH"]}',
                       CALL_LOG=str(log), DEP_EXIT=str(dep_exit),
                       DOWNLOAD_FAILURES=str(download_failures))
            result = subprocess.run(['bash', '-c', source], env=env,
                                    capture_output=True, text=True, timeout=10)
            return result.returncode, log.read_text().splitlines()

    def test_shared_and_inline_installers(self):
        workflow = WORKFLOW.read_text()
        marker = '      - name: Install system dependencies once; retry pinned browser download only\n        run: |\n'
        inline = workflow.split(marker, 1)[1].split('\n      - name:', 1)[0]
        inline = '\n'.join(line[10:] for line in inline.splitlines())
        deps = '-m playwright install-deps chromium'
        download = '-m playwright install chromium'
        for source in (SCRIPT.read_text(), inline):
            for dep_exit, failures, ok, calls in (
                (100, 0, False, [deps]),
                (0, 0, True, [deps, download]),
                (0, 1, True, [deps, download, download]),
                (0, 2, False, [deps, download, download]),
            ):
                with self.subTest(dep_exit=dep_exit, failures=failures, source=source[:70]):
                    code, actual = self.run_installer(source, dep_exit, failures)
                    self.assertEqual(code == 0, ok)
                    self.assertEqual(actual, calls)

if __name__ == '__main__':
    unittest.main()
