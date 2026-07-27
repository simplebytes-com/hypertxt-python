"""Official Python client for Hypertxt."""

from importlib.metadata import PackageNotFoundError, version

from .client import HypertxtClient, HypertxtClientError

try:
    __version__ = version("hypertxt")
except PackageNotFoundError:
    __version__ = "0.0.0"

__all__ = ["HypertxtClient", "HypertxtClientError", "__version__"]

