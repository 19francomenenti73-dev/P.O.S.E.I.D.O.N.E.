import datetime as dt
import urllib.request
from urllib.error import HTTPError
base="https://nomads.ncep.noaa.gov/pub/data/nccf/com/rtofs/prod"
now=dt.datetime.now(dt.timezone.utc)
found=[]
for age in (1,0,2):
    day=(now-dt.timedelta(days=age)).strftime("%Y%m%d")
    for name in ("rtofs_glo_2ds_f024_prog.nc","rtofs_glo_2ds_f024_diag.nc","rtofs_glo_2ds.f024.nc"):
        url=f"{base}/rtofs.{day}/{name}"
        try:
            with urllib.request.urlopen(urllib.request.Request(url,method="HEAD"),timeout=15) as response:
                print(day,name,response.status,response.headers.get("Content-Length"),response.headers.get("Content-Type"))
                if response.status==200: found.append(url)
        except HTTPError as e: print(day,name,e.code)
        except OSError as e: print(day,name,type(e).__name__)
    if found: break
if not found: raise SystemExit("No confirmed product endpoint")
print("Endpoint diagnostic only; no data published")

from pathlib import Path
import tempfile
from netCDF4 import Dataset
url=next((u for u in found if u.endswith('_prog.nc')),None)
if not url: raise SystemExit('Prognostic product unavailable')
with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp)/'ocean.nc'
    with urllib.request.urlopen(url,timeout=120) as r,p.open('wb') as out:
        total=0
        while chunk:=r.read(1024*1024):
            total+=len(chunk)
            if total>250_000_000: raise ValueError('Download limit exceeded')
            out.write(chunk)
    with Dataset(p) as ds:
        print('GLOBAL', {k:str(ds.getncattr(k))[:500] for k in ds.ncattrs()})
        for name,v in ds.variables.items():
            print('VARIABLE',name,v.dimensions,v.shape,{k:str(v.getncattr(k))[:300] for k in v.ncattrs()})
        print('SCHEMA diagnostic passed')
