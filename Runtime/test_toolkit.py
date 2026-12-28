"""Regression suite. Run with python -B -m unittest -v test_toolkit."""
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from selftest import fixture
import marvel_heroes_gui as app

class Cases(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir=Path(tmp.name)
        self.j=self.dir/'tést hero.json'
        self.o=self.dir/'output.db'
        self.a=fixture()
        self.say=lambda s:None
        self.write(self.a)
    def write(self,v):
        self.j.write_text(json.dumps(v),encoding='utf-8-sig')
    def convert(self):
        app.import_json_to_db(self.j,self.o,log=self.say)
    def reject(self):
        self.write(self.a)
        with self.assertRaises(ValueError):
            self.convert()
        self.assertFalse(self.o.exists())
    def test_export(self):
        self.a['PlayerName']='Démo Ω'
        self.write(self.a)
        self.convert()
        dest=self.dir/'account.json'
        app.export_json(app.read_db(self.o),self.a['Id'],dest,self.say)
        self.assertEqual(json.loads(dest.read_text(encoding='utf8')),self.a)
    def test_permissions(self):
        self.convert()
        r=app.read_db(self.o)
        self.assertEqual(r['Account'][self.a['Id']][-2:],(1,5))
        self.assertEqual(r['Player'][self.a['Id']][-2:],(1234567890,3))
    def test_binary(self):
        self.convert()
        r=app.read_db(self.o)
        self.assertEqual(next(iter(r['Item'].values()))[-1],bytes([0,1,2,255]))
    def test_legacy(self):
        p=self.a['Player']
        p['StartTargetRegionOverride']=123
        del p['Flags'],p['LastLogoutTime']
        self.write(self.a)
        self.convert()
        self.assertEqual(app.read_db(self.o)['Player'][self.a['Id']][-2:],(0,0))
    def test_bulk(self):
        bulk={'Account':{k:self.a[k] for k in app.COLS['Account']},'Players':[self.a['Player']]}
        bulk.update({k:self.a[k] for k in app.GROUPS if k in self.a})
        self.write(bulk)
        self.convert()
        self.assertEqual(sum(map(len,app.read_db(self.o).values())),8)
    def test_guild(self):
        self.a['Guilds']=[dict(Id=12,Name='Gamma',Motd='',CreatorDbGuid=self.a['Id'],CreationTime=131)]
        self.a['GuildMembers']=[dict(PlayerDbGuid=self.a['Id'],GuildId=12,Membership=1)]
        self.write(self.a)
        self.convert()
        self.assertEqual(app.read_db(self.o)['GuildMember'][self.a['Id']][1:],(12,1))
    def test_new_account_and_idempotence(self):
        self.convert()
        self.write(fixture(2))
        b=self.dir/'b.db'
        app.import_json_to_db(self.j,b,self.o,self.say)
        self.assertEqual(len(app.read_db(b)['Account']),2)
        c=self.dir/'merged.db'
        app.merge_databases(self.o,b,c,self.say)
        self.assertEqual(app.read_db(b),app.read_db(c))
    def test_clashing_id(self):
        self.convert()
        self.a['Items'][0]['Slot']=99
        self.write(self.a)
        b=self.dir/'other.db'
        with self.assertRaises(ValueError):
            app.import_json_to_db(self.j,b,self.o,self.say)
        self.assertFalse(b.exists())
    def test_inventory_conflict(self):
        self.convert()
        self.a['Items'].pop()
        self.write(self.a)
        with self.assertRaisesRegex(ValueError,'different inventory'):
            app.combine(app.read_db(self.o),app.load_json(self.j),self.say)
    def test_unresolved_db_item_retained(self):
        self.convert()
        with closing(sqlite3.connect(self.o)) as c:
            c.execute('PRAGMA foreign_keys=OFF')
            c.execute('update Item set ContainerDbGuid=123')
            c.commit()
        old=app.read_db(self.o)
        self.assertEqual(len(app.audit(old)),3)
        dest=self.dir/'fresh.db'
        app.save_db(old,dest,self.say)
        self.assertEqual(app.read_db(dest),old)
    def test_email_collision(self):
        self.convert()
        incoming=fixture(2)
        incoming['Email']=self.a['Email'].upper()
        self.write(incoming)
        with self.assertRaises(ValueError):
            app.combine(app.read_db(self.o),app.load_json(self.j),self.say)
    def test_unknown_version(self):
        self.convert()
        with closing(sqlite3.connect(self.o)) as c:
            c.execute('pragma user_version=8')
        with self.assertRaises(ValueError):
            app.read_db(self.o)
    def test_sidecar(self):
        self.convert()
        Path(str(self.o)+'-wal').touch()
        with self.assertRaises(ValueError):
            app.read_db(self.o)
    def test_unknown_column(self):
        self.convert()
        with closing(sqlite3.connect(self.o)) as c:
            c.execute('alter table Player add column Future integer')
        with self.assertRaises(ValueError):
            app.read_db(self.o)
    def test_overwrite(self):
        self.o.write_bytes(b'keep')
        with self.assertRaises(ValueError):
            self.convert()
        self.assertEqual(self.o.read_bytes(),b'keep')
    def test_failed_publish(self):
        with self.assertRaises(RuntimeError):
            with app.output(self.o,'.db') as temp:
                temp.write_bytes(b'partial')
                raise RuntimeError()
        self.assertFalse(self.o.exists())
    def test_bad_base64(self):
        self.a['Items'][2]['ArchiveData']='!!!'
        self.reject()
    def test_unknown_key(self):
        self.a['Skills']=[]
        self.reject()
    def test_missing_id(self):
        del self.a['Player']['DbGuid']
        self.reject()
    def test_inexact_number(self):
        self.a['Items'][1]['DbGuid']=1.5
        self.reject()
    def test_overflow(self):
        self.a['Player']['StartTarget']=1<<63
        self.reject()
    def test_duplicate_row(self):
        self.a['Avatars']*=2
        self.reject()
    def test_duplicate_json_key(self):
        self.j.write_text('{"Id":1,"Id":2}',encoding='utf8')
        with self.assertRaisesRegex(ValueError,'Repeated'):
            self.convert()
    def test_mismatched_player(self):
        self.a['Player']['DbGuid']+=11
        self.reject()
    def test_invalid_container(self):
        self.a['Items'][0]['ContainerDbGuid']=10
        self.reject()
    def test_controlled_entity(self):
        self.a['ControlledEntities'][0]['ContainerDbGuid']=self.a['Id']
        self.reject()
    def test_cross_table_conflict(self):
        self.a['Items'][0]['DbGuid']=self.a['Avatars'][0]['DbGuid']
        self.reject()
    def test_compare_difference(self):
        self.convert()
        self.a['UserLevel']=0
        self.write(self.a)
        with self.assertRaisesRegex(ValueError,'Differences'):
            app.compare(app.read_db(self.o),app.load_json(self.j),self.say)
    def test_reject_invalid_db(self):
        self.o.write_bytes(b'X'*200)
        with self.assertRaises(sqlite3.DatabaseError):
            app.read_db(self.o)
    def test_sqlite_null(self):
        self.a['Player']['ArchiveData']=None
        self.write(self.a)
        self.convert()
        self.assertIsNone(app.read_db(self.o)['Player'][self.a['Id']][1])
if __name__=='__main__':
    unittest.main()
