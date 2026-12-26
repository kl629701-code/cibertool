"""Adaptador REST configurable para APIs de routers propios/autorizados.

No asume una API universal. Configure CYBERTOOL_ROUTER_API_URL y
CYBERTOOL_ROUTER_API_TOKEN según la documentación del router o gateway.
Contrato esperado: GET /clients -> JSON array de clientes;
POST /clients/{mac}/pause y /resume; GET /acl; POST /acl.
"""
import json
import os
import urllib.error
import urllib.parse
import urllib.request


class RouterAPIError(RuntimeError):
    pass


class RouterAPI:
    def __init__(self):
        self.base = os.getenv("CYBERTOOL_ROUTER_API_URL", "").rstrip("/")
        self.token = os.getenv("CYBERTOOL_ROUTER_API_TOKEN", "")

    @property
    def configured(self):
        return bool(self.base and self.token)

    def _request(self, method, path, payload=None):
        if not self.configured:
            raise RouterAPIError("API no configurada. Definí CYBERTOOL_ROUTER_API_URL y CYBERTOOL_ROUTER_API_TOKEN para tu router.")
        url = self.base + "/" + path.lstrip("/")
        data = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(url, data=data, method=method,
            headers={"Authorization": "Bearer " + self.token,
                     "Content-Type": "application/json", "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=8) as response:
                body = response.read().decode("utf-8", "replace")
                return json.loads(body) if body else {"ok": True}
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            raise RouterAPIError(f"Error API router: {exc}") from None

    def clients(self):
        data = self._request("GET", "/clients")
        if isinstance(data, dict):
            data = data.get("clients", [])
        if not isinstance(data, list):
            raise RouterAPIError("Respuesta /clients inválida; se esperaba una lista JSON.")
        return data

    def pause(self, mac):
        return self._request("POST", "/clients/" + urllib.parse.quote(mac, safe=":") + "/pause", {})

    def resume(self, mac):
        return self._request("POST", "/clients/" + urllib.parse.quote(mac, safe=":") + "/resume", {})

    def acl(self):
        return self._request("GET", "/acl")

    def set_acl(self, payload):
        return self._request("POST", "/acl", payload)
