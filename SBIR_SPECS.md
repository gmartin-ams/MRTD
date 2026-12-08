# SBIR Model 316 / 316i evidence record

Verified against public manufacturer pages and rendered PDF drawings on 2026-12-08. Machine-readable values and source references are in [config/specs.json](config/specs.json); the same tables appear in the GUI.

## Wheel specifications

The current [SBIR Target Wheels page](https://sbir.com/products/accessories/target-wheels/) lists the 316i with 12 positions, a 3.00-inch clear aperture, DB-04 compatibility, and 331/333 illuminators. Its A-H row is 3.00, 19.69, 3.56, 9.12, 18.25, 1.58, 0.98, 0.63 inches. Series-level repeatability is better than 0.001 inch; the detent mechanism requires no continuous holding torque. Display resolution of 0.01/0.001 °C is not blackbody temperature accuracy. Remote interfaces belong to the system controller, with configuration-dependent options.

The [legacy 300 Series datasheet, 319-000-302 Rev A](https://sbir.com/wp-content/uploads/2019/08/319-000-302_A.pdf), page 2, lists the 316 as 12-position, 3.00-inch aperture with 2003/DB-04 and 331/333 compatibility. Its F/G/H values are 1.50/0.51/2.13 inches, distinct from the current 316i table. These dimension codes must be interpreted using their own diagrams, not combined into a shared depth.

The [316 outline, SK-355 Rev A](https://sbir.com/OutlineDrawings/TargetWheels/316%20TW.pdf) shows a 19.69-inch horizontal housing extent, 18.25-inch vertical extent, and approximate weight of 23 lb without targets. It includes a 1997 motor revision. The front/rear views are mirrored, so aperture placement depends on viewing direction.

The [316i outline, 319-000-700 Rev NC](https://sbir.com/OutlineDrawings/TargetWheels/316i%20Tgt%20Wheel.PDF), dated 2011-09-28, shows the same 19.69 by 18.25-inch housing extents, approximate unloaded weight 22 lb, standard straight drive with 4.63-inch motor protrusion, and a right-angle drive option. Rear-view datums place the aperture at 3.562 and 9.125 inches, more precise than the rounded product-page C/D figures. J1 is a male high-density 15-pin D-sub; J2 is RJ-12. These connectors are not a claim of direct Ethernet or GPIB on the wheel.

## Targets

[SBIR laser-cut target specification 319-002-420 Rev C](https://sbir.com/wp-content/uploads/2026/04/319-002-420_C.pdf): sheet 2 identifies size-3 blank OD 3.373 inches, clear aperture 3.000 inches and reference emissive area 7.069 in², with a 0.26-inch reference side-view thickness. Sheet 4 defines the single four-bar pattern: equal bar/gap widths, bar length seven widths, and size-3 bar widths .0016-.2724 inches. The .2724 value is used rather than distributor/calculator approximations. The 2.697-inch limit on sheet 3 is for a pinhole, and appears as a diagonal constraint for some other patterns; it is not a universal four-bar diameter.

[SBIR's target page](https://sbir.com/products/accessories/targets/) describes manual target clocking and alignment references. Those features do not establish powered per-target orientation control. Models 331/333 are illuminators; VSX names the separate integrating-sphere family.

## MRTD protocol and example geometry

[Irwin and Grigor (2014), DOI 10.1117/12.2054401](https://sbir.com/PDFs/SPIE-Std-Products-Publications/An%20alternate%20method%20for%20performing%20MRTD%20measurements.pdf), describes operator thresholds for positive and negative bar contrast and manual versus slew protocols. Its Table 1 supplies example widths .0565, .0440, .0283 and .0208 inches with a 30-inch collimator. These values reproduce approximately .2655, .3409, .5300 and .7212 cycles/mrad using the small-angle relation. The paper does not identify those targets as an installed 316 slot map. Those study widths are a reference only. The app instead defaults to the user-proposed 100-inch preset described below.

[SBIR's frequency-selection guidance](https://sbir.com/faq-items/what-is-an-appropriate-set-of-4-bar-targets-for-mrtd-minimum-resolvable-temperature-difference-measurement/) relates suggested target frequencies to 1/(2 IFOV). A useful rig-specific set requires the UUT's IFOV and collimator configuration. This simulator does not infer them from a wheel model number.

## Values still requiring bench evidence

Installed slot map and feature sizes; effective collimator focal length; actual controller/cable compatibility; index, homing and command latency; thermal slew and stabilization; external shutter presence; positional error distribution; radiometric calibration; and observer protocol. None is assigned manufacturer-verified status by this app. This separation permits a provisional engineering baseline while keeping its validation gaps visible.

## Requested default preset

The user supplied a proposed 12-slot layout with 2540 mm EFL: open aperture; 1-inch square window; .010-inch-line crosshair; and .2500, .1250, .0625, .0417, .0250, .0179, .0143, .0119, .0100-inch four-bar widths. This is retained as user-provided scenario data, not attributed to SBIR as a standard factory configuration. Calculated frequencies are 0.2000, 0.4000, 0.8000, 1.1990, 2.0000, 2.7933, 3.4965, 4.2017 and 5.0000 cycles/mrad. Some values differ slightly from rounded labels when the supplied physical widths are used exactly. UUT Nyquist is assumed 4.25 cycles/mrad and is not inferred from the wheel. Crosshair overall length remains an unverified display assumption.
