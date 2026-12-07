import pandas as pd
import matplotlib.pyplot as plt

print("\nLAYER 0 – RDI TEMPORAL VISUALIZATION")
print("="*75)

BASINS = [
    "narmada",
    "mahanadi",
    "sabarmati",
    "godavari",
    "krishna",
    "kaveri"
]

for basin in BASINS:

    print(f"Processing {basin}...")

    df = pd.read_csv(
        f"data/processed/{basin}/grid_recovery_full.csv",
        parse_dates=["date"]
    )

    # Monthly basin mean
    monthly = (
        df.groupby(pd.Grouper(key="date", freq="ME"))
        .agg({
            "rdi_ndvi": "mean",
            "rdi_lst": "mean",
            "rdi_sm": "mean"
        })
        .reset_index()
    )

    monthly["srri"] = (
        monthly["rdi_ndvi"] +
        monthly["rdi_lst"] +
        monthly["rdi_sm"]
    ) / 3

    plt.figure(figsize=(10,6))

    plt.plot(monthly["date"], monthly["rdi_ndvi"], label="RDI NDVI")
    plt.plot(monthly["date"], monthly["rdi_lst"], label="RDI LST")
    plt.plot(monthly["date"], monthly["rdi_sm"], label="RDI SM")
    plt.plot(monthly["date"], monthly["srri"], label="SRRI", linewidth=2)

    plt.title(f"{basin.upper()} – Layer 0 Recovery Debt")
    plt.xlabel("Time")
    plt.ylabel("Recovery Debt Index")
    plt.legend()
    plt.tight_layout()

    plt.savefig(f"layer0_{basin}_rdi_timeseries.png")
    plt.close()

print("\nLayer 0 Visualizations Saved.")