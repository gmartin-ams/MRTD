"""MRTD / SBIR engineering simulator. Run: streamlit run app.py."""
from copy import deepcopy
from io import StringIO
from pathlib import Path
from secrets import randbits
from time import monotonic
import json
import importlib
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
import streamlit.components.v1 as components

# Streamlit reruns this script after deployment but can retain imported modules.
# Refresh the previous thermal-ramp model before reading the new configuration.
import mrtd.model as model_module
if getattr(model_module, "RUNTIME_REVISION", None) != 2:
    importlib.reload(model_module)
from mrtd.model import Simulator, active_slots, batch, config_id, contrast_from_temperature, display_defaults, frequency, live_preparation_window, load_config, validate
from mrtd.aperture import render_open_aperture
from mrtd.analysis import THRESHOLD_COLUMNS, import_atlas, import_thresholds, pair_thresholds, sequence_stats, timing_summary
from mrtd.view import animation_html, schematic, shutter_panel_html
from mrtd.noise import NOISE_RATE_HZ

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title="MRTD | Digital Engineering Simulator", page_icon="▥", layout="wide")
st.markdown('''<style>
.block-container{max-width:1440px;padding-top:3.1rem;padding-bottom:3rem}
[data-testid="stSidebar"]{border-right:1px solid #30435a}
[data-testid="stMetric"]{border:1px solid #30435a;background:#132338;border-radius:12px;padding:13px 15px}
[data-testid="stMetricValue"]{font-size:1.55rem}
.atlas-brand{color:#42e4de;font-size:.85rem;letter-spacing:.19em;font-weight:750}
.atlas-title{font-size:clamp(2rem,4vw,3.25rem);margin:.2em 0 .12em;font-weight:760;letter-spacing:-.05em}
.atlas-sub{color:#9fb2c7;margin:0 0 1.5rem}
</style>''', unsafe_allow_html=True)
ss = st.session_state
if "config" not in ss or "target_type" not in ss.config["slots"][0]:
    ss.config = display_defaults(load_config())
    ss.sim = Simulator(ss.config, 316)
    ss.live_records = []
    ss.events = []
    ss.thresholds = []
    ss.active = None
    ss.queue = []
    ss.batch_records = None
    ss.batch_meta = None
    ss.generation = 0
c = ss.config
c.setdefault("blackbody_temp_c",35.)
display_defaults(c)
# The model update only changes methods; preserve existing session records/state.
if ss.sim.__class__ is not Simulator:
    ss.sim.__class__ = Simulator
    display_defaults(ss.sim.c)
ss.sim.__dict__.setdefault("pending_live",None)
ss.setdefault("threshold_profiles",{})
ss.setdefault("auto_in_progress",False)
ss.setdefault("live_observer_screen",False)
ss.setdefault("live_profiles",{})
if ss.live_observer_screen:
    st.markdown('<style>[data-testid="stSidebar"],[data-testid="stSidebarCollapsedControl"], [data-testid="collapsedControl"]{display:none!important}</style>',unsafe_allow_html=True)


def title(heading, subtitle):
    st.markdown('<div class="atlas-brand">MRTD · DIGITAL ENGINEERING</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="atlas-title">{heading}</div><div class="atlas-sub">{subtitle}</div>', unsafe_allow_html=True)


def download(label, df, name):
    st.download_button(label, df.to_csv(index=False), name, "text/csv")


def snapshot(records, seed):
    return dict(data_source="synthetic", seed=seed, trials=len(records), config_id=config_id(c), parameters=c,
                trial_profiles=ss.live_profiles,
                atlas_reference_commit="3ff0be1673acc9b4b21f873eabc1ed5c00579246")


def slot_name(slot):
    p = c["slots"][slot-1]
    return f"{slot:02d} · {p['target_type']}" if p["target_type"] != "Four-bar" else f"{slot:02d} · {p['width_in']:.4f} in · {p['orientation']}"


def add_events(record):
    common = dict(trial=record["trial"], slot=record["slot"], delta_k=record["delta_k"], config_id=record["config_id"])
    ss.events.extend([
        dict(simulation_s=record["start_s"], event="Target requested", **common),
        dict(simulation_s=record["start_s"]+record["indexing_s"], event="Index settled", **common),
        dict(simulation_s=record["open_s"], event="Presentation opened" if record["presented"] else "Presentation inhibited / manual move", **common)])
    if record["end_s"] is not None:
        ss.events.append(dict(simulation_s=record["end_s"],event="Presentation ended",**common))


def begin(slot, contrast, present=True, observer="None"):
    run_config=deepcopy(c)
    run_config["blackbody_temp_c"]=float(ss.get("run_temperature",c["blackbody_temp_c"]))
    run_config["display_noise_pct"]=float(ss.get("run_noise",c["display_noise_pct"]))
    direction=ss.get("run_direction","As installed")
    if direction!="As installed":
        for plate in run_config["slots"]:
            if plate["target_type"]=="Four-bar":
                plate["orientation"]=direction
    validate(run_config)
    ss.sim.c=run_config
    ss.sim.profile_id=config_id(run_config)
    preparation=None
    if observer=="Live operator" and present:
        preparation=live_preparation_window(run_config,contrast,ss.sim.delta_k)
        if ss.auto_in_progress:
            if ss.get("live_prepare_window") is None:
                ss.live_prepare_window=preparation
            preparation=ss.live_prepare_window
        ss.live_observer_screen=True
    record = ss.sim.cycle(int(slot), float(contrast), present, observer == "Synthetic observer",preparation_window_s=preparation,live_operator=observer=="Live operator")
    record["response_source"] = observer
    ss.active = dict(record=record, config=run_config, wall_start=monotonic(), answered=False)
    ss.live_profiles[config_id(run_config)]=deepcopy(run_config)
    ss.generation += 1
    add_events(record)


with st.sidebar:
    st.markdown('<div class="atlas-brand">SBIR / MRTD</div>', unsafe_allow_html=True)
    st.subheader("Engineering simulator")
    page = st.radio("Workspace", ["Rig control", "MRTD thresholds", "Monte Carlo", "ATLAS comparison", "Hardware parameters"], label_visibility="collapsed")
    st.divider()
    st.caption(f"Model {c['model']} · 12 positions · Ø 76.2 mm")
    st.caption(f"Profile {config_id(c)}")
    st.info("Synthetic engineering scenarios. Configure your installed targets and timing before using a comparison.")


if page == "Rig control":
    if ss.live_observer_screen:
        st.caption("Observer session · report whether all four bars are resolvable")
    else:
        title("Mechanism control", "Twelve-position target wheel with fixed aperture and manually clocked four-bar plates.")
    with st.sidebar:
        st.subheader("Run controls")
        busy = ss.active is not None or bool(ss.queue)
        mode = st.radio("Operating mode", ["Single cycle", "Manual control", "Automatic randomized"], disabled=busy)
        if mode == "Automatic randomized":
            slot = None
            st.caption("Targets are chosen randomly from the installed four-bar plates.")
        else:
            slot = st.selectbox("Target slot", list(range(1,13)), format_func=slot_name, disabled=busy)
        setpoint = float(ss.get("run_temperature",c["blackbody_temp_c"]))
        temperature_min = max(-273.14,min(float(c["background_temp_c"])-50.,setpoint))
        temperature_max = max(float(c["background_temp_c"])+50.,setpoint)
        temperature = st.slider("Blackbody temperature (°C)", min_value=temperature_min, max_value=temperature_max, value=setpoint, step=.1, format="%.1f", disabled=busy,key="run_temperature")
        contrast=contrast_from_temperature(c,temperature)
        st.caption(f"Background {c['background_temp_c']:.3f} °C · ΔT {contrast:+.3f} K")
        noise = st.slider("Thermal image noise (%)",0.,5.,float(c["display_noise_pct"]),step=.1,disabled=busy,key="run_noise")
        observer = st.selectbox("Response mode", ["None", "Live operator", "Synthetic observer"], disabled=busy or mode == "Manual control")
        direction=st.selectbox("Bar direction for this run",["As installed","Vertical","Horizontal"],disabled=busy,key="run_direction",
                               help="H/V overrides represent manually clocking the four-bar plates before the run; no per-target motor is simulated.")
        count = st.number_input("Presentations", min_value=1, max_value=10000, value=10, disabled=busy or mode != "Automatic randomized")
        seed_mode = st.radio("Sequence seed", ["Fixed", "Random"], horizontal=True, disabled=busy)
        seed = st.number_input("Seed", 0, 4294967295, 316, disabled=busy)
        if st.button("Home wheel", disabled=busy, width="stretch"):
            duration = ss.sim.home()
            ss.events.append(dict(simulation_s=ss.sim.clock, event="Homing complete", duration_s=duration))
            st.success(f"Homed in {duration:.2f} modeled seconds.")
        needs_bars=observer=="Live operator" and mode=="Single cycle" and c["slots"][slot-1]["target_type"]!="Four-bar"
        if needs_bars:
            st.caption("Select a four-bar slot (4–12 in the default map) for a live resolution judgment.")
        if st.button("Start sequence" if mode == "Automatic randomized" else "Run presentation" if mode == "Single cycle" else "Index with presentation blocked", type="primary", disabled=busy or needs_bars or (not ss.sim.homed and mode != "Automatic randomized"), width="stretch"):
            chosen_seed = int(seed) if seed_mode == "Fixed" else randbits(32)
            if mode == "Automatic randomized":
                ss.sim = Simulator(c, chosen_seed)
                ss.sim.home()
                ss.events.append(dict(simulation_s=ss.sim.clock,event="Automatic sequence homed",seed=chosen_seed))
                rng = np.random.default_rng(chosen_seed)
                ss.queue = [(int(x),contrast,True,observer) for x in rng.choice([p["slot"] for p in active_slots(c)], int(count))]
                ss.run_start = monotonic()
                ss.run_seed = chosen_seed
                ss.run_requested = int(count)
                ss.run_record_start = len(ss.live_records)
                ss.auto_in_progress = True
                ss.live_prepare_window = None
                ss.pop("run_results",None)
                begin(*ss.queue.pop(0))
            else:
                begin(slot,contrast,mode != "Manual control",observer if mode != "Manual control" else "None")
            st.rerun()
        if st.button("Stop after current presentation", disabled=not busy, width="stretch"):
            ss.queue = []
            st.rerun()
        outside = st.slider("Outside-aperture visibility", 0, 100, 25)
        if st.button("Reset live session", disabled=busy, width="stretch"):
            ss.sim = Simulator(c, int(seed))
            ss.live_records, ss.events = [], []
            for key in ["run_start","run_seed","run_requested","run_record_start","run_results"]:
                ss.pop(key, None)
            st.rerun()
    if not ss.sim.homed and not ss.live_observer_screen:
        st.caption("Home the wheel to enable single and manual indexing. Automatic sequences home before starting.")

    @st.fragment(run_every=.2 if ss.active is not None else None)
    def rig_view():
        active = ss.active
        record = active["record"] if active else None
        elapsed = monotonic()-active["wall_start"] if active else 0.
        is_live = record and record["response_source"] == "Live operator" and record["presented"] and record["target_type"] == "Four-bar"
        if active:
            finished = record["trial_s"] is not None and elapsed >= record["trial_s"] and (not is_live or active["answered"])
            if finished:
                if is_live:
                    ss.events.append(dict(simulation_s=record["end_s"],event="Presentation ended",trial=record["trial"],slot=record["slot"]))
                ss.live_records.append(record.copy())
                ss.events.append(dict(simulation_s=record["trial_end_s"],event=f"Trial finished · {record['response_status']}",trial=record["trial"],slot=record["slot"]))
                ss.active = None
                if ss.queue:
                    begin(*ss.queue.pop(0))
                elif ss.auto_in_progress:
                    ss.run_results = dict(records=deepcopy(ss.live_records[ss.run_record_start:]),elapsed_s=monotonic()-ss.run_start,
                                          model_s=ss.sim.clock,seed=ss.run_seed,requested=ss.run_requested)
                    ss.auto_in_progress = False
                st.rerun()
        opening = record["open_s"]-record["start_s"] if record else 0.
        visible = bool(record and record["presented"] and elapsed>=opening and
                       ((is_live and not active["answered"]) or (record["presentation_s"] is not None and elapsed<opening+record["presentation_s"])))
        display_config=active.get("config",c) if active else c
        display_defaults(display_config)
        p=display_config["slots"][record["slot"]-1] if record else c["slots"][0]
        noise_seed=record["display_noise_seed"] if record else 316
        noise_frame=max(0,int((elapsed-opening)*NOISE_RATE_HZ))

        def responses():
            if is_live and not active["answered"]:
                st.caption("Resolve all four bars. The shutter stays open until you answer.")
                for answer,column in zip([True,False],st.columns(2)):
                    if column.button("Resolved" if answer else "Unresolved",disabled=elapsed<opening,key=f"answer-{answer}",width="stretch"):
                        latency = monotonic()-active["wall_start"]-opening
                        ss.sim.finish_live(record,latency,answer)
                        active["answered"] = True
                        st.rerun()
            elif is_live and active["answered"]:
                st.caption("Response recorded.")

        live_view=ss.live_observer_screen or (not active and observer=="Live operator" and not ss.live_records)

        def aperture(state,key):
            if state=="open":
                render_open_aperture(display_config,p,record["delta_k"],noise_seed,f"{ss.generation}:{record['seed']}:{record['trial']}",key=key)
            else:
                st.markdown(shutter_panel_html(display_config,p,0.,state=state),unsafe_allow_html=True)

        if live_view:
            state="open" if visible else "preparing" if active and elapsed<opening else "closed" if active else "complete" if ss.live_observer_screen else "ready"
            aperture(state,"live-aperture")
            responses()
            if active and st.button("End session",key="observer-stop",disabled=elapsed<opening):
                ss.queue=[]
                if is_live and not active["answered"]:
                    ss.sim.finish_live(record,max(0.,monotonic()-active["wall_start"]-opening),cancelled=True)
                    active["answered"]=True
                st.rerun()
            if ss.live_observer_screen and not active and st.button("Return to operator setup"):
                ss.live_observer_screen=False
                st.rerun()
            # No slot/timing/log/parameter payload is rendered in the live observer screen.
            return

        a,b,d,e = st.columns(4)
        a.metric("Wheel position", f"{record['slot']:02d}" if record else "Home / idle")
        b.metric("Index + settle", f"{record['indexing_s']:.2f} s" if record else "—")
        d.metric("Presentation",f"{record['presentation_s']:.2f} s" if record and record['presentation_s'] is not None else "Until answer" if record else "—")
        e.metric("Queued", len(ss.queue))
        left,right = st.columns([1.8,1])
        with left:
            if active:
                components.html(animation_html(display_config, record), height=440)
            else:
                selected = int(round((-ss.sim.angle % 360)/30)) % 12 + 1
                st.plotly_chart(schematic(c,ss.sim.angle,selected,False,outside),width="stretch")
            st.caption("Carrier pitch circle is schematic. Indexing uses 30° slot spacing; each installed plate retains its clocking.")
        with right:
            st.subheader("Observer aperture")
            state="open" if visible else "preparing" if active and elapsed<opening else "closed" if active else "ready"
            aperture(state,"engineering-aperture")
            st.caption("TOD temperature display curve and colors. Seeded 36×32 noise runs on the browser clock at 12 Hz; synthetic scoring is independent of display grain.")
            responses()
            if record and record["target_type"] != "Four-bar":
                st.caption("Setup target: displayed but excluded from MRTD observer scoring. NUC, NETD, and SiTF measurement algorithms are outside this simulator.")
            elif record and record["response_source"] == "Synthetic observer":
                st.caption("Synthetic result is revealed when the presentation finishes.")
        if ss.live_records:
            df = pd.DataFrame(ss.live_records)
            st.subheader("Live trial records")
            st.dataframe(df.tail(15),hide_index=True,width="stretch")
            download("Download live trials",df,"mrtd_live_trials.csv")
        if ss.events:
            with st.expander("Event log"):
                df = pd.DataFrame(ss.events)
                st.dataframe(df.tail(30),hide_index=True,width="stretch")
                download("Download event log",df,"mrtd_events.csv")
        if "run_results" in ss and ss.active is None and not ss.queue:
            results = ss.run_results
            subset = results["records"]
            st.subheader("Sequence results")
            st.write(f"{len(subset)} / {results['requested']} completed · Seed {results['seed']}")
            st.caption(f"Modeled duration {results['model_s']:.2f} s including homing · elapsed browser session {results['elapsed_s']:.2f} s.")
            answered = [r for r in subset if r["response_status"] == "answered"]
            presented = [r for r in subset if r["presented"] and r["response_status"]!="cancelled"]
            if any(r["response_source"] != "None" for r in subset):
                a,b,d=st.columns(3)
                a.metric("Resolved / presented",f"{sum(bool(r['resolved']) for r in answered)} / {len(presented)}")
                b.metric("Timeouts",sum(r["response_status"] == "timed out" for r in subset))
                d.metric("Mean answer latency",f"{np.mean([r['response_time_s'] for r in answered]):.2f} s" if answered else "—")
                st.caption(f"Cancelled presentations: {sum(r['response_status']=='cancelled' for r in subset)}; excluded from resolved/presented counts.")
        st.download_button("Download live parameters",json.dumps(snapshot(ss.live_records,ss.sim.seed),indent=2),"mrtd_live_parameters.json","application/json")
    rig_view()

elif page == "MRTD thresholds":
    title("MRTD thresholds", "Record the contrast at which all four bars become resolvable, separately for each polarity.")
    st.info("Screen demonstration records describe this illustration. Use external bench entry or CSV import for measured instrument thresholds.")
    with st.expander("How to run the comparison"):
        st.markdown("1. Match ATLAS blackbody setpoints, background temperature, noise strength, exposure duration and observer conditions. Use **Rig control → Automatic randomized → Live operator** for the aperture-only observer screen.\n2. At each fixed setpoint, collect resolved/unresolved reports across randomized four-bar plates. Use the same settings with **Synthetic observer** to inspect the mechanism and obtain illustrative modeled responses.\n3. A fixed-temperature batch is a matched-condition visibility test. To form an MRTD curve, separately find the lowest resolvable positive and negative contrast at each plate frequency; retain observer/run/repeat IDs and record both thresholds below.\n4. Pair the signed thresholds and repeat across frequencies and observers. Keep display demonstrations separate from measured bench data.")
        st.markdown("[SBIR manual and slew MRTD methods](https://sbir.com/PDFs/SPIE-Std-Products-Publications/An%20alternate%20method%20for%20performing%20MRTD%20measurements.pdf)")
    col1,col2 = st.columns([1,1.4])
    with col1:
        slot = st.selectbox("Four-bar plate",[s["slot"] for s in active_slots(c)],format_func=slot_name)
        plate = c["slots"][slot-1]
        dt = st.number_input("Signed threshold ΔT (K)",min_value=-50.,max_value=50.,value=.1,step=.005,format="%.4f")
        threshold_noise = st.slider("Threshold image noise (%)",0.0,5.0,float(c["display_noise_pct"]),step=0.1,key="threshold_noise")
        threshold_config = deepcopy(c)
        threshold_config["display_noise_pct"] = threshold_noise
        origin = st.radio("Record source",["Screen demonstration","External bench measurement"])
        run = st.text_input("Run / protocol ID", "MRTD-001")
        observer_id = st.text_input("Observer ID", "observer-1")
        repeat = st.number_input("Repeat",1,10000,1)
        if st.button("Record threshold",type="primary"):
            row = dict(run_id=run,observer_id=observer_id,repeat=repeat,slot=slot,
                       bar_width_in=plate["width_in"],orientation=plate["orientation"],
                       spatial_frequency_cyc_mrad=frequency(plate["width_in"],c["collimator_focal_length_mm"]),
                       background_temp_c=c["background_temp_c"],delta_k=dt,
                       data_source="measured" if origin == "External bench measurement" else "screen demonstration",config_id=config_id(threshold_config))
            try:
                checked = import_thresholds(StringIO(pd.DataFrame(ss.thresholds+[row]).to_csv(index=False)))
                ss.thresholds = checked.to_dict("records")
                ss.threshold_profiles[config_id(threshold_config)] = deepcopy(threshold_config)
                st.success("Threshold recorded.")
            except (ValueError,TypeError) as exc:
                st.error(str(exc))
    with col2:
        render_open_aperture(threshold_config,plate,dt,316,"threshold-preview",key="threshold-aperture")
        st.caption(f"Blackbody {c['background_temp_c']+dt:.4f} °C · background {c['background_temp_c']:.3f} °C · display noise {threshold_noise:.1f}%")
        st.metric("Spatial frequency",f"{frequency(plate['width_in'],c['collimator_focal_length_mm']):.4f} cycles/mrad")
        st.caption(f"{frequency(plate['width_in'],c['collimator_focal_length_mm'])/c['sensor_nyquist_cyc_mrad']:.3f} × assumed UUT Nyquist ({c['sensor_nyquist_cyc_mrad']:.2f} cycles/mrad). Orientation describes bar direction; clocking is manual.")
    upload = st.file_uploader("Import threshold records",type="csv")
    st.download_button("Download empty threshold template",pd.DataFrame(columns=THRESHOLD_COLUMNS).to_csv(index=False),"mrtd_threshold_template.csv","text/csv")
    imported = None
    if upload is not None:
        try:
            imported = import_thresholds(upload)
        except (ValueError,TypeError,pd.errors.ParserError) as exc:
            st.error(str(exc))
    source = st.radio("Threshold dataset",["This session","Imported CSV"],horizontal=True)
    df = pd.DataFrame(ss.thresholds) if source == "This session" else imported
    if df is not None and not df.empty:
        pairs = pair_thresholds(df)
        a,b = st.columns(2)
        a.metric("Complete polarity pairs",int(pairs.complete_pair.sum()))
        b.metric("Incomplete pairs",int((~pairs.complete_pair).sum()))
        st.caption("MRTD = (|positive threshold| + |negative threshold|) / 2. Pairing requires identical run, observer, repeat, slot, geometry, background, source, and profile.")
        complete = pairs[pairs.complete_pair]
        if not complete.empty:
            chart = complete.copy()
            chart["series"] = chart.orientation+" · "+chart.data_source+" · "+chart.run_id+" · "+chart.observer_id+" · r"+chart["repeat"].astype(str)+" · "+chart.config_id
            st.plotly_chart(px.line(chart.sort_values("spatial_frequency_cyc_mrad"),x="spatial_frequency_cyc_mrad",y="mrtd_k",color="series",markers=True,
                                  labels={"spatial_frequency_cyc_mrad":"Spatial frequency (cycles/mrad)","mrtd_k":"MRTD (K)"}),width="stretch")
        st.dataframe(pairs,hide_index=True,width="stretch")
        download("Download thresholds",df,"mrtd_thresholds.csv")
        download("Download paired MRTD",pairs,"mrtd_paired_thresholds.csv")
        if source == "This session":
            st.download_button("Download threshold profiles",json.dumps(ss.threshold_profiles,indent=2),"mrtd_threshold_profiles.json","application/json")
        if source == "This session" and st.button("Remove last session threshold"):
            ss.thresholds.pop()
            st.rerun()

elif page == "Monte Carlo":
    title("Monte Carlo", "Reproducible wheel timing scenarios and illustrative resolved / unresolved responses.")
    with st.form("batch"):
        a,b,d = st.columns(3)
        count = a.number_input("Trial count",1,100000,1000)
        seed = b.number_input("Batch seed",0,4294967295,316)
        levels = d.text_input("Blackbody setpoints (°C), comma-separated","35, 30, 25")
        noise=st.slider("Batch thermal image noise (%)",0.,5.,float(c["display_noise_pct"]),step=.1)
        observer = st.checkbox("Simulate observer responses",value=True)
        run = st.form_submit_button("Run batch",type="primary")
    if run:
        try:
            temperatures = [float(x.strip()) for x in levels.split(",")]
            contrasts = [contrast_from_temperature(c,x) for x in temperatures]
            run_config=deepcopy(c)
            run_config["display_noise_pct"]=noise
            with st.spinner("Simulating"):
                ss.batch_records,ss.batch_meta = batch(run_config,int(seed),int(count),contrasts,observer)
                ss.pop("sensitivity",None)
        except (ValueError,TypeError) as exc:
            st.error(str(exc))
    if ss.batch_records is not None:
        df = pd.DataFrame(ss.batch_records)
        meta = ss.batch_meta
        a,b,d = st.columns(3)
        a.metric("Requests",len(df))
        b.metric("Total modeled time",f"{meta['total_s']:.2f} s")
        d.metric("Mean indexing",f"{df.indexing_s.mean():.3f} s")
        st.caption(f"Synthetic data · Seed {meta['seed']} · Profile {meta['config_id']} · Homing {meta['homing_s']:.2f} s included in total only.")
        st.dataframe(timing_summary(df),hide_index=True,width="stretch")
        a,b = st.columns(2)
        a.plotly_chart(px.histogram(df,x="indexing_s",nbins=35),width="stretch")
        b.plotly_chart(px.bar(df.slot.value_counts().sort_index().rename_axis("Slot").reset_index(name="Requests"),x="Slot",y="Requests"),width="stretch")
        if df.response_status.ne("not requested").any():
            groups = []
            for dt,g in df.groupby("delta_k"):
                presented = g[g.presented]
                answered = presented[presented.response_status == "answered"]
                groups.append(dict(blackbody_temp_c=meta["parameters"]["background_temp_c"]+dt,delta_k=dt,presented=len(presented),answered=len(answered),timeouts=int((presented.response_status == "timed out").sum()),
                                   resolved_fraction_all_presented=float(presented.resolved.fillna(False).astype(bool).sum()/len(presented)) if len(presented) else None,
                                   median_answer_s=answered.response_time_s.median()))
            st.subheader("Synthetic observer")
            st.dataframe(pd.DataFrame(groups),hide_index=True,width="stretch")
            st.caption("Resolved fraction is a yes/no report, not TOD classification accuracy. Timeouts are included as unresolved; inhibited presentations are excluded.")
        repeats = int(df.slot.eq(df.slot.shift()).sum())
        st.caption(f"Consecutive slot repeats: {repeats}. Repeated slots have no imposed dummy move. No SBIR anti-cue mechanism is assumed.")
        with st.expander("Sequence predictability and positioning spread"):
            st.dataframe(sequence_stats(df),hide_index=True,width="stretch")
            spread = df.groupby("slot").main_position_error_mm.agg(["count","mean","std"]).reset_index()
            st.dataframe(spread,hide_index=True,width="stretch")
            st.caption("Finite-sample descriptive entropy and scalar positioning spread; no independence test or verified SBIR uncertainty distribution is implied.")
        with st.expander("Timing sensitivity"):
            st.caption("One factor at a time at ±20%, using the batch seed and contrasts. Sensitivity excludes observer response waits and uses at most 2,000 requests per case.")
            if st.button("Run sensitivity scenarios"):
                result=[]
                config=meta["parameters"]
                for field in ["wheel_speed_deg_s","wheel_accel_deg_s2","settle_s"]:
                    for factor in [.8,1.2]:
                        changed=deepcopy(config)
                        changed[field]*=factor
                        rr,mm=batch(changed,meta["seed"],min(2000,len(df)),sorted(df.delta_k.unique().tolist()),False)
                        result.append(dict(parameter=field,factor=factor,value=changed[field],mean_cycle_s=float(np.mean([r["cycle_s"] for r in rr])),total_s=mm["total_s"]))
                ss.sensitivity=pd.DataFrame(result)
            if "sensitivity" in ss:
                st.dataframe(ss.sensitivity,hide_index=True,width="stretch")
                download("Download sensitivity",ss.sensitivity,"mrtd_sensitivity.csv")
        download("Download trials",df,"mrtd_synthetic_trials.csv")
        download("Download statistical report",timing_summary(df),"mrtd_statistical_report.csv")
        st.download_button("Download run parameters",json.dumps(meta,indent=2),"mrtd_run_parameters.json","application/json")

elif page == "ATLAS comparison":
    title("ATLAS comparison", "Compare shared timing definitions while preserving the different psychophysical tasks.")
    st.caption("ATLAS reference: gmartin-ams/atlas-tod @ 3ff0be1. Upload its Monte Carlo or live trial export.")
    upload = st.file_uploader("ATLAS trial CSV",type="csv")
    st.info("TOD orientation accuracy and MRTD threshold / resolved fraction measure different tasks. This workspace compares common durations only.")
    basis = st.radio("MRTD dataset",["Latest Monte Carlo","Live session"],horizontal=True)
    rows = ss.batch_records if basis == "Latest Monte Carlo" else ss.live_records
    confirmed = st.checkbox("I confirm matching timing boundaries, exposure durations, thermal setup, and comparable protocols.")
    st.caption("MRTD live cycle_s includes exposure until the observer answers; synthetic trials use a fixed exposure. Match the other system's exposure policy before interpreting timing differences. Blackbody temperature is assumed stabilized, with no thermal wait. MRTD includes blind_hold_s and any external gate travel; homing is separate.")
    if upload is not None:
        try:
            atlas = import_atlas(upload)
            if not rows:
                st.warning("Run an MRTD batch or live presentation first.")
            else:
                mrtd = pd.DataFrame(rows)
                common = ["indexing_s","presentation_s","cycle_s"]
                left = timing_summary(mrtd).query("metric in @common").assign(system="MRTD scenario")
                right = timing_summary(atlas).query("metric in @common").assign(system="ATLAS upload")
                st.dataframe(pd.concat([left,right]),hide_index=True,width="stretch")
                if confirmed:
                    comparison = left.merge(right,on="metric",suffixes=("_mrtd","_atlas"))
                    comparison["mean_difference_s"] = comparison.mean_mrtd-comparison.mean_atlas
                    comparison["relative_difference_pct"] = np.where(comparison.mean_atlas != 0,100*comparison.mean_difference_s/comparison.mean_atlas,np.nan)
                    st.dataframe(comparison[["metric","mean_mrtd","mean_atlas","mean_difference_s","relative_difference_pct"]],hide_index=True,width="stretch")
                    download("Download timing comparison",comparison,"mrtd_atlas_comparison.csv")
                else:
                    st.caption("Differences are shown after equivalence confirmation. Descriptive tables above retain each dataset’s own definition.")
        except (ValueError,TypeError,pd.errors.ParserError) as exc:
            st.error(str(exc))

else:
    title("Hardware parameters", "Published SBIR specifications and editable scenario assumptions.")
    tab1,tab2,tab3 = st.tabs(["Manufacturer specifications","Scenario assumptions","Model & methods"])
    with tab1:
        specs = json.loads((ROOT/"config/specs.json").read_text())
        selected = st.radio("Hardware profile",["316","316i"],horizontal=True,index=1 if c["model"] == "316i" else 0)
        st.dataframe(pd.DataFrame(specs["models"][selected]),hide_index=True,width="stretch")
        st.subheader("Target format")
        st.dataframe(pd.DataFrame(specs["target"]),hide_index=True,width="stretch")
        st.caption("Dimensions A–H follow each source’s diagram; they are not an interchangeable bounding box. See the source drawings for orientation and motor protrusions.")
        for source in specs["sources"]:
            st.markdown(f"[{source['title']}]({source['url']})")
        st.warning("Index time, motor RPM, acceleration, homing time, interface latency and statistical positioning distribution were not established by the public sources. Scenario values below require bench calibration.")
    with tab2:
        geometry=[]
        for plate in c["slots"]:
            f=frequency(plate["width_in"],c["collimator_focal_length_mm"]) if plate["target_type"] == "Four-bar" else None
            geometry.append(dict(**plate,spatial_frequency_cyc_mrad=f,nyquist_fraction=f/c["sensor_nyquist_cyc_mrad"] if f is not None else None))
        st.subheader("Installed target scenario")
        st.dataframe(pd.DataFrame(geometry),hide_index=True,width="stretch")
        download("Download target geometry",pd.DataFrame(geometry),"mrtd_target_geometry.csv")
        if ss.active or ss.queue:
            st.warning("Finish the active sequence before editing the profile.")
        else:
            st.caption("Default: your proposed 100-inch / 2540 mm layout. Slots 1–3 are setup targets; 4–12 are four-bar targets. UUT Nyquist defaults to an assumed 4.25 cycles/mrad. Crosshair overall length is an editable 1-inch display assumption; only its .010-inch line width was supplied.")
            with st.form("parameters"):
                edited = deepcopy(c)
                edited["model"] = st.selectbox("Model",["316","316i"],index=1 if c["model"] == "316i" else 0)
                edited["gate_enabled"] = st.checkbox("Include external presentation gate travel",value=c["gate_enabled"])
                fields = [k for k in c if k not in ("model","gate_enabled","slots")]
                columns = st.columns(3)
                for i,key in enumerate(fields):
                    edited[key] = columns[i%3].number_input(key.replace("_"," ").capitalize(),value=float(c[key]),format="%.6f")
                st.caption("Slot-map orientation describes the installed bar direction at the aperture. Changing H/V here represents manually reinstalling or clocking a plate.")
                table = st.data_editor(pd.DataFrame(c["slots"]),hide_index=True,num_rows="fixed",disabled=["slot"],
                    column_config={"target_type":st.column_config.SelectboxColumn(options=["Four-bar","Open aperture","Window","Crosshair","Blank"]),
                                   "orientation":st.column_config.SelectboxColumn(options=["Vertical","Horizontal","N/A"]),
                                   "width_in":st.column_config.NumberColumn("Feature width / side (in)",format="%.4f")},width="stretch")
                apply = st.form_submit_button("Apply profile and reset live rig",type="primary")
            if apply:
                try:
                    edited["slots"] = table.to_dict("records")
                    validate(edited)
                    ss.config = edited
                    ss.pop("run_temperature",None)
                    ss.pop("run_noise",None)
                    ss.sim = Simulator(edited,316)
                    ss.live_records,ss.events = [],[]
                    ss.active,ss.queue = None,[]
                    for key in ["run_start","run_seed","run_requested","run_record_start","run_results"]:
                        ss.pop(key,None)
                    st.rerun()
                except (ValueError,TypeError) as exc:
                    st.error(str(exc))
            st.download_button("Download current profile",json.dumps(c,indent=2),"mrtd_profile.json","application/json")
            profile_upload = st.file_uploader("Restore an exported profile",type="json")
            if profile_upload and st.button("Restore profile and reset live rig"):
                try:
                    restored = json.load(profile_upload)
                    restored.setdefault("blackbody_temp_c",35.)
                    display_defaults(restored)
                    validate(restored)
                    ss.config = restored
                    ss.pop("run_temperature",None)
                    ss.pop("run_noise",None)
                    ss.sim = Simulator(restored,316)
                    ss.live_records,ss.events,ss.active,ss.queue = [],[],None,[]
                    for key in ["run_start","run_seed","run_requested","run_record_start","run_results"]:
                        ss.pop(key,None)
                    st.rerun()
                except (ValueError,TypeError,KeyError) as exc:
                    st.error(f"Invalid profile: {exc}")
    with tab3:
        st.markdown((ROOT/"MODEL.md").read_text())
