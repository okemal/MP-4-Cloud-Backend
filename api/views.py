"""Image analysis and conversion endpoints for the MP-4 Cloud Backend."""

from __future__ import annotations

import json
import logging
from io import BytesIO
from typing import Any

from django.core.exceptions import RequestDataTooBig
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from PIL import Image, UnidentifiedImageError

logger = logging.getLogger("api")

_IMAGE_ERRORS = (UnidentifiedImageError, OSError, ValueError, SyntaxError, Image.DecompressionBombError)


def _client_ip(request: HttpRequest) -> str:
    forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "unknown")


def _log_event(event: str, request: HttpRequest, **fields: Any) -> None:
    payload = {"event": event, "client_ip": _client_ip(request), **fields}
    logger.info(json.dumps(payload, sort_keys=True))


def _error_response(
    request: HttpRequest,
    message: str,
    status: int,
    *,
    event: str,
    error: str,
    **fields: Any,
) -> JsonResponse:
    _log_event(event, request, status=status, error=error, detail=message, **fields)
    return JsonResponse({"detail": message}, status=status)


def _method_not_allowed() -> JsonResponse:
    response = JsonResponse({"detail": "Method not allowed. Use POST."}, status=405)
    response["Allow"] = "POST"
    return response


@csrf_exempt
def get_resolution(request: HttpRequest) -> JsonResponse:
    """Return width, height, format, and mode for an uploaded image."""
    if request.method != "POST":
        return _method_not_allowed()

    try:
        image_file = request.FILES.get("image")
    except RequestDataTooBig:
        return _error_response(
            request,
            "Image exceeds the 20 MB upload limit.",
            400,
            event="get_resolution_error",
            error="request_data_too_big",
        )

    if image_file is None:
        return _error_response(
            request,
            "Missing multipart form field 'image'.",
            400,
            event="get_resolution_error",
            error="missing_image",
        )

    filename = image_file.name or "unknown"
    byte_size = image_file.size

    try:
        with Image.open(image_file) as image:
            width, height = image.size
            image_format = image.format or "UNKNOWN"
            mode = image.mode
            image.verify()
    except _IMAGE_ERRORS:
        return _error_response(
            request,
            "Invalid or unsupported image file.",
            400,
            event="get_resolution_error",
            error="invalid_image",
            filename=filename,
            bytes=byte_size,
        )

    resolution = f"{width}x{height}"
    _log_event(
        "get_resolution",
        request,
        filename=filename,
        resolution=resolution,
        width=width,
        height=height,
        format=image_format,
        mode=mode,
        bytes=byte_size,
        status=200,
    )
    return JsonResponse(
        {
            "width": width,
            "height": height,
            "resolution": resolution,
            "format": image_format,
            "mode": mode,
        }
    )


@csrf_exempt
def convert_grayscale(request: HttpRequest) -> HttpResponse:
    """Convert an uploaded image to grayscale PNG and return the image bytes."""
    if request.method != "POST":
        return _method_not_allowed()

    try:
        image_file = request.FILES.get("image")
    except RequestDataTooBig:
        return _error_response(
            request,
            "Image exceeds the 20 MB upload limit.",
            400,
            event="convert_grayscale_error",
            error="request_data_too_big",
        )

    if image_file is None:
        return _error_response(
            request,
            "Missing multipart form field 'image'.",
            400,
            event="convert_grayscale_error",
            error="missing_image",
        )

    filename = image_file.name or "unknown"
    byte_size = image_file.size

    try:
        with Image.open(image_file) as image:
            width, height = image.size
            source_format = image.format or "UNKNOWN"
            source_mode = image.mode
            image.load()
            grayscale = image.convert("L")
        output = BytesIO()
        grayscale.save(output, format="PNG")
    except _IMAGE_ERRORS:
        return _error_response(
            request,
            "Invalid or unsupported image file.",
            400,
            event="convert_grayscale_error",
            error="invalid_image",
            filename=filename,
            bytes=byte_size,
        )

    resolution = f"{width}x{height}"
    png_bytes = output.getvalue()
    _log_event(
        "convert_grayscale",
        request,
        filename=filename,
        resolution=resolution,
        width=width,
        height=height,
        source_format=source_format,
        source_mode=source_mode,
        output_format="PNG",
        bytes=byte_size,
        output_bytes=len(png_bytes),
        status=200,
    )
    response = HttpResponse(png_bytes, content_type="image/png")
    response["X-Image-Resolution"] = resolution
    return response
