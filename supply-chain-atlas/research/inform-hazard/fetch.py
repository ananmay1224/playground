"""Fetch INFORM Risk scores (DRMKC API) for each edition and indicator into OUT_DIR as raw JSON.

Usage: python3 -I fetch.py OUT_DIR. The API sometimes returns an empty body, so it retries.
"""
import json, os, sys, time, urllib.request
OUT = sys.argv[1]
B = "https://drmkc.jrc.ec.europa.eu/inform-index/API/InformAPI/countries/Scores/?WorkflowId={}&IndicatorId={}"
EDITIONS = {"2016": 258, "2017": 261, "2018": 360, "2019": 370, "2020": 386, "2021": 419, "2022": 433,
            "2023": 453, "2024": 469, "2024-mid": 480, "2025": 482, "2026": 505}
IND = ["INFORM", "HA", "HA.NAT", "HA.NAT.EQ", "HA.NAT.FL", "HA.NAT.TC", "HA.NAT.TS", "HA.NAT.DR"]
for ed, wf in EDITIONS.items():
    for ind in IND:
        path = os.path.join(OUT, "{}_{}.json".format(ed, ind))
        if os.path.exists(path) and os.path.getsize(path) > 10:
            continue
        body = b""
        for attempt in range(6):
            try:
                req = urllib.request.Request(B.format(wf, ind), headers={"User-Agent": "Mozilla/5.0 (research script)"})
                body = urllib.request.urlopen(req, timeout=90).read()
            except Exception as e:
                body = b""
            if len(body) > 10:
                break
            time.sleep(3 + 3 * attempt)
        open(path, "wb").write(body)
        print(ed, ind, len(body), flush=True)
