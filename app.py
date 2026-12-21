import json, sqlite3, datetime, random, os, sys, shutil, csv, tempfile
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from tkinter import font as tkfont
BASE = Path(sys.executable).resolve().parent if getattr(sys, 'frozen', False) else Path(__file__).resolve().parent
QUESTIONS = json.loads((BASE / 'questions.json').read_text(encoding='utf8'))
BYID = {q['id']: q for q in QUESTIONS}
WRONG_LIMITS = {'累计错 ≥1 次': 1, '累计错 ≥3 次': 3, '累计错 ≥5 次': 5}
def explanation_for(q):
    """Returns the knowledge-point explanation stored with a question."""
    return q.get('explanation', '').strip()

def wrap_option(text, letter, width, measure):
    prefix = f'{letter}. '
    text = ' '.join(text.split())
    line = prefix
    lines = []
    for char in text:
        if line != prefix and measure(line + char) > width:
            lines.append(line.rstrip())
            line = '    '
        line += char
    lines.append(line.rstrip())
    return '\n'.join(lines)
def connect(path):
    db = sqlite3.connect(path)
    db.executescript('CREATE TABLE IF NOT EXISTS history (id INTEGER PRIMARY KEY, qid INTEGER, time TEXT, selected TEXT, display_order TEXT, correct INTEGER, unsure INTEGER); CREATE TABLE IF NOT EXISTS notes (qid INTEGER PRIMARY KEY, note TEXT);')
    db.execute('CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT)')
    db.execute('CREATE TABLE IF NOT EXISTS familiar (qid INTEGER PRIMARY KEY)')
    db.commit()
    return db
def stats(db):
    out = {}
    for qid, tm, ok, unsure in db.execute('SELECT qid,time,correct,unsure FROM history ORDER BY id'):
        s = out.setdefault(qid, [0,0,0,0,0,'',0,0,0])
        s[0] += 1; s[1] += ok; s[2] += 1-ok; s[3] += unsure
        s[4] = s[4]+1 if ok and not unsure else 0
        s[5] = tm; s[6] = 1-ok; s[7] = unsure; s[8] = s[8]+1 if ok else 0
    return out
def record(db, q, selected, order, unsure):
    ok = int(set(selected) == set(q['answer']))
    cur = db.execute('INSERT INTO history(qid,time,selected,display_order,correct,unsure) VALUES(?,?,?,?,?,?)', (q['id'], datetime.datetime.now().isoformat(timespec='seconds'), ''.join(sorted(selected)), ''.join(order), ok, int(unsure)))
    db.commit()
    return cur.lastrowid, ok
def mark(db, rid):
    db.execute('UPDATE history SET unsure=1 WHERE id=? AND correct=1', (rid,))
    db.commit()
def center(win,w,h):
    sw,sh=win.winfo_screenwidth(),win.winfo_screenheight()
    w,h=min(w,sw-40),min(h,sh-80)
    win.geometry(f'{w}x{h}+{max(0,(sw-w)//2)}+{max(40,(sh-h)//2)}')
class App:
    def __init__(self, root, path):
        self.root = root; self.path = path; self.db = connect(path); self.q = None; self.rid = None; self.recent = []
        self.load_coverage()
        root.title('自制汕头大学脑力奥运升级版'); center(root,940,580)
        self.summary = tk.StringVar(); ttk.Label(root,textvariable=self.summary,wraplength=900).pack(fill='x',padx=10,pady=5)
        bar = ttk.Frame(root); bar.pack(fill='x',padx=10)
        self.mode = tk.StringVar(value='智能复习'); self.chapter = tk.StringVar(value='全部章节'); self.kind = tk.StringVar(value='全部题型'); self.search = tk.StringVar()
        ttk.Combobox(bar,textvariable=self.mode,state='readonly',width=13,values=['智能复习','全题覆盖','错题本','错题与蒙对','未熟记','熟记抽查','已标记熟题']).pack(side='left')
        ttk.Combobox(bar,textvariable=self.chapter,state='readonly',width=23,values=['全部章节']+sorted(set(q['chapter'] for q in QUESTIONS))).pack(side='left')
        ttk.Combobox(bar,textvariable=self.kind,state='readonly',width=10,values=['全部题型','单选题','多选题','判断题']).pack(side='left')
        ttk.Entry(bar,textvariable=self.search,width=16).pack(side='left'); ttk.Label(bar,text='题号/题干').pack(side='left')
        self.shuffle = tk.BooleanVar(value=True); ttk.Checkbutton(bar,text='选项乱序',variable=self.shuffle).pack(side='left')
        actions = ttk.Frame(root); actions.pack(fill='x',padx=10,pady=4)
        self.guess = tk.BooleanVar(); ttk.Checkbutton(actions,text='这题不确定/靠猜',variable=self.guess).pack(side='left')
        ttk.Button(actions,text='补标蒙对',command=self.mark_guess).pack(side='left')
        ttk.Button(actions,text='本题记录与笔记',command=self.history).pack(side='left'); ttk.Button(actions,text='备份',command=self.backup).pack(side='left')
        ttk.Button(actions,text='恢复',command=self.restore).pack(side='left'); ttk.Button(actions,text='导出CSV',command=self.export).pack(side='left'); ttk.Button(actions,text='未做清单',command=self.remaining_list).pack(side='left')
        self.wrong_book_label = tk.StringVar(); ttk.Button(actions,textvariable=self.wrong_book_label,command=self.wrong_book).pack(side='left')
        filters = ttk.Frame(root); filters.pack(fill='x',padx=10,pady=(0,4))
        ttk.Label(filters,text='错题本筛选：').pack(side='left')
        self.wrong_limit = tk.StringVar(value=next(iter(WRONG_LIMITS)))
        wrong_filter = ttk.Combobox(filters,textvariable=self.wrong_limit,state='readonly',width=15,values=list(WRONG_LIMITS))
        wrong_filter.pack(side='left'); wrong_filter.bind('<<ComboboxSelected>>',lambda e: self.next() if self.mode.get()=='错题本' else None)
        self.chapter_progress = tk.StringVar()
        ttk.Label(root,textvariable=self.chapter_progress,wraplength=900,foreground='#166534').pack(fill='x',padx=10,pady=(0,4))
        pane = ttk.Frame(root); pane.pack(fill='both',expand=True,padx=10,pady=5)
        self.canvas = tk.Canvas(pane,highlightthickness=0); sb = ttk.Scrollbar(pane,orient='vertical',command=self.canvas.yview); self.canvas.configure(yscrollcommand=sb.set)
        sb.pack(side='right',fill='y'); self.canvas.pack(side='left',fill='both',expand=True)
        self.body = tk.Frame(self.canvas); win = self.canvas.create_window((0,0),window=self.body,anchor='nw')
        self.body.bind('<Configure>',lambda e: self.canvas.configure(scrollregion=self.canvas.bbox('all')))
        self.canvas.bind('<Configure>',lambda e: self.canvas.itemconfigure(win,width=e.width))
        self.canvas.bind_all('<MouseWheel>',lambda e:self.canvas.yview_scroll(-int(e.delta/120),'units'))
        meta = tk.Frame(self.body); meta.pack(fill='x',pady=(10,0))
        self.chapter_label = tk.Label(meta,font=('Microsoft YaHei',13)); self.chapter_label.pack(side='left')
        self.kind_label = tk.Label(meta,font=('Microsoft YaHei',13,'bold')); self.kind_label.pack(side='left',padx=16)
        self.id_label = tk.Label(meta,font=('Microsoft YaHei',13)); self.id_label.pack(side='left')
        self.head = tk.Label(self.body,text='',font=('Microsoft YaHei',13),wraplength=820,justify='left',anchor='w'); self.head.pack(fill='x',pady=10)
        self.opts = tk.Frame(self.body); self.opts.pack(fill='x',padx=10)
        self.option_font = tkfont.Font(root=root, family='Microsoft YaHei', size=11)
        self.opts.bind('<Configure>', self.resize_options)
        controls = tk.Frame(self.body); controls.pack(fill='x',padx=10,pady=(10,4))
        tk.Button(controls,text='提交答案',command=self.submit,font=('Microsoft YaHei',13,'bold'),bg='#1d4ed8',fg='white',activebackground='#1e40af',activeforeground='white',relief='flat',padx=28,pady=10,cursor='hand2').pack(side='left',padx=(0,12))
        tk.Button(controls,text='下一题 / 跳过',command=self.next,font=('Microsoft YaHei',13,'bold'),bg='#dbeafe',fg='#173569',relief='flat',padx=24,pady=10,cursor='hand2').pack(side='left')
        self.familiar_button = tk.Button(controls,text='标记为熟题',command=self.toggle_familiar,font=('Microsoft YaHei',12),bg='#dcfce7',fg='#166534',relief='flat',padx=18,pady=10,cursor='hand2')
        self.familiar_button.pack(side='left',padx=(12,0))
        self.book_count = tk.StringVar()
        tk.Label(self.body,textvariable=self.book_count,fg='#315b83',anchor='w',font=('Microsoft YaHei',10)).pack(fill='x',padx=10,pady=(6,0))
        self.result = tk.StringVar()
        tk.Label(self.body,textvariable=self.result,wraplength=820,justify='left',anchor='w',fg='blue').pack(fill='x',pady=10)
        self.note_editors = {}
        self.next()
        for variable in (self.chapter,self.kind,self.mode): variable.trace_add('write',lambda *args: self.update_chapter_progress())
        self.root.after(10000,self.auto_save)
    def load_coverage(self):
        row=self.db.execute("SELECT value FROM state WHERE key='coverage'").fetchone()
        try:
            self.cov_order=json.loads(row[0]) if row else []
            if len(self.cov_order)!=len(BYID) or set(self.cov_order)!=set(BYID): raise ValueError()
        except (ValueError,TypeError): self.cov_order=[]
        if not self.cov_order:
            self.cov_order=list(BYID); random.shuffle(self.cov_order); self.save_coverage()
        self.cov_current=None
    def save_coverage(self):
        self.db.execute("INSERT OR REPLACE INTO state(key,value) VALUES('coverage',?)",(json.dumps(self.cov_order),)); self.db.commit()
    def refresh(self):
        self.familiar = {qid for (qid,) in self.db.execute('SELECT qid FROM familiar') if qid in BYID}
        self.s = stats(self.db); done = len(self.s); total = len(QUESTIONS); mastered = sum(v[4]>=3 for v in self.s.values()); attempts = sum(v[0] for v in self.s.values())
        right = sum(v[1] for v in self.s.values()); effective = self.db.execute('SELECT COUNT(*) FROM history WHERE correct=1 AND unsure=0').fetchone()[0]
        self.summary.set(f'总题 {total}   已做 {done}   未做 {total-done}   覆盖 {done/total:.1%}   熟记 {mastered}   手动熟题 {len(self.familiar)}   重点 {done-mastered}   作答 {attempts}   答对率 {right/max(attempts,1):.1%}   有效答对率 {effective/max(attempts,1):.1%}')
        self.attempts = attempts
        self.update_book_count()
        self.update_chapter_progress()
    def smart_eligible(self, q):
        x = self.s.get(q['id'])
        return q['id'] not in self.familiar and (x is None or x[2] > 0 or x[8] < 3)
    def update_chapter_progress(self):
        if self.chapter.get() == '全部章节':
            self.chapter_progress.set('选择一个单元，可查看本单元剩余题数。'); return
        pool = [q for q in QUESTIONS if q['chapter']==self.chapter.get()]
        missing = sum(q['id'] not in self.s for q in pool)
        text = f'本单元共 {len(pool)} 题 · 已做 {len(pool)-missing} 题 · 未做剩余 {missing} 题'
        if self.mode.get() == '智能复习':
            pending = sum(self.smart_eligible(q) for q in pool)
            text += f' · 智能复习待复习 {pending} 题'
            if pending == 0: text += '\n本单元智能复习已完成！可以切换其他单元，或进入错题本、熟记抽查巩固。'
        if missing == 0: text += '\n本单元全部题目已完成首轮作答！可以继续巩固，或切换其他单元。'
        if self.kind.get() != '全部题型':
            subset = [q for q in pool if q['kind']==self.kind.get()]
            text += f"\n当前题型（{self.kind.get()}）未做剩余 {sum(q['id'] not in self.s for q in subset)} / {len(subset)} 题"
        self.chapter_progress.set(text)
    def wrong_items(self, pool=None, limit=None):
        threshold = WRONG_LIMITS[self.wrong_limit.get()] if limit is None else limit
        return [q for q in (QUESTIONS if pool is None else pool) if q['id'] in self.s and self.s[q['id']][2]>=threshold]
    def next(self):
        if self.cov_current is not None:
            if self.rid is None:
                self.cov_order.remove(self.cov_current); self.cov_order.append(self.cov_current); self.save_coverage()
            self.cov_current=None
        if self.q: self.recent = (self.recent + [self.q['id']])[-3:]
        self.refresh(); term = self.search.get().strip()
        pool = [q for q in QUESTIONS if (self.chapter.get()=='全部章节' or q['chapter']==self.chapter.get()) and (self.kind.get()=='全部题型' or q['kind']==self.kind.get()) and (not term or term in str(q['id']) or term in q['stem'])]
        mode = self.mode.get()
        if mode == '智能复习': pool = [q for q in pool if q['id'] not in self.familiar]
        fresh = [q for q in pool if q['id'] not in self.s]; review = [q for q in pool if q['id'] in self.s and self.s[q['id']][4]<3]; mastered = [q for q in pool if q['id'] in self.s and self.s[q['id']][4]>=3]
        if mode == '全题覆盖':
            fresh_ids={q['id'] for q in fresh}; candidates=[BYID[i] for i in self.cov_order if i in fresh_ids][:1]
        elif mode == '错题本': candidates = self.wrong_items(pool)
        elif mode == '错题与蒙对': candidates = [q for q in pool if q['id'] in self.s and (self.s[q['id']][2] or self.s[q['id']][3])]
        elif mode == '未熟记': candidates = fresh + review
        elif mode == '熟记抽查': candidates = mastered
        elif mode == '已标记熟题': candidates = [q for q in pool if q['id'] in self.familiar]
        else:
            eligible = self.smart_eligible
            review = list(filter(eligible,review)); mastered = list(filter(eligible,mastered))
            if self.attempts % 5 < 3: candidates = fresh or review or mastered
            else: candidates = (mastered if self.attempts % 20 == 19 and mastered else review) or fresh or mastered
        remaining = [q for q in candidates if q['id'] not in self.recent]
        if remaining: candidates = remaining
        for w in self.opts.winfo_children(): w.destroy()
        self.rid = None; self.guess.set(False); self.result.set(''); self.book_count.set(''); self.canvas.yview_moveto(0)
        if not candidates:
            self.q = None; self.update_book_count()
            for label in (self.chapter_label,self.kind_label,self.id_label): label.config(text='')
            self.head.config(text='当前筛选与模式下没有可安排的题目。' + ('\n已标记的熟题已排除，可在“已标记熟题”模式查看或取消标记。' if mode == '智能复习' else '')); return
        if all(q['id'] in self.s for q in candidates) and mode != '熟记抽查':
            cutoffs = [(datetime.datetime.now()-datetime.timedelta(days=d)).isoformat(timespec='seconds') for d in (0,1,3)]; random.shuffle(candidates); candidates.sort(key=lambda q: (-self.s[q['id']][6],-self.s[q['id']][7],-int(self.s[q['id']][5]<=cutoffs[min(self.s[q['id']][4],2)]),self.s[q['id']][4],self.s[q['id']][5]))
            self.q = candidates[0]
        else: self.q = random.choice(candidates)
        if mode == '全题覆盖': self.cov_current=self.q['id']
        q = self.q; self.chapter_label.config(text=q['chapter']); self.kind_label.config(text=q['kind']); self.id_label.config(text=f"原题号 {q['id']}"); self.head.config(text=q['stem'])
        self.update_book_count()
        self.order = list(q['options'])
        if self.shuffle.get() and q['kind'] != '判断题' and len(set(q['options'].values())) == len(q['options']): random.shuffle(self.order)
        self.values = {}; self.single = tk.StringVar(value=''); self.tiles = {}
        for i, key in enumerate(self.order):
            label = wrap_option(q['options'][key], chr(65+i), 800, self.option_font.measure)
            if q['kind'] == '多选题': self.values[key] = tk.BooleanVar(value=False)
            tile = tk.Button(self.opts,text=label,command=lambda k=key:self.pick_tile(k),anchor='w',justify='left',wraplength=0,font=self.option_font,padx=16,pady=10,relief='flat',bg='#f1f5f9',fg='#172b45',activebackground='#bfdbfe',cursor='hand2')
            tile.pack(fill='x',pady=4); self.tiles[key] = tile
        self.resize_options()

    def resize_options(self, event=None):
        if not self.q or not hasattr(self, 'tiles'):
            return
        width = self.opts.winfo_width() - 48
        if width < 100:
            return
        for i, key in enumerate(self.order):
            tile = self.tiles.get(key)
            if tile and tile.winfo_exists():
                text = wrap_option(self.q['options'][key], chr(65+i), width, self.option_font.measure)
                if tile.cget('text') != text:
                    tile.config(text=text)

    def pick_tile(self, key):
        if self.q['kind'] == '多选题': self.values[key].set(not self.values[key].get())
        else: self.single.set(key)
        for k, tile in self.tiles.items():
            selected = self.values[k].get() if self.q['kind'] == '多选题' else self.single.get() == k
            tile.config(bg='#bfdbfe' if selected else '#f1f5f9',relief='solid' if selected else 'flat')
    def update_book_count(self):
        self.wrong_book_label.set('错题本（%d题）' % sum(v[2]>0 for k,v in self.s.items() if k in BYID))
        q = getattr(self, 'q', None)
        x = self.s.get(q['id']) if q else None
        self.book_count.set(f"累计做错 {x[2]} 次 · 做对 {x[1]} 次" + (' · 已入错题本' if x[2] else '') if x else '')
        familiar = bool(q and q['id'] in self.familiar)
        self.familiar_button.config(text='取消熟题标记' if familiar else '标记为熟题',state='normal' if q else 'disabled')
        if familiar: self.book_count.set((self.book_count.get() + ' · ' if x else '') + '已标记熟题，智能复习已排除')
    def toggle_familiar(self):
        if not self.q: return
        qid = self.q['id']; familiar = qid in self.familiar
        try:
            if familiar: self.db.execute('DELETE FROM familiar WHERE qid=?',(qid,))
            else: self.db.execute('INSERT OR IGNORE INTO familiar(qid) VALUES(?)',(qid,))
            self.db.commit()
        except Exception as e:
            self.db.rollback(); messagebox.showerror('保存失败',str(e)); return
        if (not familiar and self.mode.get() == '智能复习') or (familiar and self.mode.get() == '已标记熟题'): self.next()
        else: self.refresh()
    def wrong_book(self):
        from tkinter.scrolledtext import ScrolledText
        self.refresh()
        win = tk.Toplevel(self.root); center(win,900,520)
        bar = ttk.Frame(win); bar.pack(fill='x',padx=8,pady=8)
        ttk.Label(bar,text='累计答错次数：').pack(side='left')
        limit = tk.StringVar(value=self.wrong_limit.get())
        selector = ttk.Combobox(bar,textvariable=limit,state='readonly',width=15,values=list(WRONG_LIMITS)); selector.pack(side='left')
        count = tk.StringVar(); ttk.Label(bar,textvariable=count).pack(side='left',padx=12)
        def practice():
            self.wrong_limit.set(limit.get()); self.mode.set('错题本'); self.next(); win.destroy()
        ttk.Button(bar,text='练习筛选出的错题',command=practice).pack(side='right')
        ttk.Label(win,text='清单统计全部单元；练习沿用主页面的单元、题型和搜索条件。').pack(anchor='w',padx=8)
        view = ScrolledText(win,wrap='word',font=('Microsoft YaHei',11)); view.pack(fill='both',expand=True)
        def render(event=None):
            self.refresh(); self.wrong_limit.set(limit.get())
            items = self.wrong_items(); count.set(f'共 {len(items)} 题'); win.title(f'错题本（{limit.get()}，{len(items)}题）')
            view.config(state='normal'); view.delete('1.0','end')
            if not items: view.insert('end','当前次数条件下暂无错题。')
            for q in items:
                x = self.s[q['id']]
                view.insert('end',f"{q['id']}  {q['chapter']}  {q['kind']}  错 {x[2]} 次  对 {x[1]} 次\n{q['stem']}\n\n")
            view.config(state='disabled')
        selector.bind('<<ComboboxSelected>>',render); render()

    def submit(self):
        if not self.q or self.rid is not None: return
        selected = [k for k,v in self.values.items() if v.get()] if self.q['kind']=='多选题' else ([self.single.get()] if self.single.get() else [])
        if not selected:
            messagebox.showinfo('提示','请先选择答案。'); return
        try: self.rid, ok = record(self.db,self.q,selected,self.order,self.guess.get())
        except Exception as e: self.db.rollback(); messagebox.showerror('保存失败',str(e)); return
        for k,w in self.tiles.items():
            if k in self.q['answer']: w.config(bg='#bfe7c9',relief='solid',disabledforeground='#183a20')
            elif k in selected: w.config(bg='#f6c6c6',relief='solid',disabledforeground='#702020')
            w.config(state='disabled')
        display = ''.join(chr(65+i) for i,k in enumerate(self.order) if k in self.q['answer'])
        explanation = explanation_for(self.q)
        note = self.q.get('note', '').strip()
        result = ('回答正确' if ok else '回答错误') + f"\n本次显示顺序的正确选项：{display}\n原答案（原顺序）：{self.q['rawanswer']}"
        if explanation: result += f'\n解析：{explanation}'
        if note: result += f'\n备注：{note}'
        self.result.set(result)
        self.refresh()
    def mark_guess(self):
        if self.rid is None:
            messagebox.showinfo('提示','请先提交本题。'); return
        row = self.db.execute('SELECT correct,unsure FROM history WHERE id=?',(self.rid,)).fetchone()
        if not row[0]:
            messagebox.showinfo('提示','本次回答错误，无需补标蒙对。'); return
        if not row[1]:
            try: mark(self.db,self.rid)
            except Exception as e: self.db.rollback(); messagebox.showerror('保存失败',str(e)); return
        self.guess.set(True); self.result.set(self.result.get() + '\n本次已标记不确定，连续有效答对次数已清零。'); self.refresh()
    def history(self):
        if not self.q: return
        from tkinter.scrolledtext import ScrolledText
        q = self.q; win = tk.Toplevel(self.root); win.title('本题记录与笔记'); center(win,800,520)
        ttk.Label(win,text=f"原题号 {q['id']}   原答案：{q['rawanswer']}").pack(anchor='w',padx=8,pady=5)
        view = ScrolledText(win,height=16,wrap='word'); view.pack(fill='both',expand=True,padx=8)
        for tm,sel,order,ok,unsure in self.db.execute('SELECT time,selected,display_order,correct,unsure FROM history WHERE qid=? ORDER BY id DESC',(q['id'],)):
            mapping = ' '.join(f'{chr(65+i)}→{k}' for i,k in enumerate(order))
            shown = ''.join(chr(65+i) for i,k in enumerate(order) if k in sel)
            view.insert('end',f"{tm}  {'正确' if ok else '错误'}  {'不确定' if unsure else ''}  所选原顺序:{sel}  本次显示:{shown}  显示→原顺序: {mapping}\n")
        view.config(state='disabled')
        ttk.Label(win,text='本题笔记').pack(anchor='w',padx=8)
        note = tk.Text(win,height=4,wrap='word'); note.pack(fill='x',padx=8)
        old = self.db.execute('SELECT note FROM notes WHERE qid=?',(q['id'],)).fetchone()
        if old: note.insert('1.0',old[0])
        self.note_editors[win] = (q['id'],note,note.get('1.0','end-1c'))
        def save_note():
            try: self.flush_notes()
            except Exception as e: messagebox.showerror('保存失败',str(e)); return
            self.note_editors.pop(win,None); win.destroy()
        win.protocol('WM_DELETE_WINDOW',save_note)
        ttk.Button(win,text='保存笔记并关闭',command=save_note).pack(pady=5)
    def flush_notes(self):
        changes = []
        for win,(qid,note,last) in list(self.note_editors.items()):
            if not win.winfo_exists(): self.note_editors.pop(win,None); continue
            value = note.get('1.0','end-1c')
            if value != last: changes.append((win,qid,note,value))
        try:
            for win,qid,note,value in changes:
                self.db.execute('INSERT OR REPLACE INTO notes(qid,note) VALUES(?,?)',(qid,value))
            self.db.commit()
        except Exception:
            self.db.rollback(); raise
        for win,qid,note,value in changes: self.note_editors[win] = (qid,note,value)
    def auto_save(self):
        tmp = None
        try:
            dest = str(Path(self.path).with_name('复习数据_自动保存.db'))
            fd,tmp = tempfile.mkstemp(suffix='.db',dir=str(Path(dest).parent)); os.close(fd)
            self.snapshot(tmp); os.replace(tmp,dest)
        except Exception as e: messagebox.showerror('自动保存失败',str(e))
        finally:
            if tmp:
                try: os.unlink(tmp)
                except OSError: pass
        self.root.after(10000,self.auto_save)
    def snapshot(self, dest):
        self.flush_notes()
        out = sqlite3.connect(dest)
        try: self.db.backup(out)
        finally: out.close()
    def backup(self):
        p = filedialog.asksaveasfilename(title='保存完整备份',defaultextension='.db',filetypes=[('SQLite备份','*.db')],initialfile='复习数据备份.db')
        if not p: return
        tmp = None
        try:
            if Path(p).resolve() == Path(self.path).resolve(): raise ValueError('不能覆盖当前数据文件')
            fd,tmp = tempfile.mkstemp(suffix='.db',dir=str(Path(p).parent)); os.close(fd)
            self.snapshot(tmp); os.replace(tmp,p); tmp = None
            messagebox.showinfo('备份完成',f'备份已保存到：\n{p}')
        except Exception as e: messagebox.showerror('备份失败',str(e))
        finally:
            if tmp and os.path.exists(tmp): os.unlink(tmp)
    def restore(self):
        p = filedialog.askopenfilename(title='选择备份',filetypes=[('SQLite备份','*.db'),('所有文件','*.*')])
        if not p: return
        if not messagebox.askyesno('恢复数据','恢复将替换当前记录，程序会先自动备份。继续吗？'): return
        tmp = None; closed = False; src = None
        try:
            if Path(p).resolve() == Path(self.path).resolve(): raise ValueError('请选择独立的备份文件')
            src = sqlite3.connect(Path(p).resolve().as_uri() + '?mode=ro',uri=True)
            if src.execute('PRAGMA integrity_check').fetchone()[0] != 'ok': raise ValueError('备份完整性检查失败')
            src.execute('SELECT qid,note FROM notes LIMIT 1').fetchall()
            src.execute('SELECT id,time FROM history LIMIT 1').fetchall()
            for rid,qid,tm,sel,order,ok,unsure in src.execute('SELECT id,qid,time,selected,display_order,correct,unsure FROM history'):
                if not isinstance(rid,int) or not isinstance(tm,str) or qid not in BYID or not isinstance(sel,str) or not isinstance(order,str): raise ValueError('备份题目或记录无效')
                datetime.datetime.fromisoformat(tm); q = BYID[qid]; keys = set(q['options'])
                if set(order)!=keys or len(order)!=len(keys) or not sel or not set(sel)<=keys or len(sel)!=len(set(sel)) or ok not in (0,1) or unsure not in (0,1) or ok!=int(set(sel)==set(q['answer'])): raise ValueError('备份记录不匹配题库')
            if any(qid not in BYID for (qid,) in src.execute('SELECT qid FROM notes')): raise ValueError('备份笔记题号无效')
            if src.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='familiar'").fetchone():
                if any(qid not in BYID for (qid,) in src.execute('SELECT qid FROM familiar')): raise ValueError('备份熟题题号无效')
            fd,tmp = tempfile.mkstemp(suffix='.db',dir=str(Path(self.path).parent)); os.close(fd)
            out = sqlite3.connect(tmp)
            try: src.backup(out)
            finally: out.close(); src.close(); src = None
            self.flush_notes()
            for win in list(self.note_editors): win.destroy()
            self.note_editors.clear()
            folder = Path(self.path).parent / '自动备份'; folder.mkdir(exist_ok=True)
            bak = folder / ('恢复前_' + datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f') + '.db')
            self.snapshot(str(bak)); replaced = False
            self.db.close(); closed = True
            os.replace(tmp,self.path); tmp = None; replaced = True
            self.db = connect(self.path); closed = False
        except Exception as e:
            if closed:
                try:
                    if replaced:
                        rollback = str(self.path) + '.rollback'; shutil.copy2(bak,rollback); os.replace(rollback,self.path)
                    self.db = connect(self.path)
                except Exception as r: messagebox.showerror('回滚失败',f'恢复前备份：{bak}\n{r}'); return
            messagebox.showerror('恢复失败',f'原数据保留。详情：{e}'); return
        finally:
            if src: src.close()
            if tmp and os.path.exists(tmp): os.unlink(tmp)
        self.q = None; self.recent = []; self.load_coverage(); self.next()
        messagebox.showinfo('恢复完成',f'恢复前的数据备份在：\n{bak}')
    def export(self):
        folder = filedialog.askdirectory(title='选择CSV导出文件夹')
        if not folder: return
        stamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f'); base = Path(folder)
        try:
            s = stats(self.db); notes = dict(self.db.execute('SELECT qid,note FROM notes'))
            familiar = {qid for (qid,) in self.db.execute('SELECT qid FROM familiar')}
            with (base / f'逐题统计_{stamp}.csv').open('w',encoding='utf-8-sig',newline='') as f:
                w = csv.writer(f); w.writerow(['原题号','章节','题型','题干','原答案（原顺序）','作答次数','答对','答错','不确定','连续有效答对','已熟记','最近作答','笔记','手动熟题'])
                for q in QUESTIONS:
                    x = s.get(q['id'],[0,0,0,0,0,'',0,0])
                    w.writerow([q['id'],q['chapter'],q['kind'],q['stem'],q['rawanswer'],x[0],x[1],x[2],x[3],x[4],'是' if x[4]>=3 else '否',x[5],notes.get(q['id'],''),'是' if q['id'] in familiar else '否'])
            with (base / f'历史错题_{stamp}.csv').open('w',encoding='utf-8-sig',newline='') as a, (base / f'完整作答记录_{stamp}.csv').open('w',encoding='utf-8-sig',newline='') as b:
                wa,wb = csv.writer(a),csv.writer(b)
                header = ['记录号','时间','原题号','章节','题型','题干','原答案（原顺序）','所选（原顺序）','所选（本次显示顺序）','显示字母→原字母','正确','不确定']
                wa.writerow(header); wb.writerow(header)
                for rid,qid,tm,sel,order,ok,unsure in self.db.execute('SELECT id,qid,time,selected,display_order,correct,unsure FROM history ORDER BY id'):
                    q = BYID[qid]; shown = ''.join(chr(65+i) for i,k in enumerate(order) if k in sel); mapping = ' '.join(f'{chr(65+i)}→{k}' for i,k in enumerate(order))
                    row = [rid,tm,qid,q['chapter'],q['kind'],q['stem'],q['rawanswer'],sel,shown,mapping,'是' if ok else '否','是' if unsure else '否']
                    wb.writerow(row)
                    if not ok: wa.writerow(row)
            messagebox.showinfo('导出完成',f'已导出三个中文CSV到：\n{folder}')
        except Exception as e: messagebox.showerror('导出失败',str(e))
    def remaining_list(self):
        from tkinter.scrolledtext import ScrolledText
        s = stats(self.db); missing = [q for q in QUESTIONS if q['id'] not in s]
        win = tk.Toplevel(self.root); win.title(f'未做题清单（{len(missing)}）'); center(win,800,520)
        view = ScrolledText(win,wrap='word'); view.pack(fill='both',expand=True)
        for q in missing: view.insert('end',f"{q['id']}  {q['chapter']}  {q['kind']}  {q['stem']}\n\n")
        view.config(state='disabled')
if __name__ == '__main__':
    root = tk.Tk(); app = App(root,BASE / '复习数据.db')
    def close():
        try: app.flush_notes()
        except Exception as e: messagebox.showerror('保存失败',str(e)); return
        app.db.close(); root.destroy()
    root.protocol('WM_DELETE_WINDOW',close); root.mainloop()
