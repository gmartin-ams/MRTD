# Model and comparison methods

The app follows the Streamlit workspace structure of `gmartin-ams/atlas-tod` at commit `3ff0be1673acc9b4b21f873eabc1ed5c00579246`. This implementation models MRTD-specific four-bar plates and the SBIR wheel arrangement. It performs no hardware I/O.

## Evidence and scenario inputs

`config/specs.json` contains source-linked manufacturer specifications for the legacy 316 and Infinity 316i. The profiles retain their different depth codes and weights. Consult the corresponding diagram: dimensions A-H do not mean a single interchangeable envelope, and the motor adds protrusion. Exact inch-to-mm conversions can differ from the manufacturer's rounded centimetre values.

`config/hardware.toml` contains scenario inputs only. Public sources do not establish indexing speed, acceleration, homing duration, slew rate, settling time, faults, or a statistical positioning distribution. These defaults are illustrative and need bench calibration. Published repeatability better than 0.001 inch is retained as a bound. The independent Gaussian positioning spread in the scenario is not derived from that bound and is not a certification limit.

The wheel selects one of 12 fixed slots at 30-degree increments. It does not rotate individual targets with a motor or translate the rig in X/Y. Install or manually clock H/V plates before a run. The default is the user-proposed 100-inch (2540 mm) collimator preset: open aperture, 1-inch square window, .010-inch-line crosshair, and nine vertical four-bar plates in slots 4-12 with widths .2500, .1250, .0625, .0417, .0250, .0179, .0143, .0119 and .0100 inches. This is a requested scenario, not a verified SBIR factory or installed slot map. The assumed UUT Nyquist is 4.25 cycles/mrad, within the user-supplied 4.0-4.5 range; it must be verified for the actual UUT. Crosshair overall length was not supplied and uses an editable 1-inch display assumption. Setup targets are rendered but do not implement NUC, NETD, SiTF, dynamic-range or boresight measurement algorithms.

The 175 mm carrier pitch radius used in the schematic is an assumed drawing layout. It is not measured by scaling an SBIR drawing. The observer image is a screen illustration, not a simulated calibrated thermal imager.

## Geometry

For bar width w in mm and collimator effective focal length F in mm:

`spatial frequency [cycles/mrad] = F / (2000 w)`

This is the small-angle relation: one cycle has one bar plus one equal gap. Each bar is 7w long; the four bars and three gaps span 7w. Widths are converted from inches with exactly 25.4 mm/in. The size-3 single-four-bar limits in SBIR Rev C are enforced; different target patterns and custom plates require a model extension.

The 2.697-inch value in the target document applies to the pinhole limit and certain other pattern constraints; it is not used as a general four-bar feature diameter. Likewise, 3 inches is the clear aperture, while the blank OD is 3.373 inches.

## Timing and motion

The requested carrier goal is `-(slot - 1) * 30°`. The shortest signed move is `((goal - angle + 180) mod 360) - 180`, with the negative direction chosen at a 180-degree tie. Repeated slots require zero travel; settling still occurs. No dummy anti-cue motor motion is assumed for SBIR. Live operator sessions instead use a common closed preparation window to avoid revealing repeated or short slot moves through the display timing.

Motion has equal acceleration/deceleration A and output speed limit V. Peak speed is `min(V, sqrt(abs(distance)*A))`; each ramp lasts peak/A. Cruise covers any remaining travel. Canvas playback integrates that same triangular/trapezoidal model.

Each run starts unhomed. Single/manual moves require an explicit home. Each automatic sequence and Monte Carlo batch includes one assumed homing duration and starts at slot 1. The homing time is an input delay, not a modeled SBIR flag acquisition sequence.

The blackbody is assumed already stabilized at the requested temperature before testing, matching the TOD comparison assumption. Presentations add no temperature-ramp or thermal-settling delay. Temperature still determines target contrast and synthetic observer responses. An optional external gate adds opening/closing times; the SBIR wheel is not claimed to contain a shutter. The default gate travel is disabled. The software presentation window still defines when the illustrative observer image is shown.

- `indexing_s`: wheel motion plus positional settling, with presentation blocked.
- `thermal_s`: always zero under the pre-stabilized blackbody assumption; retained for export compatibility.
- `presentation_s`: full clear exposure interval, excluding gate travel. It is fixed in synthetic trials and unknown until answer/cancellation in live trials.
- `cycle_s`: indexing through end of presentation/gate reclosure, with no thermal delay. In live until-answer trials, it includes time viewing and answering; in fixed-duration synthetic trials, any post-closure answer wait is excluded. Homing is always separate.
- `trial_s`: cycle duration plus any additional response wait. No overlapping next-trial indexing is modeled.
- `total_s`: initial homing plus all sequential trials.

An independent Bernoulli fault inhibits presentation. Blank slots are never presented. Setup targets are presented but never scored as MRTD responses. Fault rows remain in timing exports; neither blank nor inhibited presentations are included in resolved fractions. Closed-presentation manual moves do not change the thermal state. All event timestamps use the modeled clock. Live answer latency uses server receipt relative to modeled opening and includes UI/transport overhead. Live exposures end on the answer, so the exposure duration itself equals that latency; live presentations have no automatic response timeout. Playback can pause in hidden tabs; browser timing is not physical timing evidence.

## Observer and thresholds

Synthetic responses are reports that all four bars are resolved, not correct/incorrect orientation choices. They use an illustrative contrast- and frequency-dependent curve, with configurable false-alarm and lapse probabilities. The nominal threshold is `base * (1 + (frequency/frequency_scale)^2)`. A logistic transition is normalized to the false-alarm probability at zero contrast. Positive/negative contrasts have symmetric visibility in this placeholder model. A separate seeded stream draws lognormal response latencies. A latency beyond the configured opening-relative deadline becomes a timeout. Timeouts count as unresolved in the all-presented fraction.

This model is not fitted to a UUT, optics, NETD, MTF, Nyquist aliasing, display scale, human visual response, or measured SBIR performance. The supplied near/above-Nyquist plates are retained; their frequencies are calculated, but aliasing and sample-phase effects are not simulated. At high spatial frequencies its predictions remain illustrative. The display uses TOD's temperature-to-opacity mapping and #12283d / #edf4fa aperture/target colors. Opacity below the 35 °C reference follows the same three-band curve, with 5% opacity at that reference and an exponential rise above it using a 7 °C scale. Default warm-target opacity at 24 °C is 1.6%. Cold MRTD targets mirror this opacity magnitude and use dark bars. These rules are display assumptions, independent of synthetic scoring. Absolute blackbody setpoints default to the ATLAS value of 35 °C; signed contrast is T_blackbody minus T_background. Noise defaults to 1%, uses the same 36×32 tile dimensions, trial seed construction, 32-bit LCG offsets and nominal 12 Hz refresh as ATLAS. The tile is expanded with nearest-neighbour sampling; amplitude is expressed as a fraction of display full scale. Open apertures use a persistent canvas in both observer views, with a browser animation clock, fixed tile geometry, identical seeded offsets and no server-side image replacement at each noise frame. Repeated Streamlit renders retain the noise epoch for a trial. Closed shutters transmit no target image or noise and have a uniform opaque face without a center seam. Reduced-motion mode holds a static noise frame; hidden browser tabs can throttle rendering. The display cannot establish a physical MRTD threshold.

The threshold workspace accepts signed thresholds entered by an operator or imported from a bench. `data_source` distinguishes measured, screen demonstration, and synthetic observations. A complete pair requires the same run/protocol, observer, repeat, slot, bar width, orientation, frequency, background temperature, source, and configuration ID. The summary is `(abs(positive) + abs(negative))/2` K. Missing polarities remain incomplete, and duplicate records are rejected. Different runs or sources are never silently pooled. Set the collimator and background to match the bench before entering measurements; imported frequencies are supplied by the external record and are not recalculated from the active profile.

This is a traditional operator threshold record, not a forced-choice psychometric fit or a claim of ASTM/MIL compliance. The referenced SBIR study describes both manual and slew methods; this app supports manual threshold entry, not a calibrated Smart Slew controller.

## Reproducibility and ATLAS comparisons

Monte Carlo supports 1-100,000 requests, balanced allocation across entered contrast levels and IID draws from installed four-bar slots (the default slots 4-12). Separate seeded random streams handle requests, mechanical deviations and synthetic responses. Download trial CSVs and complete parameter snapshots. Profile hashes identify settings. Editing a profile resets live mechanical records; existing threshold records and the latest batch retain their own profile identifiers. All session data is in memory; download it before closing or resetting.

The comparison workspace reads ATLAS CSV fields `indexing_s`, `presentation_s`, and `cycle_s`. It requires confirmation of equivalent definitions before reporting differences. MRTD assumes blackbody temperature is already stabilized and excludes thermal ramp/settling delays, matching the TOD comparison assumption. An external gate must be configured consistently. Both cycle definitions exclude homing; live until-answer exposure includes answer latency, so compare it only with a compatible exposure policy. Fixed-duration synthetic cycles exclude post-closure response wait. Inspect inhibited requests and repeat-target policies in both datasets. Summary differences are descriptive, without a causal speedup claim or inferential significance test.

TOD orientation accuracy and MRTD contrast thresholds measure different tasks. They are not interchangeable performance scores. No conversion between triangle size and bar spatial frequency is assumed. For a defensible baseline, retain the same UUT, optics, background, radiometric conditions, exposure duration, observer protocol and timing boundaries; measure the unidentified mechanical and thermal inputs on your bench.

Source links and drawing revisions appear under Manufacturer specifications. The implementation source and an empty measured-data template are included in the repository.

## Observer presentation and cue control

The live observer screen contains only the shutter/aperture, a generic status and response/session controls. It omits wheel animation, slot/frequency labels, timers, motor travel, logs and downloadable records until the operator returns to setup. No mechanical animation payload or future target image is embedded in the observer panel. The synthetic observer retains the complete engineering view.

Before a fixed-temperature automatic live run, the simulator computes a common preparation duration from the longest shortest-path move (180 degrees), mechanical settling and optional gate opening. With default mechanical settings and no gate travel, this is 3.6 seconds at every temperature. Every trial in that run opens after this same interval, including repeated slots. The opaque shutter says **Wheel turning** throughout preparation; this visual auditory-cue surrogate deliberately does not report exact motor start/stop state. It plays no audio. A live exposure stays open until the observer answers Resolved/Unresolved or explicitly ends the session. It then says **Shutter closed**; there is no automatic live timeout. Ending a session records cancellation separately from an unresolved answer. This reduces visual and preparation-duration cues; it does not establish an unbiased or standardized psychophysical protocol.

Any waiting beyond natural indexing/gate preparation is exported as `blind_hold_s`. It contributes to cycle_s and trial_s; indexing_s continues to report mechanical motion plus settling only. Synthetic runs have zero blind hold. Match or explicitly account for this additional wait when comparing throughput with ATLAS.

The live observer sees fixed-temperature randomized presentations and reports whether all four bars are resolvable. While waiting for an answer, exported end/duration fields are pending rather than fabricated from a preset clear interval. The simulator prohibits advancing to another target until the pending trial is answered or cancelled. Use repeated runs at varied setpoints to examine visibility under matched conditions. For a conventional MRTD curve, estimate and record positive and negative thresholds for each frequency, then pair compatible observations. This app does not automatically fit a threshold from yes/no batches or implement an adaptive staircase. Temperature, noise and viewing controls are set during operator setup rather than exposed to the participant during a run.

Run-level H/V selection models manual plate clocking before the run. It changes the actual plate orientation in the run profile and CSV, without creating a powered per-target axis or altering the nine installed spatial frequencies.
