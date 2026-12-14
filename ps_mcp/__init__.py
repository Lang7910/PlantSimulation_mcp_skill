"""Plant Simulation adapters. COM stays unloaded until explicitly requested."""

__all__ = ["get_controller", "PlantSimulationController"]


def __getattr__(name: str):
    if name in __all__:
        from . import controller
        return getattr(controller, name)
    raise AttributeError(name)
