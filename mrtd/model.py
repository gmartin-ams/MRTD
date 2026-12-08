"""Seeded scenario model. Published repeatability is never treated as a Gaussian sigma."""
from dataclasses import dataclass
from pathlib import Path
from math import exp, sqrt, isfinite
import hashlib
import json
import tomllib
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
POSITIONS = 12
APERTURE_MM = 76.2


def load_config():
    with (ROOT / "config/hardware.toml").open("rb") as f:
        return tomllib.load(f)


def display_defaults(c):
    """Migrate prior profiles from the stronger tanh display to the TOD display."""
    c.pop("display_contrast_scale_k",None)
    for key,value in dict(display_reference_temp_c=35.,display_reference_opacity_pct=5.,display_contrast_scale_c=7.).items():
        c.setdefault(key,value)
    return c


def config_id(config):
    return hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()[:16]


def frequency(width_in, focal_length_mm):
    """Small-angle cycles/mrad: f_col / (2000 * bar width_mm)."""
    return focal_length_mm / (2000 * width_in * 25.4)


def active_slots(config):
    return [s for s in config["slots"] if s["target_type"] == "Four-bar"]


def contrast_from_temperature(config, blackbody_temp_c):
    if not isfinite(blackbody_temp_c) or blackbody_temp_c <= -273.15:
        raise ValueError("Blackbody temperature must be finite and above absolute zero.")
    return float(blackbody_temp_c - config["background_temp_c"])


def live_preparation_window(config, contrast, previous_contrast=0.):
    """Common closed interval for a fixed-temperature live run, even on repeated slots."""
    motion = Motion(180., config["wheel_speed_deg_s"], config["wheel_accel_deg_s2"])
    thermal = abs(contrast-previous_contrast)/config["thermal_slew_k_s"]+config["thermal_settle_s"]
    return motion.duration + config["settle_s"] + thermal + (config["gate_open_s"] if config["gate_enabled"] else 0.)


def validate(c):
    positive = ["collimator_focal_length_mm", "wheel_speed_deg_s", "wheel_accel_deg_s2",
                "thermal_slew_k_s", "observer_latency_median_s", "response_timeout_s",
                "observer_base_threshold_k", "observer_frequency_scale_cyc_mrad",
                "observer_transition_k", "display_contrast_scale_c", "sensor_nyquist_cyc_mrad", "crosshair_length_in"]
    nonnegative = ["settle_s", "home_s", "gate_open_s", "gate_close_s", "clear_s",
                   "thermal_settle_s", "position_sigma_mm", "observer_latency_log_sigma",
                   "display_noise_pct", "display_reference_opacity_pct"]
    for k in positive + nonnegative + ["background_temp_c", "blackbody_temp_c", "display_reference_temp_c"]:
        if isinstance(c[k], bool) or not isinstance(c[k], (int, float)) or not isfinite(c[k]):
            raise ValueError(f"{k} must be finite.")
    if c["background_temp_c"] <= -273.15 or c["blackbody_temp_c"] <= -273.15:
        raise ValueError("Temperatures must be above absolute zero.")
    if c["display_reference_temp_c"]<=c["background_temp_c"] or c["display_reference_opacity_pct"]>100:
        raise ValueError("Display reference must exceed background; opacity must be 0–100%.")
    for k in positive:
        if c[k] <= 0:
            raise ValueError(f"{k} must be positive.")
    for k in nonnegative:
        if c[k] < 0:
            raise ValueError(f"{k} cannot be negative.")
    if c["clear_s"] <= 0 or c["display_noise_pct"] > 5:
        raise ValueError("Clear interval must be positive; display noise must be 0–5%.")
    for k in ["fault_probability", "observer_false_alarm", "observer_lapse"]:
        if not isfinite(c[k]) or not 0 <= c[k] <= 1:
            raise ValueError(f"{k} must be 0–1.")
    if c["observer_false_alarm"] + c["observer_lapse"] >= 1:
        raise ValueError("False-alarm and lapse probabilities must sum to less than 1.")
    if c["model"] not in ("316", "316i") or not isinstance(c["gate_enabled"], bool):
        raise ValueError("Choose 316 or 316i and a Boolean gate setting.")
    if len(c["slots"]) != 12 or [s["slot"] for s in c["slots"]] != list(range(1, 13)):
        raise ValueError("Slot map must contain slots 1–12 exactly once in order.")
    for s in c["slots"]:
        if s["target_type"] not in ("Four-bar", "Open aperture", "Window", "Crosshair", "Blank"):
            raise ValueError("Invalid target type.")
        if s["orientation"] not in ("Vertical", "Horizontal", "N/A"):
            raise ValueError("Choose Vertical, Horizontal, or N/A for each plate.")
        if s["target_type"] == "Four-bar" and s["orientation"] == "N/A":
            raise ValueError("Four-bar plates require a Vertical or Horizontal orientation.")
        if not isfinite(s["width_in"]):
            raise ValueError("Bar widths must be finite.")
        if s["target_type"] == "Four-bar" and not .0016 <= s["width_in"] <= .2724:
            raise ValueError("Size-3 single four-bar widths must be .0016–.2724 inches (SBIR Rev C).")
        if s["target_type"] == "Window" and not 0 < s["width_in"] <= 3 / sqrt(2):
            raise ValueError("Square windows must fit within the 3-inch aperture.")
        if s["target_type"] == "Open aperture" and s["width_in"] != 3:
            raise ValueError("The open aperture is 3 inches.")
        if s["target_type"] == "Crosshair" and not 0 < s["width_in"] <= c["crosshair_length_in"] <= 2.697:
            raise ValueError("Crosshair line width must fit its assumed length (at most 2.697 inches).")
    if not active_slots(c):
        raise ValueError("Install at least one four-bar plate.")


@dataclass(frozen=True)
class Motion:
    distance: float
    vmax: float
    accel: float

    @property
    def peak(self):
        return min(self.vmax, sqrt(abs(self.distance) * self.accel))

    @property
    def ramp(self):
        return self.peak / self.accel

    @property
    def duration(self):
        return 0.0 if not self.distance else 2 * self.ramp + max(0., (abs(self.distance) - self.peak**2 / self.accel) / self.peak)

    def position(self, t):
        t = min(max(0., t), self.duration)
        if t < self.ramp:
            x = .5 * self.accel * t*t
        elif t <= self.duration - self.ramp:
            x = .5 * self.accel * self.ramp**2 + self.peak * (t - self.ramp)
        else:
            x = abs(self.distance) - .5 * self.accel * (self.duration - t)**2
        return x if self.distance >= 0 else -x


def resolve_probability(c, freq, delta_k):
    threshold = c["observer_base_threshold_k"] * (1 + (freq / c["observer_frequency_scale_cyc_mrad"])**2)
    # Normalized logistic: exactly the configured false-alarm rate at zero contrast.
    def logistic(x):
        return 1 / (1 + exp(-max(-700., min(700., x))))
    z0 = logistic(-threshold / c["observer_transition_k"])
    z = logistic((abs(delta_k) - threshold) / c["observer_transition_k"])
    visibility = max(0., min(1., (z-z0) / (1-z0))) if z0 < 1 else 0.
    return c["observer_false_alarm"] + (1 - c["observer_lapse"] - c["observer_false_alarm"]) * visibility


class Simulator:
    def __init__(self, config, seed=316):
        validate(config)
        self.c = json.loads(json.dumps(config))
        self.profile_id = config_id(self.c)
        self.seed = int(seed)
        self.mechanical, self.observer, self.request = [np.random.default_rng(s) for s in np.random.SeedSequence(seed).spawn(3)]
        self.angle = 0.
        self.delta_k = 0.
        self.clock = 0.
        self.trial = 0
        self.homed = False
        self.pending_live = None

    def home(self):
        if self.pending_live is not None:
            raise ValueError("Answer or cancel the live presentation before homing.")
        self.angle = 0.
        self.clock += self.c["home_s"]
        self.homed = True
        return self.c["home_s"]

    def cycle(self, slot, delta_k, present=True, synthetic=False, *, preparation_window_s=None,live_operator=False):
        if self.pending_live is not None:
            raise ValueError("Answer or cancel the live presentation before indexing another target.")
        if not self.homed:
            raise ValueError("Home the wheel before indexing.")
        if not isinstance(slot, int) or not 1 <= slot <= 12 or not isfinite(delta_k):
            raise ValueError("Valid slot and finite contrast required.")
        if synthetic and live_operator:
            raise ValueError("Choose one observer mode per presentation.")
        c = self.c
        plate = c["slots"][slot-1]
        goal = -(slot-1) * 30.
        travel = (goal - self.angle + 180) % 360 - 180
        motion = Motion(travel, c["wheel_speed_deg_s"], c["wheel_accel_deg_s2"])
        start, start_angle = self.clock, self.angle
        index_s = motion.duration + c["settle_s"]
        # A serial model, intentionally explicit. No claim that this is the SBIR controller schedule.
        thermal_s = (abs(delta_k-self.delta_k) / c["thermal_slew_k_s"] + c["thermal_settle_s"]) if present else 0.
        fault = self.mechanical.random() < c["fault_probability"]
        presented = bool(present and not fault and plate["target_type"] != "Blank")
        open_s = c["gate_open_s"] if presented and c["gate_enabled"] else 0.
        close_s = c["gate_close_s"] if presented and c["gate_enabled"] else 0.
        clear_s = c["clear_s"] if presented else 0.
        natural_preparation = index_s + thermal_s + open_s
        if preparation_window_s is not None and (not isfinite(preparation_window_s) or preparation_window_s < 0):
            raise ValueError("Preparation window must be finite and nonnegative.")
        blind_hold = max(0., preparation_window_s-natural_preparation) if preparation_window_s is not None else 0.
        opening = start + natural_preparation + blind_hold
        end = opening + clear_s + close_s
        latency, resolved, probability, status = None, None, None, "not requested"
        scored = synthetic and presented and plate["target_type"] == "Four-bar"
        if scored:
            probability = resolve_probability(c, frequency(plate["width_in"], c["collimator_focal_length_mm"]), delta_k)
            sample = float(self.observer.lognormal(np.log(c["observer_latency_median_s"]), c["observer_latency_log_sigma"]))
            if sample <= c["response_timeout_s"]:
                latency, status = sample, "answered"
                resolved = bool(self.observer.random() < probability)
            else:
                status = "timed out"
        response_end = opening + (latency if latency is not None else c["response_timeout_s"]) if scored else end
        trial_end = max(end, response_end)
        self.trial += 1
        record = dict(trial=self.trial, seed=self.seed, config_id=self.profile_id, data_source="synthetic",
                      model=c["model"], slot=slot, target=slot, target_type=plate["target_type"], orientation=plate["orientation"],
                      bar_width_in=plate["width_in"] if plate["target_type"] == "Four-bar" else None,
                      feature_width_in=plate["width_in"], spatial_frequency_cyc_mrad=frequency(plate["width_in"], c["collimator_focal_length_mm"]) if plate["target_type"] == "Four-bar" else None,
                      delta_k=float(delta_k), background_temp_c=c["background_temp_c"],
                      blackbody_temp_c=c["background_temp_c"]+delta_k, travel_deg=abs(travel),
                      display_noise_pct=c["display_noise_pct"],
                      display_noise_seed=int(np.random.SeedSequence([self.seed,self.trial,0x544F44]).generate_state(1)[0]),
                      blind_hold_s=blind_hold, observer_view="aperture only" if preparation_window_s is not None else "engineering",
                      main_position_error_mm=float(self.mechanical.normal(0, c["position_sigma_mm"])),
                      motion_s=motion.duration, indexing_s=index_s, thermal_s=thermal_s,
                      presentation_s=clear_s, cycle_s=end-start, trial_s=trial_end-start,
                      start_s=start, open_s=opening, end_s=end, trial_end_s=trial_end,
                      presented=presented, interlock_fault=bool(fault), response_status=status,
                      resolved=resolved, response_time_s=latency, modeled_resolve_probability=probability,
                      start_angle=start_angle, end_angle=start_angle+travel,
                      gate_enabled=c["gate_enabled"])
        if live_operator and presented and plate["target_type"]=="Four-bar":
            record.update(presentation_s=None,cycle_s=None,trial_s=None,end_s=None,trial_end_s=None,
                          response_status="awaiting answer",exposure_policy="until answer")
            self.pending_live=record
            trial_end=opening
        else:
            record["exposure_policy"]="fixed duration"
        self.angle += travel
        if present:
            self.delta_k = float(delta_k)
        self.clock = trial_end
        return record

    def finish_live(self,record,latency_s,resolved=None,*,cancelled=False):
        """Close at the live answer, with no automatic exposure limit or response timeout."""
        if self.pending_live is not record or not isfinite(latency_s) or latency_s<0:
            raise ValueError("A pending live presentation and nonnegative latency are required.")
        if not cancelled and not isinstance(resolved,bool):
            raise ValueError("Choose resolved or unresolved.")
        close_s=self.c["gate_close_s"] if self.c["gate_enabled"] else 0.
        event_s=record["open_s"]+latency_s
        end=event_s+close_s
        record.update(presentation_s=latency_s,cycle_s=end-record["start_s"],trial_s=end-record["start_s"],
                      end_s=end,trial_end_s=end,response_event_s=event_s,
                      response_time_s=None if cancelled else latency_s,resolved=None if cancelled else resolved,
                      response_status="cancelled" if cancelled else "answered")
        self.clock=end
        self.pending_live=None
        return record


def batch(c, seed, count, contrasts, observer=False):
    if not 1 <= count <= 100000 or not contrasts or any(not isfinite(x) for x in contrasts):
        raise ValueError("Use 1–100,000 trials and finite contrasts.")
    sim = Simulator(c, seed)
    sim.home()
    slots = [s["slot"] for s in active_slots(c)]
    # Balanced contrast allocation; independent seeded shuffle. Slots are IID with replacement.
    levels = np.resize(np.asarray(contrasts, dtype=float), count)
    sim.request.shuffle(levels)
    records = [sim.cycle(int(sim.request.choice(slots)), float(d), synthetic=observer) for d in levels]
    return records, dict(seed=seed, trials=count, homing_s=c["home_s"], total_s=sim.clock,
                         blackbody_setpoints_c=[c["background_temp_c"]+x for x in contrasts],
                         display_noise_pct=c["display_noise_pct"], noise_affects_synthetic_scoring=False,
                         data_source="synthetic", config_id=config_id(c), parameters=c)
