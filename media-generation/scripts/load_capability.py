"""Compatibility entry for the shared conventions loader. No local fallback."""
from functools import wraps
import importlib.util
from pathlib import Path
import stat
import sys


ROOT = Path(__file__).resolve().parents[2]


def _load_runtime():
    path = ROOT
    for part in ('conventions', 'scripts', 'runtime', 'load_capability.py'):
        path /= part
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError(f'linked runtime path: {path}')
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or not info.st_size:
        raise ValueError(f'expected a nonempty single regular file: {path}')
    spec = importlib.util.spec_from_file_location('_si_capability_runtime', path)
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


try:
    _runtime = _load_runtime()
except (OSError, ValueError, ImportError, SyntaxError) as exc:
    if __name__ != '__main__':
        raise
    print(f'Cannot load the shared conventions runtime: {exc}', file=sys.stderr)
    raise SystemExit(2)


if __name__ == '__main__':
    _runtime.main()
else:
    # Legacy importers (including runpy) access helpers directly. Old inventory
    # tools assign ROOT before checking a separate tree; keep that override local.
    def _forward(fn):
        @wraps(fn)
        def call(*args, **kwargs):
            _runtime.ROOT = ROOT
            return fn(*args, **kwargs)
        return call

    for _name, _value in vars(_runtime).items():
        if not _name.startswith('_'):
            globals()[_name] = _forward(_value) if getattr(_value, '__module__', None) == _runtime.__name__ else _value
