import pandas as pd
d=pd.read_csv('results/models_2021_2024/validation_checks.csv')
mask = (d['mode']=='full_train')&(d['residual_family']=='reference') & (
    ((d['site']=='fawn')&(d['variable'].isin(['temp_c','rh_pct']))&(d['metric'].str.startswith('SON'))) |
    ((d['site']=='fawn')&(d['variable']=='solar_mj_m2')&(d['metric'].str.startswith('MAM'))) |
    ((d['site']=='kansas')&(d['variable']=='rh_pct')&(d['metric'].str.startswith('SON'))) |
    ((d['site']=='azmet')&(d['variable']=='precip_mm')&(d['metric'].str.startswith('SON')))
)
q=d[mask]
print(q[['site','variable','metric','value','status']].to_string(index=False))
