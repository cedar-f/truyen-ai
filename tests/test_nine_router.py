"""Protect saved 9Router credentials and model selection."""
import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from truyen_ai.providers.nine_router import KEY_ENV, NineRouterLogin, RouterConfig
from truyen_ai.store import StoryError


class NineRouterTests(unittest.TestCase):
    def test_configuration_retains_key_only_for_the_same_api_url(self):
        config = RouterConfig().update({
            "url": "http://127.0.0.1:20128/v1/responses", "key": "fixture-secret", "enabled": True,
        })
        self.assertEqual(config.public(), {
            "url": "http://127.0.0.1:20128/v1", "hasKey": True, "enabled": True,
        })
        with patch("truyen_ai.providers.nine_router.write_windows_credential") as write:
            config.save("fixture")
        with patch("truyen_ai.providers.nine_router.read_windows_credential", return_value=write.call_args.args[1]):
            self.assertEqual(RouterConfig.load("fixture"), config)
        self.assertEqual(config.update({"url": config.url + "/", "enabled": False}).key, config.key)
        with self.assertRaises(StoryError):
            config.update({"url": "https://another.example/v1", "enabled": True})

    def test_openai_models_use_the_configured_url_and_bearer_key(self):
        calls = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                calls.append((self.path, self.headers.get("Authorization")))
                if self.path == "/redirect/models":
                    self.send_response(302)
                    self.send_header("Location", "/custom/v1/models")
                    self.end_headers()
                    return
                response = json.dumps({"data": [{"id": "cx/gpt-test"}, {"id": "other/model"}]}).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(response)))
                self.end_headers()
                self.wfile.write(response)

            def log_message(self, *_):
                pass

        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server, tempfile.TemporaryDirectory() as folder:
            thread = threading.Thread(target=server.serve_forever)
            thread.start()
            try:
                host = f"http://127.0.0.1:{server.server_port}"
                config = RouterConfig(host + "/custom/v1", "fixture-secret", True)
                router = NineRouterLogin("unused", Path(folder), config)
                self.assertEqual(router.account()["state"], "connected")
                self.assertEqual(router.options("gpt-test", ""), {"model": "cx/gpt-test"})
                self.assertEqual(router.options("other/model", ""), {"model": "other/model"})
                with self.assertRaises(StoryError):
                    router.options("missing-model", "")
                args, env = router._launch_config()
                self.assertEqual(env[KEY_ENV], config.key)
                self.assertTrue(all(config.key not in arg for arg in args))
                redirected = NineRouterLogin("unused", Path(folder), RouterConfig(host + "/redirect", config.key, True))
                self.assertEqual(redirected.status()["state"], "unavailable")
                self.assertEqual(calls, [
                    ("/custom/v1/models", "Bearer fixture-secret"), ("/redirect/models", "Bearer fixture-secret"),
                ])
            finally:
                server.shutdown()
                thread.join()
