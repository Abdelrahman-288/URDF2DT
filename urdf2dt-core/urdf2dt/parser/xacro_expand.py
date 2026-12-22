"""Turn a .xacro file into plain URDF, without letting the file run commands.

xacro evaluates Python expressions written in the file. Its own check looks only at the outer
expression, so a nested one can still reach the interpreter. Here every expression is parsed first and
refused when it touches private or interpreter attributes, and the two helpers that hand out such
objects (``type`` and ``vars``) and the environment variables are not available. Included files are read
from this computer only; ``$(find package)`` looks for a folder of that name near the file.
shortcut: a file with a huge computation can still keep the app busy; run it in a child process if that matters.
"""

from __future__ import annotations

import ast
import threading
from pathlib import Path

from urdf2dt.parser.urdf_input import InputPolicy, URDFInput, URDFInputError, URDFIssue

_INTERPRETER = ("f_", "gi_", "cr_", "ag_", "tb_", "co_", "func_")
_lock = threading.Lock()  # xacro keeps its state in module globals


def is_xacro(path: str | Path) -> bool:
    return Path(path).suffix.lower() == ".xacro"


def check_expression(text: str) -> None:
    """Raise ValueError for an expression that reaches outside plain arithmetic, lists and names."""
    try:
        parsed = ast.parse(text.strip(), mode="eval")
    except SyntaxError as exc:
        raise ValueError(f"not a valid expression: {text.strip()[:80]}") from exc
    for node in ast.walk(parsed):
        name = node.attr if isinstance(node, ast.Attribute) else node.id if isinstance(node, ast.Name) else ""
        if name.startswith("__") or (isinstance(node, ast.Attribute) and name.startswith(("_",) + _INTERPRETER)):
            raise ValueError(f"'{name}' is not allowed in a xacro expression")
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and "__" in node.value:
            raise ValueError("a xacro expression may not contain a double underscore")


def expand_xacro(path: str | Path, policy: InputPolicy = InputPolicy()) -> URDFInput:
    """The plain URDF of ``path``. Raises URDFInputError with a message a person can act on."""
    try:
        import xacro
        from xacro import substitution_args
    except ImportError as exc:
        raise _error("xacro_unavailable", "Opening .xacro files needs the 'xacro' Python package.") from exc
    source = Path(path).expanduser().resolve()
    if not source.is_file():
        raise _error("file_not_found", f"File not found: {source}")
    if source.stat().st_size > policy.max_bytes:
        raise _error("file_too_large", f"The file exceeds the {policy.max_bytes}-byte input limit.")

    def find(package: str) -> str:
        if not package or package in (".", "..") or any(c in package for c in "/\\:"):
            raise substitution_args.SubstitutionException(f"invalid package name '{package}'")
        for folder in (source.parent, *source.parents):
            for candidate in (folder, folder / package):
                if candidate.name == package and candidate.is_dir():
                    return str(candidate)
        raise substitution_args.SubstitutionException(
            f"package '{package}' was not found next to this file; put its folder beside this robot's folder")

    def no_environment(name: str, default: str | None = None) -> str:
        if default is None:
            raise substitution_args.SubstitutionException(f"environment variable '{name}' is not available here")
        return default

    original_eval = xacro.safe_eval

    def safe_eval(expr, globals, locals=None):  # noqa: A002  (xacro's names)
        check_expression(expr)
        return original_eval(expr, globals, locals)

    def eval_argument(text, context, _original=substitution_args._eval):
        check_expression(text)
        return _original(text, context)

    symbols = xacro.create_global_symbols()
    for unsafe in ("type", "vars"):
        dict.pop(symbols["python"], unsafe, None)
    patches = [(xacro, "safe_eval", safe_eval), (xacro, "_global_symbols", symbols),
               (xacro, "message", lambda *a, **k: ""),
               (substitution_args, "_eval", eval_argument), (substitution_args, "_eval_find", find),
               (substitution_args, "_eval_env", no_environment),
               (substitution_args, "_eval_optenv", lambda name, default="": default),
               (substitution_args, "_eval_dict", {**substitution_args._eval_dict, "find": find, "env": no_environment,
                                                  "optenv": lambda name, default="": default})]
    with _lock:
        saved = [(module, name, getattr(module, name)) for module, name, _ in patches]
        for module, name, value in patches:
            setattr(module, name, value)
        try:
            content = xacro.process_file(str(source)).toxml(encoding="utf-8")
        except Exception as exc:  # noqa: BLE001  (xacro raises many kinds; all mean the file cannot be expanded)
            raise _error("xacro_failed", f"The xacro file could not be expanded: {str(exc).strip() or type(exc).__name__}") from exc
        finally:
            for module, name, value in saved:
                setattr(module, name, value)
    if len(content) > policy.max_bytes:
        raise _error("file_too_large", f"The expanded URDF exceeds the {policy.max_bytes}-byte input limit.")
    return URDFInput(source.stem.removesuffix(".urdf") + ".urdf", content, str(source))


def _error(code: str, message: str) -> URDFInputError:
    return URDFInputError(URDFIssue(code, message))
