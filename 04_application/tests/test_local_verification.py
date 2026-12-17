"""Exercise the controller's verification client against a real local Uvicorn server."""
from contextlib import contextmanager
import socket
from threading import Thread
import time
import unittest

import uvicorn
from app.config import Settings
from app.main import create_app
from verify_local import verify_http

TOKEN='local-integration-test-token-123456'


@contextmanager
def running_server():
    sock=socket.socket();sock.bind(('127.0.0.1',0))
    port=sock.getsockname()[1]
    server=uvicorn.Server(uvicorn.Config(create_app(Settings(environment='test',api_token=TOKEN)),
                                       log_level='critical',access_log=False,proxy_headers=False))
    thread=Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True)
    thread.start()
    try:
        deadline=time.monotonic()+5
        while not server.started:
            if not thread.is_alive() or time.monotonic()>deadline:
                raise RuntimeError('Test server did not start')
            time.sleep(.02)
        yield 'http://127.0.0.1:'+str(port)
    finally:
        server.should_exit=True
        thread.join(timeout=5)
        sock.close()


class LocalVerificationTests(unittest.TestCase):
    def test_local_docker_http_checks_work_over_real_tcp(self):
        with running_server() as base:
            checks=verify_http(base,TOKEN)
        self.assertIn('unauthorized write rejected',checks)
        self.assertIn('create/get/update/delete task',checks)
        self.assertIn('Prometheus task metrics',checks)

    def test_verification_failure_does_not_print_credentials(self):
        wrong_token='incorrect-local-test-token-123456'
        with running_server() as base,self.assertRaises(RuntimeError) as caught:
            verify_http(base,wrong_token)
        self.assertNotIn(wrong_token,str(caught.exception))
        self.assertNotIn(TOKEN,str(caught.exception))


if __name__=='__main__': unittest.main()
