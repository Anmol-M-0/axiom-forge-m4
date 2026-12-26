"""The two schemas in docs/spec/ against every case: a request that gives anything but BadInput, BadProgram or TooLarge must fit the schema,
and every result must fit its own. Also counts the bad requests that the schema already refuses.
usage: schemas.py SPEC-FOLDER lang34.py      needs the package jsonschema"""
import json,os,sys,jsonschema
G={'__name__':'m'}; exec(open(sys.argv[2]).read(),G); at=lambda n:json.load(open(os.path.join(sys.argv[1],n)))
Q,R=[jsonschema.Draft202012Validator(at(n+'.schema.json')) for n in('request','result')]; bad=0; shape=[0,0]
for x in at('cases.json')['cases']+[dict(name=x['name'],raw=x['text']) for x in at('requests.json')['requests'] if 'text' in x]:
    raw=x['raw'] if 'raw' in x else json.dumps(dict(language='3.4',program=x['program'],input=x['input']))
    t=json.loads(G['decide'](raw.encode()))
    if not R.is_valid(t): bad+=1; print('RESULT',x['name'])
    try: q=json.loads(raw)
    except (ValueError,RecursionError): continue
    ok=Q.is_valid(q)
    if t['outcome'] in('BadInput','BadProgram','TooLarge'): shape[ok]+=1
    elif not ok: bad+=1; print('REQUEST',x['name'],next(Q.iter_errors(q)).message[:200])
print('faults',bad,'| refused requests that the schema refuses too:',shape[0],'of',sum(shape)); sys.exit(bool(bad))
