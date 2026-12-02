import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from host_preflight import collect,UNITS
class HostPreflightTests(unittest.TestCase):
    def test_missing_services_are_not_accepted(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            result=collect(root,run=lambda a,c:(1,''),monitor=lambda:{},clock=lambda:1800000000000)
            self.assertFalse(result['preflight_pass'])
            self.assertFalse(result['persistent_host_acceptance'])
            self.assertFalse(result['independent_security_acceptance'])
            self.assertEqual(set(result['units']),set(UNITS))
    def test_matching_units_healthy_paused_fixture_is_not_host_acceptance(self):
        with tempfile.TemporaryDirectory() as d:
            home=Path(d);root=home/'Trading-tool';root.mkdir()
            (root/'data').mkdir(mode=0o700);(root/'deploy').mkdir()
            py=root/'.venv/bin/python';py.parent.mkdir(parents=True);py.touch();py.chmod(0o700)
            for unit in UNITS:(root/'deploy'/unit).write_text('fixture')
            def run(args,cwd):
                if args[:2]==['git','rev-parse']:return 0,'a'*40
                if args[:2]==['git','status']:return 0,''
                return 0,'LoadState=loaded\nActiveState=active\nUnitFileState=enabled\nFragmentPath='+str(root/'deploy'/args[3])
            with patch('host_preflight.Path.home',return_value=home),patch('host_preflight.platform.system',return_value='Linux'),patch('host_preflight.shutil.disk_usage') as disk:
                disk.return_value.free=2**31
                result=collect(root,run=run,monitor=lambda:{'endpoint_reachable':True,'research_state':'healthy heartbeat','paper_state':'paused paper'},clock=lambda:1800000000000)
            self.assertTrue(result['preflight_pass'])
            self.assertFalse(result['persistent_host_acceptance'])
            self.assertFalse(result['independent_security_acceptance'])
if __name__=='__main__':unittest.main()
