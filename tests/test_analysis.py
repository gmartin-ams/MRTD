from io import StringIO
import numpy as np
import pandas as pd
import pytest
from mrtd.analysis import import_atlas, import_thresholds, pair_thresholds


def row(**kw):
    return dict(run_id="r1",observer_id="o1",repeat=1,slot=1,bar_width_in=.0565,orientation="Vertical",
                spatial_frequency_cyc_mrad=.2655,background_temp_c=20,delta_k=.1,data_source="measured",config_id="test",**kw)


def csv(rows):return StringIO(pd.DataFrame(rows).to_csv(index=False))


def test_signed_polarity_pair():
    a=row(); b=row(); b['delta_k']=-.2
    paired=pair_thresholds(import_thresholds(csv([a,b])))
    assert paired.mrtd_k.iloc[0] == pytest.approx(.15)
    assert paired.complete_pair.iloc[0]


def test_unpaired_records_not_zero_or_pooled():
    a=row(); b=row(); b.update(delta_k=-.2,data_source="screen demonstration")
    paired=pair_thresholds(import_thresholds(csv([a,b])))
    assert len(paired)==2
    assert not paired.complete_pair.any()
    assert paired.mrtd_k.isna().all()


@pytest.mark.parametrize("field,value",[("delta_k",0),("delta_k",np.inf),("slot",1.5),("repeat",0),("orientation","Up"),("run_id"," "),("bar_width_in",.3)])
def test_malformed_thresholds(field,value):
    a=row();a[field]=value
    with pytest.raises(ValueError):import_thresholds(csv([a]))


def test_duplicate_rejected():
    with pytest.raises(ValueError,match="Duplicate"):import_thresholds(csv([row(),row()]))


def test_geometry_change_prevents_pairing():
    a=row(); b=row();b.update(delta_k=-.1,spatial_frequency_cyc_mrad=.5)
    assert not pair_thresholds(import_thresholds(csv([a,b]))).complete_pair.any()


def test_atlas_validation():
    valid=dict(indexing_s=.1,presentation_s=2,cycle_s=2.34)
    assert len(import_atlas(csv([valid])))==1
    with pytest.raises(ValueError):import_atlas(csv([dict(valid,cycle_s=-1)]))
    with pytest.raises(ValueError):import_atlas(csv([dict(foo=1)]))
