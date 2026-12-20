"""Finds app files, loads them, and loads them again when they change."""

import importlib.machinery
import importlib.util
import logging
import re
import sys
import traceback
from pathlib import Path

from retroboard.app import App

log = logging.getLogger(__name__)
BUILT_IN = Path(__file__).parent / "apps"


def explain(error, path):
    """Describe an error in one line, with the line number in the app's own code."""
    message = f"{type(error).__name__}: {error}"
    if isinstance(error, SyntaxError):
        return message  # It already names the file and the line.
    folder = path if path.is_dir() else path.parent
    lines = [frame.lineno for frame in traceback.extract_tb(error.__traceback__)
             if Path(frame.filename).is_relative_to(folder)]
    return f"{message} (line {lines[-1]})" if lines else message


class _Source(importlib.machinery.SourceFileLoader):
    """Always compiles the file, because cached bytecode can miss two quick edits."""

    def get_code(self, fullname):
        return self.source_to_code(self.get_data(self.path), self.path)


class Library:
    """The available app classes by id, which is the name of the file or folder.

    An app in the user's folder replaces a built-in app with the same id.
    """

    def __init__(self, user_folder=None):
        self.folders = [BUILT_IN] + ([Path(user_folder).resolve()] if user_folder else [])
        self.classes = {}
        self.errors = {}  # The problems of files that cannot be loaded, by id.
        self._seen = {}

    def is_built_in(self, app_id):
        return self._seen[app_id][0].parent == BUILT_IN

    def path(self, app_id):
        return self._seen[app_id][0]

    def scan(self):
        """Load what is new or changed. Return True if anything is different."""
        found = {}
        for folder in self.folders:
            for path in sorted(folder.iterdir()) if folder.is_dir() else []:
                is_app = path.suffix == ".py" if path.is_file() else (path / "__init__.py").is_file()
                if is_app and not path.name.startswith(("_", ".")):
                    found[path.stem] = (path, self._fingerprint(path))
        if found == self._seen:
            return False
        before, self._seen = self._seen, found
        for app_id in before.keys() - found.keys():
            self.classes.pop(app_id, None)
            self.errors.pop(app_id, None)
        for app_id, source in found.items():
            if source != before.get(app_id):
                self._load(app_id, source[0])
        return True

    @staticmethod
    def _fingerprint(path):
        files = [path] if path.is_file() else sorted(path.rglob("*.py"))
        stats = []
        for file in files:
            try:
                stat = file.stat()
            except FileNotFoundError:
                continue  # An editor is replacing it. The next scan sees the new file.
            stats.append((str(file), stat.st_mtime_ns, stat.st_size))
        return tuple(stats)

    def _load(self, app_id, path):
        """A file that fails to load keeps its previous version, so that the board goes on."""
        try:
            self.classes[app_id] = self._import(app_id, path)
            self.errors.pop(app_id, None)
        except (Exception, SystemExit) as error:
            self.errors[app_id] = explain(error, path)
            log.warning("Cannot load %s: %s", path, self.errors[app_id])

    @staticmethod
    def _import(app_id, path):
        if not re.fullmatch(r"[a-z][a-z0-9_]*", app_id):
            raise ValueError("use only lowercase letters, digits, and _ in the file name")
        name = f"retroboard_app_{app_id}"
        for module in [key for key in sys.modules if key == name or key.startswith(f"{name}.")]:
            del sys.modules[module]
        file = path if path.is_file() else path / "__init__.py"
        folders = None if path.is_file() else [str(path)]
        spec = importlib.util.spec_from_file_location(
            name, file, loader=_Source(name, str(file)), submodule_search_locations=folders)
        module = sys.modules[name] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        apps = [value for value in vars(module).values() if isinstance(value, type) and issubclass(value, App)
                and value.__module__.split(".")[0] == name]
        apps = [app for app in apps if not any(other is not app and issubclass(other, app) for other in apps)]
        if len(set(apps)) != 1:
            raise ValueError(f"the file must define one App class, but it defines {len(set(apps))}")
        apps[0]()  # Find a broken class now, and not when it is first shown.
        return apps[0]
