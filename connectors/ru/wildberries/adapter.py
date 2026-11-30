"""Wildberries adapter — L2 slice with scope-gated tokens and quarantine warning.

Endpoint names come from the local official OpenAPI specs (13 YAML files) and from
docs/research/marketplaces/ru/data.json (measured 2026-11-02). The read-back price endpoint is
emulator-only and labelled as such in the profile.
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "connectors"))

from config import get  # noqa: E402
from connectors.kernel import EntitlementError, HttpAdapter, RateLimiter, ValidationError, load  # noqa: E402

PROFILE_PATH = Path(__file__).with_name("profile.json")


def money_to_minor(value) -> int | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return int(round(float(value) * 100))
    try:
        return int(round(float(str(value).replace(" ", "").replace(",", ".")) * 100))
    except ValueError:
        return None


class WildberriesAdapter:
    def __init__(self, base_url: str | None = None, tokens: dict[str, str] | None = None):
        self.profile = load(PROFILE_PATH)
        self.base_url = base_url or get("WB_API_URL") or self.profile.api["base_url"]
        self.tokens = tokens or {
            scope: get(f"WB_TOKEN_{scope.upper()}") or f"token-{scope}"
            for scope in self.profile.auth["scopes"]
        }
        self.http = HttpAdapter(
            base_url=self.base_url,
            headers={"Content-Type": "application/json"},
            limiter=RateLimiter({"statistics": 60.0, "marketplace": 0.3, "default": 0.2}),
        )

    def profile_summary(self) -> dict:
        return {"id": self.profile.id, "layer": self.profile.layer,
                "role": self.profile.role, "capabilities": self.profile.capabilities,
                "maturity": self.profile.maturity}

    def _nm_id(self, offer_id: str) -> int:
        """Real WB nmID is numeric; our canonical offer id is a hash.

        The deterministic hash-to-number mapping is emulator-only. Production needs an explicit
        `external_id` mapping per listing from the catalogue.
        """
        text = str(offer_id)
        if text.isdigit():
            return int(text)
        return int(hashlib.sha256(text.encode("utf-8")).hexdigest()[:12], 16) % 1_000_000_000 + 1

    def _token(self, scope: str) -> str:
        if scope not in self.profile.auth["scopes"]:
            raise EntitlementError(f"unknown WB token scope: {scope}")
        token = self.tokens.get(scope)
        if not token:
            raise EntitlementError(f"missing token for scope {scope}")
        return token

    def _headers(self, scope: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._token(scope)}",
                "Content-Type": "application/json"}

    def health(self) -> dict:
        self._token("marketplace")  # entitlement checked before HTTP
        return self._health_request()

    def _health_request(self) -> dict:
        old = dict(self.http.headers)
        self.http.headers.update(self._headers("marketplace"))
        try:
            return self.http.request("GET", self.profile.endpoints["warehouses"],
                                     scope="marketplace")
        finally:
            self.http.headers.clear()
            self.http.headers.update(old)

    def validate(self, nm_id: str, price_minor: int, scope: str = "marketplace",
                 reference_price_minor: int | None = None) -> list[str]:
        problems = []
        if not nm_id:
            problems.append("missing nmID")
        if price_minor is None or price_minor <= 0:
            problems.append("price must be positive")
        self._token(scope)
        return problems

    def quarantine_warning(self, price_minor: int, reference_price_minor: int | None) -> str | None:
        if reference_price_minor and price_minor < reference_price_minor / 3:
            return ("quarantine: price is below one third of the reference price; "
                    "WB may place the card in quarantine")
        return None

    def update_price(self, nm_id: str, price_minor: int, idempotency_key: str,
                     scope: str = "marketplace", reference_price_minor: int | None = None,
                     currency: str = "RUB") -> dict:
        if currency != self.profile.content["currency"]:
            raise ValidationError(f"currency {currency} != {self.profile.content['currency']}")
        problems = self.validate(nm_id, price_minor, scope, reference_price_minor)
        if problems:
            raise ValidationError("; ".join(problems))
        if not self.profile.supports("price_write"):
            raise EntitlementError("price_write is not enabled for this profile")
        old = dict(self.http.headers)
        self.http.headers.update(self._headers(scope))
        body = {"data": [{"nmID": self._nm_id(nm_id), "price": price_minor / 100}]}
        try:
            result = self.http.request("POST", self.profile.endpoints["price_write"],
                                       body=body, scope=scope,
                                       idempotency_key=idempotency_key)
        finally:
            self.http.headers.clear()
            self.http.headers.update(old)
        warning = self.quarantine_warning(price_minor, reference_price_minor)
        if warning:
            result["warning"] = warning
        return result

    def verify_price(self, nm_id: str, scope: str = "marketplace") -> int | None:
        old = dict(self.http.headers)
        self.http.headers.update(self._headers(scope))
        try:
            result = self.http.request("GET",
                                       self.profile.endpoints["test_price_read"].replace(
                                           "{nmId}", str(self._nm_id(nm_id))),
                                       scope=scope)
        finally:
            self.http.headers.clear()
            self.http.headers.update(old)
        return money_to_minor(result.get("price"))

    def update_stock(self, nm_id: str, stock: int, warehouse_id: int,
                     idempotency_key: str, scope: str = "marketplace") -> dict:
        self._token(scope)
        old = dict(self.http.headers)
        self.http.headers.update(self._headers(scope))
        path = self.profile.endpoints["stock_write"].replace("{warehouseId}", str(warehouse_id))
        try:
            return self.http.request("POST", path,
                                     body={"stocks": [{"nmID": self._nm_id(nm_id), "amount": stock}]},
                                     scope=scope, idempotency_key=idempotency_key)
        finally:
            self.http.headers.clear()
            self.http.headers.update(old)
