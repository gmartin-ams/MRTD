import numpy as np
from mrtd.model import load_config
from mrtd.view import target_rectangles, thermal_image


def test_four_bar_7_to_1_geometry():
    c=load_config();p=c["slots"][3]
    rectangles=target_rectangles(c,p)
    assert len(rectangles)==4
    for x0,y0,x1,y1 in rectangles:
        assert abs((y1-y0)/(x1-x0)-7)<1e-10


def test_signed_contrast_and_setup_masks():
    c=load_config();c["display_noise_pct"]=0
    for p in c["slots"][:4]:
        neutral=np.array(thermal_image(c,p,0))
        warm=np.array(thermal_image(c,p,1))
        cold=np.array(thermal_image(c,p,-1))
        assert np.any(warm>neutral)
        assert np.any(cold<neutral)
        assert not np.any(warm<neutral)
