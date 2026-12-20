"""Portable ownership-policy tests with disposable loopback listeners."""
import importlib.util
import json
from pathlib import Path
import socket
import threading
import unittest
from unittest.mock import Mock, patch
from urllib.request import Request

FILE=Path(__file__).resolve().parents[1]/'tools/offline-mode/model_endpoint.py'
spec=importlib.util.spec_from_file_location('owned_endpoint',FILE)
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class EndpointTests(unittest.TestCase):
    def setUp(self):
        self.supervisor=Mock(pid=100)
        self.supervisor.poll.return_value=None
        self.process_patch=patch.object(module,'process_rows',return_value=[(200,100,200)])
        self.processes=self.process_patch.start()
        self.addCleanup(self.process_patch.stop)

    def listener(self, response=b'{"models":[{"name":"fixture"}]}', status=200):
        sock=socket.socket()
        sock.bind(('127.0.0.1',0));sock.listen();sock.settimeout(.3)
        port=sock.getsockname()[1]
        received=[]
        def serve():
            try:
                conn,_=sock.accept()
                with conn:
                    conn.settimeout(2)
                    data=conn.recv(65536)
                    received.append(data)
                    if data:
                        conn.sendall(f'HTTP/1.1 {status} Test\r\nContent-Length: {len(response)}\r\nConnection: close\r\n\r\n'.encode()+response)
            except (TimeoutError,OSError):
                pass
            finally:sock.close()
        thread=threading.Thread(target=serve);thread.start()
        self.addCleanup(thread.join,3)
        return port,received,thread

    def records(self, port, established_owner=200):
        def rows(*,pid=None,port=None,state='LISTEN'):
            if state=='LISTEN':return [(200,f'127.0.0.1:{target}')]
            # Derive the real client's local port only for the synthetic OS table.
            client=self.connection.sock.getsockname()[1]
            return [(established_owner,f'127.0.0.1:{target}->127.0.0.1:{client}')]
        target=port
        return rows

    def connect_capture(self):
        original=module._OwnedConnection.connect
        def connect(connection):
            self.connection=connection
            return original(connection)
        return patch.object(module._OwnedConnection,'connect',connect)

    def test_owned_listener_and_accepted_socket_allow_request(self):
        port,received,thread=self.listener()
        endpoint=module.OwnedModelEndpoint(self.supervisor)
        with patch.object(module,'socket_rows',side_effect=self.records(port)),self.connect_capture():
            self.assertEqual(endpoint.models(),['fixture'])
        thread.join(3)
        self.assertEqual(endpoint.port,port)
        self.assertTrue(received[0].startswith(b'GET /api/tags '))

    def test_unrelated_listener_and_wildcard_receive_no_request(self):
        for owner,address in ((999,'127.0.0.1'),(200,'*'),(200,'[::1]')):
            with self.subTest(owner=owner,address=address):
                port,received,thread=self.listener()
                endpoint=module.OwnedModelEndpoint(self.supervisor,port)
                with patch.object(module,'socket_rows',return_value=[(owner,f'{address}:{port}')]):
                    with self.assertRaises(module.EndpointOwnershipError):endpoint.models()
                thread.join(3)
                self.assertEqual(received,[])

    def test_collision_before_child_start_is_not_readiness(self):
        self.processes.return_value=[]
        endpoint=module.OwnedModelEndpoint(self.supervisor,12345)
        with patch.object(module,'socket_rows',return_value=[(999,'127.0.0.1:12345')]):
            with self.assertRaises(module.EndpointOwnershipError) as caught:endpoint.models()
        self.assertNotIsInstance(caught.exception,module.ModelNotReady)

    def test_check_connect_race_sends_no_prompt(self):
        port,received,thread=self.listener()
        endpoint=module.OwnedModelEndpoint(self.supervisor,port)
        with patch.object(module,'socket_rows',side_effect=[[(200,f'127.0.0.1:{port}')],[(999,f'127.0.0.1:{port}')]]):
            with self.assertRaises(module.EndpointOwnershipError):
                endpoint.open(Request('http://127.0.0.1:11435/api/generate',data=b'PRIVATE-FIXTURE-PROMPT'))
        thread.join(3)
        self.assertEqual(received,[b''])

    def test_foreign_accepted_socket_sends_no_prompt(self):
        port,received,thread=self.listener()
        endpoint=module.OwnedModelEndpoint(self.supervisor,port)
        with patch.object(module,'socket_rows',side_effect=self.records(port,999)),self.connect_capture():
            with self.assertRaises(module.EndpointOwnershipError):
                endpoint.open(Request('http://127.0.0.1:11435/api/generate',data=b'PRIVATE-FIXTURE-PROMPT'))
        thread.join(3)
        self.assertEqual(received,[b''])

    def test_missing_accepted_socket_fails_without_sending(self):
        port,received,thread=self.listener()
        endpoint=module.OwnedModelEndpoint(self.supervisor,port)
        def rows(**kwargs):return [] if kwargs.get('state')=='ESTABLISHED' else [(200,f'127.0.0.1:{port}')]
        with patch.object(module,'socket_rows',side_effect=rows):
            with self.assertRaises(module.EndpointOwnershipError):endpoint.models()
        thread.join(3)
        self.assertEqual(received,[b''])

    def test_dead_or_replaced_model_never_connects(self):
        port,received,thread=self.listener()
        endpoint=module.OwnedModelEndpoint(self.supervisor,port)
        with patch.object(module,'socket_rows',return_value=[(200,f'127.0.0.1:{port}')]):
            endpoint.verify_listener()
            self.processes.return_value=[(201,100,201)]
            with self.assertRaises(module.EndpointOwnershipError):endpoint.models()
            self.supervisor.poll.return_value=1
            with self.assertRaises(module.EndpointOwnershipError):endpoint.models()
        thread.join(3)
        self.assertEqual(received,[])

    def test_ambiguous_listener_or_process_fails_closed(self):
        endpoint=module.OwnedModelEndpoint(self.supervisor)
        with patch.object(module,'socket_rows',return_value=[(200,'127.0.0.1:12345'),(200,'127.0.0.1:12346')]):
            with self.assertRaises(module.EndpointOwnershipError):endpoint.models()
        self.processes.return_value=[(200,100,200),(201,100,201)]
        with self.assertRaises(module.EndpointOwnershipError):endpoint.models()

    def test_unavailable_inspection_does_not_fallback(self):
        endpoint=module.OwnedModelEndpoint(self.supervisor,12345)
        with patch.object(module,'socket_rows',side_effect=module.EndpointOwnershipError('unavailable')):
            with patch.object(module._OwnedConnection,'connect') as connect:
                with self.assertRaises(module.EndpointOwnershipError):endpoint.models()
                connect.assert_not_called()

    def test_opener_rejects_other_destinations_and_methods(self):
        endpoint=module.OwnedModelEndpoint(self.supervisor)
        for request in (Request('https://example.invalid/api/generate',data=b'private'),
                        Request('http://127.0.0.1:11435/api/generate'),
                        Request('http://127.0.0.1:11435/api/pull',data=b'private')):
            with self.subTest(url=request.full_url),patch.object(endpoint,'request') as send:
                with self.assertRaises(module.EndpointOwnershipError):endpoint.open(request)
                send.assert_not_called()

    def test_redirect_is_rejected_without_following(self):
        port,received,thread=self.listener(status=302)
        endpoint=module.OwnedModelEndpoint(self.supervisor,port)
        with patch.object(module,'socket_rows',side_effect=self.records(port)),self.connect_capture():
            with self.assertRaises(module.EndpointOwnershipError):endpoint.models()
        thread.join(3)
        self.assertEqual(len(received),1)

    def test_socket_inspection_parser_rejects_errors_and_ambiguity(self):
        with patch.object(module.Path,'is_file',return_value=True):
            for result in (Mock(returncode=1,stdout='',stderr='denied'),
                           Mock(returncode=0,stdout='p200\nunknown\n',stderr=''),
                           Mock(returncode=2,stdout='',stderr='')):
                with patch.object(module.subprocess,'run',return_value=result):
                    with self.assertRaises(module.EndpointOwnershipError):module.socket_rows(port=1234)
            with patch.object(module.subprocess,'run',return_value=Mock(returncode=1,stdout='',stderr='')):
                self.assertEqual(module.socket_rows(port=1234),[])
            with patch.object(module.subprocess,'run',return_value=Mock(returncode=0,stdout='p200\nf4\nn127.0.0.1:1234\n',stderr='')):
                self.assertEqual(module.socket_rows(port=1234),[(200,'127.0.0.1:1234')])


class NativeProcessInspectionTests(unittest.TestCase):
    def test_native_child_count_and_process_group(self):
        def query(parent, buffer, size):
            self.assertEqual(parent, 100)
            buffer[0] = 200
            return 1  # libproc returns a PID count, not a byte count.
        lib = Mock()
        lib.proc_listchildpids.side_effect = query
        with patch.object(module.ctypes, 'CDLL', return_value=lib), \
                patch.object(module.os, 'getpgid', return_value=200):
            self.assertEqual(module.process_rows(100), [(200, 100, 200)])

    def test_native_failures_and_full_buffer_are_rejected(self):
        lib = Mock()
        for count in (-1, 64, 65):
            lib.proc_listchildpids.return_value = count
            with self.subTest(count=count), patch.object(module.ctypes, 'CDLL', return_value=lib):
                with self.assertRaises(module.EndpointOwnershipError): module.process_rows(100)
        with patch.object(module.ctypes, 'CDLL', side_effect=OSError('unavailable')):
            with self.assertRaises(module.EndpointOwnershipError): module.process_rows(100)
