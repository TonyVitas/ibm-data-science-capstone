"""Independently reproduce and execute the seven notebooks; Dash is a separate app."""
from pathlib import Path
import os, json, io, contextlib, base64, textwrap, sys
import nbformat as nbf
ROOT=Path(__file__).resolve().parent
os.chdir(ROOT)
from download_data import download
download()
common="""from pathlib import Path
import json
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path.cwd()
if ROOT.name=='notebooks': ROOT=ROOT.parent
DATA=ROOT/'data'; OUT=ROOT/'results'
OUT.mkdir(exist_ok=True)
"""
def notebook(name,title,description,code,figs=()):
    code=common+'\n'+textwrap.dedent(code)
    ns={'__name__':'__main__'}; buf=io.StringIO()
    with contextlib.redirect_stdout(buf):
        exec(compile(code,name,'exec'),ns)
    out=[nbf.v4.new_output('stream',name='stdout',text=buf.getvalue())]
    for f in figs:
        p=ROOT/'results'/f
        if p.exists():
            out.append(nbf.v4.new_output('display_data',data={'image/png':base64.b64encode(p.read_bytes()).decode()},metadata={}))
    n=nbf.v4.new_notebook(cells=[nbf.v4.new_markdown_cell('# '+title+'\n\n'+description),nbf.v4.new_code_cell(code,execution_count=1,outputs=out)],metadata={'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'},'language_info':{'name':'python'}})
    nbf.write(n,ROOT/'notebooks'/name)
    print(title,buf.getvalue()[:10000],flush=True)

notebook('01_data_collection_api.ipynb','Data collection: SpaceX API','Reproduce the lab against the fixed IBM JSON export of the SpaceX v4 past launches API. The live metadata endpoints returned HTTP 522 during reconstruction. We use IBM’s official enriched snapshot for linked attributes, explicitly checking all overlapping raw core fields and dates. No live API metadata fetch is claimed.',r"""
raw=json.loads((DATA/'API_call_spacex_api.json').read_text())
df=pd.json_normalize(raw)
cutoff='2020-11-05'
rocket='5e9d0d95eda69973a809d1ec' # Falcon 9 rocket ID in archived launch records
keep=[r for r in raw if r['rocket']==rocket and len(r['cores'])==1 and len(r['payloads'])==1 and r['date_utc'][:10]<=cutoff]
core=[]
for i,r in enumerate(keep,1):
    c=r['cores'][0]
    core.append(dict(FlightNumber=i,Date=r['date_utc'][:10],rocket_id=r['rocket'],payload_id=r['payloads'][0],launchpad_id=r['launchpad'],core_id=c['core'],Flights=c['flight'],GridFins=c['gridfins'],Reused=c['reused'],Legs=c['legs'],LandingPad=c['landpad'],Outcome=f"{c['landing_success']} {c['landing_type']}"))
raw_core=pd.DataFrame(core)
enriched=pd.read_csv(DATA/'dataset_part_1.csv')
assert len(raw_core)==len(enriched)==90
check_cols=['FlightNumber','Date','Flights','GridFins','Reused','Legs','LandingPad','Outcome']
for col in check_cols:
    assert raw_core[col].fillna('__missing__').astype(str).equals(enriched[col].fillna('__missing__').astype(str)), col
raw_core.to_csv(OUT/'api_core_records.csv',index=False)
print('SpaceX v4 archived launches:',len(raw))
print('Normalized columns:',len(df.columns))
print('Falcon 9 single-payload/single-core through',cutoff,':',len(raw_core))
print('All',len(check_cols),'overlapping columns match the course enrichment snapshot.')
print('Linked fields: rockets/{id}, launchpads/{id}, payloads/{id}, cores/{id}.')
print('Live linked endpoint HTTP 522; IBM dataset_part_1 supplies linked metadata.')
print(enriched[['FlightNumber','Date','PayloadMass','LaunchSite','Outcome']].head().to_string(index=False))
(OUT/'api_summary.json').write_text(json.dumps({'raw':len(raw),'filtered':len(raw_core),'matched_columns':check_cols,'cutoff':cutoff,'live_status':522},indent=2))
""")

notebook('02_web_scraping.ipynb','Data collection: Web scraping','Parse the exact historical Wikipedia revision referenced in the course lab. Scraping is separate from the fixed IBM modeling snapshot.',r"""
from bs4 import BeautifulSoup
import re
soup=BeautifulSoup((DATA/'wikipedia.html').read_text(), 'html.parser')
tables=soup.select('table.wikitable')
headers=['FlightNumber','DateTime','Booster','LaunchSite','Payload','PayloadMassText','Orbit','Customer','MissionOutcome','LandingOutcome']
rows=[]
for table in tables:
    for row in table.select('tr'):
        cells=row.find_all(['td','th'],recursive=False)
        if len(cells)!=10: continue
        vals=[]
        for cell in cells:
            for tag in cell.select('sup.reference'): tag.decompose()
            vals.append(' '.join(cell.stripped_strings))
        if not re.fullmatch(r'\d+',vals[0]): continue
        rows.append(vals)
scraped=pd.DataFrame(rows,columns=headers)
scraped['FlightNumber']=scraped.FlightNumber.astype(int)
scraped['PayloadMassKg']=pd.to_numeric(scraped.PayloadMassText.str.extract(r'([\d,]+(?:\.\d+)?)\s*kg',expand=False).str.replace(',','',regex=False),errors='coerce')
scraped=scraped.drop_duplicates('FlightNumber').sort_values('FlightNumber')
scraped.to_csv(OUT/'web_scraped_launches.csv',index=False)
print('Wiki tables:',len(tables),'| Parsed historical launch rows:',len(scraped))
print('Missing or undisclosed mass:',int(scraped.PayloadMassKg.isna().sum()))
print(scraped[['FlightNumber','Booster','LaunchSite','PayloadMassKg','LandingOutcome']].head(6).to_string(index=False))
(OUT/'scrape_summary.json').write_text(json.dumps({'tables':len(tables),'records':len(scraped),'missing_mass':int(scraped.PayloadMassKg.isna().sum())},indent=2))
""")

notebook('03_data_wrangling.ipynb','Data wrangling','Build the course landing class and verify it against the fixed dataset. Successful ocean outcomes are counted as Class 1, consistent with the course definition; a success label does not guarantee booster reuse.',r"""
d=pd.read_csv(DATA/'dataset_part_1.csv')
d['Date']=pd.to_datetime(d.Date)
assert not d.FlightNumber.duplicated().any()
print('Null counts before class creation:')
print(d.isna().sum().to_string())
print('Landing outcome counts:',d.Outcome.value_counts().to_dict())
d['Class']=d.Outcome.str.startswith('True ').astype(int)
target=pd.read_csv(DATA/'dataset_part_2.csv')
assert d.Class.equals(target.Class)
d.to_csv(OUT/'wrangled_launches.csv',index=False)
print('Class distribution:',d.Class.value_counts().to_dict())
print('Landing success rate:',d.Class.mean())
print('Snapshot already has mean-imputed payload masses; no additional imputation performed.')
print('Unknown or not attempted = Class 0.')
(OUT/'wrangle_summary.json').write_text(json.dumps({'n':len(d),'success':int(d.Class.sum()),'rate':float(d.Class.mean()),'null_landingpad':int(d.LandingPad.isna().sum()),'outcome':d.Outcome.value_counts().to_dict()},indent=2))
""")

notebook('04_eda_visualization.ipynb','Exploratory data analysis with visualization','Six charts explore associations across the fixed 90-launch modeling sample. Group success rate is mean(Class), not causal impact.',r"""
d=pd.read_csv(DATA/'dataset_part_2.csv')
d['Year']=pd.to_datetime(d.Date).dt.year
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'axes.labelcolor':'#25344a','axes.titlecolor':'#25344a','figure.facecolor':'white','axes.grid':True,'grid.alpha':.16})
colors={0:'#d05551',1:'#147d69'}
def scatter(x,y,filename,xlabel,ylabel):
    fig,ax=plt.subplots(figsize=(8,4.2))
    cats=sorted(d[y].unique())
    for k in [0,1]:
        a=d[d.Class==k]
        ax.scatter(a[x],a[y].map({v:i for i,v in enumerate(cats)}),c=colors[k],s=38,alpha=.83,label=['Class 0','Class 1'][k],edgecolor='white',linewidth=.3)
    ax.set_yticks(range(len(cats)),cats);ax.set_xlabel(xlabel);ax.set_ylabel(ylabel);ax.legend(loc='lower right',frameon=False)
    fig.tight_layout();fig.savefig(OUT/filename,dpi=130);plt.close(fig)
scatter('FlightNumber','LaunchSite','eda_flight_site.png','Flight number','Launch site')
scatter('PayloadMass','LaunchSite','eda_payload_site.png','Payload mass (kg)','Launch site')
scatter('FlightNumber','Orbit','eda_flight_orbit.png','Flight number','Orbit')
scatter('PayloadMass','Orbit','eda_payload_orbit.png','Payload mass (kg)','Orbit')
orbit=d.groupby('Orbit').Class.agg(['mean','count','sum']).sort_index()
fig,ax=plt.subplots(figsize=(8,4.2)); b=ax.bar(orbit.index,orbit['mean']*100,color='#2364a9')
ax.bar_label(b,labels=[f'{p:.0f}%\n(n={n})' for p,n in zip(100*orbit['mean'],orbit['count'])],fontsize=8,padding=2)
ax.set_ylim(0,125);ax.set_ylabel('Success rate (%)');ax.set_xlabel('Orbit');fig.tight_layout();fig.savefig(OUT/'eda_orbit_success.png',dpi=130);plt.close(fig)
yr=d.groupby('Year').Class.agg(['mean','count','sum'])
fig,ax=plt.subplots(figsize=(8,4.2));ax.plot(yr.index,yr['mean']*100,marker='o',color='#2364a9',lw=2.5)
ax.set_xticks(yr.index);ax.set_ylim(-5,105);ax.set_xlabel('Year');ax.set_ylabel('Success rate (%)')
for year,r in yr.iterrows():ax.annotate(f'{r["mean"]:.0%}',(year,r['mean']*100),xytext=(0,8),textcoords='offset points',ha='center',fontsize=8)
fig.tight_layout();fig.savefig(OUT/'eda_yearly.png',dpi=130);plt.close(fig)
sites=d.groupby('LaunchSite').Class.agg(['mean','count','sum'])
print('Site summary:\n',sites.to_string())
print('Orbit summary:\n',orbit.to_string())
print('Year summary:\n',yr.to_string())
print('Class payload mass median:',d.groupby('Class').PayloadMass.median().to_dict())
(OUT/'eda_summary.json').write_text(json.dumps({'sites':sites.reset_index().to_dict('records'),'orbits':orbit.reset_index().to_dict('records'),'years':yr.reset_index().to_dict('records'),'payload_median':d.groupby('Class').PayloadMass.median().to_dict()},indent=2))
""",['eda_flight_site.png','eda_payload_site.png','eda_orbit_success.png','eda_flight_orbit.png','eda_payload_orbit.png','eda_yearly.png'])

notebook('05_eda_sql.ipynb','Exploratory data analysis with SQL','Ten queries executed in SQLite against the fixed 101-record IBM SQL table. Mission outcome differs from booster landing outcome. Normalized whitespace avoids false duplicate categories.',r"""
import sqlite3
d=pd.read_csv(DATA/'Spacex.csv')
conn=sqlite3.connect(':memory:')
d.to_sql('spacex',conn,index=False)
queries=[
("Distinct sites","SELECT DISTINCT Launch_Site FROM spacex ORDER BY Launch_Site"),
("Five CCA records","SELECT Date, Booster_Version, Launch_Site FROM spacex WHERE Launch_Site LIKE 'CCA%' ORDER BY Date LIMIT 5"),
("NASA (CRS) total","SELECT SUM(PAYLOAD_MASS__KG_) AS total_payload_kg FROM spacex WHERE TRIM(Customer)='NASA (CRS)'"),
("F9 v1.1 average","SELECT ROUND(AVG(PAYLOAD_MASS__KG_),2) AS avg_payload_kg FROM spacex WHERE Booster_Version LIKE 'F9 v1.1%'"),
("First ground landing","SELECT MIN(Date) AS first_ground_landing FROM spacex WHERE TRIM(Landing_Outcome)='Success (ground pad)'"),
("Drone ship payload 4-6 t","SELECT DISTINCT Booster_Version, PAYLOAD_MASS__KG_ AS payload_kg FROM spacex WHERE TRIM(Landing_Outcome)='Success (drone ship)' AND PAYLOAD_MASS__KG_>4000 AND PAYLOAD_MASS__KG_<6000 ORDER BY payload_kg"),
("Mission outcomes","SELECT CASE WHEN TRIM(Mission_Outcome) LIKE 'Success%' THEN 'Success' WHEN TRIM(Mission_Outcome) LIKE 'Failure%' THEN 'Failure' ELSE TRIM(Mission_Outcome) END AS mission_outcome, COUNT(*) AS missions FROM spacex GROUP BY 1 ORDER BY 2 DESC"),
("Maximum payload boosters","SELECT DISTINCT Booster_Version, PAYLOAD_MASS__KG_ AS payload_kg FROM spacex WHERE PAYLOAD_MASS__KG_=(SELECT MAX(PAYLOAD_MASS__KG_) FROM spacex) ORDER BY Booster_Version"),
("2015 drone failures","SELECT Date, Landing_Outcome, Booster_Version, Launch_Site FROM spacex WHERE Date LIKE '2015%' AND TRIM(Landing_Outcome)='Failure (drone ship)' ORDER BY Date"),
("Rank historical outcomes","SELECT TRIM(Landing_Outcome) AS landing_outcome, COUNT(*) AS records FROM spacex WHERE Date BETWEEN '2010-06-04' AND '2017-03-20' GROUP BY 1 ORDER BY 2 DESC,1")]
results=[]
for i,(title,sql) in enumerate(queries,1):
    result=pd.read_sql_query(sql,conn)
    print(f'{i}. {title}\n{sql}\n{result.to_string(index=False)}\n')
    results.append({'title':title,'sql':sql,'columns':list(result.columns),'rows':result.values.tolist()})
(OUT/'sql_results.json').write_text(json.dumps(results,indent=2,default=str))
""")

notebook('06_folium_maps.ipynb','Interactive launch sites with Folium','Map the 56 historical records supplied by IBM. For proximity, use OpenStreetMap ways in the local bounding box and find the nearest point on mapped coastline, active railway and road segments. Distances are approximate straight-line estimates, not road distances or surveyed measurements.',r"""
import folium
from folium.plugins import MarkerCluster
from folium.features import DivIcon
from math import radians,sin,cos,asin,sqrt
d=pd.read_csv(DATA/'spacex_launch_geo.csv')
sites=d.groupby('Launch Site',as_index=False).agg(Lat=('Lat','first'),Long=('Long','first'),success=('class','sum'),n=('class','size'))
# Draw basemaps with public vector data; the tile server refused automated access.
# This leaves actual Folium/Leaflet interactivity intact without relying on tiles.
import xml.etree.ElementTree as ET
from branca.element import Element
osm=ET.parse(DATA/'osm_proximity.osm').getroot()
osm_nodes={n.attrib['id']:(float(n.attrib['lat']),float(n.attrib['lon'])) for n in osm.findall('node')}
def base_map(location,zoom,regional=False):
    m=folium.Map(location=location,zoom_start=zoom,tiles=None,max_zoom=19)
    m.options['max_zoom']=19
    m.get_root().header.add_child(Element('<style>.leaflet-container{background:#dbeaf3!important}</style>'))
    if regional:
        gj=json.loads((DATA/'natural_earth_countries.geojson').read_text())
        names={'United States of America','Canada','Mexico','Cuba','Bahamas','Guatemala','Belize','Honduras','Nicaragua','Costa Rica','Panama','Dominican Republic','Haiti','Jamaica'}
        gj['features']=[f for f in gj['features'] if f['properties'].get('ADMIN') in names]
        folium.GeoJson(gj,style_function=lambda _: {'fillColor':'#edf0e3','color':'#6f8b91','weight':1,'fillOpacity':1}).add_to(m)
        for label,point in [('United States',[39,-99]),('Pacific Ocean',[28,-125]),('Atlantic Ocean',[29,-66]),('Mexico',[24,-102]),('Canada',[48,-98])]:
            folium.Marker(point,icon=DivIcon(icon_size=(120,20),icon_anchor=(60,10),html=f'<span style="font-size:13px;font-weight:bold;color:#567380">{label}</span>')).add_to(m)
        label='Natural Earth public-domain country boundaries'
    else:
        m.get_root().header.add_child(Element('<style>.leaflet-container{background:#f7f6f0!important}</style>'))
        for way in osm.findall('way'):
            t={v.attrib['k']:v.attrib['v'] for v in way.findall('tag')}
            coords=[osm_nodes.get(n.attrib['ref']) for n in way.findall('nd')]
            if len(coords)<2 or any(p is None for p in coords):continue
            if t.get('natural') in {'water','wetland'} and coords[0]==coords[-1]:
                folium.Polygon(coords,color='#a3cadb',weight=1,fill=True,fill_color='#cce2eb',fill_opacity=.65).add_to(m)
            elif t.get('natural')=='coastline':
                folium.PolyLine(coords,color='#2491ae',weight=4,tooltip='Mapped coastline').add_to(m)
            elif t.get('railway')=='rail':
                folium.PolyLine(coords,color='#536e58',weight=2.5,dash_array='5,4',tooltip='Mapped railway').add_to(m)
            elif t.get('highway') in {'service','unclassified','residential','tertiary','secondary','primary'}:
                folium.PolyLine(coords,color='#a8a8a2',weight=2,tooltip='Mapped road').add_to(m)
        label='© OpenStreetMap contributors (ODbL), vector geometry'
    m.get_root().html.add_child(Element(f'<div style="position:fixed;bottom:5px;left:8px;z-index:9999;background:white;padding:3px 6px;font-size:11px">{label}</div>'))
    return m
def site_map():
    m=base_map([33,-100],4,True)
    for r in sites.itertuples(index=False,name=None):
        site,lat,lon,success,n=r
        folium.CircleMarker([lat,lon],radius=9,color='#114b92',fill=True,fill_opacity=.85,tooltip=f'{site}: {success}/{n} successes').add_to(m)
    for label,point in [('VAFB SLC-4E',[36.0,-123.5]),('Cape Canaveral / KSC (3 site labels)',[27.0,-79.2])]:
        folium.Marker(point,icon=DivIcon(icon_size=(230,28),icon_anchor=(0,0),html=f'<div style="background:white;border:1px solid #b6c8d6;padding:4px;font-size:12px;font-weight:bold;color:#164b91">{label}</div>')).add_to(m)
    return m
m=site_map();m.save(OUT/'folium_sites.html')
m=base_map([28.563,-80.577],15)
cluster=MarkerCluster().add_to(m)
for _,r in d.iterrows():
    folium.Marker([r.Lat,r.Long],popup=f"{r['Launch Site']} | {r.Date} | class {r['class']}",icon=folium.Icon(color='green' if r['class']==1 else 'red')).add_to(cluster)
m.save(OUT/'folium_outcomes.html')
def distance(a,b):
    lat1,lon1,lat2,lon2=map(radians,[*a,*b])
    q=sin((lat2-lat1)/2)**2+cos(lat1)*cos(lat2)*sin((lon2-lon1)/2)**2
    return 6371*2*asin(sqrt(q))
site=sites.loc[sites['Launch Site']=='CCAFS SLC-40',['Lat','Long']].iloc[0].tolist()
# Nearest points on OSM ways inside the downloaded local bbox.
import xml.etree.ElementTree as ET
from math import hypot
osm=ET.parse(DATA/'osm_proximity.osm').getroot()
nodes={n.attrib['id']:(float(n.attrib['lat']),float(n.attrib['lon'])) for n in osm.findall('node')}
k_lat=111.195; k_lon=111.195*cos(radians(site[0]))
def local(p): return ((p[1]-site[1])*k_lon,(p[0]-site[0])*k_lat)
def nearest_segment(a,b):
    x,y=local(a);u,v=local(b);dx=u-x;dy=v-y
    t=max(0,min(1,-(x*dx+y*dy)/(dx*dx+dy*dy))) if dx or dy else 0
    return [a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1])]
best_points={}
for way in osm.findall('way'):
    tags={t.attrib['k']:t.attrib['v'] for t in way.findall('tag')}
    labels=[]
    if tags.get('natural')=='coastline': labels.append('Coastline')
    if tags.get('railway')=='rail': labels.append('Railway')
    if tags.get('highway') in {'unclassified','residential','tertiary','secondary','primary'}: labels.append('Road')
    if not labels: continue
    pts=[nodes.get(n.attrib['ref']) for n in way.findall('nd')]
    for a,b in zip(pts,pts[1:]):
        if not a or not b: continue
        p=nearest_segment(a,b); dkm=distance(site,p)
        for label in labels:
            if label not in best_points or dkm<best_points[label][0]: best_points[label]=(dkm,p,tags.get('name','(unnamed mapped way)'),way.attrib['id'])
points={key:best_points[key][1] for key in ['Coastline','Railway','Road']}
print('OSM nearest way IDs and names:',best_points)
m=base_map([28.563,-80.5745],15)
folium.Marker(site,tooltip='CCAFS SLC-40',icon=folium.Icon(color='blue')).add_to(m)
distances={}
for label,point in points.items():
    km=distance(site,point);distances[label]=km
    folium.PolyLine([site,point],color='#e77a18',weight=3).add_to(m)
    folium.Marker(point,icon=DivIcon(icon_size=(160,25),icon_anchor={'Railway':(145,35),'Road':(0,35),'Coastline':(0,-12)}[label],html=f'<div style="font-size:13px;font-weight:bold;background:white;border:1px solid #b6c8d6;padding:3px">{label}: {km:.2f} km</div>')).add_to(m)
m.save(OUT/'folium_proximity.html')
print(sites.to_string(index=False));print('Nearest mapped feature distance (km):',distances)
(OUT/'geo_summary.json').write_text(json.dumps({'sites':sites.to_dict('records'),'proximity':distances,'coordinates':{'site':site,**points}},indent=2))
""")

notebook('07_predictive_analysis.ipynb','Predictive analysis: classification','Fit four models with training-only standardization, ten-fold cross-validation and a fixed 80/20 split. Select the model by cross-validation rather than inspecting the test set. Reproduce the course feature matrix, with limitations on prospective interpretation.',r"""
from sklearn.model_selection import train_test_split, GridSearchCV, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier
from sklearn.neighbors import KNeighborsClassifier
from sklearn.metrics import accuracy_score, confusion_matrix, precision_score, recall_score, f1_score
X=pd.read_csv(DATA/'dataset_part_3.csv')
y=pd.read_csv(DATA/'dataset_part_2.csv').Class
assert len(X)==len(y)==90
Xtr,Xte,ytr,yte=train_test_split(X,y,test_size=.2,random_state=2,stratify=y)
cv=StratifiedKFold(n_splits=10,shuffle=True,random_state=2)
options=[
 ('Logistic regression',LogisticRegression(max_iter=2000,random_state=2),{'model__C':[.01,.1,1,10]}),
 ('SVM',SVC(),{'model__kernel':['linear','rbf'],'model__C':[.01,.1,1,10,100],'model__gamma':['scale',.001,.01,.1]}),
 ('Decision tree',DecisionTreeClassifier(random_state=2),{'model__criterion':['gini','entropy'],'model__max_depth':[2,4,6,8,None],'model__min_samples_leaf':[1,2,4]}),
 ('KNN',KNeighborsClassifier(),{'model__n_neighbors':[1,3,5,7,9],'model__weights':['uniform','distance'],'model__p':[1,2]})]
results=[]
for name,model,grid in options:
    search=GridSearchCV(Pipeline([('scale',StandardScaler()),('model',model)]),grid,cv=cv,scoring='accuracy',n_jobs=1)
    search.fit(Xtr,ytr)
    pred=search.predict(Xte)
    results.append({'model':name,'cv_accuracy':float(search.best_score_),'test_accuracy':float(accuracy_score(yte,pred)),'precision':float(precision_score(yte,pred,zero_division=0)),'recall':float(recall_score(yte,pred,zero_division=0)),'f1':float(f1_score(yte,pred)),'best_params':search.best_params_,'matrix':confusion_matrix(yte,pred,labels=[0,1]).tolist()})
best=max(results,key=lambda r:r['cv_accuracy'])
print('Train:',len(Xtr),'Test:',len(Xte),'Features:',X.shape[1],'Majority baseline:',yte.mean())
print(pd.DataFrame(results).drop(columns=['matrix','best_params']).to_string(index=False))
print('Best by CV:',best)
out={'models':results,'best':best['model'],'n_train':len(Xtr),'n_test':len(Xte),'features':X.shape[1],'baseline':float(yte.mean())}
(OUT/'ml_results.json').write_text(json.dumps(out,indent=2))
fig,ax=plt.subplots(figsize=(8,4.2));x=np.arange(4);w=.34
b=ax.bar(x-w/2,[100*r['cv_accuracy'] for r in results],w,label='CV accuracy',color='#648dc2');c=ax.bar(x+w/2,[100*r['test_accuracy'] for r in results],w,label='Holdout accuracy',color='#147d69')
ax.bar_label(b,fmt='%.1f%%',fontsize=9,padding=2);ax.bar_label(c,fmt='%.1f%%',fontsize=9,padding=2);ax.axhline(100*yte.mean(),ls='--',color='#777',label='Test majority baseline');ax.set_xticks(x,[r['model'] for r in results]);ax.set_ylim(0,112);ax.set_ylabel('Accuracy (%)');ax.legend(frameon=False,loc='lower right');fig.tight_layout();fig.savefig(OUT/'model_accuracy.png',dpi=140);plt.close(fig)
fig,ax=plt.subplots(figsize=(5,4));cm=np.array(best['matrix']);im=ax.imshow(cm,cmap='Blues',vmin=0,vmax=cm.max())
for i in range(2):
 for j in range(2): ax.text(j,i,str(cm[i,j]),ha='center',va='center',fontsize=24,color='white' if cm[i,j]>cm.max()/2 else '#172740',weight='bold')
ax.set_xticks([0,1],['Class 0','Class 1']);ax.set_yticks([0,1],['Class 0','Class 1']);ax.set_xlabel('Predicted label');ax.set_ylabel('True label');fig.colorbar(im,ax=ax,shrink=.8);fig.tight_layout();fig.savefig(OUT/'confusion_matrix.png',dpi=140);plt.close(fig)
""",['model_accuracy.png','confusion_matrix.png'])
