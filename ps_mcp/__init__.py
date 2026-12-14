"""Plant Simulation adapters. COM stays unloaded until explicitly requested."""

__all__ = ["PlantSimulationController", "get_controller"]


def __getattr__(name: str):
    if name in __all__:
        from . import controller

        return getattr(controller, name)
    raise AttributeError(name)
