from npe2 import PluginManifest

import ndev_measure


def test_widget_is_public():
    """napari-ndev builds its app from this name."""
    from ndev_measure import MeasureContainer

    assert MeasureContainer.__name__ == 'MeasureContainer'


def test_manifest_points_at_the_public_widget():
    manifest = PluginManifest.from_distribution('ndev-measure')
    (command,) = manifest.contributions.commands

    assert command.python_name == 'ndev_measure:MeasureContainer'
    assert ndev_measure.MeasureContainer is not None
