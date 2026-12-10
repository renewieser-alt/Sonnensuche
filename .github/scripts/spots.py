"""Holt Bike-Spots (Pumptracks, Bikeparks, BMX/Dirtjump) aus OpenStreetMap für die Schweiz + Umgebung
und schreibt sie kompakt nach spots.json. Abfrage in Kacheln, mit Server-Rotation und Wiederholungen,
weil öffentliche Overpass-Server oft überlastet sind."""
import json, sys, time, urllib.parse, urllib.request
from datetime import datetime, timezone

S, W, N, E = 45.0, 5.0, 48.8, 11.5          # Gebiet
STEP_LAT, STEP_LON = 0.95, 1.3              # Kachelgrösse (4 x 5 Kacheln)
SERVERS = [
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
]
SWISS = "https://overpass.osm.ch/api/interpreter"  # nur Schweiz, oft weniger ausgelastet
UA = "Sonnensuche weekly update (github.com/renewieser-alt/Sonnensuche)"

def query(bbox):
    return (f'[out:json][timeout:120][bbox:{bbox}];('
            'nwr["cycling"~"^(pump_track|dirtjump|bmx)$"];'
            'nwr["leisure"="bike_park"];'
            'nwr["leisure"]["sport"~"(^|;)(bmx|mtb|pumptrack|pump_track)(;|$)"];'
            'nwr["leisure"]["name"~"bike ?park|pump ?track",i];'
            ');out center tags;')

def fetch(url, q):
    data = urllib.parse.urlencode({"data": q}).encode()
    req = urllib.request.Request(url, data=data, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=180) as r:
        body = r.read()
    j = json.loads(body)                       # wirft bei HTML-Fehlerseiten
    rem = j.get("remark", "")
    if "runtime error" in rem or "timed out" in rem:
        raise RuntimeError(rem[:120])
    return j.get("elements", [])

def tile(bbox, swiss_first):
    servers = ([SWISS] if swiss_first else []) + SERVERS
    for attempt in range(4):
        for url in servers:
            try:
                els = fetch(url, query(bbox))
                print(f"  {bbox}: {len(els)} von {url.split('/')[2]}")
                return els
            except Exception as e:
                print(f"  {bbox}: {url.split('/')[2]} -> {str(e)[:100]}")
                time.sleep(5)
        time.sleep(30 * (attempt + 1))
    return None

elements, failed = {}, []
lat = S
while lat < N - 1e-9:
    lon = W
    while lon < E - 1e-9:
        s, w, n, e = lat, lon, min(lat + STEP_LAT, N), min(lon + STEP_LON, E)
        bbox = f"{s:.2f},{w:.2f},{n:.2f},{e:.2f}"
        swiss = 45.8 < (s + n) / 2 < 47.9 and 5.9 < (w + e) / 2 < 10.5
        els = tile(bbox, swiss)
        if els is None: failed.append(bbox)
        else:
            for el in els: elements[(el["type"], el["id"])] = el
        time.sleep(3)
        lon += STEP_LON
    lat += STEP_LAT

if failed:
    print("Fehlgeschlagene Kacheln:", failed)
if not elements or len(failed) > 4:
    sys.exit("Zu viele Fehler, spots.json bleibt unverändert")

KEEP = ("name", "sport", "leisure", "cycling", "website")
spots = []
for el in elements.values():
    la = el.get("lat", el.get("center", {}).get("lat"))
    lo = el.get("lon", el.get("center", {}).get("lon"))
    if la is None: continue
    tags = el.get("tags", {})
    t = {k: tags[k] for k in KEEP if k in tags}
    if "contact:website" in tags: t["cw"] = tags["contact:website"]
    spots.append({"lat": round(la, 5), "lon": round(lo, 5), "t": t})
# Ergänzung: Pumptracks, die in OSM fehlen (Abgleich mit mbrand.info/map, siehe pumptracks_extra.json).
# Nur übernehmen, wenn OSM im Umkreis von 300 m noch keinen Pumptrack kennt.
import math, os, re
def _km(a, b, c, d):
    p = math.radians
    x = math.sin(p(c - a) / 2) ** 2 + math.cos(p(a)) * math.cos(p(c)) * math.sin(p(d - b) / 2) ** 2
    return 12742 * math.asin(math.sqrt(x))
def _pump(t):
    return (t.get("cycling") == "pump_track" or "pump" in (t.get("sport") or "").lower()
            or re.search("pump ?track", (t.get("name") or "").lower()))
if os.path.exists("pumptracks_extra.json"):
    extra = json.load(open("pumptracks_extra.json", encoding="utf-8"))["spots"]
    osm_pump = [s for s in spots if _pump(s["t"])]
    osm_park = [s for s in spots if s["t"].get("leisure") == "bike_park" and not _pump(s["t"])]
    added = 0
    for e in extra:
        park = e.get("kind") == "park"
        r = 3.0 if e.get("ca") else 0.3   # «Lage ca.» = Ortsmitte, daher grösserer Radius
        if any(_km(e["lat"], e["lon"], s["lat"], s["lon"]) < r for s in (osm_park if park else osm_pump)): continue
        t = {"name": e["name"], "src": e.get("src", "mbrand")}
        if park: t["leisure"] = "bike_park"
        else: t["cycling"] = "pump_track"
        if e.get("web"): t["website"] = e["web"]
        spots.append({"lat": e["lat"], "lon": e["lon"], "t": t})
        added += 1
    print(f"Ergänzte Pumptracks: {added}")
spots.sort(key=lambda x: (x["lat"], x["lon"]))
with open("spots.json", "w", encoding="utf-8") as f:
    json.dump({"updated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "partial": failed, "spots": spots}, f, ensure_ascii=False, separators=(",", ":"))
print(f"Anzahl Spots: {len(spots)}, fehlgeschlagene Kacheln: {len(failed)}")
