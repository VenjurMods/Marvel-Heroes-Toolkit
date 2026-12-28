"""Offline smoke tests. Only synthetic data in a private temporary directory."""
import json
import tempfile
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import marvel_heroes_gui as app

def fixture(n=1):
    a=0x2000000000000000+100*n
    def entity(offset,owner):
        return dict(DbGuid=a+offset,ContainerDbGuid=a+owner,InventoryProtoGuid=-9007199254740997,
                    Slot=offset,EntityProtoGuid=-7130000000000000101,ArchiveData='AAEC/w==')
    return dict(Id=a,Email=f'test{n}@example.invalid',PlayerName=f'Offline{n}',PasswordHash='AQID',
                Salt='BAUG',Flags=5,UserLevel=1,
                Player=dict(DbGuid=a,ArchiveData='AABm',StartTarget=0,AOIVolume=2,GazillioniteBalance=4,
                            LastLogoutTime=1234567890,Flags=3),
                Avatars=[entity(1,0)],TeamUps=[entity(2,0)],ControlledEntities=[entity(3,1)],
                Items=[entity(4,0),entity(5,1),entity(6,2)])

def run():
    with tempfile.TemporaryDirectory(prefix='MHT-check-') as folder,redirect_stdout(StringIO()):
        p=Path(folder)
        for n in (1,2):
            j=p/f'{n}.json'
            j.write_text(json.dumps(fixture(n)),encoding='utf-8-sig')
            app.import_json_to_db(j,p/f'{n}.db')
        app.merge_databases(p/'1.db',p/'2.db',p/'out.db')
        rows=app.read_db(p/'out.db')
        app.require(len(rows['Account'])==2,'Merge check failed.')
        app.export_json(rows,fixture()['Id'],p/'export.json')
        app.require(json.loads((p/'export.json').read_text(encoding='utf8'))==fixture(),'Export check failed.')
        app.compare(rows,app.load_json(p/'1.json'))
        app.require(app.combine(rows,rows)==rows,'Duplicate check failed.')
        try:
            app.save_db(rows,p/'out.db')
        except ValueError:
            pass
        else:
            raise ValueError('Overwrite protection failed.')
    print('Conversion, merge, export, comparison and file protection passed.')
    print('Synthetic data only. No account files were opened.')
    print()
    print('To convert a single account, select the JSON and leave Base DB empty.')
    print('Choose a new filename, then select Create database.')

if __name__=='__main__':
    run()
