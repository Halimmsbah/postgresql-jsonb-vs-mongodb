"""M1: deterministic, streaming JSON document generator.

Standard library only. No database drivers, no benchmark code.
"""
__version__ = "0.2.0"

from .builder import (  # noqa: E402
    DEEP_FIELDS,
    QUERY_FIELDS,
    UPDATE_FIELDS,
    deep_path,
    dumps,
    field_path,
    get_path,
    iter_docs,
    make_doc,
)
from .config import GeneratorConfig, load_config  # noqa: E402
from .params import make_params  # noqa: E402
from .updates import SUPPORTED_UPDATES, apply_update  # noqa: E402

__all__ = [
    "GeneratorConfig", "load_config", "make_doc", "iter_docs", "dumps", "make_params",
    "deep_path", "field_path", "get_path", "DEEP_FIELDS", "QUERY_FIELDS", "UPDATE_FIELDS",
    "SUPPORTED_UPDATES", "apply_update",
]
