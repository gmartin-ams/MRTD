"""Regenerate the seeded example bundle from the repository root."""
import json
from pathlib import Path
import pandas as pd
from mrtd.analysis import THRESHOLD_COLUMNS, timing_summary
from mrtd.model import batch, load_config

root = Path(__file__).resolve().parent
records, parameters = batch(load_config(),316,256,[-.2,-.1,.05,.1,.2],observer=True)
df = pd.DataFrame(records)
df.to_csv(root/"mrtd_synthetic_trials.csv",index=False)
timing_summary(df).to_csv(root/"mrtd_statistical_report.csv",index=False)
(root/"mrtd_run_parameters.json").write_text(json.dumps(parameters,indent=2)+"\n")
pd.DataFrame(columns=THRESHOLD_COLUMNS).to_csv(root/"mrtd_threshold_template.csv",index=False)
