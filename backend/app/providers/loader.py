"""Dynamic dependency-injection loader for external MedFlow connectors.

Allows host software (or an agent wiring MedFlow into an external codebase) to
inject custom ``Provider`` implementations without forking or editing MedFlow's
core package:

1. **Environment / sidecar DI**: set ``MEDFLOW_PROVIDER_MODULES`` to a
   comma-separated list of importable Python modules (e.g.
   ``my_ehr.medflow_provider``). Each module either defines a
   ``register_providers(register)`` hook or calls ``providers.register(...)``
   at import time.
2. **In-process Python DI**: pass ``providers={"my-ehr": MyEhrProvider}`` to
   :func:`backend.app.main.create_app` (or call :func:`register_providers_map`).
"""

from __future__ import annotations

import importlib
import os
from collections.abc import Callable, Mapping

from backend.app.providers.base import ConnectorError, Provider
from backend.app.providers.registry import list_connectors, register

PROVIDER_MODULES_ENV = "MEDFLOW_PROVIDER_MODULES"


class ProviderLoadError(ConnectorError):
    """Raised when an injected provider module fails to import or register."""


def register_providers_map(providers: Mapping[str, Callable[..., Provider]]) -> list[str]:
    """Bulk-register injected provider factories into the live registry."""
    registered: list[str] = []
    for name, factory in providers.items():
        if not name or not name.strip():
            raise ProviderLoadError("Connector name must be a non-empty string")
        if not callable(factory):
            raise ProviderLoadError(f"Connector factory for {name!r} must be callable")
        register(name, factory)
        registered.append(name)
    return registered


def load_provider_modules(spec: str | None = None) -> list[str]:
    """Import and register connectors from ``spec`` or ``MEDFLOW_PROVIDER_MODULES``.

    Each module in the comma-separated list is imported via
    :func:`importlib.import_module`. If the module exposes a callable
    ``register_providers(register_fn)`` hook, it is invoked with a tracked
    ``register`` function. Modules that call ``register(...)`` directly at
    import time are also supported.
    """
    raw = os.environ.get(PROVIDER_MODULES_ENV, "") if spec is None else spec
    module_names = [part.strip() for part in raw.split(",") if part.strip()]
    if not module_names:
        return []

    loaded: list[str] = []
    for module_name in module_names:
        before = set(list_connectors())
        try:
            module = importlib.import_module(module_name)
        except Exception as exc:
            raise ProviderLoadError(
                f"Failed to import provider module {module_name!r}: {type(exc).__name__}"
            ) from exc

        hook = getattr(module, "register_providers", None)
        if hook is not None:
            if not callable(hook):
                raise ProviderLoadError(
                    f"Provider module {module_name!r} has non-callable register_providers"
                )
            hook_registered: list[str] = []

            def _tracked_register(
                name: str,
                factory: Callable[..., Provider],
                _bucket: list[str] = hook_registered,
            ) -> None:
                register(name, factory)
                _bucket.append(name)

            try:
                hook(_tracked_register)
            except Exception as exc:
                raise ProviderLoadError(
                    f"register_providers failed in {module_name!r}: {type(exc).__name__}"
                ) from exc
            loaded.extend(hook_registered)
        else:
            after = list_connectors()
            loaded.extend(name for name in after if name not in before)

    return loaded
