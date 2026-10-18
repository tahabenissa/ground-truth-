import ksmesopy as ms
a = ms.get_stations_active()
# print(a["OBS_INTERVAL"].unique())          # check the daily value
# d = a[(a.OBS_INTERVAL == 86400) & (a.START < "2023-01-01") & (a.END >= "2026-10-01")]
# print(d[["STATION", "START", "END"]].to_string())

# print(a[a.STATION == "Manhattan"].T)
# print(a.columns.tolist())

df = ms.request_data(station="Manhattan", start="2023-01-01", end="2024-12-31",
    interval="day",
    variables=["TEMP2MAVG","RELHUM2MAVG","WSPD2MAVG","PRECIP","PRECIP2","SRAVG"])
print(df.shape); print(df.isna().sum()); print(df.head())