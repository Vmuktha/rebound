import pandas as pd
import matplotlib.pyplot as plt

print("\nINTERVENTION ELASTICITY BARPLOT")
print("="*70)

summary = pd.read_csv("analysis/intervention/intervention_elasticity_summary.csv")

plt.figure(figsize=(8,5))
plt.bar(summary["basin"], summary["escape_rate"])
plt.xticks(rotation=45)
plt.ylabel("Escape Rate")
plt.title("Intervention Elasticity Across Basins")
plt.tight_layout()
plt.savefig("intervention_escape_rates.png")
plt.close()

print("Intervention barplot saved.")