"""Local JSON protocol for the Windows desktop host, RC2."""
import sys, json, os, hashlib, tempfile, shutil, sqlite3
from pathlib import Path
from datetime import datetime
from contextlib import redirect_stdout
from io import StringIO
import marvel_heroes_gui as m
from marvel_heroes_gui import require

def digest(p):
    with open(p,'rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def snapshot(paths):
    return hashlib.sha256(json.dumps([(str(p),digest(p)) for p in paths]).encode()).hexdigest()

def prune(rows,ids):
    avatars={k for k,r in rows['Avatar'].items() if r[1] in ids}
    teams={k for k,r in rows['TeamUp'].items() if r[1] in ids}
    owners=ids|avatars|teams
    for t,group in rows.items():
        if t=='Guild':
            continue
        for k,r in list(group.items()):
            remove=(r[1] in owners if t=='Item' else r[1] in avatars if t=='ControlledEntity'
                    else k in avatars if t=='Avatar' else k in teams if t=='TeamUp' else k in ids)
            if remove:
                del group[k]

def reconcile(base,inc,policy,report):
    retained={}
    previous=m.audit(base)|m.audit(inc)
    same=base['Account'].keys() & inc['Account'].keys()
    def norm(s): return s.strip().casefold()
    names={norm(v[2]):k for k,v in base['Account'].items()}
    emails={norm(v[1]):k for k,v in base['Account'].items()}
    collisions={k for k,v in inc['Account'].items()
                if names.get(norm(v[2]),k)!=k or emails.get(norm(v[1]),k)!=k}
    hits=same|collisions
    if hits:
        report['duplicates']+=len(hits)
        report['conflicts'].extend(inc['Account'][k][2] for k in sorted(hits))
        if collisions: report['canReplace']=False
        if policy=='replace':
            require(not collisions,'A player name or email belongs to a different account ID. Use Skip or cancel.')
            require(same<=inc['Player'].keys(),'Replacement needs a complete player record.')
            require(all(inc['Account'][k][1].strip().casefold()==base['Account'][k][1].strip().casefold() for k in same),
                    'Account IDs match but emails differ. Replacement blocked.')
            retained={k:base['GuildMember'][k] for k in same & base['GuildMember'].keys()
                      if k not in inc['GuildMember']}
            prune(base,same)
        else:
            if any(k in same and norm(inc['Account'][k][1])!=norm(base['Account'][k][1]) for k in hits):
                report['canReplace']=False
            prune(inc,hits)
            for gid,g in list(inc['Guild'].items()):
                if g[3] in hits and gid not in base['Guild'] and not any(v[1]==gid for v in inc['GuildMember'].values()):
                    del inc['Guild'][gid]
    result=m.combine(base,inc,lambda s:None)
    result['GuildMember'].update(retained)
    require(m.audit(result)==previous,'An item would change owners unexpectedly. Merge stopped.')
    return result

def publish(staged,dest,expected,report):
    m.check_sidecars(dest)
    if expected is None:
        if os.name=='nt': os.rename(staged,dest)
        else: os.link(staged,dest)
        return
    require(digest(dest)==expected,'Destination changed. Save again under a new name.')
    backup=dest.with_name(dest.name+'.'+datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.bak')
    pending=staged.with_suffix('.backup')
    with open(dest,'rb') as src, open(pending,'xb') as dst:
        shutil.copyfileobj(src,dst)
        dst.flush()
        os.fsync(dst.fileno())
    require(digest(pending)==expected==digest(dest),'Backup verification failed. Original kept.')
    if os.name=='nt':
        os.rename(pending,backup)
    else:
        os.link(pending,backup)
    require(digest(backup)==expected==digest(dest),'Backup verification failed. Original kept.')
    m.check_sidecars(dest)
    os.replace(staged,dest)
    report['backup']=str(backup)

def request(q):
    mode=q['mode']
    action=q.get('action','preview')
    if mode=='test':
        import selftest
        with redirect_stdout(StringIO()):
            selftest.run()
        import unittest
        suite=unittest.defaultTestLoader.loadTestsFromNames(['test_toolkit','test_rc2'])
        buf=StringIO()
        tests=unittest.TextTestRunner(stream=buf,verbosity=2).run(suite)
        if not tests.wasSuccessful():
            return {'error':'One or more diagnostic checks failed.','log':[buf.getvalue()]}
        return {'message':f'Self-test passed. All {tests.testsRun} checks passed using sample data.', 'log':[buf.getvalue()]}
    require(mode in ('convert','merge','export','verify','compare'),'Unknown mode.')
    paths=[Path(x).resolve(strict=True) for x in q['paths']]
    require(paths and (mode=='convert' or len(paths)==(2 if mode in ('merge','compare') else 1)),'Select all required files.')
    require(len(set(paths))==len(paths),'Use different input files.')
    if mode=='merge':
        require(not os.path.samefile(*paths),'Select two different databases.')
    for i,p in enumerate(paths):
        allowed=['.json','.db'] if mode=='verify' else ['.json'] if mode=='convert' or (mode=='compare' and i==0) else ['.db']
        require(p.is_file() and p.suffix.lower() in allowed,'Select a valid '+ ' or '.join(allowed)+' file.')
    token=snapshot(paths)
    saving=action=='save'
    if saving:
        require(q.get('token')==token,'Inputs changed after preview. Select the files again.')
    report=dict(token=token,duplicates=0,conflicts=[],canReplace=True,log=[],warnings=[],accounts=[])
    notes=report['log'].append
    policy=q.get('policy','ask')
    require(policy in ('ask','skip','replace'),'Unknown duplicate policy.')
    def load(p):
        try:
            if p.suffix.lower()=='.json':
                return m.load_json(p,notes)
            with m.closing(sqlite3.connect(p.as_uri()+'?mode=ro&immutable=1',uri=True)) as c:
                v=c.execute('pragma user_version').fetchone()[0]
            if v<7:
                report['warnings'].append(f'{p.name} uses schema {v}. Database output will use schema 7.')
            return m.read_db(p,notes)
        except (ValueError,sqlite3.Error) as e:
            raise ValueError(p.name+' • '+str(e)) from None
    if mode=='convert':
        rows=m.empty()
        for p in paths:
            rows=reconcile(rows,load(p),policy,report)
        notes(f'Validated {len(paths)} JSON file(s). Built-in schema 7.')
    elif mode=='merge':
        base,inc=load(paths[1]),load(paths[0])
        report['target']=len(base['Account'])
        report['incoming']=len(inc['Account'])
        rows=reconcile(base,inc,policy,report)
    elif mode=='compare':
        rows=load(paths[0])
        m.compare(load(paths[1]),rows,notes)
        report['message']='Exact match for the supplied account data.'
    else:
        rows=load(paths[0])
    if report['duplicates']:
        require(not saving or policy!='ask','Choose Skip or Replace before saving.')
        notes('Matching accounts: '+', '.join(report['conflicts']))
    unresolved=m.audit(rows)
    if unresolved:
        report['warnings'].append(f'{len(unresolved)} items have unresolved owners. '+(
            'These stay in the source database.' if mode=='export' else 'Database saves retain these rows.'))
    for k,r in rows['Account'].items():
        if mode=='export' and k not in rows['Player']: continue
        report['accounts'].append(dict(id=str(k),name=r[2],heroes=0,teams=0,items=0))
    players={int(v['id']):v for v in report['accounts']}
    owners=players.copy()
    for table,field in [('Avatar','heroes'),('TeamUp','teams')]:
        for entity,record in rows[table].items():
            owners[entity]=players[record[1]]
            owners[entity][field]+=1
    for record in rows['Item'].values():
        if record[1] in owners:
            owners[record[1]]['items']+=1
    if mode=='export':
        require(report['accounts'],'This database has no players to export.')
        aid=int(q.get('id') or report['accounts'][0]['id'])
        selected=m.subset(rows,aid)
        report['selected']=str(aid)
    else:
        selected=rows
    report['counts']={k:len(v) for k,v in selected.items()}
    report['total']=sum(report['counts'].values())
    notes(' • '.join(f'{k} {v:,}' for k,v in report['counts'].items()))
    require(snapshot(paths)==token,'Files changed while being read. Use offline copies.')
    if saving:
        require(mode in ('convert','merge','export'),'Read-only operation.')
        dest=Path(q['dest']).absolute()
        suffix='.json' if mode=='export' else '.db'
        require(dest.suffix.lower()==suffix,'Filename must end with '+suffix)
        require(not dest.is_symlink(),'Choose a regular file destination.')
        m.check_sidecars(dest)
        expected=None
        if os.path.lexists(dest):
            require(q.get('overwrite') is True and dest.is_file(),'Choose a new filename or confirm replacement.')
            require(not any(os.path.samefile(dest,p) for p in paths[:1] if mode=='merge'),
                    'The incoming database is protected. Use a new filename or the target.')
            require(dest.stat().st_nlink==1,'Cannot replace a linked file.')
            if suffix=='.db':
                with dest.open('rb') as stream: header=stream.read(16)
                require(header==b'SQLite format 3\0','Only an existing SQLite database can be replaced. Choose a new name.')
            if mode=='merge' and os.path.samefile(dest,paths[1]):
                require(policy!='ask' or not report['duplicates'],'Resolve duplicate accounts first.')
            expected=digest(dest)
        with tempfile.TemporaryDirectory(dir=dest.parent,prefix='.toolkit-') as work:
            stage=Path(work)/('verified'+suffix)
            if mode=='export':
                m.export_json(rows,aid,stage,notes)
            else:
                m.save_db(rows,stage,notes)
            require(snapshot(paths)==token,'Inputs changed during save. No output published.')
            publish(stage,dest,expected,report)
        report['saved']=str(dest)
    return report

if __name__=='__main__':
    try:
        result=request(json.load(sys.stdin))
    except Exception as e:
        result={'error':str(e) or 'Unable to process these files.'}
    print(json.dumps(result,ensure_ascii=True))
