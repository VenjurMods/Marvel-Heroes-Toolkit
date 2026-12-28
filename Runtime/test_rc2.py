"""Synthetic RC2 acceptance cases. No real accounts required."""
import json, unittest, tempfile, os
from pathlib import Path
from unittest.mock import patch
from desktop import request
from selftest import fixture
import marvel_heroes_gui as m

class RC2(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p=Path(tmp.name)
        self.a=self.make('First',fixture(1))
        self.b=self.make('Second',fixture(2))
        third=fixture(1)
        third['Player']['Flags']=85
        third['Items'].pop()
        self.c=self.make('Third',third)
        self.o=self.p/'Account.db'
    def make(self,name,obj):
        path=self.p/(name+'.json')
        path.write_text(json.dumps(obj),encoding='utf-8-sig')
        return str(path)
    def runjob(self,paths,mode='convert',dest=None,policy='ask',overwrite=False,**kw):
        q=dict(mode=mode,paths=list(map(str,paths)),policy=policy,**kw)
        r=request(q)
        if dest:
            r=request(dict(q,action='save',token=r['token'],dest=str(dest),overwrite=overwrite))
        return r
    def test_preview_only(self):
        r=self.runjob([self.a])
        self.assertEqual(r['accounts'][0]['items'],3)
        self.assertFalse(self.o.exists())
        self.assertNotIn('example.invalid',str(r))
    def test_batch_25(self):
        paths=[self.make('Ω '+str(i),fixture(i)) for i in range(25)]
        self.assertEqual(self.runjob(paths,dest=self.o)['total'],200)
        self.assertEqual(len(m.read_db(self.o)['Account']),25)
    def test_duplicate_hold(self):
        with self.assertRaisesRegex(ValueError,'Choose Skip'):
            self.runjob([self.a,self.c],dest=self.o)
        self.assertFalse(self.o.exists())
    def test_batch_skip(self):
        r=self.runjob([self.a,self.c,self.b],dest=self.o,policy='skip')
        self.assertEqual((r['duplicates'],r['total']),(1,16))
    def test_batch_replace(self):
        r=self.runjob([self.a,self.c,self.b],dest=self.o,policy='replace')
        self.assertEqual(r['total'],15)
        self.assertEqual(m.read_db(self.o)['Player'][fixture()['Id']][-1],85)
    def test_invalid_partial_batch(self):
        Path(self.c).write_text('{"Id":')
        with self.assertRaises(ValueError):
            self.runjob([self.a,self.b,self.c],dest=self.o)
        self.assertFalse(self.o.exists())
    def test_skip_new_id_same_email(self):
        obj=fixture(3)
        obj['Email']=fixture()['Email']
        r=self.runjob([self.a,self.make('d',obj)],policy='skip',dest=self.o)
        self.assertFalse(r['canReplace'])
        self.assertEqual(r['total'],8)
    def test_replace_block(self):
        obj=fixture(3)
        obj['PlayerName']=fixture()['PlayerName']
        with self.assertRaises(ValueError):
            self.runjob([self.a,self.make('d',obj)],policy='replace',dest=self.o)
    def test_identity_block(self):
        obj=fixture(1)
        obj['Email']='changed@example.invalid'
        with self.assertRaises(ValueError):
            self.runjob([self.a,self.make('d',obj)],policy='replace',dest=self.o)
    def test_input_changed(self):
        q=dict(mode='convert',paths=[self.a])
        token=request(q)['token']
        Path(self.a).write_text(json.dumps(fixture(3)))
        with self.assertRaisesRegex(ValueError,'changed'):
            request(dict(q,token=token,action='save',dest=str(self.o)))
    def test_backup(self):
        self.runjob([self.a],dest=self.o)
        old=self.o.read_bytes()
        r=self.runjob([self.b],dest=self.o,overwrite=True)
        self.assertEqual(Path(r['backup']).read_bytes(),old)
        self.assertNotEqual(self.o.read_bytes(),old)
    def test_backup_failure(self):
        self.runjob([self.a],dest=self.o)
        old=self.o.read_bytes()
        with patch('desktop.shutil.copyfileobj',side_effect=OSError('No room')), self.assertRaises(OSError):
            self.runjob([self.b],dest=self.o,overwrite=True)
        self.assertEqual(self.o.read_bytes(),old)
        self.assertFalse(list(self.p.glob('*.bak')))
    def test_no_permission(self):
        self.runjob([self.a],dest=self.o)
        with self.assertRaises(ValueError):
            self.runjob([self.b],dest=self.o)
    def test_sidecar_dest(self):
        Path(str(self.o)+'-wal').touch()
        with self.assertRaises(ValueError):
            self.runjob([self.a],dest=self.o)
    def pair(self):
        inc=self.p/'incoming.db'
        self.runjob([self.a],dest=self.o)
        self.runjob([self.c,self.b],dest=inc)
        return [inc,self.o]
    def test_merge_skip(self):
        pair=self.pair()
        self.assertEqual(self.runjob(pair,'merge',self.p/'fresh.db','skip')['total'],16)
    def test_merge_replace_target(self):
        pair=self.pair()
        orig=self.o.read_bytes()
        r=self.runjob(pair,'merge',self.o,'replace',True)
        self.assertEqual(Path(r['backup']).read_bytes(),orig)
        self.assertEqual(r['total'],15)
    def test_merge_protect_import(self):
        pair=self.pair()
        with self.assertRaisesRegex(ValueError,'incoming'):
            self.runjob(pair,'merge',pair[0],'replace',True)
    def test_export_and_compare(self):
        self.runjob([self.a,self.b],dest=self.o)
        path=self.p/'new.json'
        self.runjob([self.o],'export',path,id=str(fixture(2)['Id']))
        self.assertEqual(json.loads(path.read_text(encoding='utf8')),fixture(2))
        self.assertIn('Exact match',self.runjob([path,self.o],'compare')['message'])
    def test_guild_replacement(self):
        obj=fixture(1)
        obj['Guilds']=[dict(Id=12,Name='Gamma',Motd='',CreatorDbGuid=obj['Id'],CreationTime=131)]
        obj['GuildMembers']=[dict(PlayerDbGuid=obj['Id'],GuildId=12,Membership=1)]
        r=self.runjob([self.make('guild',obj),self.c],dest=self.o,policy='replace')
        self.assertEqual(r['counts']['GuildMember'],1)
    def test_verify_only(self):
        self.assertEqual(self.runjob([self.a],'verify')['total'],8)
        self.assertFalse(self.o.exists())
if __name__=='__main__':unittest.main()
