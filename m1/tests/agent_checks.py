"""Isolated synthetic agent trace. Never execute tool output or model code."""
import json
from pathlib import Path
from bench import user,status
from quality import post

def run(port,path):
    model=status(port)['instance']['model']
    base=dict(model=model,temperature=0,reasoning_effort='none',max_tokens=96)
    def record(label,answer,valid,usage):
        row=dict(task=label,answer=answer,valid=valid,usage=usage)
        print(label,valid,flush=True)
        with Path(path).open('a') as f:print(json.dumps(row),file=f)
    for lang,expr,want in [
        ('Swift','[3, 9, 12].filter { $0 > 5 }.reduce(0, +)','21'),
        ('JavaScript','[1,2,3].map(x => x * x).reduce((a,b) => a+b,0)','14'),
        ('Python','sum(i for i in range(9) if i % 3 == 0)','9')]:
        result=post(port,'',dict(base,messages=[user(f'{lang}: what value does this expression return? Answer with the integer alone. {expr}')]))
        content=result['choices'][0]['message']['content'].strip()
        record(lang,content,content==want,result['usage'])
    tools=[dict(type='function',function=dict(name='lookup',description='Return record for this key',strict=True,
          parameters=dict(type='object',properties=dict(key=dict(type='string')),required=['key'],additionalProperties=False)))]
    msgs=[dict(role='system',content='Call lookup for the requested key. If the tool returns a next key, call lookup for that next key. Return the final code alone.\n' + ''.join(f'Record {i} is archived.\n' for i in range(128))),user('Look up A12.')]
    for i,(key,reply) in enumerate([('A12','Next key: B24'),('B24','Final code: LIME-713')]):
        r=post(port,'',dict(base,messages=msgs,tools=tools,tool_choice='required'))
        msg=r['choices'][0]['message']
        calls=msg.get('tool_calls') or []
        try:ok=len(calls)==1 and calls[0]['function']['name']=='lookup' and json.loads(calls[0]['function']['arguments'])==dict(key=key)
        except ValueError:ok=False
        record('tool'+str(i),calls,ok,r['usage'])
        if not ok:return
        msgs.extend([msg,dict(role='tool',tool_call_id=calls[0]['id'],content=reply)])
    r=post(port,'',dict(base,messages=msgs,tools=tools,tool_choice='auto'))
    value=r['choices'][0]['message']['content']
    record('final',value,value.strip()=='LIME-713',r['usage'])
