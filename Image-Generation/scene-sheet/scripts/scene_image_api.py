"""Images API transport compatible with the character-sheet prompt-pack Generator."""

import base64
import json
import os
import urllib.error
import urllib.request
import uuid

KEY_NAMES = ("OPEN_ROUTER_KEY", "OPENROUTER_API_KEY", "OPENAI_KEY", "OPENAI_API_KEY")
OPENROUTER_URL = "https://openrouter.ai/api/v1/images"
OPENAI_URL = "https://api.openai.com/v1/images"
DEFAULT_MODEL = "gpt-image-2.5-sunburst"
SIZES = {"1:1": "1024x1024", "3:2": "1536x1024", "2:3": "1024x1536"}
MAX_REFERENCES = 16
REQUEST_TIMEOUT = 600


def redact(text):
    for name in KEY_NAMES:
        secret = os.environ.get(name)
        if secret:
            text = text.replace(secret, "[REDACTED]")
    return text


def redact_json(value):
    if isinstance(value, dict):
        return {redact(key): redact_json(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact_json(item) for item in value]
    return redact(value) if isinstance(value, str) else value


def multipart(fields, references):
    boundary = "scene-pipeline-" + uuid.uuid4().hex
    parts = []
    for name, value in fields.items():
        parts.append((f'--{boundary}\r\nContent-Disposition: form-data; '
                      f'name="{name}"\r\n\r\n{value}\r\n').encode())
    for index, png in enumerate(references, 1):
        parts.append((f'--{boundary}\r\nContent-Disposition: form-data; '
                      f'name="image[]"; filename="reference-{index}.png"\r\n'
                      'Content-Type: image/png\r\n\r\n').encode())
        parts.extend((png, b"\r\n"))
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def capture_metadata(record, data, headers):
    usage = data.get("usage")
    if isinstance(usage, dict):
        record["usage"] = usage
    cost = data.get("cost")
    if cost is None and isinstance(usage, dict):
        cost = usage.get("cost")
    if type(cost) in (int, float):
        record["cost_usd"] = cost
    for name in ("id", "request_id", "response_id", "generation_id"):
        if isinstance(data.get(name), str):
            record.setdefault("provider_ids", {})[f"response.{name}"] = data[name]
    for name in ("x-request-id", "request-id", "openai-request-id",
                 "x-openrouter-request-id", "x-response-id", "x-generation-id"):
        if name in headers:
            record.setdefault("provider_ids", {})[f"headers.{name}"] = headers[name]


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        # The provider's Bearer credential stays on the exact configured endpoint.
        return None


class ImageAPIError(RuntimeError):
    def __init__(self, status, retry_after):
        self.retry_delay = None
        if status == 429:
            delay = retry_after or "2"
            if delay.isascii() and delay.isdecimal() and len(delay) <= 2 and int(delay) <= 30:
                self.retry_delay = max(1, int(delay))
        super().__init__(f"Image API returned HTTP {status}")


class Generator:
    def __init__(self, model=None):
        for name in KEY_NAMES:
            key = os.environ.get(name)
            if key:
                break
        else:
            raise ValueError("Set " + ", ".join(KEY_NAMES) + " (first nonempty value wins)")
        self._key = key
        self.provider = "openrouter" if name in KEY_NAMES[:2] else "openai"
        self.model = model or DEFAULT_MODEL
        if self.provider == "openrouter" and "/" not in self.model:
            self.model = "openai/" + self.model
        elif self.provider == "openai" and "/" in self.model:
            raise ValueError("For direct OpenAI, use a model name without a provider prefix")

    def prepare(self, prompt, references, aspect, quality):
        if len(references) > MAX_REFERENCES:
            raise ValueError(f"Image API accepts at most {MAX_REFERENCES} reference images")
        fields = {"model": self.model, "prompt": prompt, "n": 1, "quality": quality,
                  "background": "opaque", "output_format": "png"}
        if self.provider == "openrouter":
            url = OPENROUTER_URL
            fields["aspect_ratio"] = aspect
            if references:
                fields["input_references"] = [
                    {"type": "image_url", "image_url": {
                        "url": "data:image/png;base64," + base64.b64encode(png).decode("ascii")}}
                    for png in references
                ]
            body, content_type = json.dumps(fields).encode(), "application/json"
        else:
            fields["size"] = SIZES[aspect]
            if references:
                url = OPENAI_URL + "/edits"
                body, content_type = multipart(fields, references)
            else:
                url = OPENAI_URL + "/generations"
                body, content_type = json.dumps(fields).encode(), "application/json"
        return urllib.request.Request(url, data=body, method="POST", headers={
            "Authorization": "Bearer " + self._key, "Content-Type": content_type,
        })

    def generate(self, request, record):
        try:
            opener = urllib.request.build_opener(NoRedirect())
            with opener.open(request, timeout=REQUEST_TIMEOUT) as response:
                record["http_status"] = response.status
                capture_metadata(record, {}, response.headers)
                data = json.load(response)
                capture_metadata(record, data, response.headers)
        except urllib.error.HTTPError as error:
            with error:
                record["http_status"] = error.code
                try:
                    data = json.load(error)
                except (ValueError, UnicodeError):
                    data = {}
                capture_metadata(record, data if isinstance(data, dict) else {}, error.headers)
            # Raw responses can echo request data. Only persist status and selected metadata.
            raise ImageAPIError(error.code, error.headers.get("Retry-After")) from None

        images = data.get("data") or []
        if images:
            item = images[0]
            if item.get("b64_json"):
                return base64.b64decode(item["b64_json"], validate=True)
            url = item.get("url", "")
            if url.startswith("https://"):
                # Signed image downloads use their URL alone.
                with opener.open(url, timeout=REQUEST_TIMEOUT) as response:
                    return response.read()
        raise ValueError("Image API returned no PNG")
