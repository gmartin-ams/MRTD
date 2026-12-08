from pathlib import Path
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1]/"app.py")


def boot():
    at = AppTest.from_file(APP,default_timeout=20).run()
    assert not at.exception
    return at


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
