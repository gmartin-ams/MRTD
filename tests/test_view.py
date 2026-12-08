import numpy as np
from mrtd.model import load_config
from mrtd.view import shutter_panel_html, target_rectangles, thermal_image
from mrtd.noise import noise_offsets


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


def test_closed_shutter_contains_no_target_or_mechanical_payload():
    c=load_config()
    for state in ["preparing","closed","ready","complete"]:
        a=shutter_panel_html(c,c["slots"][3],15,state=state)
        b=shutter_panel_html(c,c["slots"][11],-.1,state=state)
        assert a==b
        assert "data:image" not in a
        assert "<script" not in a
        assert "canvas" not in a
        assert "Slot" not in a
    assert "Wheel turning" in shutter_panel_html(c,c["slots"][3],.2,state="preparing")
    assert "Exposed thermal target" in shutter_panel_html(c,c["slots"][3],.2,state="open")


def test_noise_replay_and_refresh_are_independent_of_view():
    a=noise_offsets(316,0,1.)
    assert np.array_equal(a,noise_offsets(316,0,1.))
    assert not np.array_equal(a,noise_offsets(316,1,1.))
    assert np.max(np.abs(a))<=.01
    assert np.count_nonzero(noise_offsets(316,0,0.))==0
    c=load_config();p=c["slots"][3]
    assert not np.array_equal(np.array(thermal_image(c,p,.1,True,316,0)),np.array(thermal_image(c,p,.1,True,316,1)))
