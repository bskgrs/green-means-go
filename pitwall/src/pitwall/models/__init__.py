"""Forecasting models. A new model is one file here with the `@register` decorator."""

import importlib
import pkgutil


def load_all() -> None:
    """Import every module in this package so that each model registers itself."""
    for module in pkgutil.iter_modules(__path__):
        importlib.import_module(f"{__name__}.{module.name}")
