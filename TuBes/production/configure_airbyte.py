"""Provision isolated Airbyte inputs from the existing Week 11 workspace."""
import argparse
import json
import os
from pathlib import Path
from urllib.parse import urljoin
from psycopg2.extensions import parse_dsn
from production.airbyte import request

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = '43b37d0c-c25d-46dd-8a79-6d9b8d2dc601'
OLD_DESTINATION = '9eabb36c-621e-4869-b8af-0210113087b0'


def configure(base_url):
    existing = request('GET', 'destinations')['data']
    destination = next((x for x in existing if x['name'] == 'TuBes Supabase Raw'), None)
    if destination is None:
        template = request('GET', f'destinations/{OLD_DESTINATION}')
        config = template['configuration']
        pg = parse_dsn(os.environ['SUPABASE_DB_URI'])
        config.update(destinationType='postgres', host=pg['host'], port=int(pg.get('port',5432)), database=pg['dbname'],
                      username=pg['user'], password=pg['password'], schema='tubes_raw',
                      raw_data_schema='tubes_raw', disable_type_dedupe=True)
        destination = request('POST','destinations',json={'name':'TuBes Supabase Raw',
            'workspaceId':WORKSPACE,'configuration':config})
    sources = request('GET','sources')['data']
    connections = request('GET','connections')['data']
    result = {}
    specs = [
        ('csv','af3aba5a-35cb-4489-bf1a-655f066eb019','tubes_accidents','us_accidents_sample.csv.gz'),
        ('json','fc85ea0c-0a00-4e44-b6db-8fdb66e7fca3','tubes_nhtsa','nhtsa_api_live.json'),
    ]
    for kind, old_id, stream, filename in specs:
        name = f'TuBes {kind.upper()} raw'
        source = next((x for x in sources if x['name']==name),None)
        if source is None:
            template = request('GET',f'sources/{old_id}')
            config = template['configuration']
            config.update(sourceType='file', url=urljoin(base_url.rstrip('/')+'/',filename),dataset_name=stream)
            if kind=='csv':
                config['reader_options']=json.dumps({'dtype':'string','keep_default_na':False})
            source=request('POST','sources',json={'name':name,'workspaceId':WORKSPACE,'configuration':config})
        name=f'TuBes {kind.upper()} to Supabase raw'
        connection=next((x for x in connections if x['name']==name),None)
        if connection is None:
            connection=request('POST','connections',json={'name':name,'sourceId':source['sourceId'],
                'destinationId':destination['destinationId'],'namespaceDefinition':'destination',
                'schedule':{'scheduleType':'manual'},
                'configurations':{'streams':[{'name':stream,'syncMode':'full_refresh_overwrite'}]}})
        result[kind]=connection['connectionId']
        print(f'{kind} connection ready', flush=True)
    path=ROOT/'production/airbyte_config.json'
    path.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('base_url')
    configure(parser.parse_args().base_url)
