"""Declarative follow-up callbacks and component updates."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Update:
    visible: bool


def update(*, visible):
    return Update(bool(visible))


class Event:
    def __init__(self, app, name, owner=None):
        self.app, self.name, self.owner = app, name, owner

    def __getattr__(self, name):
        if self.owner is None:
            raise AttributeError(name)
        return getattr(self.owner, name)

    def _chain(self, trigger, fn, inputs, outputs, api_name):
        event = self.app._automatic(
            trigger, fn, inputs, outputs, api_name, parent=self.name
        )
        return event

    def then(self, fn, inputs=None, outputs=None, *, api_name=None):
        return self._chain("then", fn, inputs, outputs, api_name)

    def success(self, fn, inputs=None, outputs=None, *, api_name=None):
        return self._chain("success", fn, inputs, outputs, api_name)
