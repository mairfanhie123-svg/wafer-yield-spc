import pandas as pd

import sqlite3


data0 = pd.read_csv(
    r'C:\Users\Mohd Farhan\OneDrive\irfan\wafer-yield-spc\data\raw\uci-secom.csv',
    index_col=0
)

data1 = data0.copy()
data1.insert(0, "wafer_id", range (1,len(data1)+1))
#print(data1.head(5))
wafer=data1.iloc[data1[0:2,
                       
                       ]]
#data1.index=pd.to_datetime(data1.index, format="%d-%m-%Y %H:%M:%S")
db="data/fab_yield.db"
conn=sqlite3.connect (db)
wafer.to_sql("wafer",conn,if_exists="replace",index=False)