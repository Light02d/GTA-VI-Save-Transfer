import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'engine'))
import app

DEVICE = '0123456789AB'


def stamp(t):
    return time.strftime('%Y%m%d-%H%M%S', time.localtime(t))


class RetentionRuleTests(unittest.TestCase):
    def setUp(self):
        self.now = time.mktime(time.strptime('20261129-120000', '%Y%m%d-%H%M%S'))

    def test_keeps_backups_younger_than_window(self):
        names = [stamp(self.now - 23 * 3600), stamp(self.now - 3600)]
        self.assertEqual(app.expired_sessions(names, self.now, 24), [])

    def test_removes_backups_older_than_window_but_never_the_newest(self):
        old, older, newest = stamp(self.now - 25 * 3600), stamp(self.now - 48 * 3600), stamp(self.now - 24.5 * 3600)
        self.assertEqual(app.expired_sessions([old, older, newest], self.now, 24), [older, old])
        self.assertEqual(app.expired_sessions([older], self.now, 24), [])

    def test_protected_and_foreign_names_survive(self):
        a, b, c = (stamp(self.now - h * 3600) for h in (72, 48, 1))
        self.assertEqual(app.expired_sessions([a, b, c, 'notes', '2026-bad'], self.now, 24, protected={a}), [b])

    def test_zero_hours_disables_cleanup(self):
        self.assertEqual(app.expired_sessions([stamp(self.now - 999 * 3600), stamp(self.now)], self.now, 0), [])

    def test_expiry_is_creation_plus_window(self):
        name = '20261129-100000'
        self.assertEqual(app.backup_expiry(name, 24) - app.session_time(name), 24 * 3600)
        self.assertIsNone(app.backup_expiry(name, 0))
        self.assertIsNone(app.backup_expiry('bogus', 24))


class PruneTests(unittest.TestCase):
    def test_prune_deletes_only_expired_unprotected_sessions(self):
        now = time.time()
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            portable = root / 'portable'
            sessions = portable / DEVICE / 'sessions'
            names = {h: stamp(now - h * 3600) for h in (50, 30, 26, 2)}
            for n in names.values():
                (sessions / n / 'orig').mkdir(parents=True)
                (sessions / n / 'orig' / 'sdimg_sce_sdmemory').write_bytes(b'x')
            state = {'session': str(sessions / names[50]), 'localEdit': False, 'resumeDownload': None}
            with patch.object(app, 'DATA', root), patch.object(app, 'saves_console_root', return_value=portable), \
                    patch.object(app, 'BACKUP_HOURS', 24.0), patch.dict(app.STATE, state), \
                    patch.dict(app.JOB, {'status': 'idle'}):
                removed = app.prune_backups(now)
            left = sorted(p.name for p in sessions.iterdir())
            self.assertEqual(sorted(removed), sorted(DEVICE + '/' + names[h] for h in (30, 26)))
            self.assertEqual(left, sorted([names[50], names[2]]))   # open session and newest stay

    def test_prune_waits_while_a_job_runs(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            old = root / 'consoles' / DEVICE / 'sessions'
            for h in (90, 80):
                (old / stamp(time.time() - h * 3600)).mkdir(parents=True)
            with patch.object(app, 'DATA', root), patch.object(app, 'saves_console_root', return_value=root / 'consoles'), \
                    patch.object(app, 'BACKUP_HOURS', 24.0), patch.dict(app.JOB, {'status': 'running'}):
                self.assertEqual(app.prune_backups(), [])
            self.assertEqual(len(list(old.iterdir())), 2)


if __name__ == '__main__':
    unittest.main()
