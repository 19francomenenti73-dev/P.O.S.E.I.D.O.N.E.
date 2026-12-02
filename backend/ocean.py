import datetime as dt
import json, tempfile, urllib.request
from pathlib import Path
import numpy as np
from netCDF4 import Dataset, num2date

def extract(path):
    with Dataset(path) as ds:
        for name,unit in [('u_velocity','m/s'),('v_velocity','m/s'),('sst','degC')]:
            if ds[name].units != unit: raise ValueError('Unexpected units: '+name)
        time=ds['MT']
        valid=num2date(time[0],time.units,calendar=time.calendar,only_use_cftime_datetimes=False)
        points=[]
        for start in range(0,len(ds.dimensions['Y']),128):
            sl=slice(start,start+128)
            lat=np.ma.filled(ds['Latitude'][sl,:],np.nan)
            lon=(np.ma.filled(ds['Longitude'][sl,:],np.nan)+180)%360-180
            region=(lat>=30)&(lat<=48)&(lon>=-6)&(lon<=37)
            if not region.any(): continue
            u=np.ma.filled(ds['u_velocity'][0,0,sl,:],np.nan)
            v=np.ma.filled(ds['v_velocity'][0,0,sl,:],np.nan)
            s=np.ma.filled(ds['sst'][0,sl,:],np.nan)
            ok=region&np.isfinite(u)&np.isfinite(v)&np.isfinite(s)&(abs(u)<10)&(abs(v)<10)&(s>=-3)&(s<=45)
            points.extend(np.round(np.column_stack([lat[ok],lon[ok],u[ok],v[ok],s[ok]]).astype(float),5).tolist())
        if len(points)<1000: raise ValueError('Insufficient ocean points')
        return dict(source='NOAA/NCEP RTOFS',valid_at=valid.isoformat()+'Z',units=['degrees_north','degrees_east','m/s','m/s','degC'],points=points)

def main():
    now=dt.datetime.now(dt.timezone.utc)
    day=(now-dt.timedelta(days=1)).strftime('%Y%m%d')
    url=f'https://nomads.ncep.noaa.gov/pub/data/nccf/com/rtofs/prod/rtofs.{day}/rtofs_glo_2ds_f024_prog.nc'
    outpath=Path('data/ocean.json')
    if outpath.exists() and json.loads(outpath.read_text()).get('source_url')==url:
        print('Ocean field already acquired'); return
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/'ocean.nc'
        with urllib.request.urlopen(url,timeout=120) as r,p.open('wb') as out:
            total=0
            while chunk:=r.read(1048576):
                total+=len(chunk)
                if total>250_000_000: raise ValueError('Download limit')
                out.write(chunk)
        d=extract(p)
        print('Ocean points',len(d['points']),'valid',d['valid_at'])
        for i in (2,3,4):
            print('Range',d['units'][i],min(p[i] for p in d['points']),max(p[i] for p in d['points']))
        print('Encoded bytes',len(json.dumps(d,allow_nan=False)))
        d.update(source_url=url,attribution='NOAA/NCEP RTOFS HYCOM; regional extraction by Nowcasting Italia',retrieved_at=now.isoformat(),disclaimer='Model output, not observations; not for navigation')
        outpath.parent.mkdir(exist_ok=True)
        tmpout=outpath.with_suffix('.tmp'); tmpout.write_text(json.dumps(d,allow_nan=False,separators=(',',':'))); tmpout.replace(outpath)
        print('Ocean dataset exported')
if __name__=='__main__': main()
