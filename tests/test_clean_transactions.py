import pandas as pd

from src.clean_transactions import clean_transactions


def sample_data():
    return pd.DataFrame([
        {
            "STORE_ID": " yr-1 ",
            "STORE_LOCATION": "New York!",
            "PRODUCT_CATEGORY": " electronics ",
            "PRODUCT_ID": "ab-123]",
            "MRP": "$10.00",
            "CP": "$6.00",
            "DISCOUNT": "$1.00",
            "SP": "$9.00",
            "Date": "2019-11-26",
        },
        {
            "STORE_ID": " yr-1 ",
            "STORE_LOCATION": "New York!",
            "PRODUCT_CATEGORY": " electronics ",
            "PRODUCT_ID": "ab-123]",
            "MRP": "$10.00",
            "CP": "$6.00",
            "DISCOUNT": "$1.00",
            "SP": "$9.00",
            "Date": "2019-11-26",
        },
        {
            "STORE_ID": "yr-2",
            "STORE_LOCATION": None,
            "PRODUCT_CATEGORY": None,
            "PRODUCT_ID": "xy-456",
            "MRP": "$20.00",
            "CP": None,
            "DISCOUNT": "$2.00",
            "SP": "$18.00",
            "Date": "2019-11-27",
        },
    ])


def test_cleaning_normalizes_and_deduplicates():
    cleaned = clean_transactions(sample_data())
    assert len(cleaned) == 2
    assert cleaned.loc[0, "store_location"] == "New York"
    assert cleaned.loc[0, "product_id"] == "AB123"
    assert cleaned.loc[0, "product_category"] == "ELECTRONICS"
    assert cleaned.loc[0, "mrp"] == 10.0


def test_missing_numeric_is_imputed_with_median():
    cleaned = clean_transactions(sample_data())
    assert cleaned["cp"].isna().sum() == 0
    assert cleaned.loc[1, "cp"] == 6.0


def test_invalid_required_date_is_dropped():
    df = sample_data().iloc[[0]].copy()
    df.loc[df.index[0], "Date"] = "not-a-date"
    cleaned = clean_transactions(df)
    assert cleaned.empty
