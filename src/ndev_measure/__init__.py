"""Measure labels in batch and map them to an experiment."""

try:
    from ._version import version as __version__
except ImportError:
    __version__ = 'unknown'

__all__ = ['MeasureContainer', '__version__']


def __getattr__(name: str):
    """Load the widget on first use, so importing the package stays fast."""
    if name == 'MeasureContainer':
        from ._measure_container import MeasureContainer

        return MeasureContainer
    raise AttributeError(f'module {__name__!r} has no attribute {name!r}')
