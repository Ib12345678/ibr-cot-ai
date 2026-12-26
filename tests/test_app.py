import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import app


class ProviderResponse:
    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def read(self):
        content = json.dumps(
            {"scenes": [{"title": "مقدمة", "text": "النص الأول"}]}
        )
        return json.dumps(
            {"choices": [{"message": {"content": content}}]}
        ).encode()


class AppTest(unittest.TestCase):
    def setUp(self):
        self.environment = patch.dict(
            os.environ,
            {
                "OPENAI_API_KEY": "",
                "APP_API_TOKEN": "",
                "ALLOWED_ORIGINS": "https://ib12345678.github.io",
            },
            clear=True,
        )
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.client = app.app.test_client()

    def test_health(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["status"], "ok")

    def test_ai_requires_server_configuration_and_token(self):
        response = self.client.post("/api/scenes", json={"transcript": "نص"})
        self.assertEqual(response.status_code, 503)

        os.environ["OPENAI_API_KEY"] = "test-key"
        response = self.client.post("/api/scenes", json={"transcript": "نص"})
        self.assertEqual(response.status_code, 401)

    def test_ai_returns_provider_scenes_and_cors_header(self):
        os.environ["OPENAI_API_KEY"] = "test-key"
        os.environ["APP_API_TOKEN"] = "test-token"
        with patch("urllib.request.urlopen", return_value=ProviderResponse()):
            response = self.client.post(
                "/api/scenes",
                json={"transcript": "نص"},
                headers={
                    "Authorization": "Bearer test-token",
                    "Origin": "https://ib12345678.github.io",
                },
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["scenes"][0]["text"], "النص الأول")
        self.assertEqual(
            response.headers["Access-Control-Allow-Origin"],
            "https://ib12345678.github.io",
        )

    def test_ai_rejects_empty_transcript(self):
        os.environ["OPENAI_API_KEY"] = "test-key"
        os.environ["APP_API_TOKEN"] = "test-token"
        response = self.client.post(
            "/api/scenes",
            json={"transcript": " "},
            headers={"Authorization": "Bearer test-token"},
        )
        self.assertEqual(response.status_code, 400)

    def test_upload_requires_token_and_saves_video(self):
        response = self.client.post(
            "/upload",
            data={"video": (io.BytesIO(b"video"), "test.mp4", "video/mp4")},
        )
        self.assertEqual(response.status_code, 503)

        os.environ["APP_API_TOKEN"] = "test-token"
        with tempfile.TemporaryDirectory() as upload_dir:
            with patch.object(app, "UPLOAD_DIR", Path(upload_dir)):
                response = self.client.post(
                    "/upload",
                    data={"video": (io.BytesIO(b"video"), "../test.mp4", "video/mp4")},
                    headers={"Authorization": "Bearer test-token"},
                )
                self.assertEqual(response.status_code, 200)
                self.assertTrue((Path(upload_dir) / response.json["filename"]).is_file())


if __name__ == "__main__":
    unittest.main()
