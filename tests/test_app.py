from pathlib import Path
from time import monotonic
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1]/"app.py")


def boot():
    at = AppTest.from_file(APP,default_timeout=20).run()
    assert not at.exception
    return at


def test_deployment_refreshes_cached_thermal_model(monkeypatch):
    import mrtd.model as model
    def old_validate(config):
        # Removed from hardware.toml when thermal waits were eliminated.
        config["thermal_slew_k_s"]
    monkeypatch.delattr(model, "RUNTIME_REVISION")
    monkeypatch.setattr(model, "validate", old_validate)
    at = boot()
    assert model.RUNTIME_REVISION == 2
    next(b for b in at.sidebar.button if b.label=="Home wheel").click().run()
    next(b for b in at.sidebar.button if b.label=="Run presentation").click().run()
    assert not at.exception
    assert at.session_state['active']['record']['thermal_s'] == 0


def test_deployment_upgrades_existing_simulator_without_losing_records(monkeypatch):
    import mrtd.model as model
    at = boot()
    previous_class = at.session_state['sim'].__class__
    records = at.session_state['live_records']
    at.session_state['config']['thermal_slew_k_s'] = 1.0
    at.session_state['sim'].c['thermal_settle_s'] = 0.5
    monkeypatch.delattr(model, "RUNTIME_REVISION")
    at.run()
    assert not at.exception
    assert at.session_state['sim'].__class__ is model.Simulator
    assert at.session_state['sim'].__class__ is not previous_class
    assert at.session_state['live_records'] is records
    assert 'thermal_slew_k_s' not in at.session_state['config']
    assert 'thermal_settle_s' not in at.session_state['sim'].c


def test_all_workspaces_render():
    at=boot()
    for page in ["MRTD thresholds","Monte Carlo","ATLAS comparison","Hardware parameters","Rig control"]:
        at.sidebar.radio[0].set_value(page).run()
        assert not at.exception, page


def test_batch_and_manual_pair_workflow():
    at=boot()
    at.sidebar.radio[0].set_value("Monte Carlo").run()
    at.number_input[0].set_value(25)
    at.button[0].click().run()
    assert not at.exception
    assert len(at.session_state['batch_records'])==25
    at.sidebar.radio[0].set_value("MRTD thresholds").run()
    at.button[0].click().run()
    assert not at.exception
    at.number_input[0].set_value(-.2)
    at.button[0].click().run()
    assert not at.exception
    assert len(at.session_state['thresholds'])==2


def test_home_and_live_cycle():
    at=boot()
    next(b for b in at.sidebar.button if b.label=="Home wheel").click().run()
    assert not at.exception
    next(b for b in at.sidebar.button if b.label=="Run presentation").click().run()
    assert not at.exception
    assert at.session_state['active']['record']['presented']


def set_label(elements,label,value):
    next(e for e in elements if e.label==label).set_value(value)


def test_threshold_noise_slider_records_selected_profile():
    at=boot()
    at.sidebar.radio[0].set_value("MRTD thresholds").run()
    for strength in [0.0,5.0]:
        set_label(at.slider,"Threshold image noise (%)",strength)
        next(b for b in at.button if b.label=="Record threshold").click().run()
        assert not at.exception
        row=at.session_state['thresholds'][-1]
        profile=at.session_state['threshold_profiles'][row['config_id']]
        assert profile['display_noise_pct']==strength
    assert at.session_state['thresholds'][0]['config_id']!=at.session_state['thresholds'][1]['config_id']
    assert at.session_state['config']['display_noise_pct']==1.0


def test_live_screen_hides_mechanism_and_preserves_stimulus_settings():
    at=boot()
    set_label(at.sidebar.radio,"Operating mode","Automatic randomized")
    at.run()
    set_label(at.sidebar.selectbox,"Response mode","Live operator")
    set_label(at.sidebar.number_input,"Blackbody temperature (°C)",20.2)
    set_label(at.sidebar.slider,"Thermal image noise (%)",1.5)
    set_label(at.sidebar.number_input,"Presentations",2)
    next(b for b in at.sidebar.button if b.label=="Start sequence").click().run()
    assert not at.exception
    assert at.session_state['live_observer_screen']
    record=at.session_state['active']['record']
    assert record['response_source']=="Live operator"
    assert record['blackbody_temp_c']==20.2
    assert record['display_noise_pct']==1.5
    assert record['blind_hold_s']>=0
    assert len(at.metric)==0
    assert len(at.get('plotly_chart'))==0
    assert not any(b.label=="Download live trials" for b in at.button)
    markup="\n".join(m.value for m in at.markdown)
    assert 'Wheel turning' in markup
    assert 'Opaque shutter' in markup
    assert 'data:image' not in markup


def test_synthetic_screen_retains_engineering_metrics():
    at=boot()
    set_label(at.sidebar.selectbox,"Response mode","Synthetic observer")
    set_label(at.sidebar.number_input,"Blackbody temperature (°C)",20.2)
    next(b for b in at.sidebar.button if b.label=="Home wheel").click().run()
    next(b for b in at.sidebar.button if b.label=="Run presentation").click().run()
    assert not at.exception
    assert not at.session_state['live_observer_screen']
    assert any(m.label=="Wheel position" for m in at.metric)
    assert at.session_state['active']['record']['blackbody_temp_c']==20.2


def test_live_answer_completion_and_operator_return():
    at=boot()
    set_label(at.sidebar.radio,"Operating mode","Automatic randomized");at.run()
    set_label(at.sidebar.selectbox,"Response mode","Live operator")
    set_label(at.sidebar.number_input,"Blackbody temperature (°C)",20.2)
    set_label(at.sidebar.number_input,"Presentations",1)
    next(b for b in at.sidebar.button if b.label=="Start sequence").click().run()
    active=at.session_state['active']
    record=active['record']
    active['wall_start']=monotonic()-(record['open_s']-record['start_s'])-30
    at.run()
    assert at.session_state['active'] is not None
    assert at.session_state['active']['record']['response_status']=='awaiting answer'
    next(b for b in at.button if b.label=="Resolved").click().run()
    assert not at.exception
    assert at.session_state['active'] is None
    assert record['resolved'] is True
    assert record['presentation_s']>=30
    assert at.session_state['live_records'][-1]['response_status']=="answered"
    next(b for b in at.button if b.label=="Return to operator setup").click().run()
    assert not at.exception
    assert not at.session_state['live_observer_screen']
    assert any(m.label=="Wheel position" for m in at.metric)
    assert any(b.proto.label=="Download live trials" for b in at.get("download_button"))


def test_manual_horizontal_setup_is_exported():
    at=boot()
    set_label(at.sidebar.selectbox,'Bar direction for this run','Horizontal')
    next(b for b in at.sidebar.button if b.label=='Home wheel').click().run()
    set_label(at.sidebar.selectbox,'Target slot',4)
    next(b for b in at.sidebar.button if b.label=='Run presentation').click().run()
    assert not at.exception
    assert at.session_state['active']['record']['orientation']=='Horizontal'
    assert at.session_state['active']['config']['slots'][3]['orientation']=='Horizontal'
