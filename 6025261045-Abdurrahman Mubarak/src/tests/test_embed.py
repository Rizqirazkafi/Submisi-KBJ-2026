"""Unit tests for `maf_ppvo.embed` against MATLAB R2025b golden outputs."""

from pathlib import Path
import numpy as np
import scipy.io

from maf_ppvo.embed import embed_data, secret_data_embedding

GOLDEN_DIR = Path(__file__).resolve().parent / "golden"


def test_secret_data_embedding_against_matlab():
    """Verify `secret_data_embedding` matches MATLAB `Secret_data_embedding.m` pixel-for-pixel."""
    map_data = scipy.io.loadmat(GOLDEN_DIR / "golden_mapping.mat")
    unit_data = scipy.io.loadmat(GOLDEN_DIR / "golden_unit_small.mat")

    mapList = map_data["mapList"]
    EC_List = list(map_data["EC_List"][0])
    ED_List = list(map_data["ED_List"][0])

    I_small = unit_data["I_small"]
    FE_s = unit_data["FE_s"].reshape(-1)
    FID_s = unit_data["FID_s"]
    FSig_s = unit_data["FSig_s"].reshape(-1)
    BE_s = unit_data["BE_s"].reshape(-1)
    BID_s = unit_data["BID_s"]
    BSig_s = unit_data["BSig_s"].reshape(-1)
    msg_s = unit_data["msg_s"].reshape(-1)

    st_s, num_s, ie_s = secret_data_embedding(
        I_small,
        FE_s,
        FID_s,
        BE_s,
        BID_s,
        mapList,
        EC_List,
        ED_List,
        FSig_s,
        BSig_s,
        15,
        msg=msg_s,
        fixedMapID=None,
    )

    assert np.array_equal(st_s, unit_data["st_s"])
    assert num_s == int(unit_data["num_s"].squeeze())

    expected_ie = unit_data["ie_s"][0, 0]
    assert ie_s.fn_end == int(expected_ie["fn_end"].squeeze())
    assert ie_s.bb_end == int(expected_ie["bb_end"].squeeze())
    assert ie_s.mapID == int(expected_ie["mapID"].squeeze())
    assert np.array_equal(ie_s.map, expected_ie["map"].reshape(-1))
    assert np.array_equal(ie_s.bits, expected_ie["bits"].reshape(-1))


def test_embed_data_small_against_matlab():
    """Verify `embed_data` on `I_small` with injected MATLAB bits matches MATLAB `Embed_data.m`."""
    unit_data = scipy.io.loadmat(GOLDEN_DIR / "golden_unit_small.mat")
    I_small = unit_data["I_small"]
    expected_stego = unit_data["stego_small"]
    expected_perf = unit_data["perf_small"]
    expected_side = unit_data["side_small"][0, 0]
    expected_layers = expected_side["layer"][0]

    # Inject the exact per-layer bits from MATLAB's rng(0) run (padded with 2 zeros to length Pylod+2)
    matlab_msgs = [
        np.concatenate([expected_layers[k]["bits"].reshape(-1), np.zeros(3)])
        for k in range(4)
    ]

    perf, stego, side = embed_data(I_small, 60, msg=matlab_msgs)

    assert np.array_equal(stego, expected_stego)
    assert np.array_equal(side.lmIdx, expected_side["lmIdx"].reshape(-1))
    assert np.array_equal(side.lmVal, expected_side["lmVal"].reshape(-1))
    assert perf[0, 0] == expected_perf[0, 0]  # Capacy
    assert np.isclose(perf[1, 0], expected_perf[1, 0], rtol=1e-12, atol=1e-12)  # SSIM
    assert np.isclose(perf[2, 0], expected_perf[2, 0], rtol=1e-12, atol=1e-12)  # PSNR
    assert perf[3, 0] == expected_perf[3, 0]  # BN

    for k in range(4):
        lyr = side.layer[k]
        exp_lyr = expected_layers[k]
        assert lyr.BN == int(exp_lyr["BN"].squeeze())
        assert lyr.BTP == int(exp_lyr["BTP"].squeeze())
        assert np.isclose(lyr.T, float(exp_lyr["T"].squeeze()), rtol=1e-12, atol=0.0)
        assert np.array_equal(lyr.a, exp_lyr["a"].reshape(-1))
        assert np.array_equal(lyr.last, exp_lyr["last"].reshape(-1))
        assert lyr.mapID == int(exp_lyr["mapID"].squeeze())
        assert np.array_equal(lyr.map, exp_lyr["map"].reshape(-1))
        assert np.array_equal(lyr.bits, exp_lyr["bits"].reshape(-1))


def test_full_stego_matrices_against_matlab_r2025b():
    """Verify full 512x512 stego matrices match MATLAB R2025b pixel-for-pixel (np.array_equal)."""
    full_stego_path = GOLDEN_DIR / "golden_full_stego.mat"
    if not full_stego_path.exists():
        return
    golden = scipy.io.loadmat(full_stego_path)
    rng_msgs = scipy.io.loadmat(GOLDEN_DIR / "golden_rng_msgs.mat")
    from run_experiments import load_matlab_test_multi_msgs
    from maf_ppvo.io_utils import imread_double
    from maf_ppvo.main import DEFAULT_CODE_DIR
    test_msgs = load_matlab_test_multi_msgs(GOLDEN_DIR)

    # 1. Barbara 10,000 bit (main.m)
    I_barb = imread_double(DEFAULT_CODE_DIR / "Barbara.bmp")
    msg_barb = [m.reshape(-1) for m in rng_msgs["msgs_single_10k"][0]]
    _, stego_barb, _ = embed_data(I_barb, 10000, msg=msg_barb)
    assert np.array_equal(stego_barb, golden["stego_barb_10k"])

    # 2. Airplane 10,000 bit (test_multi.m)
    I_air = imread_double(DEFAULT_CODE_DIR / "Airplane.bmp")
    _, stego_air_10k, _ = embed_data(I_air, 10000, msg=test_msgs[(0, 0)])
    assert np.array_equal(stego_air_10k, golden["stego_air_10k"])

    # 3. Airplane 20,000 bit (test_multi.m)
    _, stego_air_20k, _ = embed_data(I_air, 20000, msg=test_msgs[(0, 1)])
    assert np.array_equal(stego_air_20k, golden["stego_air_20k"])

    # 4. Boat 20,000 bit (test_multi.m)
    I_boat = imread_double(DEFAULT_CODE_DIR / "Boat.bmp")
    _, stego_boat_20k, _ = embed_data(I_boat, 20000, msg=test_msgs[(3, 1)])
    assert np.array_equal(stego_boat_20k, golden["stego_boat_20k"])


def test_layer_search_options_reversibility():
    """Verify proposed method H1 switches ('all', 'narrow') on I_small."""
    from maf_ppvo.config import AblationConfig
    from maf_ppvo.extract import extract_data

    unit_data = scipy.io.loadmat(GOLDEN_DIR / "golden_unit_small.mat")
    I_small = unit_data["I_small"]

    for mode in ("layer1", "all", "narrow"):
        cfg = AblationConfig(layer_search=mode, narrow_dn=8, narrow_dt=2)
        perf, stego, side = embed_data(I_small, 40, config=cfg)
        rec, bits = extract_data(stego, side, config=cfg)
        assert np.array_equal(rec, I_small), f"Reversibility failed for layer_search={mode}"
        assert len(side.layer) == 4
        assert "n_star_per_layer" in side.stats
        assert len(side.stats["n_star_per_layer"]) == 4


