import os
import sys

import pandera.pandas as pa
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from generate_data import generate  # noqa: E402
from validate import schema  # noqa: E402


def test_generated_data_passes_schema():
    schema.validate(generate(1500, seed=3))


def test_schema_catches_bad_category():
    df = generate(1500, seed=3)
    df.loc[0, "category"] = "Toasters"
    with pytest.raises(pa.errors.SchemaError):
        schema.validate(df)


def test_drift_generator_shifts_deal_size():
    base, shifted = generate(2000, 1), generate(2000, 1, shift=True)
    assert shifted["annual_list_price"].median() > base["annual_list_price"].median() * 1.5
