import importlib.util
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

FILE = Path(__file__).resolve().parents[1]/'tools/offline-mode/lifecycle.py'
spec = importlib.util.spec_from_file_location('offline_lifecycle', FILE)
life = importlib.util.module_from_spec(spec)
spec.loader.exec_module(life)


class LifecycleTests(unittest.TestCase):
    def test_repeated_shutdown_signals_do_not_interrupt_cleanup(self):
        shutdown = life.ShutdownSignals()
        with self.assertRaises(KeyboardInterrupt):
            shutdown(signal.SIGTERM, None)
        shutdown(signal.SIGTERM, None)
        shutdown(signal.SIGHUP, None)
        shutdown = life.ShutdownSignals()
        shutdown.begin()  # EOF already requested cleanup.
        shutdown(signal.SIGTERM, None)

    def child(self, code):
        proc = life.spawn([sys.executable, '-u', '-c', code],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        def cleanup():
            life.stop_group(proc, .15)
            proc.stdin.close()
            proc.stdout.close()
        self.addCleanup(cleanup)
        return proc

    def test_silent_and_partial_startup_deadlines(self):
        for prefix in ("", "print('REA',end='',flush=True);"):
            with self.subTest(prefix=prefix):
                p=self.child(prefix+"import time; time.sleep(10)")
                started=time.monotonic()
                with self.assertRaises(TimeoutError): life.ready(p,.2)
                self.assertLess(time.monotonic()-started,1)

    def test_valid_readiness(self):
        p=self.child("import time; print('progress'); print('READY 1234 1235'); time.sleep(10)")
        self.assertEqual(life.ready(p,2),(1234,1235))

    def test_invalid_readiness(self):
        for value in ('1234 1234','0 1235','x y','1234'):
            with self.subTest(value=value):
                p=self.child("import time; print('READY "+value+"'); time.sleep(10)")
                with self.assertRaises(RuntimeError):life.ready(p,2)

    def test_startup_exit(self):
        with self.assertRaises(RuntimeError):life.ready(self.child("pass"),2)

    def test_health_failure_with_idle_control_pipe(self):
        class Server:
            alive=True
            def is_alive(self):return self.alive
        for target in ('model','server'):
            with self.subTest(target=target):
                p=self.child("import time; time.sleep(10)")
                server=Server()
                reader,writer=os.pipe()
                self.addCleanup(os.close,writer)
                with os.fdopen(reader,'rb') as control:
                    def fail():
                        if target=='model':p.terminate()
                        else:server.alive=False
                    timer=threading.Timer(.1,fail);timer.start()
                    with self.assertRaises(RuntimeError):life.monitor(p,server,control,.02)
                    timer.join()

    def test_control_eof_stops_monitor(self):
        p=self.child("import time; time.sleep(10)")
        reader,writer=os.pipe();os.close(writer)
        with os.fdopen(reader,'rb') as control:
            life.monitor(p,type('Server',(),{'is_alive':lambda _:True})(),control,.02)

    def test_term_resistant_child_is_killed(self):
        p=self.child("import signal,time; signal.signal(signal.SIGTERM,signal.SIG_IGN); print('READY 1234 1235'); time.sleep(10)")
        life.ready(p,2);life.stop_group(p,.15)
        self.assertEqual(p.returncode,-signal.SIGKILL)

    def test_descendant_cleanup_after_leader_exit(self):
        with tempfile.TemporaryDirectory() as folder:
            marker=Path(folder)/'alive'
            code="import time,pathlib; p=pathlib.Path("+repr(str(marker))+");\nwhile True: p.write_text(str(time.monotonic())); time.sleep(.02)"
            p=self.child("import subprocess,sys; subprocess.Popen([sys.executable,'-c',"+repr(code)+"],stdout=subprocess.DEVNULL)")
            p.wait(timeout=2)
            deadline=time.monotonic()+2
            while not marker.exists() and time.monotonic()<deadline:time.sleep(.02)
            self.assertTrue(marker.exists())
            life.stop_group(p,.15)
            old=marker.read_bytes();time.sleep(.15)
            self.assertEqual(marker.read_bytes(),old)

    def test_server_escalation_and_failure(self):
        class Server:should_exit=False;force_exit=False
        server=Server()
        class Worker:
            def join(self,timeout):pass
            def is_alive(self):return not server.force_exit
        life.stop_server(server,Worker(),.01)
        self.assertTrue(server.force_exit)
        class Stuck(Worker):
            def is_alive(self):return True
        with self.assertRaises(RuntimeError):life.stop_server(server,Stuck(),.01)

    def test_permission_failure_requires_no_live_group_members(self):
        proc=type('Child',(),{'pid':123})()
        with patch.object(life.os,'killpg',side_effect=PermissionError):
            for rows in ('123 S\n', '123 Z\n123 S\n'):
                with patch.object(life.subprocess,'check_output',return_value=rows):
                    with self.assertRaises(PermissionError):life.signal_group(proc,0)
            for rows in ('', '123 Z\n', '456 S\n'):
                with patch.object(life.subprocess,'check_output',return_value=rows):
                    self.assertFalse(life.signal_group(proc,0))
            with patch.object(life.subprocess,'check_output',side_effect=PermissionError):
                with self.assertRaises(PermissionError):life.signal_group(proc,0)

    def test_server_startup_deadline_and_failed_dependencies(self):
        server=type('Server',(),{'started':False})()
        thread=type('Thread',(),{'is_alive':lambda _:True})()
        model=type('Model',(),{'poll':lambda _:None})()
        started=time.monotonic()
        with self.assertRaises(TimeoutError):life.wait_server(server,thread,model,.05)
        self.assertLess(time.monotonic()-started,1)
        server.started=True
        life.wait_server(server,thread,model,.05)
        with patch.object(thread,'is_alive',return_value=False):
            with self.assertRaises(RuntimeError):life.wait_server(server,thread,model,.05)
        with patch.object(model,'poll',return_value=1):
            with self.assertRaises(RuntimeError):life.wait_server(server,thread,model,.05)

    def test_guardian_reaps_model_and_descendant_after_owner_kill(self):
        with tempfile.TemporaryDirectory() as folder:
            marker=Path(folder)/'alive'
            pidfile=Path(folder)/'guardian.pid'
            child_code=("import pathlib,time,signal; "
                        "signal.signal(signal.SIGTERM,signal.SIG_IGN); "
                        "p=pathlib.Path("+repr(str(marker))+"); "
                        "\nwhile True: p.write_text(str(time.monotonic())); time.sleep(.02)")
            model_code=("import subprocess,sys,time,signal; "
                        "signal.signal(signal.SIGTERM,signal.SIG_IGN); "
                        "subprocess.Popen([sys.executable,'-c',"+repr(child_code)+"]); "
                        "time.sleep(30)")
            owner_code=("import pathlib,sys,time; sys.path.insert(0,"+repr(str(FILE.parent))+"); "
                        "from lifecycle import spawn_guarded; "
                        "p=spawn_guarded([sys.executable,'-c',"+repr(model_code)+"]); "
                        "pathlib.Path("+repr(str(pidfile))+").write_text(str(p.pid)); "
                        "print('READY 1234 1235',flush=True); time.sleep(30)")
            owner=self.child(owner_code)
            life.ready(owner,3)
            guardian_pid=int(pidfile.read_text())
            deadline=time.monotonic()+3
            while not marker.exists() and time.monotonic()<deadline:time.sleep(.02)
            self.assertTrue(marker.exists())
            owner.kill();owner.wait(timeout=2)
            deadline=time.monotonic()+5
            while time.monotonic()<deadline:
                rows=subprocess.check_output(['/bin/ps','-axo','pid=,stat='],text=True)
                live=[r.split() for r in rows.splitlines() if r.split()[0]==str(guardian_pid)
                      and not r.split()[1].startswith('Z')]
                if not live:break
                time.sleep(.05)
            self.assertFalse(live, 'Guardian must exit after cleaning its child group')
            old=marker.read_bytes();time.sleep(.15)
            self.assertEqual(marker.read_bytes(),old)

    def test_guardian_propagates_child_failure_and_closes_lifeline(self):
        proc=life.spawn_guarded([sys.executable,'-c','raise SystemExit(7)'],
                                stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL)
        try:
            self.assertEqual(proc.wait(timeout=3),7)
        finally:
            with self.assertRaisesRegex(RuntimeError, "supervisor exited with status 7"):
                life.stop_group(proc,.2)
        self.assertIsNone(proc._lifeline)

    def test_guardian_normal_shutdown(self):
        proc=life.spawn_guarded([sys.executable,'-c','import time; time.sleep(30)'],
                                stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL)
        life.stop_group(proc,3)
        self.assertEqual(proc.returncode,0)

    def test_guardian_allows_configured_graceful_shutdown(self):
        with tempfile.TemporaryDirectory() as folder:
            marker=Path(folder)/'stopped'
            code=("import pathlib,signal,time; "
                  "\ndef stop(*_):\n time.sleep(.3); pathlib.Path("+repr(str(marker))+").write_text('clean'); raise SystemExit(0)"
                  "\nsignal.signal(signal.SIGTERM,stop); print('READY 1234 1235',flush=True); time.sleep(30)")
            proc=life.spawn_guarded([sys.executable,'-u','-c',code],cleanup_timeout=.7,
                                    stdin=subprocess.DEVNULL,stdout=subprocess.PIPE)
            try:
                life.ready(proc,3)
                life.stop_group(proc,2)
                self.assertEqual(marker.read_text(),'clean')
                self.assertEqual(proc.returncode,0)
            finally:
                life.stop_group(proc,2)
                proc.stdout.close()

    def test_guardian_rejects_unbounded_cleanup_budget(self):
        for timeout in (0,-1,float('inf'),float('nan'),61):
            with self.subTest(timeout=timeout), self.assertRaises(ValueError):
                life.spawn_guarded(['unused'],cleanup_timeout=timeout)

    def test_guardian_failure_after_grace_timeout_is_reported(self):
        reader, writer = os.pipe()
        try:
            proc = Mock(pid=123, _lifeline=writer)
            proc.wait.side_effect = [subprocess.TimeoutExpired('guardian', .01), 1]
            with patch.object(life, 'signal_group', return_value=False):
                with self.assertRaisesRegex(RuntimeError, 'supervisor exited with status 1'):
                    life.stop_group(proc, .01)
            self.assertIsNone(proc._lifeline)
            self.assertEqual(proc.wait.call_count, 2)
        finally:
            os.close(reader)
