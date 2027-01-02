import pathlib

import numpy as np
import pandas as pd
import pytest
from bioio.writers import OmeTiffWriter
from ndevio import nImage, write_layers_to_ome_zarr

from ndev_measure._measure_container import (
    MeasureContainer,
    _find_images,
    _read_by_name,
    measure_single_file,
)


def test_widg_init_no_viewer():
    wdg = MeasureContainer()
    assert wdg._image_directory.label == 'Image directory'
    assert wdg._image_directory.value is None
    assert len(wdg._props_container) == len(wdg._sk_props)
    assert hasattr(wdg._prop, 'area')
    assert hasattr(wdg._prop, 'intensity_min')
    assert wdg.viewer is None


def test_widg_init_with_viewer(make_napari_viewer):
    viewer = make_napari_viewer()
    wdg = MeasureContainer(viewer)
    assert wdg.viewer == viewer


def test_find_images(tmp_path):
    for name in ['img10.tif', 'img2.tiff', 'img1.png', 'notes.txt']:
        (tmp_path / name).touch()

    assert [file.name for file in _find_images(tmp_path)] == [
        'img1.png',
        'img2.tiff',
        'img10.tif',
    ]


def test_find_images_none_found(tmp_path):
    file = tmp_path / 'image.tif'
    assert _find_images(None) == []
    assert _find_images(tmp_path) == []
    file.touch()
    assert _find_images(file) == []
    with pytest.raises(FileNotFoundError):
        _find_images(tmp_path / 'missing')


def test_get_0th_img_from_dir(tmp_path):
    image_directory = pathlib.Path('tests/resources/Apoc/Images')
    container = MeasureContainer()
    img, file_id = container._get_0th_img_from_dir(image_directory)

    assert img is not None
    assert isinstance(file_id, pathlib.Path)


def test_update_dim_and_scales():
    image_directory = pathlib.Path('tests/resources/Apoc/Images')
    file_name = 'SPF-4MM-22 slide 9-S6_Top Slide_TR2_p00_0_A01f00d0.tiff'
    container = MeasureContainer()
    img = nImage(image_directory / file_name)
    container._update_dim_and_scales(img)

    assert container._scale_tuple.value == (1.0, 0.2634, 0.2634)


def test_update_choices():
    container = MeasureContainer()
    image_directory = pathlib.Path('tests/resources/Workflow/Images')
    label_directory = pathlib.Path('tests/resources/Workflow/Labels')
    region_directory = pathlib.Path('tests/resources/Workflow/ShapesAsLabels')
    container._image_directory.value = image_directory
    container._label_directory.value = label_directory
    container._region_directory.value = region_directory

    container._update_choices(image_directory, 'Intensity')
    container._update_choices(label_directory, 'Labels', update_label=True)
    container._update_choices(region_directory, 'Region')

    # Check the choices in the label image ComboBox
    assert container._label_images.choices == ('Labels: Labels',)

    # Check the choices in the intensity images Select widget
    assert container._intensity_images.choices == (
        None,  # The default choice
        'Intensity: membrane',
        'Intensity: nuclei',
        'Labels: Labels',
        'Region: Shapes',
    )


def test_batch_measure_label_only(tmp_path, qtbot):
    container = MeasureContainer()
    label_directory = pathlib.Path('tests/resources/Workflow/Labels')
    # make a dummy output folder
    output_folder = tmp_path / 'Output'
    output_folder.mkdir()

    container._label_directory.value = label_directory
    container._label_images.value = 'Labels: Labels'
    container._output_directory.value = output_folder
    # the optional directories are unset
    assert container._image_directory.value is None
    assert container._region_directory.value is None
    container.batch_measure()

    # Wait for batch to complete
    qtbot.waitUntil(
        lambda: (
            container._batch_runner is None
            or not container._batch_runner.is_running
        ),
        timeout=60000,
    )

    assert output_folder.exists()
    assert (output_folder / 'measure_props_Labels.csv').exists()
    df = pd.read_csv(output_folder / 'measure_props_Labels.csv')
    assert list(df.columns) == ['label_name', 'id', 'label', 'area']


def test_batch_measure_no_labels(tmp_path):
    container = MeasureContainer()
    with container._label_directory.changed.blocked():
        container._label_directory.value = tmp_path
    container.batch_measure()

    assert not container._batch_runner.is_running
    assert container._measure_button.text == 'Measure'


def test_batch_measure_missing_optional_directory(tmp_path):
    container = MeasureContainer()
    with container._image_directory.changed.blocked():
        container._image_directory.value = tmp_path / 'missing'
    with pytest.raises(FileNotFoundError, match='missing'):
        container.batch_measure()


# TODO: figure out why _intensity_images.value is not in index order, but alphabetical
def test_batch_measure_intensity(tmp_path, qtbot):
    container = MeasureContainer()
    image_directory = pathlib.Path('tests/resources/Workflow/Images')
    label_directory = pathlib.Path('tests/resources/Workflow/Labels')
    region_directory = pathlib.Path('tests/resources/Workflow/ShapesAsLabels')
    # make a dummy output folder
    output_folder = tmp_path / 'Output'
    output_folder.mkdir()

    container._image_directory.value = image_directory
    container._label_directory.value = label_directory
    container._region_directory.value = region_directory
    container._scale_tuple.value = (3, 0.25, 0.25)
    container._prop.intensity_mean.value = True

    container._label_images.value = 'Labels: Labels'
    container._intensity_images.value = [
        'Region: Shapes',
        'Intensity: membrane',
        'Intensity: nuclei',
    ]
    container._output_directory.value = output_folder
    container.batch_measure()

    # Wait for batch to complete
    qtbot.waitUntil(
        lambda: (
            container._batch_runner is None
            or not container._batch_runner.is_running
        ),
        timeout=60000,
    )

    assert output_folder.exists()
    assert (output_folder / 'measure_props_Labels.csv').exists()
    df = pd.read_csv(output_folder / 'measure_props_Labels.csv')
    assert list(df.columns) == [
        'label_name',
        'id',
        'label',
        'area',
        'intensity_mean-membrane',
        'intensity_mean-nuclei',
        'intensity_mean-Shapes',
    ]


def test_batch_measure_with_regex(tmp_path, qtbot):
    container = MeasureContainer()
    label_directory = pathlib.Path('tests/resources/Measure/Labels')
    output_folder = tmp_path / 'Output'
    output_folder.mkdir()

    container._label_directory.value = label_directory
    container._label_images.value = 'Labels: DAPI'
    container._output_directory.value = output_folder
    container._id_regex_dict.value = r"""
        {
            'scene': r'(P\d{1,3}-\w+).ome',
            'well': r'-(\w+).ome',
            'HIC': r'(\d{1,3})HIC',
            'date': r'(\d{4}-\d{2}-\d{2})',
        }
    """
    container._update_tx_id_choices_button.clicked()
    assert container._tx_id.choices == (
        None,
        'id',
        'scene',
        'well',
        'HIC',
        'date',
    )

    container._tx_id.value = 'well'
    container._tx_n_well.value = 96
    container._tx_dict.value = r"""
        {
            'chelation':{
                'Control': ['B1:C12'],
                '50uM DFP': ['D1:E12'],
                '100uM DFP': ['F1:G12'],
                '100uM DFO': ['A1:A12', 'H1:H12'],
            },
        }
    """

    container.batch_measure()

    # Wait for batch to complete
    qtbot.waitUntil(
        lambda: (
            container._batch_runner is None
            or not container._batch_runner.is_running
        ),
        timeout=60000,
    )

    assert (output_folder / 'measure_props_DAPI.csv').exists()
    df = pd.read_csv(output_folder / 'measure_props_DAPI.csv')
    assert 'scene' in df.columns
    assert 'well' in df.columns
    assert 'chelation' in df.columns


def test_batch_measure_multiple_label_images(tmp_path, qtbot):
    container = MeasureContainer()
    label_directory = pathlib.Path('tests/resources/Measure/Labels')
    output_folder = tmp_path / 'Output'
    output_folder.mkdir()

    container._label_directory.value = label_directory
    container._label_images.value = ['Labels: DAPI', 'Labels: Ferritin']
    container._output_directory.value = output_folder

    container.batch_measure()

    # Wait for batch to complete
    qtbot.waitUntil(
        lambda: (
            container._batch_runner is None
            or not container._batch_runner.is_running
        ),
        timeout=60000,
    )

    assert (output_folder / 'measure_props_DAPI_Ferritin.csv').exists()
    df = pd.read_csv(output_folder / 'measure_props_DAPI_Ferritin.csv')
    assert 'label_name' in df.columns
    assert np.array_equal(df['label_name'].unique(), ['DAPI', 'Ferritin'])


def test_group_measurements_no_agg_defaults(qtbot, tmp_path):
    import shutil

    container = MeasureContainer()
    # Copy test data to tmp_path to avoid writing artifacts to source tree
    source_path = pathlib.Path(r'tests/resources/measure_props_Labels.csv')
    test_data_path = tmp_path / source_path.name
    shutil.copy(source_path, test_data_path)

    container._measured_data_path.value = test_data_path

    # Manually trigger the update since changed events might not fire in tests
    container._update_grouping_cols()

    # group_measurements is now threaded
    container.group_measurements()
    with qtbot.waitSignal(container._group_worker.finished, timeout=10000):
        pass

    # Check the output file was created
    expected_output = (
        test_data_path.parent / 'measure_props_Labels_grouped.csv'
    )
    assert expected_output.exists()

    # With pivot_wider=True (default) and label_name in grouping,
    # the result has MultiIndex columns when read back
    grouped_df = pd.read_csv(expected_output, header=[0, 1])
    # Columns are multi-index due to pivoting by label_name
    assert 'id' in [col[0] for col in grouped_df.columns]
    assert 'label_count' in [col[0] for col in grouped_df.columns]


def test_group_measurements_with_agg(qtbot, tmp_path):
    import shutil

    container = MeasureContainer()
    # Copy test data to tmp_path to avoid writing artifacts to source tree
    source_path = pathlib.Path(r'tests/resources/measure_props_Labels.csv')
    test_data_path = tmp_path / source_path.name
    shutil.copy(source_path, test_data_path)

    container._measured_data_path.value = test_data_path
    container._grouping_cols.value = [
        'label_name',
        'id',
        'intensity_max-Labels',
    ]
    container._agg_cols.value = ['area']
    container._agg_funcs.value = ['mean']
    container._pivot_wider.value = False

    # group_measurements is now threaded
    container.group_measurements()
    with qtbot.waitSignal(container._group_worker.finished, timeout=10000):
        pass

    # Check the output file was created
    expected_output = (
        test_data_path.parent / 'measure_props_Labels_grouped.csv'
    )
    assert expected_output.exists()

    grouped_df = pd.read_csv(expected_output)
    assert list(grouped_df.columns) == [
        'label_name',
        'id',
        'intensity_max-Labels',
        'label_count',
        'area_mean',
    ]


def test_measure_button_toggle_state(tmp_path, qtbot):
    """Test that measure button toggles between Measure/Cancel states."""
    container = MeasureContainer()
    label_directory = pathlib.Path('tests/resources/Workflow/Labels')
    output_folder = tmp_path / 'Output'
    output_folder.mkdir()

    container._label_directory.value = label_directory
    container._label_images.value = 'Labels: Labels'
    container._output_directory.value = output_folder

    # Initially button should show "Measure"
    assert container._measure_button.text == 'Measure'

    # Start measurement
    container.batch_measure()

    # Button should show "Cancel" while running
    assert container._measure_button.text == 'Cancel'

    # Wait for completion
    qtbot.waitUntil(
        lambda: (
            container._batch_runner is None
            or not container._batch_runner.is_running
        ),
        timeout=60000,
    )

    # Button should show "Measure" again after completion
    assert container._measure_button.text == 'Measure'


def test_measure_cancel(tmp_path, qtbot):
    """Test that measurement can be cancelled."""
    container = MeasureContainer()
    # Use Measure/Labels which has multiple files
    label_directory = pathlib.Path('tests/resources/Measure/Labels')
    output_folder = tmp_path / 'Output'
    output_folder.mkdir()

    container._label_directory.value = label_directory
    container._label_images.value = 'Labels: DAPI'
    container._output_directory.value = output_folder

    # Start measurement
    container.batch_measure()

    # Wait briefly then cancel
    qtbot.wait(100)

    # Cancel via button handler
    container._on_measure_button_clicked()

    # Wait for cancellation
    qtbot.waitUntil(
        lambda: (
            container._batch_runner is None
            or not container._batch_runner.is_running
        ),
        timeout=10000,
    )

    # Button should show "Measure" after cancellation
    assert container._measure_button.text == 'Measure'


def test_batch_runner_initialization():
    """Test that BatchRunner is initialized with correct callbacks."""
    container = MeasureContainer()

    # BatchRunner should be initialized during __init__
    assert container._batch_runner is not None
    # Verify on_start callback is configured
    assert container._batch_runner._on_start is not None


@pytest.mark.parametrize('with_image', [True, False])
def test_batch_measure_labels_stored_in_ome_zarr(tmp_path, qtbot, with_image):
    """Labels saved in the image's OME-Zarr, or in one of their own."""
    attrs = {
        'axis_labels': ('Y', 'X'),
        'scale': (0.5, 0.5),
        'units': ('micrometer', 'micrometer'),
    }
    labels = np.zeros((16, 16), dtype=np.int32)
    labels[2:4, 2:4] = 1
    labels[8:12, 8:12] = 2
    image = np.where(labels == 2, 50, 10).astype(np.uint16)
    image_layer = (image, {'name': 'dna', **attrs}, 'image')
    label_layer = (labels, {'name': 'nuclei', **attrs}, 'labels')
    images = tmp_path / 'images'
    folder = images if with_image else tmp_path / 'labels'
    for name in ('a.ome.zarr', 'b.ome.zarr'):
        if with_image:
            write_layers_to_ome_zarr(images / name, [image_layer, label_layer])
        else:
            write_layers_to_ome_zarr(images / name, [image_layer])
            write_layers_to_ome_zarr(folder / name, [label_layer])
    output = tmp_path / 'output'
    output.mkdir()

    container = MeasureContainer()
    container._label_directory.value = folder
    container._image_directory.value = images
    container._output_directory.value = output
    expected = ['Labels: dna'] if with_image else []
    assert list(container._label_images.choices) == [
        *expected,
        'Labels: nuclei',
    ]
    container._label_images.value = ['Labels: nuclei']
    container._intensity_images.value = ['Intensity: dna']
    container._prop.area.value = True
    container._prop.intensity_mean.value = True

    container.batch_measure()
    qtbot.waitUntil(
        lambda: not container._batch_runner.is_running, timeout=15000
    )

    (csv,) = output.glob('*.csv')
    df = pd.read_csv(csv)
    assert list(df['label']) == [1, 2, 1, 2]
    assert list(df['area']) == [1.0, 4.0] * 2
    assert list(df.filter(like='intensity_mean').iloc[:, 0]) == [10, 50] * 2


def test_batch_measure_matches_other_extensions(tmp_path, qtbot):
    """The labels cells.tiff belong to the image cells.ome.tif."""
    images, labels, output = (tmp_path / n for n in ('im', 'lb', 'out'))
    for folder in (images, labels, output):
        folder.mkdir()
    data = np.zeros((16, 16), dtype=np.uint8)
    data[2:6, 2:6] = 1
    OmeTiffWriter.save(data, labels / 'cells.tiff', channel_names=['L'])
    OmeTiffWriter.save(data * 7, images / 'cells.ome.tif', channel_names=['I'])
    container = MeasureContainer()
    container._label_directory.value = labels
    container._image_directory.value = images
    container._output_directory.value = output
    container._label_images.value = ['Labels: L']
    container._intensity_images.value = ['Intensity: I']
    container._prop.intensity_mean.value = True

    container.batch_measure()
    qtbot.waitUntil(
        lambda: not container._batch_runner.is_running, timeout=15000
    )

    df = pd.read_csv(output / 'measure_props_L.csv')
    assert list(df.filter(like='intensity_mean').iloc[:, 0]) == [7]


def test_batch_measure_refuses_two_files_for_one_image(tmp_path):
    for name in ('cells.tiff', 'cells.ome.tif', 'other.tiff'):
        OmeTiffWriter.save(np.ones((4, 4), np.uint8), tmp_path / name)
    container = MeasureContainer()
    container._label_directory.value = tmp_path
    with pytest.raises(ValueError, match=r'cells\S+ and cells\S+\.$'):
        container.batch_measure()


def test_directory_without_images(tmp_path, monkeypatch):
    messages = []
    monkeypatch.setattr(
        'napari.utils.notifications.show_warning', messages.append
    )
    container = MeasureContainer()
    resources = pathlib.Path('tests/resources/Workflow')
    container._image_directory.value = resources / 'Images'
    container._label_directory.value = resources / 'Labels'
    assert messages == []

    # the choices of the earlier directories go away
    container._image_directory.value = tmp_path
    assert container._intensity_images.choices == (None, 'Labels: Labels')
    container._label_directory.value = tmp_path
    assert container._label_images.choices == ()
    assert container._intensity_images.choices == (None,)
    assert messages == [f'No images found in {tmp_path}.'] * 2


@pytest.fixture
def measure_folders(tmp_path):
    """Folders with a zarr of an image and labels, and a region as TIFF."""
    attrs = {
        'axis_labels': ('Y', 'X'),
        'scale': (1.0, 1.0),
        'units': ('micrometer', 'micrometer'),
    }
    labels = np.zeros((16, 16), dtype=np.int32)
    labels[2:6, 2:6] = 1
    image = np.where(labels, 7, 0).astype(np.uint16)
    write_layers_to_ome_zarr(
        tmp_path / 'images' / 'cells.ome.zarr',
        [
            (image, {'name': 'dna', **attrs}, 'image'),
            (labels, {'name': 'nuclei', **attrs}, 'labels'),
        ],
    )
    (tmp_path / 'regions').mkdir()
    OmeTiffWriter.save(
        image * 2, tmp_path / 'regions' / 'cells.tiff', channel_names=['R']
    )
    return tmp_path


def measure(folders, intensity_channels, **directories):
    (df,) = measure_single_file(
        file=folders / 'images' / 'cells.ome.zarr',
        label_dir=folders / 'images',
        image_dir=directories.get('image_dir'),
        region_dir=directories.get('region_dir'),
        label_channels=['Labels: nuclei'],
        intensity_channels=intensity_channels,
        squeezed_dims='YX',
        properties=['area', 'intensity_mean'],
        props_scale=(1, 1),
        id_regex_dict=None,
        tx_id=None,
        tx_dict=None,
        tx_n_well=None,
    )
    return df


def test_measure_single_file_reads_each_source(measure_folders):
    df = measure(
        measure_folders,
        ['Labels: nuclei', 'Intensity: dna', 'Region: R'],
        image_dir=measure_folders / 'images',
        region_dir=measure_folders / 'regions',
    )
    assert list(df['area']) == [16]
    means = df.filter(like='intensity_mean')
    assert sorted(means.iloc[0]) == [1, 7, 14]


@pytest.mark.parametrize('channel', ['Intensity: dna', 'Region: R'])
def test_measure_single_file_needs_the_directory(measure_folders, channel):
    with pytest.raises(ValueError, match='image directory was provided'):
        measure(measure_folders, [channel])


def test_read_by_name_errors(measure_folders):
    img = nImage(measure_folders / 'images' / 'cells.ome.zarr')
    with pytest.raises(ValueError, match='axons is not in'):
        _read_by_name(img, 'axons', 'YX')
    with pytest.raises(ValueError, match='dimensions YX, not ZYX'):
        _read_by_name(img, 'nuclei', 'ZYX')
