import requests
import json

url = "https://dmsdemo.iwmi.org:8443/drought/dryspell/timeseries"

headers = {
    "Authorization": "",
    "Content-Type": "application/json"
}

payload = {
    "country_name": "India",
    "basin_name": "Godavari",
    "spatial_aggregation": "mean",
    "start_date": "2001-01-01",
    "end_date": "2024-12-31"
}

r = requests.post(url, headers=headers, json=payload, verify=False)

print(r.status_code)
print(r.json())
