from copy import deepcopy
from math import isclose
import numpy as np
import pytest
from mrtd.model import Motion, Simulator, batch, config_id, contrast_from_temperature, frequency, live_preparation_window, load_config, resolve_probability, validate


def test_published_study_geometry():
    assert frequency(.0565,762) == pytest.approx(.2654867,rel=1e-6)
    assert frequency(.0208,762) == pytest.approx(.7211538,rel=1e-6)


@pytest.mark.parametrize("distance",[0,1,-30,30,180,360])
def test_motion_integrates_to_goal(distance):
    p = Motion(distance,60,120)
    assert p.position(0) == 0
    assert p.position(p.duration+1) == pytest.approx(distance)
    samples = [p.position(t) for t in np.linspace(0,p.duration,100)]
    assert all(abs(x) <= abs(distance)+1e-9 for x in samples)
    assert all((b-a)*np.sign(distance) >= -1e-9 for a,b in zip(samples,samples[1:]))


def test_triangular_and_trapezoidal_times():
    assert Motion(10,60,120).duration == pytest.approx(2*np.sqrt(10/120))
    assert Motion(180,60,120).duration == pytest.approx(3.5)


def test_home_slot_alignment_and_repeat():
    s = Simulator(load_config())
    with pytest.raises(ValueError,match="Home"):
        s.cycle(1,.1)
    s.home()
    for slot in range(1,13):
        r = s.cycle(slot,.1)
        assert (r["end_angle"] + (slot-1)*30) % 360 == pytest.approx(0)
        assert r["travel_deg"] <= 180
    repeated = s.cycle(12,.1)
    assert repeated["travel_deg"] == 0
    assert repeated["indexing_s"] == s.c["settle_s"]


def test_timing_boundaries_and_gate():
    c = load_config()
    c["gate_enabled"] = True
    s = Simulator(c)
    s.home()
    r = s.cycle(2,-.2)
    assert r["cycle_s"] == pytest.approx(r["indexing_s"]+r["thermal_s"]+c["gate_open_s"]+c["clear_s"]+c["gate_close_s"])
    assert r["open_s"] == pytest.approx(r["start_s"]+r["indexing_s"]+r["thermal_s"]+c["gate_open_s"])
    assert r["blackbody_temp_c"] == pytest.approx(19.8)
    assert s.clock == pytest.approx(c["home_s"]+r["cycle_s"])


def test_inhibited_and_blank_presentations_are_unscored():
    c = load_config()
    c["fault_probability"] = 1
    s = Simulator(c)
    s.home()
    for slot in [1,9]:
        r = s.cycle(slot,.2,synthetic=True)
        assert not r["presented"]
        assert r["presentation_s"] == 0
        assert r["resolved"] is None


def test_manual_move_does_not_change_temperature():
    s = Simulator(load_config()); s.home()
    r = s.cycle(4,10,present=False)
    assert s.delta_k == 0
    assert r["thermal_s"] == 0
    assert r["cycle_s"] == pytest.approx(r["indexing_s"])


def test_observer_polarity_and_zero():
    c = load_config()
    assert resolve_probability(c,.5,0) == c["observer_false_alarm"]
    assert resolve_probability(c,.5,-.1) == resolve_probability(c,.5,.1)
    assert resolve_probability(c,.5,10) == pytest.approx(1-c["observer_lapse"])
    assert resolve_probability(c,.2,.2) > resolve_probability(c,2,.2)


def test_timeout_extends_trial_only():
    c = load_config()
    c["response_timeout_s"] = 4
    c["observer_latency_median_s"] = 100
    c["observer_latency_log_sigma"] = 0
    s = Simulator(c);s.home()
    r = s.cycle(4,.1,synthetic=True)
    assert r["response_status"] == "timed out"
    assert r["resolved"] is None
    assert r["trial_end_s"] == pytest.approx(r["open_s"]+4)
    assert r["trial_s"] > r["cycle_s"]


def test_reproducibility_and_independent_observer_stream():
    c = load_config()
    a,ma = batch(c,316,40,[-.1,.1],False)
    b,mb = batch(c,316,40,[-.1,.1],False)
    d,_ = batch(c,316,40,[-.1,.1],True)
    assert a == b and ma == mb
    assert [r["slot"] for r in a] == [r["slot"] for r in d]
    assert [r["main_position_error_mm"] for r in a] == [r["main_position_error_mm"] for r in d]
    assert sum(r["delta_k"] > 0 for r in a) == 20
    assert ma["total_s"] == pytest.approx(c["home_s"]+sum(r["trial_s"] for r in a))


@pytest.mark.parametrize("key,value",[("wheel_speed_deg_s",0),("position_sigma_mm",-.1),("background_temp_c",float('nan')),("observer_lapse",1)])
def test_invalid_profile(key,value):
    c = load_config(); c[key]=value
    with pytest.raises(ValueError):validate(c)


def test_width_limits_and_profile_hash():
    c = load_config(); d=deepcopy(c)
    assert config_id(c)==config_id(d)
    d["slots"][0]["width_in"] = .3
    assert config_id(c)!=config_id(d)
    with pytest.raises(ValueError):validate(d)


def test_user_100_inch_layout():
    c=load_config()
    assert c["collimator_focal_length_mm"]==2540
    assert [s["slot"] for s in c["slots"] if s["target_type"]=="Four-bar"]==list(range(4,13))
    expected=[.2,.4,.8,1.19904077,2,2.79329609,3.49650350,4.20168067,5]
    assert [frequency(p["width_in"],2540) for p in c["slots"][3:]]==pytest.approx(expected)


def test_setup_targets_present_but_never_scored():
    s=Simulator(load_config());s.home()
    for slot in [1,2,3]:
        r=s.cycle(slot,.1,synthetic=True)
        assert r["presented"]
        assert r["spatial_frequency_cyc_mrad"] is None
        assert r["modeled_resolve_probability"] is None
        assert r["response_status"]=="not requested"


def test_blank_target_is_inhibited():
    c=load_config()
    c["slots"][11].update(target_type="Blank",orientation="N/A",width_in=0)
    s=Simulator(c);s.home()
    assert not s.cycle(12,.2,synthetic=True)["presented"]


def test_absolute_setpoint_and_exported_noise():
    c=load_config()
    assert c["blackbody_temp_c"]==35.
    assert contrast_from_temperature(c,35.)==15.
    assert contrast_from_temperature(c,19.8)==pytest.approx(-.2)
    for bad in [float("nan"),float("inf"),-273.15]:
        with pytest.raises(ValueError):contrast_from_temperature(c,bad)
    s=Simulator(c);s.home()
    r=s.cycle(4,contrast_from_temperature(c,35.),synthetic=True)
    assert r["blackbody_temp_c"]==35.
    assert r["display_noise_pct"]==1.
    assert isinstance(r["display_noise_seed"],int)


def test_blind_preparation_hides_repeat_and_distance_timing():
    c=load_config();s=Simulator(c);s.home()
    contrast=contrast_from_temperature(c,20.2)
    window=live_preparation_window(c,contrast)
    records=[s.cycle(slot,contrast,preparation_window_s=window) for slot in [4,4,10,5]]
    for r in records:
        assert r["open_s"]-r["start_s"]==pytest.approx(window)
        assert r["cycle_s"]==pytest.approx(window+c["clear_s"])
        assert r["blind_hold_s"]>=0
        assert r["observer_view"]=="aperture only"
    assert records[1]["travel_deg"]==0
    assert records[1]["blind_hold_s"]>0
    assert records[2]["travel_deg"]==180


def test_synthetic_view_has_no_blind_timing_hold():
    s=Simulator(load_config());s.home()
    r=s.cycle(4,.2,synthetic=True)
    assert r["blind_hold_s"]==0
    assert r["observer_view"]=="engineering"


@pytest.mark.parametrize("temperature",[15.,24.,35.,60.])
def test_stabilized_blackbody_adds_no_wait_at_any_setpoint(temperature):
    c=load_config();s=Simulator(c);s.home()
    contrast=contrast_from_temperature(c,temperature)
    window=live_preparation_window(c,contrast)
    assert window==pytest.approx(3.6)
    r=s.cycle(4,contrast,preparation_window_s=window,live_operator=True)
    assert r['thermal_s']==0.
    assert r['open_s']-r['start_s']==pytest.approx(3.6)
    assert r['blackbody_temp_c']==temperature
    s.finish_live(r,1.,True)
    r=s.cycle(5,-contrast,synthetic=True)
    assert r['thermal_s']==0.
    assert r['open_s']-r['start_s']==pytest.approx(r['indexing_s'])


def test_live_exposure_is_pending_until_answer_without_timeout():
    c=load_config();s=Simulator(c);s.home()
    r=s.cycle(4,4,live_operator=True)
    assert r['presentation_s'] is None and r['end_s'] is None
    assert r['trial_s'] is None and r['response_status']=='awaiting answer'
    with pytest.raises(ValueError,match='Answer or cancel'):s.cycle(5,4)
    with pytest.raises(ValueError,match='Answer or cancel'):s.home()
    s.finish_live(r,60.,False)
    assert r['response_status']=='answered'
    assert r['resolved'] is False
    assert r['presentation_s']==60.
    assert r['response_time_s']>c['response_timeout_s']
    assert r['end_s']==pytest.approx(r['open_s']+60.)
    assert s.clock==r['trial_end_s']
    s.cycle(5,4)


def test_live_cancellation_is_separate_from_unresolved():
    c=load_config();c['gate_enabled']=True
    s=Simulator(c);s.home()
    r=s.cycle(4,4,live_operator=True)
    s.finish_live(r,3.,cancelled=True)
    assert r['response_status']=='cancelled'
    assert r['resolved'] is None and r['response_time_s'] is None
    assert r['end_s']==pytest.approx(r['open_s']+3+c['gate_close_s'])
