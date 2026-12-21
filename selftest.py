import app, tempfile, pathlib, collections, tkinter as tk, csv, sqlite3
Q = app.QUESTIONS
assert len(Q)==1403 and len({q['id'] for q in Q})==1403
assert all('explanation' in q for q in Q)
assert all(q['explanation']=='' for q in Q if q['kind']=='判断题' and q['options'][q['answer'][0]]=='对')
assert all(q['explanation'] for q in Q if q['kind']=='判断题' and q['options'][q['answer'][0]]=='错')
assert all(q['explanation'] for q in Q if q['kind']!='判断题')
assert '法治意识' in app.explanation_for(app.BYID[2196]) and '看齐意识' in app.explanation_for(app.BYID[2196])
assert '直接动力' in app.explanation_for(app.BYID[1911])
assert '农民' in app.explanation_for(app.BYID[1548])
assert '该选项概括了题干' not in '\n'.join(q['explanation'] for q in Q)
wrapped = app.wrap_option('两制并存，在祖国统一的前提下，国家的主体部分实行社会主义制度', 'C', 12, len)
assert wrapped.startswith('C. 两制并存') and '\n' in wrapped
assert all(len(line) <= 12 for line in wrapped.splitlines())
assert '邓小平理论' in app.explanation_for(next(q for q in Q if q['id']==1408))
assert '“小康”应为“全面”' in app.explanation_for(next(q for q in Q if q['id']==2415))
assert app.explanation_for(next(q for q in Q if q['id']==1410)) == ''
assert collections.Counter(q['kind'] for q in Q)=={'单选题':567,'多选题':290,'判断题':546}
assert set(q['id'] for q in Q)==set(range(1408,2811))
assert all(q['stem'] and q['answer'] and set(q['answer'])<=set(q['options']) and all(q['options'][x] in q['rawanswer'] for x in q['answer']) for q in Q)
print('corpus OK')
td = pathlib.Path(tempfile.mkdtemp()); db = app.connect(td/'logic.db')
for kind in ('单选题','判断题','多选题'):
    q = next(q for q in Q if q['kind']==kind and (kind!='多选题' or 1<len(q['answer'])<len(q['options'])))
    order = list(reversed(q['options']))
    _,ok = app.record(db,q,q['answer'],order,False); assert ok
    wrong = [next(x for x in q['options'] if x not in q['answer'])]
    _,ok = app.record(db,q,wrong,order,False); assert not ok
    if kind=='多选题':
        _,ok = app.record(db,q,q['answer'][:-1],order,False); assert not ok
        _,ok = app.record(db,q,q['answer']+wrong[0],order,False); assert not ok
print('grading OK')
db.close(); db = app.connect(td/'streak.db'); q = Q[0]; order = list(q['options'])
for _ in range(3): rid,ok = app.record(db,q,q['answer'],order,False)
assert app.stats(db)[q['id']][4]==3
app.mark(db,rid); s=app.stats(db)[q['id']]; assert s[0]==3 and s[4]==0 and s[3]==1
for _ in range(3): app.record(db,q,q['answer'],order,False)
_,ok = app.record(db,q,[next(x for x in order if x not in q['answer'])],order,False); assert not ok and app.stats(db)[q['id']][4]==0
for _ in range(3): app.record(db,q,q['answer'],order,False)
app.record(db,q,q['answer'],order,True); assert app.stats(db)[q['id']][4]==0
before = app.stats(db); db.close(); db=app.connect(td/'streak.db'); assert app.stats(db)==before; db.close()
print('streak, guess, reopen OK')
root = tk.Tk(); root.withdraw(); a = app.App(root,td/'coverage.db'); a.mode.set('全题覆盖')
a.next(); skipped = a.q['id']; a.next(); assert skipped not in app.stats(a.db)
def answer(a):
    if a.q['kind']=='多选题':
        for k,v in a.values.items(): v.set(k in a.q['answer'])
    else: a.single.set(a.q['answer'])
    a.submit()
seen = set()
for i in range(1403):
    q = a.q; assert q and q['id'] not in seen
    seen.add(q['id']); answer(a)
    assert a.db.execute('SELECT correct FROM history WHERE id=?',(a.rid,)).fetchone()[0]==1
    a.next()
assert a.q is None and len(seen)==1403 and skipped in seen and len(app.stats(a.db))==1403
rows = list(a.db.execute('SELECT qid,selected,display_order,correct FROM history'))
assert any(order!=''.join(app.BYID[qid]['options']) for qid,sel,order,ok in rows)
assert all(set(sel)==set(app.BYID[qid]['answer']) and set(order)==set(app.BYID[qid]['options']) and ok for qid,sel,order,ok in rows)
assert all(order==''.join(app.BYID[qid]['options']) for qid,sel,order,ok in rows if app.BYID[qid]['kind']=='判断题')
print('coverage 1403, skip, shuffle OK')
errors = []; app.messagebox.showinfo = lambda *a,**k: None
app.messagebox.showerror = lambda *a,**k: errors.append(a)
app.messagebox.askyesno = lambda *a,**k: True
backup = td/'backup.db'; app.filedialog.asksaveasfilename = lambda **k: str(backup)
a.backup(); assert backup.exists() and not errors
q = Q[0]; order = list(q['options']); wrong = [next(x for x in order if x not in q['answer'])]
app.record(a.db,q,wrong,order,False); assert a.db.execute('SELECT COUNT(*) FROM history').fetchone()[0]==1404
app.filedialog.askopenfilename = lambda **k: str(backup)
a.restore(); assert not errors and a.db.execute('SELECT COUNT(*) FROM history').fetchone()[0]==1403
prebackup = list((td/'自动备份').glob('*.db')); assert len(prebackup)==1
testdb = sqlite3.connect(prebackup[0]); assert testdb.execute('SELECT COUNT(*) FROM history').fetchone()[0]==1404; testdb.close()
bad = td/'bad.db'; bad.write_text('not a database'); app.filedialog.askopenfilename = lambda **k: str(bad)
a.restore(); assert errors and a.db.execute('SELECT COUNT(*) FROM history').fetchone()[0]==1403; errors.clear()
bad2=app.connect(td/'badtime.db'); bad2.execute('INSERT INTO history(qid,time,selected,display_order,correct,unsure) VALUES(?,?,?,?,?,?)',(q['id'],'bad-time',q['answer'],''.join(order),1,0)); bad2.commit(); bad2.close()
app.filedialog.askopenfilename=lambda **k: str(td/'badtime.db'); a.restore(); assert errors and a.db.execute('SELECT COUNT(*) FROM history').fetchone()[0]==1403; errors.clear()
app.record(a.db,q,wrong,order,False); app.filedialog.askdirectory = lambda **k: str(td); a.export(); assert not errors
stat = list(td.glob('逐题统计_*.csv')); wrongs = list(td.glob('历史错题_*.csv')); hist = list(td.glob('完整作答记录_*.csv'))
assert len(stat)==len(wrongs)==len(hist)==1
def count_csv(p):
    with p.open(encoding='utf-8-sig',newline='') as f: return len(list(csv.reader(f)))
assert count_csv(stat[0])==1404 and count_csv(wrongs[0])==2 and count_csv(hist[0])==1405
print('backup, restore, invalid restore, CSV OK')
a.db.close(); root.destroy()
root = tk.Tk(); root.withdraw(); a = app.App(root,td/'smart.db')
q = Q[0]; a.search.set(str(q['id'])); a.chapter.set(q['chapter']); a.kind.set(q['kind']); a.next()
assert a.q['id']==q['id']; answer(a); n=a.db.execute('SELECT COUNT(*) FROM history').fetchone()[0]
assert '解析：' in a.result.get() and q['explanation'] in a.result.get()
a.mark_guess(); assert a.db.execute('SELECT COUNT(*) FROM history').fetchone()[0]==n and app.stats(a.db)[q['id']][4]==0
a.search.set(''); a.chapter.set('全部章节'); a.kind.set('全部题型')
fresh = 0
for i in range(15):
    a.next(); fresh += int(a.q['id'] not in app.stats(a.db)); answer(a)
assert fresh==9
a.db.close(); root.destroy(); print('filter, post-mark, smart schedule OK')

root = tk.Tk(); root.withdraw(); path = td/'familiar.db'; a = app.App(root,path)
q = Q[0]; a.search.set(str(q['id'])); a.next(); before = app.stats(a.db)
a.toggle_familiar()
assert a.q is None and a.familiar_button['state']=='disabled'
assert q['id'] in a.familiar and app.stats(a.db)==before
a.db.close(); root.destroy()
root = tk.Tk(); root.withdraw(); a = app.App(root,path)
assert q['id'] in a.familiar
a.search.set(str(q['id'])); a.next(); assert a.q is None
a.mode.set('已标记熟题'); a.next(); assert a.q['id']==q['id']
a.toggle_familiar(); assert a.q is None and q['id'] not in a.familiar
a.mode.set('智能复习'); a.next(); assert a.q['id']==q['id']
answer(a); a.toggle_familiar(); assert a.q is None
# Exercises fresh, review, and mastered fallback scheduling with a marked wrong answer.
wrong = [next(k for k in q['options'] if k not in q['answer'])]
app.record(a.db,q,wrong,list(q['options']),False)
for _ in range(3): app.record(a.db,q,q['answer'],list(q['options']),False)
for phase in range(20):
    a.db.execute('DELETE FROM history WHERE qid=?',(Q[1]['id'],))
    for _ in range(phase): app.record(a.db,Q[1],Q[1]['answer'],list(Q[1]['options']),False)
    a.next(); assert a.q is None
a.search.set('');
for _ in range(25): a.next(); assert a.q and a.q['id']!=q['id']
a.mode.set('全题覆盖'); a.search.set(str(Q[2]['id'])); a.next(); a.toggle_familiar()
assert a.q['id']==Q[2]['id'] and Q[2]['id'] not in app.stats(a.db)
a.mode.set('智能复习'); a.next(); assert a.q is None
backup = td/'familiar-backup.db'; app.filedialog.asksaveasfilename=lambda **k: str(backup); a.backup()
a.mode.set('已标记熟题'); a.next(); a.toggle_familiar()
app.filedialog.askopenfilename=lambda **k: str(backup); a.restore()
assert Q[2]['id'] in a.familiar and q['id'] in a.familiar and not errors
export_dir = td/'familiar-export'; export_dir.mkdir(); app.filedialog.askdirectory=lambda **k: str(export_dir); a.export()
with next(export_dir.glob('逐题统计_*.csv')).open(encoding='utf-8-sig',newline='') as f:
    rows = list(csv.DictReader(f))
assert next(row for row in rows if row['原题号']==str(q['id']))['手动熟题']=='是'
legacy = td/'legacy.db'; old = app.connect(legacy); old.execute('DROP TABLE familiar'); old.commit(); old.close()
app.filedialog.askopenfilename=lambda **k: str(legacy); a.restore()
assert not a.familiar and not errors and a.q is None
a.db.close(); root.destroy(); print('manual familiar, exclusions, undo, restart, backup, export, legacy restore OK')

root = tk.Tk(); root.withdraw(); a = app.App(root,td/'chapter-progress.db')
chapter = Q[0]['chapter']; unit = [q for q in Q if q['chapter']==chapter]
a.chapter.set(chapter)
assert f'未做剩余 {len(unit)} 题' in a.chapter_progress.get()
a.next(); a.next(); assert f'未做剩余 {len(unit)} 题' in a.chapter_progress.get()
for q in unit[:-1]: app.record(a.db,q,q['answer'],list(q['options']),False)
a.refresh(); assert '未做剩余 1 题' in a.chapter_progress.get()
last = unit[-1]; a.search.set(str(last['id'])); a.next(); answer(a)
assert '未做剩余 0 题' in a.chapter_progress.get() and '全部题目已完成首轮作答' in a.chapter_progress.get()
assert 'bold' in a.kind_label.cget('font') and a.kind_label.cget('text')==last['kind']
for q in unit: a.db.execute('INSERT OR IGNORE INTO familiar(qid) VALUES(?)',(q['id'],))
a.db.commit(); a.refresh()
assert '智能复习待复习 0 题' in a.chapter_progress.get() and '本单元智能复习已完成' in a.chapter_progress.get()
a.kind.set(last['kind']); assert '当前题型' in a.chapter_progress.get()
a.next(); assert a.q is None
a.db.close(); root.destroy(); print('chapter progress, skip, submission, completion, familiar exclusions OK')

root = tk.Tk(); root.withdraw(); a = app.App(root,td/'wrong-thresholds.db')
samples = Q[:7]
for count,q in enumerate(samples):
    wrong = [next(k for k in q['options'] if k not in q['answer'])]
    for _ in range(count): app.record(a.db,q,wrong,list(q['options']),False)
    app.record(a.db,q,q['answer'],list(q['options']),False)
a.refresh(); a.mode.set('错题本')
for label,threshold in app.WRONG_LIMITS.items():
    a.wrong_limit.set(label)
    expected = {q['id'] for i,q in enumerate(samples) if i>=threshold}
    assert {q['id'] for q in a.wrong_items()}==expected
    for _ in range(10): a.next(); assert a.q['id'] in expected
    a.chapter.set(samples[-1]['chapter']); a.search.set(str(samples[-1]['id'])); a.next()
    assert a.q['id']==samples[-1]['id']
    a.search.set(str(samples[0]['id'])); a.next(); assert a.q is None
    a.search.set(''); a.chapter.set('全部章节')
a.wrong_book(); win = next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel))
bar = next(w for w in win.winfo_children() if isinstance(w,app.ttk.Frame))
selector = next(w for w in bar.winfo_children() if isinstance(w,app.ttk.Combobox))
from tkinter.scrolledtext import ScrolledText
view = next(w for w in win.winfo_children() if isinstance(w,tk.Frame) and any(isinstance(c,ScrolledText) for c in w.winfo_children()))
view = next(w for w in view.winfo_children() if isinstance(w,ScrolledText))
for label,threshold in app.WRONG_LIMITS.items():
    selector.set(label); selector.event_generate('<<ComboboxSelected>>')
    displayed = {int(line.split()[0]) for line in view.get('1.0','end').splitlines() if line.split() and line.split()[0].isdigit()}
    assert displayed=={q['id'] for i,q in enumerate(samples) if i>=threshold}
practice = next(w for w in bar.winfo_children() if isinstance(w,app.ttk.Button)); practice.invoke()
assert a.mode.get()=='错题本' and a.s[a.q['id']][2]>=5
a.db.close(); root.destroy(); print('wrong thresholds 1/3/5, boundaries, filters, list and practice OK')
print('ALL TESTS PASSED',td)
