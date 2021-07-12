# Version Control
# v0.1: initial version 
# ---------------------------------------------------------
# Missing:
# simplify future change, pot. issue different lengths data tables (check at import)
# Opt: Lending info
##############################################################


import anvil.tables as tables
import anvil.tables.query as q
from anvil.tables import app_tables
import anvil.server
import anvil.media
import json
import numpy as np
import pandas as pd
import datetime
import dateutil.parser
#from datetime import datetime, date, timedelta
import time
import plotly.graph_objects as go
from . import _exchange_import
from . import _ftx

# Initial setup --> to be updated
ftx_api_key = "fvnZ3Rv-hzvTPSZzy1kF34GYuJfvubXHdcZc8whA"
ftx_api_secret = "76llpF5rCdEaD2D3gJMcbM6R5qfyO8Ccc2XaPb8A"
url_API = 'https://ftx.com/api'

# -------------------- Own functions -----------------------------------

def query_prices(col_name):
  global ftx_api_key
  global ftx_api_secret
    
  client = _ftx.FtxClient(api_key=ftx_api_key, api_secret=ftx_api_secret)
    
  # Init pricing dict dict
  time_now = datetime.datetime.now()
  time_now_str = time_now.strftime("%d-%m-%YT%H:%M:%S.%f")
  dict_price_latest = {'time': time_now_str}
  
  # Retrieve prices
  for i in range(len(col_name)):
    asset = col_name[i]#['name']
    coin = asset + '/USD'
    #print('Coin name: ', coin)
    try:
      price = client.get_market(coin)
      # Extracting specific keys from dictionary
      price_temp = dict((k, price[k]) for k in ['last'] if k in price)
      price_temp[asset] = price_temp.pop('last') # Change key to asset name
      #print('Price update :', price_temp[asset])
      dict_price_latest.update(price_temp) # Add to pricing dict
    except:
      pass
  return dict_price_latest


def read_price_table(coin):
  # Get the data from correct data table
  db_spot = app_tables.price_spot.search(tables.order_by("time", ascending=True))

  # y_graphx = first selected instrument
  #print('Instrument = USD')
  try:
    y_graph = [x[coin] for x in db_spot]
  except:
    y_graph = [x[coin] for x in db_perp]
    
  return y_graph


@anvil.server.callable
@anvil.server.background_task
def update_price_perp_table():
    global ftx_api_key
    global ftx_api_secret
 
    client = _ftx.FtxClient(api_key=ftx_api_key, api_secret=ftx_api_secret)
    
    # Automatic list creation based on data table
    #future_instruments = [r['name'] for r in app_tables.instruments.search()]
    #future_instruments.remove('USD') # Remove USD item, to keep only futures
    #future_instruments.remove('1231') # Remove item, as no valid contracts yet
    #future_instruments = ['USD']
    #print(future_instruments)
    
    price_old = app_tables.price_spot.search() 
    price_columns = app_tables.price_spot.list_columns()
    #print(price_columns[0]['name'])
    
    col_name = []
    for i in range(len(price_columns)):
      col_name_add = price_columns[i]['name']
      col_name.append(col_name_add)
    col_name.remove('time') # Remove time column, as it will be added with new request
    #print('Column names: ', col_name)
    # Query new prices and store in relevant data table
    dict_price_latest = query_prices(col_name)
    app_tables.price_spot.add_row(**dict_price_latest) # Add row to pricing data table   
    #print(dict_price_latest)
    return


# ---------------------------------------------------------------------------------
# Update lending Chart

@anvil.server.callable
def read_lending_table():
  return app_tables.lending.search(tables.order_by("time", ascending=True))

@anvil.server.callable
def update_lending_chart(selected_values):
  # Get the data from our server function, and store it as 'db_lending'
  db_lending = read_lending_table()

  asset = selected_values[0] # list of assets
  coin1 = asset[0]
  coin2 = asset[1]
  coin3 = asset[2]
    
  data = []
  trace = go.Scatter(
    x = [x['time'] for x in db_lending],
    y = [x[coin1] for x in db_lending],
    mode = 'lines',
    name = coin1)
  data.append(trace)
  trace = go.Scatter(
    x = [x['time'] for x in db_lending],
    y = [x[coin2] for x in db_lending],
    mode = 'lines',
    name = coin2)
  data.append(trace)
  trace = go.Scatter(
    x = [x['time'] for x in db_lending],
    y = [x[coin3] for x in db_lending],
    mode = 'lines',
    name = coin3)
  data.append(trace)
  return data


@anvil.server.callable
@anvil.server.background_task
def update_lending_table():
    global ftx_api_key
    global ftx_api_secret
    
    client = _ftx.FtxClient(api_key=ftx_api_key, api_secret=ftx_api_secret)
 
    # Read current lending table
    lending_old = app_tables.lending.search()
    
    # extract column names and store as list
    lending_columns = app_tables.lending.list_columns()
    #print(lending_columns[0]['name'])
    col_name = []
    for i in range(len(lending_columns)):
      #print(lending_columns[i]['name'])
      col_name_add = lending_columns[i]['name']
      col_name.append(col_name_add)
    #dict_funding_old = [{'time': r['time'], 'BTC': r['BTC'], 'ETH': r['ETH'], 'LINK': r['LINK']} for r in funding_old]
    #print(col_name)
    
    #df_funding_old = pd.DataFrame.from_dict(dict_funding_old)
    #print(df_funding_old)
    
    # Retrieve lending rates
    df_lend = pd.DataFrame(client.get_lending_rates())
    #df_lend = pd.DataFrame(client.get_funding_rates())
    df_lend['annual_rate'] = df_lend['rate'] * 365 * 100 *24
    #print(df_lend)
    filt = (df_lend['time'] == df_lend['time'].max()) # Pick latest entries
    df_lend_temp = df_lend.loc[filt]
    #df_lend_temp['future'] = df_lend_temp['future'].replace({'-PERP': ''}, regex=True) # delete PERP add-on  
    print('New lending rates: ', df_lend_temp)
    df_lend_temp = df_lend_temp[df_lend_temp['coin'].isin(col_name)] # filter coins which are in data table
    print('New lending rates - filtered:')
    print(df_lend_temp)
    df_lend_latest = df_lend_temp.transpose()
    print('New lending rates - transposed: ')
    print(df_lend_latest)  
    lend_new_header = df_lend_latest.iloc[0] #grab the first row for the header
    print('New header: ', lend_new_header)
    df_lend_latest = df_lend_latest[1:] #take the data less the header row
    print('data: ', df_lend_latest)
    df_lend_latest.columns = lend_new_header #set the header row as the df header
    df_lend_latest['time']=df_lend_latest.iloc[1][1]
    df_lend_latest = df_lend_latest.iloc[0] #take the data less the header row   
    print(df_lend_latest)
    dict_lend_latest = df_lend_latest.to_dict() # converting to dict
    print('Latest lending rates - row: ')
    print(dict_lend_latest)  
    #app_tables.lending.add_row(**dict_lend_latest) # Add row to lending data table    
    return

# ---------------------------------------------------------------------------------------------------
# Pricing Table & Chart

@anvil.server.callable
def update_price_chart(selected_values):
  # Get the data from our server function, and store it as 'db_lending'
  db_lending = app_tables.lending.search(tables.order_by("time", ascending=True))

  asset = selected_values[0] # list of assets
  
  coin = asset + '/USD'
  print('Selected Coin: ', coin)
  
  data = []
  x_axis = [x['time'] for x in db_lending]
  # y_graphx = read correct data table based on instrument selection 
  y_graph1 = read_price_table(coin)
  y_graph2 = read_price_table(coin)
  y_graph3 = read_price_table(coin)
  
  trace = go.Scatter(
    x = x_axis,
    y = y_graph1,
    mode = 'lines',
    name = coin)
  data.append(trace)
  trace = go.Scatter(
    x = x_axis,
    y = y_graph2,
    mode = 'lines',
    name = coin)
  data.append(trace)
  trace = go.Scatter(
    x = x_axis,
    y = y_graph3,
    mode = 'lines',
    name = coin)
  data.append(trace)
  return data
  


# ---------------------------------------------------------------------------------------------
# Automatically load data table by csv file
# REPLACE 'my_table_name' by real table name; click option to automatically add missing columns
@anvil.server.callable
def store_data(file):
  with anvil.media.TempFile(file) as file_name:
    if file.content_type == 'text/csv':
      df = pd.read_csv(file_name)
    else:
      df = pd.read_excel(file_name)
    df = df.replace({pd.np.nan: None})
    for d in df.to_dict(orient="records"):
      # d is now a dict of {columnname -> value} for this row
      # We use Python's **kwargs syntax to pass the whole dict as
      # keyword arguments
      
      #Select tables to be loaded
      #app_tables.lending.add_row(**d) 
      app_tables.price_spot.add_row(**d) 


@anvil.server.callable
def read_overview_table():
  return app_tables.lending_table.search(tables.order_by("funding_24h", ascending=False))

  #sorted_by_name = app_tables.people.search(tables.order_by("name", ascending=False))
  #self.repeating_panel_1.items = sorted_by_name
      
@anvil.server.callable
def update_overview_table():
  db_spot = app_tables.price_spot.search()
  db_lending = app_tables.lending.search()
  db_lending_table = app_tables.lending_table.search()
  # delete all existing entries in lending table
  for row in db_lending_table:
    row.delete()
  lending_columns = app_tables.lending.list_columns()
  #lending_columns.remove('time') # Remove time item, to keep only assets
  #lending_latest = db_lending[:10]
  #funding_latest_time = [x['time'] for x in lending_latest]
  #print(funding_latest_time)

  
  # extract column names and store as list
  #print(lending_columns[0]['name'])   
  col_name = []
  for i in range(len(lending_columns)):
    asset = lending_columns[i]['name']
    if asset != 'time': # Exclude row 'time'
      col_name.append(asset)
      # extract fundings for last 24h
      lending_latest = db_lending[:24]
      lending_latest_coin = [x[asset] for x in lending_latest] * 100
      try:
        funding_24h = sum(lending_latest_coin)# Sum of last 24 fundings   / len(lending_latest_coin)
      except:
        funding_24h = 0.0
        
      # extract latest spread
      spot_latest = db_spot[:1]
      spot_latest_coin = [x[asset] for x in spot_latest]
      app_tables.lending_table.add_row(name=asset,funding_24h=funding_24h,spread_perp_fut=spread_perp,imbal_perp_fut=imbalance_perp,
                                      spread_usd_perp=spread_spot,imbal_usd_perp=imbalance_spot)
      print(funding_24h, spread_perp,spread_spot)
  print(col_name)  
  return


@anvil.server.callable
def test():
  pass
      