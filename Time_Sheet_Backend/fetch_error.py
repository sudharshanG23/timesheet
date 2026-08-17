import urllib.request
import json

try:
    req = urllib.request.urlopen('http://localhost:8000/api/reports/invoice-summary?start_date=2026-05-31&end_date=2026-06-23')
    print('SUCCESS')
except Exception as e:
    if hasattr(e, 'read'):
        print('ERROR_BODY:', e.read().decode())
    else:
        print('ERROR:', e)
