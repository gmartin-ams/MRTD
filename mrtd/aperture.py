"""Persistent browser renderer: noise advances without Streamlit image replacements."""
from pathlib import Path
import streamlit.components.v1 as components
from .noise import NOISE_RATE_HZ
from .view import target_opacity,target_rectangles

_component=components.declare_component("mrtd_aperture",path=str(Path(__file__).with_name("aperture_component")))


def aperture_payload(c,plate,delta_k,seed,cycle_id):
    return dict(cycle_id=str(cycle_id),seed=int(seed),strength=c["display_noise_pct"]/100,
                rate=NOISE_RATE_HZ,opacity=target_opacity(c,delta_k),cold=delta_k<0,
                rectangles=target_rectangles(c,plate),horizontal=plate["orientation"]=="Horizontal",
                flood=plate["target_type"]=="Open aperture")


def render_open_aperture(c,plate,delta_k,seed,cycle_id,*,key):
    _component(payload=aperture_payload(c,plate,delta_k,seed,cycle_id),key=key,default=None)
