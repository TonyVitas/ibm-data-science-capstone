"""Interactive dashboard on the fixed 56-launch IBM sample."""
from pathlib import Path
import pandas as pd
import plotly.express as px
from dash import Dash, dcc, html, Input, Output
ROOT=Path(__file__).resolve().parent
df=pd.read_csv(ROOT/'data/spacex_launch_dash.csv')
SITE='Launch Site'
MASS='Payload Mass (kg)'
def pie_figure(site):
    if site=='ALL':
        counts=df[df['class']==1].groupby(SITE,as_index=False).size()
        return px.pie(counts,names=SITE,values='size',title='Successful landings by site',hole=.15)
    counts=df.loc[df[SITE]==site,'class'].value_counts().reindex([0,1],fill_value=0)
    return px.pie(names=['Unsuccessful / no landing','Successful'],values=counts.values,title=f'Landing outcome: {site}',color=['Unsuccessful / no landing','Successful'],color_discrete_map={'Unsuccessful / no landing':'#d94841','Successful':'#18856e'},hole=.15)
def scatter_figure(site, mass):
    d=df.loc[df[MASS].between(*mass)].copy()
    if site!='ALL': d=d[d[SITE]==site]
    d['Landing outcome']=d['class'].map({0:'Unsuccessful',1:'Successful'})
    fig=px.scatter(d,x=MASS,y='class',color='Booster Version Category',hover_data=[SITE,'Booster Version','Landing outcome'],title=f'Payload vs landing outcome ({site}, {mass[0]:,}–{mass[1]:,} kg)',opacity=.85)
    fig.update_yaxes(tickvals=[0,1],ticktext=['0: Unsuccessful','1: Successful'],range=[-.2,1.2])
    return fig
app=Dash(__name__)
app.layout=html.Div([html.H1('SpaceX Launch Records Dashboard'),dcc.Dropdown(id='site',options=[{'label':'All sites','value':'ALL'}]+[{'label':s,'value':s} for s in sorted(df[SITE].unique())],value='ALL',clearable=False),dcc.Graph(id='pie'),html.Label('Payload range (kg)'),dcc.RangeSlider(id='mass',min=0,max=10000,step=500,value=[0,10000],marks={x:str(x) for x in range(0,10001,2000)}),dcc.Graph(id='scatter')],style={'fontFamily':'Arial','maxWidth':'1100px','margin':'auto'})
@app.callback(Output('pie','figure'),Input('site','value'))
def update_pie(site): return pie_figure(site)
@app.callback(Output('scatter','figure'),Input('site','value'),Input('mass','value'))
def update_scatter(site,mass): return scatter_figure(site,mass)
if __name__=='__main__': app.run(debug=False)
