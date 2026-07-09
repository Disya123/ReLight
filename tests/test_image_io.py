import numpy as np

from relight.io import image_io


def test_rgb_roundtrip(tmp_path):
    rgb = (np.random.rand(40, 60, 3).astype(np.float32))
    p = tmp_path / "x.png"
    image_io.save_rgb(p, rgb)
    back, size = image_io.load_rgb(p)
    assert size == (40, 60)
    assert back.shape == (40, 60, 3)
    # uint8 round-trip introduces <=1/255 error.
    assert np.abs(back - rgb).max() < 2.0 / 255.0


def test_depth16_roundtrip(tmp_path):
    depth = np.linspace(0, 1, 50 * 70, dtype=np.float32).reshape(50, 70)
    p = tmp_path / "d.png"
    image_io.save_depth16(p, depth)
    from PIL import Image
    arr = np.asarray(Image.open(p), dtype=np.uint16)
    assert arr.shape == (50, 70)
    # 16-bit quantization error is <= 1/65535.
    recovered = arr.astype(np.float32) / 65535.0
    assert np.abs(recovered - depth).max() < 2.0 / 65535.0


def test_resize_long_edge_no_upscale():
    rgb = np.zeros((10, 20, 3), dtype=np.float32)
    out = image_io.resize_long_edge(rgb, 100)
    assert out.shape[:2] == (10, 20)


def test_resize_long_edge_downscales():
    rgb = np.zeros((200, 400, 3), dtype=np.float32)
    out = image_io.resize_long_edge(rgb, 100)
    assert max(out.shape[:2]) <= 100
