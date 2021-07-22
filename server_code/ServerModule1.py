import anvil.secrets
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
import anvil.secrets


# Initial setup --> to be updated
ftx_api_key = anvil.secrets.get_secret("ftx_api_key")
ftx_api_secret = anvil.secrets.get_secret("ftx_api_secret")
#ftx_api_key = "fvnZ3Rv-hzvTPSZzy1kF34GYuJfvubXHdcZc8whA"
#ftx_api_secret = "76llpF5rCdEaD2D3gJMcbM6R5qfyO8Ccc2XaPb8A"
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
    y_graph = []
    
  return y_graph


@anvil.server.callable
@anvil.server.background_task
def update_price_perp_table():
    global ftx_api_key
    global ftx_api_secret
 
    client = _ftx.FtxClient(api_key=ftx_api_key, api_secret=ftx_api_secret)
    
    price_old = app_tables.price_spot.search() 
    price_columns = app_tables.price_spot.list_columns()
    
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

  coin1 = selected_values[0] # list of assets
  coin2 = selected_values[1] # list of assets
  coin3 = selected_values[2] # list of assets
    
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
def update_all_lending_chart(selected_values):
  # Get the data from our server function, and store it as 'db_lending'
  db_lending = read_lending_table()

  overview_columns = app_tables.lending.list_columns()
  data = []
  
  for i in range(len(overview_columns)):
    asset = overview_columns[i]['name']
    if asset != 'time': # Exclude row 'time'
      trace = go.Scatter(
        x = [x['time'] for x in db_lending],
        y = [x[asset] for x in db_lending],
        mode = 'lines',
        name = asset)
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
    df_lend_latest['time']=df_lend_latest.iloc[0][0]
    df_lend_latest = df_lend_latest.iloc[3] #take the annual rate data less the header row   
    print(df_lend_latest)
    dict_lend_latest = df_lend_latest.to_dict() # converting to dict
    print('Latest lending rates - row: ')
    print(dict_lend_latest)  
    app_tables.lending.add_row(**dict_lend_latest) # Add row to lending data table    
    return

# ---------------------------------------------------------------------------------------------------
# Pricing Table & Chart

@anvil.server.callable
def update_price_chart(selected_values):
  # Get the data from our server function, and store it as 'db_lending'
  db_lending = app_tables.lending.search(tables.order_by("time", ascending=True))

  coin1 = selected_values[0] # list of assets
  coin2 = selected_values[1] # list of assets
  coin3 = selected_values[2] # list of assets
  
  #coin = asset + '/USD'
  print('Selected Coin: ', coin1)
  
  data = []
  x_axis = [x['time'] for x in db_lending]
  # y_graphx = read correct data table based on instrument selection 
  y_graph1 = read_price_table(coin1)
  y_graph2 = read_price_table(coin2)
  y_graph3 = read_price_table(coin3)
  
  trace = go.Scatter(
    x = x_axis,
    y = y_graph1,
    mode = 'lines',
    name = coin1)
  data.append(trace)
  trace = go.Scatter(
    x = x_axis,
    y = y_graph2,
    mode = 'lines',
    name = coin2)
  data.append(trace)
  trace = go.Scatter(
    x = x_axis,
    y = y_graph3,
    mode = 'lines',
    name = coin3)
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
  return app_tables.overview_table.search(tables.order_by("annual_rate", ascending=False))

      
@anvil.server.callable
def update_overview_table():
  db_spot = app_tables.price_spot.search()
  db_lending = app_tables.lending.search(tables.order_by("time", ascending=False))    
  db_overview_table = app_tables.overview_table.search()
  # delete all existing entries in lending table
  for row in db_overview_table:
    row.delete()
  overview_columns = app_tables.lending.list_columns()

  # test
  #test_row = app_tables.lending.get(time="2021-07-22T08:00:00+00:00")
  #print('Lending rate AAVE: ', test_row['BNT'])

  col_name = []
  for i in range(len(overview_columns)):
    asset = overview_columns[i]['name']
    if asset != 'time': # Exclude row 'time'
      col_name.append(asset)
      # extract latest lending rate
      lending_latest = db_lending[:1]
      lending_latest_coin = [x[asset] for x in lending_latest]
      annual_rate = lending_latest_coin[0]
      # extract previous lending rate
      lending_latest_1 = db_lending[1:2]
      lending_latest_coin_1 = [x[asset] for x in lending_latest_1]
      annual_rate_1 = lending_latest_coin_1[0]
      # extract previous lending rate
      lending_latest_2 = db_lending[2:3]
      lending_latest_coin_2 = [x[asset] for x in lending_latest_2]
      annual_rate_2 = lending_latest_coin_2[0]
      
      # extract latest spot price
      spot_latest = db_spot[:1]
      spot_latest_coin = [x[asset] for x in spot_latest]
      price_spot = spot_latest_coin[0]
      #app_tables.overview_table.add_row(name=asset,annual_rate=annual_rate,annual_rate_1=annual_rate_1,price_spot=price_spot)
      app_tables.overview_table.add_row(name=asset,annual_rate=annual_rate,annual_rate_1=annual_rate_1,annual_rate_2=annual_rate_2,price_spot=price_spot)
      print('Data for coin: ', asset, annual_rate, price_spot)
  print(col_name)  
  return


@anvil.server.callable
def test():
  pass
      