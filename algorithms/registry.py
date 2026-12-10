from __future__ import annotations

import importlib.util
import inspect
import sys
from dataclasses import dataclass
from pathlib import Path

from algorithms.base import ParamSpec, QueueAlgorithm

_EXCLUDED = {"base.py", "registry.py", "__init__.py"}
# Anchored to this file, not the current directory: a bare Path("algorithms") silently
# finds nothing (no error) whenever the process is started from anywhere but the repo root.
_DEFAULT_FOLDER = Path(__file__).resolve().parent


@dataclass
class PluginError:
    file: str
    message: str


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _metadata_problem(cls) -> str:
    """Return why a plugin class's name/params are unusable, or "" if they are fine."""
    try:
        name = cls.name
        if not isinstance(name, str) or not name.strip():
            return "class has no 'name' (must be a non-empty string)"
        params = cls.params
        if not isinstance(params, (list, tuple)):
            return "'params' must be a list of ParamSpec"
        seen = set()
        for spec in params:
            if not isinstance(spec, ParamSpec):
                return "'params' must contain only ParamSpec objects, got %r" % (spec,)
            if spec.type not in ("int", "float"):
                return "param '%s': type must be 'int' or 'float', got %r" % (spec.name, spec.type)
            if not (_is_number(spec.min) and _is_number(spec.max) and _is_number(spec.default)):
                return "param '%s': default, min and max must be numbers" % spec.name
            if not spec.min <= spec.default <= spec.max:
                return "param '%s': needs min <= default <= max (got %r <= %r <= %r)" % (
                    spec.name, spec.min, spec.default, spec.max)
            if spec.name in seen:
                return "duplicate param name '%s'" % spec.name
            seen.add(spec.name)
    except Exception as exc:  # noqa: BLE001 - odd metadata must not break discovery
        return "could not read name/params: %s: %s" % (type(exc).__name__, exc)
    return ""


def discover_algorithms(folder: Path = _DEFAULT_FOLDER) -> tuple:
    """Load every plugin file in `folder`; return ({name: class}, [PluginError])."""
    algos = {}
    origin = {}
    errors = []
    for path in sorted(Path(folder).glob("*.py")):
        if path.name.startswith("_") or path.name in _EXCLUDED:
            continue
        mod_name = "nimbus_plugin_" + path.stem
        try:
            spec = importlib.util.spec_from_file_location(mod_name, path)
            module = importlib.util.module_from_spec(spec)
            sys.modules[mod_name] = module
            try:
                spec.loader.exec_module(module)
            except BaseException:
                sys.modules.pop(mod_name, None)
                raise
        except (Exception, SystemExit) as exc:
            errors.append(PluginError(path.name, "%s: %s" % (type(exc).__name__, exc)))
            continue
        for _, cls in inspect.getmembers(module, inspect.isclass):
            if not (issubclass(cls, QueueAlgorithm) and cls is not QueueAlgorithm
                    and cls.__module__ == module.__name__):
                continue
            if inspect.isabstract(cls):
                missing = ", ".join(sorted(cls.__abstractmethods__))
                errors.append(PluginError(path.name, "%s: missing abstract methods: %s" % (cls.__name__, missing)))
                continue
            problem = _metadata_problem(cls)
            if problem:
                errors.append(PluginError(path.name, "%s: %s" % (cls.__name__, problem)))
                continue
            if cls.name in algos:
                errors.append(PluginError(
                    path.name,
                    "duplicate algorithm name '%s' (already defined in %s)" % (cls.name, origin[cls.name])))
                continue
            algos[cls.name] = cls
            origin[cls.name] = path.name
    return dict(sorted(algos.items())), errors
