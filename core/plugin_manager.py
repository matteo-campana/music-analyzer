from abc import ABC, abstractmethod
from typing import Iterable


class Plugin(ABC):
    @abstractmethod
    def before_plan(self, tracks):
        raise NotImplementedError

    @abstractmethod
    def after_organize(self, summary):
        raise NotImplementedError


class NoOpPlugin(Plugin):
    def before_plan(self, tracks):
        return tracks

    def after_organize(self, summary):
        return summary


class PluginManager:
    def __init__(self, plugins: Iterable[Plugin] | None = None):
        self.plugins = list(plugins or [])

    def register(self, plugin: Plugin):
        self.plugins.append(plugin)

    def run_before_plan(self, tracks):
        for plugin in self.plugins:
            tracks = plugin.before_plan(tracks)
        return tracks

    def run_after_organize(self, summary):
        for plugin in self.plugins:
            summary = plugin.after_organize(summary)
        return summary
