"""Fetch the fixed IBM course snapshots and the historical Wikipedia revision."""
from pathlib import Path
import urllib.request
import hashlib, json
ROOT=Path(__file__).resolve().parent
DATA=ROOT/'data'
BASE='https://cf-courses-data.s3.us.cloud-object-storage.appdomain.cloud/IBM-DS0321EN-SkillsNetwork/'
SOURCES={name:BASE+'datasets/'+name for name in ['dataset_part_1.csv','dataset_part_2.csv','dataset_part_3.csv','spacex_launch_dash.csv','spacex_launch_geo.csv','API_call_spacex_api.json']}
SOURCES['Spacex.csv']=BASE+'labs/module_2/data/Spacex.csv'
SOURCES['wikipedia.html']='https://en.wikipedia.org/w/index.php?title=List_of_Falcon_9_and_Falcon_Heavy_launches&oldid=1027686922'
SOURCES['osm_proximity.osm']='https://api.openstreetmap.org/api/0.6/map?bbox=-80.603,28.545,-80.558,28.585'
SOURCES['natural_earth_countries.geojson']='https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_110m_admin_0_countries.geojson'
def download():
    DATA.mkdir(exist_ok=True)
    metadata={}
    for name,url in SOURCES.items():
        path=DATA/name
        if not path.exists():
            req=urllib.request.Request(url,headers={'User-Agent':'IBM Capstone educational analysis'})
            with urllib.request.urlopen(req,timeout=60) as response:
                path.write_bytes(response.read())
        metadata[name]={'url':url,'bytes':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
    (DATA/'sources.json').write_text(json.dumps(metadata,indent=2))
if __name__=='__main__': download()
