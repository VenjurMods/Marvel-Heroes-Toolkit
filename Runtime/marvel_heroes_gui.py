"""Marvel Heroes Toolkit 2.5.0 RC2 | VenjurMods v2.4 update, MIT.
Python conversion and validation engine. Desktop UI in Toolkit.cs.
"""
import argparse
import base64
import binascii
import json
import os
import sqlite3
import sys
import tempfile
from pathlib import Path
from contextlib import closing, contextmanager

HOME = Path(__file__).resolve().parent
SCHEMA = '''CREATE TABLE "Account" (
	"Id"	INTEGER NOT NULL UNIQUE,
	"Email"	TEXT NOT NULL UNIQUE,
	"PlayerName"	TEXT NOT NULL UNIQUE,
	"PasswordHash"	BLOB NOT NULL,
	"Salt"	BLOB NOT NULL,
	"UserLevel"	INTEGER NOT NULL,
	"Flags"	INTEGER NOT NULL,
	PRIMARY KEY("Id")
);
CREATE TABLE "Player" (
	"DbGuid"	INTEGER NOT NULL UNIQUE,
	"ArchiveData"	BLOB,
	"StartTarget"	INTEGER,
	"AOIVolume"	INTEGER,
	"GazillioniteBalance"	INTEGER,
	"LastLogoutTime"	INTEGER, Flags INTEGER NOT NULL DEFAULT 0,
	FOREIGN KEY("DbGuid") REFERENCES "Account"("Id") ON DELETE CASCADE,
	PRIMARY KEY("DbGuid")
);
CREATE TABLE "Avatar" (
	"DbGuid"	INTEGER NOT NULL UNIQUE,
	"ContainerDbGuid"	INTEGER,
	"InventoryProtoGuid"	INTEGER,
	"Slot"	INTEGER,
	"EntityProtoGuid"	INTEGER,
	"ArchiveData"	BLOB,
	FOREIGN KEY("ContainerDbGuid") REFERENCES "Player"("DbGuid") ON DELETE CASCADE,
	PRIMARY KEY("DbGuid")
);
CREATE TABLE "TeamUp" (
	"DbGuid"	INTEGER NOT NULL UNIQUE,
	"ContainerDbGuid"	INTEGER,
	"InventoryProtoGuid"	INTEGER,
	"Slot"	INTEGER,
	"EntityProtoGuid"	INTEGER,
	"ArchiveData"	BLOB,
	FOREIGN KEY("ContainerDbGuid") REFERENCES "Player"("DbGuid") ON DELETE CASCADE,
	PRIMARY KEY("DbGuid")
);
CREATE TABLE "Item" (
	"DbGuid"	INTEGER NOT NULL UNIQUE,
	"ContainerDbGuid"	INTEGER,
	"InventoryProtoGuid"	INTEGER,
	"Slot"	INTEGER,
	"EntityProtoGuid"	INTEGER,
	"ArchiveData"	BLOB,
	FOREIGN KEY("ContainerDbGuid") REFERENCES "Player"("DbGuid") ON DELETE CASCADE,
	FOREIGN KEY("ContainerDbGuid") REFERENCES "Avatar"("DbGuid") ON DELETE CASCADE,
	FOREIGN KEY("ContainerDbGuid") REFERENCES "TeamUp"("DbGuid") ON DELETE CASCADE,
	PRIMARY KEY("DbGuid")
);
CREATE TABLE "ControlledEntity" (
	"DbGuid"	INTEGER NOT NULL UNIQUE,
	"ContainerDbGuid"	INTEGER,
	"InventoryProtoGuid"	INTEGER,
	"Slot"	INTEGER,
	"EntityProtoGuid"	INTEGER,
	"ArchiveData"	BLOB,
	FOREIGN KEY("ContainerDbGuid") REFERENCES "Avatar"("DbGuid") ON DELETE CASCADE,
	PRIMARY KEY("DbGuid")
);
CREATE TABLE "Guild" (
	"Id"	INTEGER NOT NULL UNIQUE,
	"Name"	TEXT NOT NULL UNIQUE,
	"Motd"	TEXT NOT NULL,
	"CreatorDbGuid"	INTEGER,
	"CreationTime"	INTEGER,
	PRIMARY KEY("Id")
);
CREATE TABLE "GuildMember" (
	"PlayerDbGuid"	INTEGER NOT NULL UNIQUE,
	"GuildId"	INTEGER NOT NULL,
	"Membership"	INTEGER NOT NULL,
	FOREIGN KEY("PlayerDbGuid") REFERENCES "Account"("Id") ON DELETE CASCADE,
	FOREIGN KEY("GuildId") REFERENCES "Guild"("Id") ON DELETE CASCADE,
	PRIMARY KEY("PlayerDbGuid")
);
CREATE INDEX "IX_Avatar_ContainerDbGuid" ON "Avatar" ("ContainerDbGuid");
CREATE INDEX "IX_TeamUp_ContainerDbGuid" ON "TeamUp" ("ContainerDbGuid");
CREATE INDEX "IX_Item_ContainerDbGuid" ON "Item" ("ContainerDbGuid");
CREATE INDEX "IX_ControlledEntity_ContainerDbGuid" ON "ControlledEntity" ("ContainerDbGuid");
PRAGMA user_version=7;
'''
GROUPS = {'Avatars':'Avatar', 'TeamUps':'TeamUp', 'Items':'Item',
          'ControlledEntities':'ControlledEntity','Guilds':'Guild','GuildMembers':'GuildMember'}
BLOBS = {'PasswordHash','Salt','ArchiveData'}
TEXT = {'Email','PlayerName','Name','Motd'}
with closing(sqlite3.connect(':memory:')) as ref:
    ref.executescript(SCHEMA)
    COLS = {t:[r[1] for r in ref.execute(f'PRAGMA table_info("{t}")')]
            for t, in ref.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    REQUIRED = {t:{r[1] for r in ref.execute(f'PRAGMA table_info("{t}")') if r[3]} for t in COLS}

def require(condition, reason):
    if not condition:
        raise ValueError(reason)

def empty():
    return {t:{} for t in COLS}

def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'Repeated field in JSON.')
        result[key] = value
    return result

def store(rows, table, obj, from_json=False, legacy=False):
    require(isinstance(obj,dict),f'{table} must contain objects.')
    obj = obj.copy()
    if table=='Player' and (legacy or from_json):
        obj.pop('StartTargetRegionOverride',None)
        obj.setdefault('LastLogoutTime',0)
        obj.setdefault('Flags',0)
    if table=='Account' and from_json:
        obj.setdefault('UserLevel',0)
        obj.setdefault('Flags',0)
    keys=COLS[table]
    require(not (obj.keys()-set(keys)),f'Unknown {table} columns. Refusing to lose data.')
    for field in keys:
        require(field in obj,f'{table}.{field} is missing.')
        v=obj[field]
        if v is None and field not in REQUIRED[table]:
            continue
        if field in BLOBS:
            if from_json:
                require(isinstance(v,str),f'{table}.{field} must be Base64 text.')
                try:
                    v=obj[field]=base64.b64decode(v,validate=True)
                except (ValueError,binascii.Error):
                    raise ValueError(f'Invalid Base64 in {table}.{field}.')
            require(isinstance(v,bytes),f'{table}.{field} must be binary.')
        elif field in TEXT:
            require(isinstance(v,str) and '\0' not in v,f'Invalid {table}.{field} text.')
            if field!='Motd':
                require(v.strip(),f'Empty {table}.{field}.')
        else:
            require(type(v) is int and -(1<<63)<=v<(1<<63),f'Expected a signed 64-bit integer for {table}.{field}.')
    key=obj[keys[0]]
    require(key not in rows[table],f'Duplicate {table} ID within input.')
    rows[table][key]=tuple(obj[c] for c in keys)

def audit(rows):
    for t,ix in [('Account',1),('Account',2),('Guild',1)]:
        values=[r[ix].strip().casefold() for r in rows[t].values()]
        require(len(values)==len(set(values)),f'Conflicting {t} {COLS[t][ix]} values.')
    ids=set()
    for t in ('Account','Avatar','TeamUp','Item','ControlledEntity'):
        require(ids.isdisjoint(rows[t]),f'Cross-table identifier collision in {t}.')
        ids.update(rows[t])
    for t,ix,parent in [('Player',0,'Account'),('Avatar',1,'Player'),('TeamUp',1,'Player'),
                        ('ControlledEntity',1,'Avatar'),('GuildMember',0,'Account'),('GuildMember',1,'Guild')]:
        require(all(r[ix] in rows[parent] for r in rows[t].values()),f'{t} references a missing {parent}.')
    # The server declares three FKs against ONE Item column. It can belong to
    # any one of these types, so PRAGMA foreign_key_check alone is misleading.
    owners=set(rows['Player'])|set(rows['Avatar'])|set(rows['TeamUp'])
    return {k for k,r in rows['Item'].items() if r[1] not in owners}

def summary(rows, log=print):
    for t,group in rows.items():
        log(f'{t:<19} {len(group):>7,}')
    log(f'{"Total records":<19} {sum(map(len,rows.values())):>7,}')
    n=len(audit(rows))
    if n:
        log(f'Warning: {n} existing items have unresolved owners. All are retained.')

def load_json(path,log=print):
    with open(path,encoding='utf-8-sig') as stream:
        doc=json.load(stream,object_pairs_hook=unique)
    rows=empty()
    require(isinstance(doc,dict),'Expected an account object.')
    if 'Account' in doc and 'Players' in doc:
        accounts=doc.pop('Account')
        if not isinstance(accounts,list):
            accounts=[accounts]
        players=doc.pop('Players')
    else:
        require('Id' in doc and 'Player' in doc,'Select an MHServerEmu account JSON export.')
        accounts=[{c:doc.pop(c) for c in COLS['Account'] if c in doc}]
        players=[doc.pop('Player')]
    require(accounts and isinstance(players,list) and players,'Missing account or player.')
    require(not (doc.keys()-GROUPS.keys()),'Unknown JSON section. Check the export version.')
    for account in accounts:
        store(rows,'Account',account,True)
    for player in players:
        if isinstance(player,dict) and 'StartTargetRegionOverride' in player:
            log('Legacy region override has no schema 7 destination. The original JSON is unchanged.')
        store(rows,'Player',player,True)
    require(rows['Account'].keys()==rows['Player'].keys(),'Account and player IDs do not match.')
    for key,table in GROUPS.items():
        group=doc.get(key,[])
        require(isinstance(group,list),f'{key} must be an array.')
        for obj in group:
            store(rows,table,obj,True)
    require(not audit(rows),'JSON contains an item without a player, avatar or team-up owner.')
    return rows

def check_sidecars(path):
    require(not any(Path(str(path)+s).exists() for s in ('-journal','-wal','-shm')),
            'SQLite sidecar found. Close the server cleanly and use a consistent offline database copy.')

def read_db(path,log=print,allow_old=True):
    p=Path(path).resolve(strict=True)
    check_sidecars(p)
    rows=empty()
    with closing(sqlite3.connect(p.as_uri()+'?mode=ro&immutable=1',uri=True)) as con:
        con.execute('PRAGMA query_only=ON')
        con.execute('PRAGMA trusted_schema=OFF')
        version=con.execute('PRAGMA user_version').fetchone()[0]
        require(version==7 or (allow_old and version in (3,4,5,6)),
                f'Unsupported schema {version}. Expected version 7 or a compatible legacy database.')
        tables=set()
        for kind,name,sql in con.execute("SELECT type,name,sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'"):
            require(kind in ('index','table') and 'virtual table' not in (sql or '').lower(),
                    'Unexpected database objects. Use a standard account database.')
            if kind=='table':
                tables.add(name)
        require(tables<=COLS.keys() and (set(COLS) if version==7 else set(COLS)-{'Guild','GuildMember'})<=tables,
                'Account database tables do not match the expected schema.')
        require(con.execute('PRAGMA integrity_check').fetchall()==[('ok',)],'Database integrity check failed.')
        if version!=7:
            log(f'Legacy schema {version} read. Obsolete region overrides are omitted. Missing flags and logout times default to 0.')
        for t in tables:
            fields=[r[1] for r in con.execute(f'PRAGMA table_info("{t}")')]
            actual=set(fields)
            if version<7 and t=='Player':
                actual.discard('StartTargetRegionOverride')
                actual.update(['LastLogoutTime','Flags'])
            require(actual==set(COLS[t]),f'Incompatible columns in {t}.')
            for row in con.execute(f'SELECT * FROM "{t}"'):
                store(rows,t,dict(zip(fields,row)),legacy=version<7)
    check_sidecars(p)
    audit(rows)
    return rows

def combine(base, incoming, log=print):
    previous=audit(base)|audit(incoming)
    result=empty()
    skipped=0
    for t in COLS:
        result[t].update(base[t])
        for k,r in incoming[t].items():
            if k in base[t]:
                require(base[t][k]==r,f'{t} ID conflict. Same key, different values. No output saved.')
                skipped+=1
            else:
                result[t][k]=r
    # Combining different snapshots of the same player can resurrect deleted
    # items even if no individual primary key conflicts.
    common=base['Player'].keys() & incoming['Player'].keys()
    if common:
        def inventory(data):
            avatars={k for k,v in data['Avatar'].items() if v[1] in common}
            teamups={k for k,v in data['TeamUp'].items() if v[1] in common}
            owners=common|avatars|teamups
            return (avatars,teamups,{k for k,v in data['Item'].items() if v[1] in owners},
                    {k for k,v in data['ControlledEntity'].items() if v[1] in avatars})
        require(inventory(base)==inventory(incoming),
                'Overlapping accounts have different inventory or character lists. Merge stopped.')
    require(audit(result)==previous,'Merge would reassign an unresolved item. No output saved.')
    log(f'Added {sum(map(len,incoming.values()))-skipped:,} rows. Identical rows skipped: {skipped:,}.')
    return result

@contextmanager
def output(path,ext):
    dest=Path(path).absolute()
    require(dest.suffix.lower()==ext,'Output must end in '+ext)
    require(not os.path.lexists(dest),'Choose an unused output name. Existing files are protected.')
    check_sidecars(dest)
    with tempfile.TemporaryDirectory(prefix='.mht-',dir=dest.parent) as folder:
        temp=Path(folder)/('result'+ext)
        yield temp
        check_sidecars(dest)
        if os.name=='nt':
            os.rename(temp,dest)  # Windows rename fails on an existing destination
        else:
            os.link(temp,dest)   # POSIX rename would overwrite

def save_db(rows,path,log=print):
    audit(rows)
    with output(path,'.db') as temp:
        with closing(sqlite3.connect(temp)) as con:
            con.execute('PRAGMA foreign_keys=OFF')
            con.executescript(SCHEMA)
            with con:
                for t,fields in COLS.items():
                    placeholders=','.join('?' for _ in fields)
                    con.executemany(f'INSERT INTO "{t}" ({",".join(fields)}) VALUES ({placeholders})',rows[t].values())
        require(read_db(temp,allow_old=False)==rows,'Database verification failed. No output saved.')
    log('Verified schema 7, SQLite integrity and every field after reopening.')
    summary(rows,log)

def import_json_to_db(json_path,db_path,base=None,log=print):
    rows=load_json(json_path,log)
    if base:
        rows=combine(read_db(base,log),rows,log)
    save_db(rows,db_path,log)

def merge_databases(source_db,target_db,output_db,log=print):
    require(not os.path.samefile(source_db,target_db),'Select two different databases.')
    save_db(combine(read_db(target_db,log),read_db(source_db,log),log),output_db,log)

def subset(rows,aid):
    out=empty()
    require(aid in rows['Account'] and aid in rows['Player'],'No matching player for this account.')
    for t in ('Account','Player'):
        out[t][aid]=rows[t][aid]
    for t in ('Avatar','TeamUp','ControlledEntity','Item'):
        parents=({aid} if t in ('Avatar','TeamUp') else set(out['Avatar']) if t=='ControlledEntity'
                 else {aid}|set(out['Avatar'])|set(out['TeamUp']))
        out[t]={k:r for k,r in rows[t].items() if r[1] in parents}
    return out

def export_json(rows,aid,dest,log=print):
    selected=subset(rows,aid)
    if audit(rows):
        log('Warning: items with unresolved owners cannot be assigned to a single account. They remain in the source DB.')
    def encode(t,r):
        return {key:base64.b64encode(v).decode('ascii') if isinstance(v,bytes) else v for key,v in zip(COLS[t],r)}
    doc=encode('Account',selected['Account'][aid])
    doc['Player']=encode('Player',selected['Player'][aid])
    for key,t in GROUPS.items():
        if not t.startswith('Guild'):
            doc[key]=[encode(t,r) for r in selected[t].values()]
    with output(dest,'.json') as temp:
        temp.write_text(json.dumps(doc,ensure_ascii=False,indent=2),encoding='utf8')
        require(load_json(temp)==selected,'JSON verification failed.')
    summary(selected,log)
    log('Verified account export. Server guild data stays in the database.')
    log('This private file contains login data. Do not share it.')

def compare(rows,data,log=print):
    actual=empty()
    for aid in data['Account']:
        part=subset(rows,aid)
        for t in actual:
            actual[t].update(part[t])
    for t in ('Guild','GuildMember'):
        actual[t]={k:rows[t][k] for k in data[t] if k in rows[t]}
    problems=[]
    for t in COLS:
        matched=sum(actual[t].get(k)==r for k,r in data[t].items())
        if matched!=len(data[t]) or matched!=len(actual[t]):
            problems.append(f'{t} ({matched} equal, {len(data[t])} JSON, {len(actual[t])} DB)')
    require(not problems,'Differences: '+', '.join(problems))
    log('Exact match across all supplied account records and binary fields.')
    summary(data,log)

def main(args=None):
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=['convert','merge','check','compare','export','list','selftest'])
    parser.add_argument('--source')
    parser.add_argument('--base')
    parser.add_argument('--out')
    parser.add_argument('--id',type=int)
    a=parser.parse_args(args)
    if a.mode=='convert':
        import_json_to_db(a.source,a.out,a.base)
    elif a.mode=='merge':
        merge_databases(a.source,a.base,a.out)
    elif a.mode=='compare':
        require(a.source.lower().endswith('.json'),'Select the JSON first and the comparison database second.')
        compare(read_db(a.base),load_json(a.source))
    elif a.mode=='check':
        rows=load_json(a.source) if a.source.lower().endswith('.json') else read_db(a.source)
        summary(rows)
        print('Read-only check finished.')
    elif a.mode=='export':
        export_json(read_db(a.source),a.id,a.out)
    elif a.mode=='list':
        rows=read_db(a.source,lambda _:None)
        for k,r in rows['Account'].items():
            if k in rows['Player']:
                print(str(k)+'\t'+' '.join(r[2].split()))
    else:
        from selftest import run
        run()

if __name__=='__main__':
    try:
        main()
    except (ValueError,OSError,sqlite3.Error,TypeError,RecursionError) as ex:
        print('Stopped. '+str(ex))
        sys.exit(1)
