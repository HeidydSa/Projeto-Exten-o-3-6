import json
from urllib.error import HTTPError
from urllib.request import Request, urlopen


API_BASE_URL = "http://localhost:9000"


class ApiClient:
    def request(self, path, method="GET", payload=None, token=None):
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        body = json.dumps(payload).encode() if payload is not None else None
        request = Request(
            API_BASE_URL + path,
            data=body,
            headers=headers,
            method=method,
        )
        try:
            with urlopen(request, timeout=5) as response:
                content = response.read()
        except HTTPError as error:
            message = error.read().decode("utf-8", errors="replace")
            raise RuntimeError(
                f"API {method} {path} returned {error.code}: {message}"
            ) from error
        if not content:
            return None
        return json.loads(content)
