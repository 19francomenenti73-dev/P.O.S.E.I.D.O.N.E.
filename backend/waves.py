import datetime as dt
import urllib.request
import urllib.parse
import tempfile
import math
import time
from pathlib import Path
import eccodes as e

now = dt.datetime.now(dt.timezone.utc)
cycle = (now-dt.timedelta(hours=6)).replace(minute=0,second=0,microsecond=0)
cycle = cycle.replace(hour=cycle.hour//6*6)
lead = math.ceil((now-cycle).total_seconds()/3600)
expected = {(10,0,3): "height", (10,0,10): "direction", (10,0,11): "period"}
# Identify fields by GRIB2 codes or explicit inspected names.
params = dict(file=f"gfswave.t{cycle.hour:02}z.global.0p16.f{lead:03}.grib2",
 dir=f"/gfs.{cycle:%Y%m%d}/{cycle:%H}/wave/gridded",
 lev_surface="on",var_HTSGW="on",var_DIRPW="on",var_PERPW="on",
 subregion="",leftlon="-6",rightlon="37",toplat="48",bottomlat="30")
url="https://nomads.ncep.noaa.gov/cgi-bin/filter_gfswave.pl?"+urllib.parse.urlencode(params)
with urllib.request.urlopen(url,timeout=60) as response:
    raw=response.read(12*1024*1024+1)
if not raw.startswith(b"GRIB") or len(raw)>12*1024*1024:
    raise RuntimeError("Invalid or oversized GRIB response")
with tempfile.TemporaryFile() as f:
    f.write(raw); f.seek(0)
    fields=[]
    grids={}
    while True:
        g=e.codes_grib_new_from_file(f)
        if g is None: break
        try:
            name=e.codes_get(g,"name")
            short=e.codes_get(g,"shortName")
            valid=dt.datetime.strptime(str(e.codes_get(g,"validityDate"))+f"{e.codes_get(g,'validityTime'):04}", "%Y%m%d%H%M").replace(tzinfo=dt.timezone.utc)
            if valid != cycle+dt.timedelta(hours=lead): raise RuntimeError("Unexpected validity")
            vals=e.codes_get_values(g)
            missing=e.codes_get(g,"missingValue")
            ok=[float(v) for v in vals if math.isfinite(v) and v!=missing]
            if not ok: raise RuntimeError("Empty field")
            fields.append(short)
            lats=e.codes_get_array(g,"latitudes")
            lons=e.codes_get_array(g,"longitudes")
            grids[short]={(round(float(y),5),round((float(x)+180)%360-180,5)):round(float(v),3) for y,x,v in zip(lats,lons,vals) if math.isfinite(v) and v!=missing}
            print(name,short,e.codes_get(g,"units"),valid.isoformat(),len(ok),min(ok),max(ok))
        finally: e.codes_release(g)
    if len(fields)!=3 or len(set(fields))!=3: raise RuntimeError("Expected three distinct fields")
import json
assert set(grids)=={"swh","perpw","dirpw"}
keys=set.intersection(*(set(v) for v in grids.values()))
assert keys
Path("data").mkdir(exist_ok=True)
Path("data/waves.json").write_text(json.dumps({"source":"NOAA GFSwave","cycle":cycle.isoformat(),"valid_at":valid.isoformat(),"points":[[y,x,grids["swh"][y,x],grids["perpw"][y,x],grids["dirpw"][y,x]] for y,x in sorted(keys)]},separators=(",",":")))
print("Wave grid prepared:",len(keys))
