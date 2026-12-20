import json, re, pathlib, collections
base = pathlib.Path(__file__).resolve().parent
lines = (base / 'source.txt').read_text(encoding='utf-8').splitlines()
questions = []
chapter = kind = ''
q = None
extras = []
for line in lines:
    s = line.strip()
    if re.match(r'^\d+ .+站（第.+章）$', s):
        chapter = s
    elif re.match(r'^\d+\.\d+ (单选题|多选题|判断题)$', s):
        kind = s.split()[-1]
    elif re.match(r'^\d+\. .*（原题号：\s*\d+）$', s):
        m = re.match(r'^(\d+)\. (.*)（原题号：\s*(\d+)）$', s)
        q = dict(id=int(m[3]), local=int(m[1]), stem=m[2].strip(), chapter=chapter, kind=kind, options={}, answer='', rawanswer='')
        questions.append(q)
    elif q and re.match(r'^[A-Z]\. ', s):
        q['options'][s[0]] = s[3:]
    elif q and s.startswith('答案：'):
        q['rawanswer'] = s
        m = re.match(r'([A-D](?:[、,，]\s*[A-D])*)', s[3:].strip())
        q['answer'] = ''.join(re.findall('[A-D]', m[1])) if m else ''
    elif q and s and not re.match(r'^原题号|^\d+ .+站|^\d+\.\d+ ', s):
        extras.append((q['id'], s))
counts = collections.Counter(q['kind'] for q in questions)
ids = collections.Counter(q['id'] for q in questions)
bad = [(q['id'],q['rawanswer'],q['options']) for q in questions if not q['answer'] or not set(q['answer']) <= set(q['options']) or (q['kind'] != '多选题' and len(q['answer']) != 1)]
report = {'count':len(questions),'types':counts,'duplicate_ids':[i for i,n in ids.items() if n>1],'missing_ids':[i for i in range(1408,2811) if i not in ids],'bad':bad,'extras':extras}
(base / 'questions.json').write_text(json.dumps(questions,ensure_ascii=False,indent=2),encoding='utf-8')
(base / 'audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')