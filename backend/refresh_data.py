"""Regenerate the trimmed Long Island ZHVI dataset from Zillow.

The upstream file is ~93 MB and covers every US city. We commit only the
Nassau/Suffolk rows (~188) so a reviewer can clone and run without a large
download, and so the PR diff shows exactly what the model was trained on.

Usage:  python -m backend.refresh_data
"""
from pathlib import Path

import pandas as pd
import requests

ZHVI_URL = (
    "https://files.zillowstatic.com/research/public_csvs/zhvi/"
    "City_zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month.csv"
)

DATA_DIR = Path(__file__).parent / "data"
RAW_PATH = DATA_DIR / "City_zhvi_raw.csv"
TRIMMED_PATH = DATA_DIR / "li_zhvi.csv"

LI_COUNTIES = ("Nassau County", "Suffolk County")


def download(url: str = ZHVI_URL, dest: Path = RAW_PATH) -> Path:
    """Stream the full ZHVI city file to disk."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    print(f"Downloading {url} ...")
    with requests.get(url, stream=True, timeout=300) as response:
        response.raise_for_status()
        with open(dest, "wb") as handle:
            for chunk in response.iter_content(chunk_size=1 << 20):
                handle.write(chunk)
    print(f"Wrote {dest} ({dest.stat().st_size / 1e6:.1f} MB)")
    return dest


def trim(source: Path = RAW_PATH, dest: Path = TRIMMED_PATH) -> Path:
    """Filter the full file down to Long Island town rows."""
    frame = pd.read_csv(source, low_memory=False)
    mask = (frame["State"] == "NY") & (frame["CountyName"].isin(LI_COUNTIES))
    li = frame.loc[mask]
    if li.empty:
        raise RuntimeError("No Long Island rows found — did the upstream schema change?")
    dest.parent.mkdir(parents=True, exist_ok=True)
    li.to_csv(dest, index=False)
    print(f"Wrote {dest}: {len(li)} town rows, {dest.stat().st_size / 1e3:.0f} KB")
    return dest


def main() -> None:
    download()
    trim()


if __name__ == "__main__":
    main()
