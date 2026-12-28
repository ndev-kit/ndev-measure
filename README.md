# ndev-measure

Measure every labelled object in a folder of label images, read identifiers such as the well from file names, map treatments onto them, and group the results into a table.

It adds one [napari](https://napari.org) widget, **Measure Widget**, and is part of the [ndev-kit](https://ndev-kit.github.io). Installing [napari-ndev](https://github.com/ndev-kit/napari-ndev) gives you this together with the rest of the kit.

## Installation

```bash
pip install "ndev-measure[all]"
```

`[all]` includes napari with its default Qt backend; leave it out if you already have one.

## From Python

The same functions work without a viewer:

```python
from ndev_measure.measure import measure_regionprops

table = measure_regionprops(labels, properties=['label', 'area'])
```

Treatments for a well plate are expanded with [platemapper](https://github.com/ndev-kit/platemapper).

## History

This was the Measure widget and `measure` module of napari-ndev up to version 0.12.

## License

BSD-3-Clause
