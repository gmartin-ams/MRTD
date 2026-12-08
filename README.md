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
