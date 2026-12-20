"""API tests for the MP-4 Cloud Backend."""

from __future__ import annotations

from io import BytesIO

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase
from PIL import Image


class GetResolutionTests(SimpleTestCase):
    def _image_file(self, *, name: str = "sample.png", width: int = 32, height: int = 16, mode: str = "RGB"):
        buffer = BytesIO()
        Image.new(mode, (width, height)).save(buffer, format="PNG")
        return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")

    def test_returns_resolution_metadata(self) -> None:
        response = self.client.post("/get/resolution", {"image": self._image_file(width=64, height=48)})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "width": 64,
                "height": 48,
                "resolution": "64x48",
                "format": "PNG",
                "mode": "RGB",
            },
        )

    def test_accepts_trailing_slash_without_redirect(self) -> None:
        response = self.client.post("/get/resolution/", {"image": self._image_file()})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["resolution"], "32x16")

    def test_missing_image_field_returns_400_json(self) -> None:
        response = self.client.post("/get/resolution", {})

        self.assertEqual(response.status_code, 400)
        self.assertIn("detail", response.json())

    def test_invalid_image_returns_400_json(self) -> None:
        bad_file = SimpleUploadedFile("notes.txt", b"not an image", content_type="text/plain")
        response = self.client.post("/get/resolution", {"image": bad_file})

        self.assertEqual(response.status_code, 400)
        self.assertIn("detail", response.json())

    def test_get_method_returns_405_json(self) -> None:
        response = self.client.get("/get/resolution")

        self.assertEqual(response.status_code, 405)
        self.assertEqual(response["Allow"], "POST")
        self.assertIn("detail", response.json())

    def test_upload_limits_are_20mb(self) -> None:
        self.assertEqual(settings.DATA_UPLOAD_MAX_MEMORY_SIZE, 20 * 1024 * 1024)
        self.assertEqual(settings.FILE_UPLOAD_MAX_MEMORY_SIZE, 20 * 1024 * 1024)


class ConvertGrayscaleTests(SimpleTestCase):
    def _image_file(self, *, name: str = "sample.png", width: int = 80, height: int = 40, mode: str = "RGB"):
        buffer = BytesIO()
        Image.new(mode, (width, height), (200, 80, 40)).save(buffer, format="PNG")
        return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")

    def test_returns_grayscale_png_with_resolution_header(self) -> None:
        response = self.client.post("/convert/grayscale", {"image": self._image_file(width=80, height=40)})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/png")
        self.assertEqual(response["X-Image-Resolution"], "80x40")
        with Image.open(BytesIO(response.content)) as converted:
            self.assertEqual(converted.format, "PNG")
            self.assertEqual(converted.mode, "L")
            self.assertEqual(converted.size, (80, 40))

    def test_accepts_trailing_slash_without_redirect(self) -> None:
        response = self.client.post("/convert/grayscale/", {"image": self._image_file(width=32, height=16)})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["X-Image-Resolution"], "32x16")
        self.assertEqual(response["Content-Type"], "image/png")

    def test_missing_image_field_returns_400_json(self) -> None:
        response = self.client.post("/convert/grayscale", {})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response["Content-Type"], "application/json")
        self.assertIn("detail", response.json())

    def test_invalid_image_returns_400_json(self) -> None:
        bad_file = SimpleUploadedFile("notes.txt", b"not an image", content_type="text/plain")
        response = self.client.post("/convert/grayscale", {"image": bad_file})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response["Content-Type"], "application/json")
        self.assertIn("detail", response.json())

    def test_get_method_returns_405_json(self) -> None:
        response = self.client.get("/convert/grayscale")

        self.assertEqual(response.status_code, 405)
        self.assertEqual(response["Allow"], "POST")
        self.assertIn("detail", response.json())
