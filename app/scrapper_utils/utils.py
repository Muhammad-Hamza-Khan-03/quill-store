import pandas as pd
from pydantic import BaseModel


def is_duplicated(record: str, seen_names: set) -> bool:
    return record in seen_names


def save_data_to_csv(records: list, data_struct: BaseModel, filename: str):
    if not records:
        return

    fieldnames = list(data_struct.model_fields.keys())

    # Read existing if any
    try:
        df = pd.read_csv(filename)
    except FileNotFoundError:
        df = pd.DataFrame(columns=fieldnames)

    # Convert new records to df
    new_df = pd.DataFrame(records)

    # Merge / update
    df = pd.concat([df, new_df], ignore_index=True).drop_duplicates(
        subset=["url"], keep="last"
    )

    # Save
    df.to_csv(filename, index=False)
    print(f"Saved/updated {len(records)} new records → total rows now: {len(df)}")
