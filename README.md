# MRTD Digital Engineering Simulator

A Streamlit companion to ATLAS-TOD, using the same dark/cyan workspace layout for an SBIR Model 316 / 316i MRTD baseline.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Python 3.11+ is required. On Windows PowerShell activate with `.venv\Scripts\Activate.ps1`. Run verification with `python -m pytest -q`.

| Workspace | Purpose |
| --- | --- |
| Rig control | Home/index the 12-position wheel, animate a presentation, capture live resolved/unresolved reports, run seeded randomized sequences, and export trials/events. |
| MRTD thresholds | Record positive and negative contrast thresholds; pair compatible observations and plot MRTD versus spatial frequency. Import external bench data with the empty CSV template. |
| Monte Carlo | Run up to 100,000 synthetic requests; inspect timing, request frequencies, response reports and timeouts; export full parameters. |
| ATLAS comparison | Import an ATLAS trial CSV and compare common timing fields after confirming protocol equivalence. |
| Hardware parameters | Inspect source-linked 316/316i specifications, edit scenario inputs and installed slot maps, and export/restore profiles. |

Start with **Hardware parameters** and enter your installed bar widths, H/V orientations, collimator effective focal length, background, and measured timings. Published wheel specifications are separate from assumed scenario settings. The default is your proposed 100-inch collimator preset: three setup targets followed by nine four-bar plates. It is labeled as a user-proposed scenario; actual plate sizes are not determined by the wheel model number. Nyquist is an editable 4.25 cycles/mrad assumption. Setup plates are displayed without implementing NUC, NETD or SiTF measurement algorithms.

The 316 and 316i profiles preserve their documented dimensional differences. Position repeatability is a published bound, not the simulator's Gaussian positioning spread. Index speed, acceleration, homing and thermal timing require calibration. The wheel has no simulated powered target-rotation axis, X/Y stage, or built-in shutter. Optional external gate timing is available for matched exposure comparisons.

Read [MODEL.md](MODEL.md) for equations, field definitions and comparison limits. [SBIR_SPECS.md](SBIR_SPECS.md) explains the source evidence. The app is an engineering scenario tool and does not control hardware. Screen demonstrations and synthetic responses do not establish measured instrument MRTD. Download session records before closing the app or resetting the live profile.

For Streamlit Community Cloud, select this repository, the desired branch, and `app.py`; dependency installation uses `requirements.txt`. No credentials or external services are needed at runtime. Data remains session-local.

The `examples/` directory includes 256 seeded synthetic trials, parameters, statistical summary and an empty threshold template. Regenerate with `python -m examples.generate` from the repository root.

## Live and synthetic observer sessions

In Rig control, set **Blackbody temperature (°C)** and **Thermal image noise (%)**, choose the response mode, then run a presentation or randomized sequence. Startup defaults match ATLAS-TOD: 35 °C blackbody, 20 °C background and 1% display noise. The signed contrast is calculated from the two temperatures; the Monte Carlo workspace also accepts absolute blackbody setpoints.

**Live operator** starts an aperture-only observer screen. It hides the wheel, slot numbers, timing metrics, sidebar controls, logs and results during the session. The opaque shutter shows a generic **Wheel turning** cue throughout a common closed preparation interval, including repeated slots. This is a visual stand-in for an auditory cue, not actual audio or exact motor telemetry. The shutter stays open until the participant chooses Resolved or Unresolved. There is no automatic live timeout. End session cancels a presentation explicitly, without recording it as an unresolved judgment. At completion, use **Return to operator setup** to inspect and export the records.

**Synthetic observer** retains the full animated wheel and dedicated target display. Both display modes use TOD's opacity curve and colors: with a 20 °C background, opacity is 1.6% at 24 °C and 5% at 35 °C. Cold MRTD targets mirror the opacity magnitude with dark bars. Noise uses the seeded ATLAS 36×32 tile and nominal 12 Hz refresh, painted by a persistent browser canvas rather than server-replaced PNG frames. The closed shutter is a uniform opaque surface with no center seam. The synthetic response curve remains independent of this display-only noise, as in ATLAS; it is not an image-reading observer model.

For matched-condition comparison, match blackbody/background temperatures, noise strength, UUT optics and observer conditions, and explicitly account for exposure policy. Live trials now expose until an answer; fixed-duration synthetic/ATLAS trials have different timing boundaries. A fixed-setpoint run produces visibility reports; an MRTD curve requires separate positive and negative threshold estimates at each spatial frequency. The threshold workspace contains a short procedure and the SBIR methods reference. Live records identify additional closed-shutter waiting as `blind_hold_s`; account for this hold before interpreting timing differences against ATLAS.

**Bar direction for this run** selects As installed, Vertical or Horizontal. An override represents manually clocking all four-bar plates before the run; the nine-frequency default slot map remains unchanged. H/V runs are exported with their actual orientation and profile.

The blackbody is assumed already stabilized at its setpoint. Temperature changes affect contrast without adding ramp or thermal-settling waits. Live trials retain a constant mechanical preparation interval (3.6 seconds with default settings) to conceal slot movement timing.
