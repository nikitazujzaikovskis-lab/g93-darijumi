"""Install the November 2026 VZD transaction supplement once per snapshot."""
import json
import os
from pathlib import Path

import duckdb

UPDATED_AT = '2026-11-08T00:00:00+00:00'
TABLES = ('raw_records', 'chosen_ids', 'transactions', 'transaction_objects',
          'buildings', 'premise_groups', 'land_units', 'quality_flags')


def install(app_root):
    pointer = app_root / 'data/processed/current.json'
    state = json.loads(pointer.read_text(encoding='utf8'))
    if state['updated_at'][:10] >= UPDATED_AT[:10]:
        return
    supplement = Path(__file__).with_name('vzd-autumn-2026.duckdb')
    database = app_root / 'data' / state['database'].replace('\\', '/')
    with duckdb.connect(str(database)) as connection:
        path = supplement.as_posix().replace("'", "''")
        connection.execute(f"ATTACH '{path}' AS supplement (READ_ONLY)")
        connection.execute('BEGIN')
        connection.execute('''
            CREATE TEMP TABLE missing_ids AS
            SELECT transaction_id FROM supplement.transactions
            EXCEPT SELECT transaction_id FROM transactions
        ''')
        for table in TABLES:
            connection.execute(f'''
                INSERT INTO {table} BY NAME
                SELECT s.* FROM supplement.{table} s
                JOIN missing_ids i ON CAST(s.transaction_id AS VARCHAR) = i.transaction_id
            ''')
        connection.execute('COMMIT')
    state['updated_at'] = UPDATED_AT
    state['run_id'] += '-vzd-autumn-2026'
    temp = pointer.with_suffix('.vzd.tmp')
    temp.write_text(json.dumps(state), encoding='utf8')
    os.replace(temp, pointer)
