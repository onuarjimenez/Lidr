class ProviderError(Exception):
    """El proveedor no pudo generar una estimación utilizable."""


class ProviderNotConfiguredError(ProviderError):
    """Falta la configuración para conectar con el proveedor."""

