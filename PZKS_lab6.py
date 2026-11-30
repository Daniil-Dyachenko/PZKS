from __future__ import annotations
import re
import heapq
import math
import random
import time
import csv
import itertools
from collections import Counter, deque
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
import tkinter as tk
from tkinter import ttk, filedialog

OPS = '+-*/'
DEFAULT = {'+': 1, '-': 1, '*': 2, '/': 4, 'READ': 1, 'WRITE': 1}
EXAMPLES = {
    'А1 — спільні множники': 'a*b+a*c+b*c',
    'А3 — подвійне винесення': 'a*b-2*a+b*c-c*2',
    'А4 — спільний знаменник': 'a/b-c/b+2/b',
    'А6 — складний вираз': 'a-b*k+b*t-f*f*5.9+f*q+g*f*5.9-g*q-f/(d+q-w)-g/(d+q-w)',
    'Д1 — множення дужок': 'a*(b+c-1)*d',
    'Д2 — дві дужки': '(a-c)*(b-k+1)',
    'Д3 — ділення': '(1-d)/(a+b-2)/e',
    'Д4 — змішані перетворення': 'a-b*(k-t)-(f-g)*(f*5.9-q)-(f+g)/(d+q-w)',
    'Змішані операції': '(a*b+a*c)/(d+e)+(f-g)*(h+k)+m/n',
    'Незалежне ділення': 'a/b+c/d+e/f+g/h',
    'ЛР2 — ланцюг ділення': 'a/b/c/d/e/f/g/h',
}

@dataclass(frozen=True)
class Node:
    value: str
    left: Node | None = None
    right: Node | None = None

    @property
    def leaf(self):
        return self.left is None


def op(symbol, left, right):
    return Node(symbol, left, right)


def number(n):
    if n.leaf:
        try:
            return Fraction(n.value)
        except (ValueError, ZeroDivisionError):
            pass
    return None


def const(v):
    return Node(str(Fraction(v)))


def infix(n):
    if n.leaf:
        return '(' + n.value + ')' if '/' in n.value or n.value.startswith('-') else n.value
    return f'({infix(n.left)} {n.value} {infix(n.right)})'


def display_expr(n):
    s = infix(n)
    return s if n.leaf else s[1:-1]


def tokenize(s):
    pattern = re.compile(r'\s+|(?:[0-9][A-Za-z0-9_.]*|\.[0-9][A-Za-z0-9_.]*)|[A-Za-z_][A-Za-z_0-9]*|[+*/()\-]|.', re.ASCII)
    raw, errors = [], []
    for m in pattern.finditer(s):
        v, pos = m.group(), m.start()+1
        if v.isspace():
            continue
        if v in '+-*/()':
            raw.append((v, v, pos))
        elif re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]*', v):
            if v.lower() in ('sin','cos','exp','log','sqrt') and s[m.end():].lstrip().startswith('('):
                errors.append(f'Функція {v} не підтримується (позиція {pos}).')
            raw.append(('atom', v, pos))
        else:
            try:
                if re.fullmatch(r'\d+(?:\.\d*)?|\.\d+', v, re.ASCII):
                    val = str(Fraction(v))
                elif re.fullmatch(r'0[xX][0-9a-fA-F]+', v): val = str(int(v,16))
                elif re.fullmatch(r'0[bB][01]+', v): val = str(int(v,2))
                elif re.fullmatch(r'[01]+[bB]', v): val = str(int(v[:-1],2))
                elif re.fullmatch(r'[0-9a-fA-F]+[hH]', v): val = str(int(v[:-1],16))
                else: raise ValueError()
                raw.append(('num', val, pos))
            except ValueError:
                errors.append(f'Некоректна лексема «{v}», позиція {pos}.')
    out = []
    for t in raw:
        if out and out[-1][0] in ('atom','num',')') and t[0] in ('atom','num','('):
            if out[-1][0] == t[0] == 'num':
                errors.append(f'Пропущено оператор, позиція {t[2]}.')
            else: out.append(('*','*',t[2]))
        out.append(t)
    expected, previous, stack = True, None, []
    for typ, val, pos in out:
        if typ == '(':
            stack.append(pos); expected = True
        elif typ == ')':
            if not stack: errors.append(f'Зайва дужка, позиція {pos}.')
            else: stack.pop()
            if expected: errors.append(f'Пропущений операнд, позиція {pos}.')
            expected = False
        elif typ in OPS:
            if expected and not (typ in '+-' and previous in (None,'(')):
                errors.append(f'Неочікуваний оператор {typ}, позиція {pos}.')
            expected = True
        else:
            expected = False
        previous = typ
    errors.extend(f'Незакрита дужка, позиція {p}.' for p in stack)
    if expected: errors.append('Порожній вираз або відсутній кінцевий операнд.')
    if errors: raise ValueError('\n'.join(errors))
    return out


def parse(s):
    if len(s) > 2000: raise ValueError('Вираз надто довгий (максимум 2000 символів).')
    tokens = tokenize(s)
    i = 0
    def atom():
        nonlocal i
        typ, val, _ = tokens[i]; i += 1
        if typ == '(':
            n = expr(0); i += 1; return n
        if typ in ('+','-'):
            n = atom(); return n if typ == '+' else op('-', const(0), n)
        return Node(val)
    def expr(minimum):
        nonlocal i
        left = atom()
        while i < len(tokens):
            typ = tokens[i][0]
            p = 1 if typ in ('+','-') else 2 if typ in ('*','/') else -1
            if p < minimum: break
            i += 1
            left = op(typ, left, expr(p+1))
        return left
    return expr(0)


@lru_cache(maxsize=30000)
def height(n):
    return 0 if n.leaf else 1 + max(height(n.left), height(n.right))


@lru_cache(maxsize=30000)
def count(n):
    return 0 if n.leaf else 1 + count(n.left) + count(n.right)


def calc(symbol, a, b):
    if symbol == '+': return a+b
    if symbol == '-': return a-b
    if symbol == '*': return a*b
    return a/b


def simplify(n):
    if n.leaf: return n
    a,b = simplify(n.left),simplify(n.right)
    x,y = number(a),number(b)
    if n.value == '/' and y == 0: raise ValueError('Ділення на нуль: '+infix(n))
    if x is not None and y is not None: return const(calc(n.value,x,y))
    if n.value == '-' and a == b: return const(0)
    if n.value == '+' and x == 0: return b
    if n.value in ('+','-') and y == 0: return a
    if n.value == '*':
        if x == 0 or y == 0: return const(0)
        if x == 1: return b
        if y == 1: return a
    if n.value == '/' and y == 1: return a
    return op(n.value,a,b)


def terms(n, sign=1):
    if not n.leaf and n.value in '+-':
        return terms(n.left, sign)+terms(n.right, sign if n.value=='+' else -sign)
    return [(sign,n)]


def factors(n, denominator=False):
    if not n.leaf and n.value == '*':
        return factors(n.left,denominator)+factors(n.right,denominator)
    if not n.leaf and n.value == '/':
        return factors(n.left,denominator)+factors(n.right,not denominator)
    return [(denominator,n)]


def chain(items, symbol):
    it = iter(items); n = next(it)
    for a in it: n = op(symbol,n,a)
    return n


def signed_sum(items):
    sign,n = items[0]
    if sign < 0: n = op('-',const(0),n)
    for sign,a in items[1:]: n = op('+' if sign>0 else '-',n,a)
    return n


def product(items):
    num = [n for den,n in items if not den]
    den = [n for d,n in items if d]
    n = chain(num,'*') if num else const(1)
    return op('/',n,chain(den,'*')) if den else n


def balance(n, weights=None):
    def merge(items,symbol):
        seq = itertools.count()
        def cost(a):
            if weights is None: return height(a)
            if a.leaf: return 0
            return weights[a.value]+max(cost(a.left),cost(a.right))
        q = [(cost(a),next(seq),a) for a in items]; heapq.heapify(q)
        while len(q)>1:
            x,_,a=heapq.heappop(q); y,_,b=heapq.heappop(q)
            heapq.heappush(q,(max(x,y)+(1 if weights is None else weights[symbol]),next(seq),op(symbol,a,b)))
        return q[0][2]
    if n.leaf: return n
    if n.value in '+-':
        ts=terms(n); pos=[balance(a,weights) for s,a in ts if s>0]; neg=[balance(a,weights) for s,a in ts if s<0]
        if neg: return op('-',merge(pos,'+') if pos else const(0),merge(neg,'+'))
        return merge(pos,'+')
    if n.value=='*':
        def flatten(a): return flatten(a.left)+flatten(a.right) if not a.leaf and a.value=='*' else [balance(a,weights)]
        return merge(flatten(n),'*')
    if n.value=='/':
        ds=[]; cur=n
        while not cur.leaf and cur.value=='/': ds.append(balance(cur.right,weights)); cur=cur.left
        return op('/',balance(cur,weights),merge(list(reversed(ds)),'*'))
    return op(n.value,balance(n.left,weights),balance(n.right,weights))


def local_rewrites(n):
    if n.leaf: return
    a,b=n.left,n.right
    if n.value in '+-':
        ts=terms(n); fs=[factors(t) for _,t in ts]
        groups={}
        for i,ff in enumerate(fs):
            for k in set(ff):
                if number(k[1]) not in (0,1): groups.setdefault(k,[]).append(i)
        for key,idx in sorted(groups.items(),key=lambda z:(-len(z[1]),str(z[0]))):
            if len(idx)<2: continue
            first=ts[idx[0]][0]; inside=[]
            for i in idx:
                rem=list(fs[i]); rem.remove(key)
                inside.append((ts[i][0]*first,product(rem)))
            inner=signed_sum(inside)
            group=op('/',inner,key[1]) if key[0] else op('*',key[1],inner)
            rest=[(s,t) for i,(s,t) in enumerate(ts) if i not in idx]
            rest.append((first,group))
            yield signed_sum(rest),'А: винесення '+infix(key[1])
        if n.value=='-' and not b.leaf and b.value in '+-':
            yield op('-' if b.value=='+' else '+',op('-',a,b.left),b.right),'Д: зміна знаків'
    elif n.value=='*':
        for branch,other,left in ((a,b,True),(b,a,False)):
            if not branch.leaf and branch.value in '+-':
                l=op('*',branch.left,other) if left else op('*',other,branch.left)
                r=op('*',branch.right,other) if left else op('*',other,branch.right)
                yield op(branch.value,l,r),'Д: розкриття дужок'
    elif n.value=='/' and not a.leaf and a.value in '+-':
        yield op(a.value,op('/',a.left,b),op('/',a.right,b)),'Д: розподіл чисельника'


def rewrites(n):
    yield from local_rewrites(n)
    if not n.leaf:
        for a,label in rewrites(n.left): yield op(n.value,a,n.right),label
        for b,label in rewrites(n.right): yield op(n.value,n.left,b),label


def neighbors(n, durations):
    # Структурна рівність, а не канонічна алгебраїчна: різне групування може змінити Tp.
    seen={n}
    for candidate,label in itertools.chain(((simplify(n),'Спрощення'),(balance(n),'ЛР2: баланс висоти'),(balance(n,durations),'Баланс ваги')),rewrites(n)):
        if count(candidate)>150: continue
        for tree,suffix in ((candidate,''),(simplify(candidate),' + спрощення'),(balance(candidate),' + баланс')):
            if tree not in seen and count(tree)<=150:
                seen.add(tree); yield tree,label+suffix


@dataclass(frozen=True)
class Task:
    tid: int
    symbol: str
    deps: tuple
    level: int
    initial: bool
    text: str


def task_graph(root):
    records=[]; index=0
    def visit(n):
        nonlocal index
        if n.leaf: index+=1; return 0,float(index),None
        hl,xl,l=visit(n.left); hr,xr,r=visit(n.right)
        record=[1+max(hl,hr),(xl+xr)/2,n,l,r]
        records.append(record); return record[0],record[1],record
    visit(root)
    records.sort(key=lambda r:(r[0],r[1])); ids={id(r):i+1 for i,r in enumerate(records)}
    tasks=[Task(ids[id(r)],r[2].value,tuple(ids[id(k)] for k in r[3:] if k is not None),r[0],any(k is None for k in r[3:]),infix(r[2])) for r in records]
    return tasks


@dataclass
class Runtime:
    task: Task
    phase: str='WAIT'
    pe: int=-1
    bank: int=-1
    remaining: int=0
    result_pe: int=-1


def simulate(tasks,p,b,d,record=False):
    runs={t.tid:Runtime(t) for t in tasks}; tick=0; history=[]
    while any(r.phase!='DONE' for r in runs.values()):
        tick+=1
        if tick>100000: raise RuntimeError('Перевищено ліміт тактів.')
        pe_busy={r.pe for r in runs.values() if r.pe>=0 and r.phase!='DONE'}
        bank_busy={r.bank for r in runs.values() if r.phase in ('READ','WRITE')}
        for r in runs.values():
            if r.phase=='WAIT_WRITE':
                free=next((i for i in range(b) if i not in bank_busy),None)
                if free is not None:
                    r.phase='WRITE'; r.bank=free; r.remaining=d['WRITE']; bank_busy.add(free)
        for r in runs.values():
            if r.phase!='WAIT' or any(runs[k].phase!='DONE' for k in r.task.deps): continue
            free=[i for i in range(p) if i not in pe_busy]
            if not free: break
            chosen=min(free,key=lambda i:(-sum(runs[k].result_pe==i for k in r.task.deps),i))
            needs_read=r.task.initial or any(runs[k].result_pe!=chosen for k in r.task.deps)
            if needs_read:
                bank=next((i for i in range(b) if i not in bank_busy),None)
                if bank is None: continue
                r.phase='READ'; r.bank=bank; r.remaining=d['READ']; bank_busy.add(bank)
            else: r.phase='EXEC'; r.remaining=d[r.task.symbol]
            r.pe=chosen; pe_busy.add(chosen)
        if record:
            pes=['·']*p; banks=['·']*b
            labels={'READ':'R','EXEC':'E','WRITE':'W','WAIT_WRITE':'оч.W'}
            for r in runs.values():
                if r.phase in labels:
                    lab=labels[r.phase]+str(r.task.tid); pes[r.pe]=lab
                    if r.phase in ('READ','WRITE'): banks[r.bank]=lab
            history.append((tick,pes,banks))
        for r in runs.values():
            if r.phase not in ('READ','EXEC','WRITE'): continue
            r.remaining-=1
            if r.remaining: continue
            if r.phase=='READ': r.phase='EXEC'; r.bank=-1; r.remaining=d[r.task.symbol]
            elif r.phase=='EXEC': r.phase='WAIT_WRITE'
            else: r.phase='DONE'; r.result_pe=r.pe; r.pe=r.bank=-1
    return tick,history


@dataclass
class Form:
    tree: Node
    depth: int
    source: str
    t1: int
    tp: int
    operations: int
    h: int
    width: int
    parent: Node | None=None

    def score(self): return self.tp,self.operations,self.h
    def speed(self): return self.t1/self.tp if self.tp else None


@dataclass
class SearchResult:
    forms: list
    expanded: int
    elapsed: float
    limited: bool
    depth_limited: bool
    name: str
    @property
    def best(self): return min(self.forms,key=lambda f:f.score())


def evaluate(n,p,b,d,depth=0,source='Початкова',parent=None):
    tasks=task_graph(n); levels=Counter(t.level for t in tasks)
    t1,_=simulate(tasks,1,b,d); tp,_=simulate(tasks,p,b,d)
    return Form(n,depth,source,t1,tp,len(tasks),height(n),max(levels.values(),default=0),parent)


def search(root,p,b,d,max_depth,budget,directed=False):
    start=time.perf_counter(); initial=evaluate(root,p,b,d); forms={root:initial}; expanded_at={}; serial=itertools.count(); q=[] if directed else deque()
    def push(f):
        if directed: heapq.heappush(q,(f.score(),f.depth,next(serial),f.tree))
        else: q.append((f.tree,f.depth))
    push(initial); limited=False; depth_limited=False; expanded=0
    while q:
        if directed: _,depth,_,n=heapq.heappop(q)
        else: n,depth=q.popleft()
        if depth!=forms[n].depth or expanded_at.get(n,999)<=depth: continue
        if depth>=max_depth:
            depth_limited=True; continue
        expanded_at[n]=depth; expanded+=1
        for candidate,label in neighbors(n,d):
            if candidate in forms:
                f=forms[candidate]
                if depth+1<f.depth:
                    f.depth=depth+1; f.source=label; f.parent=n; push(f)
                continue
            if len(forms)>=budget:
                limited=True; break
            f=evaluate(candidate,p,b,d,depth+1,label,n); forms[candidate]=f; push(f)
        if limited: break
    return SearchResult(list(forms.values()),expanded,time.perf_counter()-start,limited,depth_limited,'Best-First' if directed else 'BFS')


def variables(n):
    if n.leaf: return {n.value} if number(n) is None else set()
    return variables(n.left)|variables(n.right)


def value(n,env):
    if n.leaf:
        v=number(n); return env[n.value] if v is None else v
    return calc(n.value,value(n.left,env),value(n.right,env))


def verify(original,candidate,trials=20):
    rng=random.Random(61); names=sorted(variables(original)|variables(candidate)); valid=0
    for _ in range(trials*10):
        env={name:Fraction(rng.choice([i for i in range(-9,10) if i]),rng.randint(1,4)) for name in names}
        try: expected=value(original,env)
        except ZeroDivisionError: continue
        try: actual=value(candidate,env)
        except ZeroDivisionError: return False,valid,'Нова форма не визначена на допустимій підстановці.'
        if actual!=expected: return False,valid,'Результати не збігаються.'
        valid+=1
        if valid==trials: return True,valid,'Збіг на всіх перевірених підстановках.'
    return False,valid,'Недостатньо допустимих підстановок.'


class App:
    def __init__(self,root):
        self.root=root; root.title('ПЗКС • ЛР №6 — оптимізація графів Dataflow'); root.geometry('1250x790'); root.minsize(900,600)
        self.results={}; self.selected={}; self.config=None
        style=ttk.Style(); style.configure('Treeview',rowheight=25); style.configure('Title.TLabel',font=('Segoe UI',14,'bold'))
        base=ttk.Frame(root,padding=10); base.pack(fill='both',expand=True)
        ttk.Label(base,text='Вибір оптимальної форми арифметичного виразу',style='Title.TLabel').pack(anchor='w')
        box=ttk.LabelFrame(base,text='Вхідні дані та параметри системи',padding=8); box.pack(fill='x',pady=6)
        self.expr=tk.StringVar(value=EXAMPLES['Змішані операції']); self.example=tk.StringVar(value='Змішані операції')
        ttk.Label(box,text='Арифметичний вираз:').grid(row=0,column=0,sticky='w')
        ttk.Entry(box,textvariable=self.expr).grid(row=0,column=1,columnspan=13,sticky='ew',padx=4)
        combo=ttk.Combobox(box,textvariable=self.example,values=list(EXAMPLES),state='readonly',width=32); combo.grid(row=1,column=0,columnspan=3,sticky='w',pady=5); combo.bind('<<ComboboxSelected>>',lambda e:self.expr.set(EXAMPLES[self.example.get()]))
        self.params={}
        fields=[('P','ПЕ',3),('B','Банки',1),('+','+',1),('-','−',1),('*','×',2),('/','÷',4),('READ','Read',1),('WRITE','Write',1),('depth','Глибина',4),('bfs','Ліміт BFS',150),('best','Ліміт Best-First',60)]
        controls=ttk.Frame(box); controls.grid(row=2,column=0,columnspan=14,sticky='ew')
        for i,(key,label,default) in enumerate(fields):
            v=tk.StringVar(value=str(default)); self.params[key]=v
            ttk.Label(controls,text=label).grid(row=0,column=i,padx=4,sticky='w'); ttk.Entry(controls,textvariable=v,width=8).grid(row=1,column=i,padx=4,sticky='w')
        ttk.Button(box,text='Виконати дослідження',width=23,command=self.run).grid(row=1,column=3,columnspan=3,padx=6,sticky='w')
        ttk.Button(box,text='Очистити',command=self.clear).grid(row=1,column=6,columnspan=2,sticky='w')
        ttk.Button(box,text='Експорт CSV',command=self.export).grid(row=1,column=8,columnspan=2,sticky='w')
        box.columnconfigure(13,weight=1)
        self.summary=tk.StringVar(value='Введіть вираз та запустіть дослідження.'); ttk.Label(base,textvariable=self.summary,wraplength=1100,justify='left').pack(fill='x',pady=(0,5))
        self.tabs=ttk.Notebook(base); self.tabs.pack(fill='both',expand=True)
        res=ttk.Frame(self.tabs,padding=6); self.tabs.add(res,text='Еквівалентні форми')
        row=ttk.Frame(res); row.pack(fill='x'); self.mode=tk.StringVar(value='BFS')
        ttk.Label(row,text='Метод:').pack(side='left'); cb=ttk.Combobox(row,textvariable=self.mode,values=['BFS','Best-First'],state='readonly',width=14); cb.pack(side='left',padx=5); cb.bind('<<ComboboxSelected>>',lambda e:self.fill_results())
        ttk.Button(row,text='Показати найкращу',command=self.select_best).pack(side='left',padx=5)
        ttk.Button(row,text='Деталі обраної форми',command=self.open_detail).pack(side='left')
        cols=[('id','№',45),('expr','Арифметичний вираз',420),('method','Перетворення',180),('depth','Крок',48),('n','Опер.',52),('h','Висота',55),('w','Ширина',55),('t1','T₁',50),('tp','Tₚ',50),('s','S',65),('e','E, %',65),('s0','S₀',65)]
        self.table=self.make_table(res,cols); self.table.tag_configure('best',background='#d9f0df'); self.table.tag_configure('initial',background='#e8eef8'); self.table.bind('<<TreeviewSelect>>',self.on_select); self.table.bind('<Double-1>',lambda e:self.open_detail())
        self.info=tk.StringVar(); ttk.Label(res,textvariable=self.info,wraplength=1100).pack(fill='x',pady=4)
        compare=ttk.Frame(self.tabs,padding=8); self.tabs.add(compare,text='Порівняння пошуку')
        self.compare=self.make_table(compare,[('method','Метод',120),('forms','Оцінено форм',110),('expand','Розкрито станів',130),('tp','Найкращий Tₚ',120),('time','Час пошуку, с',125),('limit','Завершення',220)],height=4,expand=False)
        self.compare_text=tk.Text(compare,height=12,wrap='word',font=('Segoe UI',10)); self.compare_text.pack(fill='both',expand=True,pady=8); self.compare_text.config(state='disabled')
        details=ttk.Frame(self.tabs,padding=6); self.detail_tab=details; self.tabs.add(details,text='Дерева та перевірка')
        self.detail=tk.StringVar(); ttk.Label(details,textvariable=self.detail,wraplength=1100).pack(fill='x',pady=3)
        panes=ttk.Panedwindow(details,orient='horizontal'); panes.pack(fill='both',expand=True)
        self.tree_canvases=[]
        for title in ('Початкове дерево','Обрана форма'):
            frame=ttk.LabelFrame(panes,text=title); panes.add(frame,weight=1); self.tree_canvases.append(self.scroll_canvas(frame))
        schedule=ttk.Frame(self.tabs,padding=6); self.schedule_tab=schedule; self.tabs.add(schedule,text='Моделювання Dataflow')
        bar=ttk.Frame(schedule); bar.pack(fill='x',pady=(0,4))
        ttk.Button(bar,text='Показати найкращу з обох методів',command=self.select_global_best).pack(side='left')
        ttk.Label(bar,text='Діаграма відповідає рядку, обраному в таблиці форм.').pack(side='left',padx=10)
        self.schedule_info=tk.StringVar(); ttk.Label(schedule,textvariable=self.schedule_info,wraplength=1080,justify='left').pack(fill='x',anchor='w',pady=(0,5))
        self.chart=self.scroll_canvas(schedule)
        scale=ttk.Frame(self.tabs,padding=8); self.tabs.add(scale,text='Масштабованість')
        self.scale_selection=tk.StringVar(); ttk.Label(scale,textvariable=self.scale_selection,wraplength=1080,justify='left').pack(fill='x',anchor='w')
        self.scale_info=tk.StringVar(); ttk.Label(scale,textvariable=self.scale_info,wraplength=1050).pack(fill='x',anchor='w',pady=(5,8))
        scale_body=ttk.Frame(scale); scale_body.pack(fill='both',expand=True)
        scale_body.columnconfigure(0,weight=0); scale_body.columnconfigure(1,weight=1); scale_body.rowconfigure(0,weight=1)
        scale_table=ttk.LabelFrame(scale_body,text='Результати моделювання',padding=5); scale_table.grid(row=0,column=0,sticky='nsew',padx=(0,8))
        self.scale=self.make_table(scale_table,[('p','ПЕ',42),('b','Банки',55),('t1','T₁',50),('tp','Tₚ',50),('s','S',62),('e','E, %',75)],height=6,expand=True)
        scale_plot=ttk.LabelFrame(scale_body,text='Графік масштабованості',padding=5); scale_plot.grid(row=0,column=1,sticky='nsew')
        self.scale_points={}
        self.scale_canvas=tk.Canvas(scale_plot,background='white',highlightthickness=0,width=1,height=1)
        self.scale_canvas.pack(fill='both',expand=True)
        self.scale_canvas.bind('<Configure>',lambda e:self.render_scaling())
        # Локальні прив'язки для стандартних гарячих клавіш Tk у Windows.
        root.bind_class('TEntry','<Control-a>',lambda e:(e.widget.selection_range(0,'end'), 'break')[-1])

    def make_table(self,parent,cols,height=12,expand=True):
        f=ttk.Frame(parent); f.pack(fill='both',expand=expand,pady=4)
        t=ttk.Treeview(f,columns=[c[0] for c in cols],show='headings',height=height,selectmode='browse')
        vs=ttk.Scrollbar(f,orient='vertical',command=t.yview); hs=ttk.Scrollbar(f,orient='horizontal',command=t.xview); t.configure(yscrollcommand=vs.set,xscrollcommand=hs.set)
        t.grid(row=0,column=0,sticky='nsew'); vs.grid(row=0,column=1,sticky='ns'); hs.grid(row=1,column=0,sticky='ew'); f.rowconfigure(0,weight=1); f.columnconfigure(0,weight=1)
        for key,label,w in cols: t.heading(key,text=label); t.column(key,width=w,minwidth=w,anchor='w' if key in ('expr','method','limit') else 'center',stretch=key=='expr')
        return t

    def scroll_canvas(self,parent):
        f=ttk.Frame(parent); f.pack(fill='both',expand=True)
        c=tk.Canvas(f,background='white',highlightthickness=0); vs=ttk.Scrollbar(f,orient='vertical',command=c.yview); hs=ttk.Scrollbar(f,orient='horizontal',command=c.xview); c.configure(yscrollcommand=vs.set,xscrollcommand=hs.set)
        c.grid(row=0,column=0,sticky='nsew'); vs.grid(row=0,column=1,sticky='ns'); hs.grid(row=1,column=0,sticky='ew'); f.rowconfigure(0,weight=1); f.columnconfigure(0,weight=1); return c

    def clear(self):
        self.results={}; self.selected={}; self.config=None
        for table in (self.table,self.compare,self.scale): table.delete(*table.get_children())
        self.scale_points={}
        for canvas in [*self.tree_canvases,self.chart,self.scale_canvas]: canvas.delete('all')
        for v in (self.info,self.detail,self.schedule_info,self.scale_info,self.scale_selection): v.set('')
        self.compare_text.config(state='normal'); self.compare_text.delete('1.0','end'); self.compare_text.config(state='disabled'); self.summary.set('Введіть вираз та запустіть дослідження.')

    def read_params(self):
        try: q={k:int(v.get()) for k,v in self.params.items()}
        except ValueError: raise ValueError('Усі параметри повинні бути цілими числами.')
        for k,lo,hi in [('P',1,32),('B',1,16),('depth',0,10),('bfs',1,1000),('best',1,1000)]+[(k,1,100) for k in DEFAULT]:
            if not lo<=q[k]<=hi: raise ValueError(f'Параметр {k}: допустимий діапазон {lo}–{hi}.')
        return q['P'],q['B'],{k:q[k] for k in DEFAULT},q['depth'],q['bfs'],q['best']

    def run(self):
        self.clear()
        try:
            p,b,d,depth,lim1,lim2=self.read_params(); original=parse(self.expr.get()); simplify(original)
            if count(original)>150: raise ValueError('Максимум 150 арифметичних операцій.')
            self.root.config(cursor='watch'); self.summary.set('Виконується моделювання та пошук...'); self.root.update_idletasks()
            bfs=search(original,p,b,d,depth,lim1); best=search(original,p,b,d,depth,lim2,True)
            self.config=(original,p,b,d); self.results={'BFS':bfs,'Best-First':best}; self.mode.set('BFS'); self.fill_compare(); self.fill_results()
            opt=min((bfs.best,best.best),key=lambda f:f.score()); self.summary.set(f'Dataflow: {p} ПЕ, {b} банк(и). Початковий Tₚ = {bfs.forms[0].tp}; найкращий знайдений Tₚ = {opt.tp}. Форми: BFS — {len(bfs.forms)}, Best-First — {len(best.forms)}.')
            self.tabs.select(0)
        except Exception as e:
            self.clear(); self.summary.set('Помилка: '+str(e))
        finally: self.root.config(cursor='')

    def fill_results(self):
        self.table.delete(*self.table.get_children()); self.selected={}
        r=self.results.get(self.mode.get())
        if r is None: return
        p=self.config[1]; base=r.forms[0].t1
        for i,f in enumerate(r.forms,1):
            s=f.speed(); row=(i,display_expr(f.tree),f.source,f.depth,f.operations,f.h,f.width,f.t1,f.tp,fmt(s),fmt(s/p*100 if s is not None else None),fmt(base/f.tp if f.tp else None))
            iid=str(i); self.selected[iid]=f; self.table.insert('','end',iid=iid,values=row,tags=('best',) if f.tree==r.best.tree else ('initial',) if i==1 else ())
        self.select_best()

    def select_best(self):
        r=self.results.get(self.mode.get())
        if not r: return
        iid=next(k for k,f in self.selected.items() if f.tree==r.best.tree); self.table.selection_set(iid); self.table.focus(iid); self.table.see(iid); self.on_select()

    def select_global_best(self):
        if not self.results: return
        method=min(self.results,key=lambda name:self.results[name].best.score())
        if self.mode.get()!=method:
            self.mode.set(method)
            self.fill_results()
        else:
            self.select_best()

    def on_select(self,event=None):
        if not self.table.selection(): return
        f=self.selected.get(self.table.selection()[0]); r=self.results.get(self.mode.get())
        if not f or not r: return
        self.info.set(f'Обрана форма: {display_expr(f.tree)} | Tₚ={f.tp} | '+('найкраща у цьому пошуку' if f.tree==r.best.tree else f'найкращий Tₚ={r.best.tp}'))
        self.render_details(f, self.table.selection()[0])

    def open_detail(self):
        if self.table.selection(): self.tabs.select(self.detail_tab)

    def fill_compare(self):
        a,b=self.results.values(); self.compare.delete(*self.compare.get_children())
        for r in (a,b):
            end='Ліміт кількості' if r.limited else 'Межа глибини' if r.depth_limited else 'Черга вичерпана'
            self.compare.insert('','end',values=(r.name,len(r.forms),r.expanded,r.best.tp,f'{r.elapsed:.4f}',end))
        orig=a.forms[0]; best=min((a.best,b.best),key=lambda f:f.score()); delta=orig.tp-best.tp
        lines=[f'Початковий вираз: {display_expr(orig.tree)}',f'Найкраща знайдена форма: {display_expr(best.tree)}',f'Скорочення Tₚ: {delta} тактів'+(f' ({100*delta/orig.tp:.2f} %).' if orig.tp else '.'),f'Різниця Best-First − BFS: {b.best.tp-a.best.tp} тактів.']
        self.compare_text.config(state='normal'); self.compare_text.delete('1.0','end'); self.compare_text.insert('1.0','\n\n'.join(lines)); self.compare_text.config(state='disabled')

    def render_details(self,f,iid):
        original,p,b,d=self.config; ok,n,msg=verify(original,f.tree)
        method=self.mode.get(); best=self.results[method].best
        global_best=min((r.best for r in self.results.values()),key=lambda x:x.score())
        status='найкраща за критеріями вибору' if f.score()==global_best.score() else ('найкраща в цьому методі' if f.score()==best.score() else 'інша обрана форма')
        selection=f'{method} · форма №{iid} ({status})'
        self.detail.set(f'{selection} | Tₚ = {f.tp} тактів\n{display_expr(f.tree)}\nЧислова перевірка: {"успішно" if ok else "не підтверджено"} ({n} підстановок). {msg}')
        self.draw_tree(self.tree_canvases[0],original); self.draw_tree(self.tree_canvases[1],f.tree)
        tasks=task_graph(f.tree); tp,hist=simulate(tasks,p,b,d,True)
        self.schedule_info.set(f'{selection} | Tₚ обраної форми = {tp} тактів | Найкращий Tₚ серед обох методів = {global_best.tp} тактів\n{display_expr(f.tree)}')
        self.scale_selection.set(f'{selection} | {display_expr(f.tree)}\nМоделювання цієї форми при зміні ПЕ та банків (інші параметри незмінні).')
        self.draw_schedule(hist,p,b,tasks); self.draw_scaling(f.tree,p,b,d)

    def draw_tree(self,c,n):
        c.delete('all'); step=75; margin=40; next_leaf=0; positions=[]; edges=[]; ids={}; records=[]
        def layout(node,depth):
            nonlocal next_leaf
            if node.leaf:
                x=margin+step*next_leaf; next_leaf+=1; item=(x,margin+depth*65,node,0); positions.append(item); return item
            a=layout(node.left,depth+1); b=layout(node.right,depth+1); x=(a[0]+b[0])/2; item=(x,margin+depth*65,node,height(node)); positions.append(item); records.append(item); edges.extend(((item,a),(item,b))); return item
        layout(n,0); records.sort(key=lambda t:(t[3],t[0])); ids={id(item):i+1 for i,item in enumerate(records)}
        for a,b in edges: c.create_line(a[0],a[1]+13,b[0],b[1]-13,fill='#8190a3',width=1.5)
        for item in positions:
            x,y,node,_=item; text=node.value if node.leaf else f'R{ids[id(item)]}: {node.value}'; w=max(24,len(text)*7+10)
            c.create_rectangle(x-w/2,y-13,x+w/2,y+13,fill='#eef2f6' if node.leaf else '#d9e9fa',outline='#7691ae'); c.create_text(x,y,text=text,font=('Segoe UI',9))
        c.configure(scrollregion=(0,0,max(c.winfo_width(),margin*2+step*max(next_leaf-1,0)),max(c.winfo_height(),margin*2+height(n)*65)))

    def draw_schedule(self,hist,p,b,tasks):
        # Оформлення просторово-часової діаграми з ЛР5.
        c=self.chart; c.delete('all')
        unit=47
        left,top,row_height=75,76,52
        labels=[f'Б{i+1}' for i in range(b)]+[f'П{i+1}' for i in range(p)]
        colors={'R':'#beddf7','E':'#bce7bd','W':'#ffc88d','о':'#e5e7eb','·':'#f8fafc'}
        c.create_text(left,23,anchor='nw',text='Dataflow · просторова-часова діаграма',font=('Arial',15,'bold'))
        legends=[('R — читання',colors['R']),('E — виконання',colors['E']),('W — запис',colors['W']),('оч.W — очікування банку',colors['о'])]
        for j,(label,color) in enumerate(legends):
            x=left+j*185
            c.create_rectangle(x,53,x+15,66,fill=color,outline='#a0a0a0')
            c.create_text(x+22,59,text=label,anchor='w',font=('Arial',10))
        for row,label in enumerate(labels):
            y=top+row_height*row
            c.create_text(left-10,y+row_height/2,text=label,anchor='e',font=('Arial',11,'bold'))
            for tick,pes,banks in hist:
                val=banks[row] if row<b else pes[row-b]
                x=left+unit*(tick-1)
                c.create_rectangle(x,y,x+unit,y+row_height-6,fill=colors.get(val[0],'#f8fafc'),outline='#ddd')
                if val!='·':
                    c.create_text(x+unit/2,y+(row_height-6)/2,text=val,font=('Consolas',8 if len(val)>5 else 10,'bold'))
        axis=top+row_height*len(labels)
        for j in range(len(hist)+1):
            c.create_text(left+unit*j,axis+10,text=str(j),anchor='n',font=('Arial',9))
        c.create_text(left+unit*len(hist)/2 if hist else left+70,axis+37,text='Час (такти)',font=('Arial',11))
        if not hist:
            c.create_text(left,top+15,anchor='w',text='Арифметичних операцій немає.')
        y=axis+80
        c.create_text(15,y,anchor='w',text='Граф задач: операція | ярус | залежності | підвираз',font=('Segoe UI',10,'bold'))
        for i,t in enumerate(tasks):
            c.create_text(15,y+24*(i+1),anchor='w',text=f'R{t.tid} ({t.symbol}) | {t.level} | '+(', '.join('R'+str(k) for k in t.deps) or '—')+' | '+t.text,font=('Consolas',9))
        bounds=c.bbox('all')
        c.configure(scrollregion=(0,0,max(left+unit*len(hist)+35,1000,bounds[2]+20),y+24*(len(tasks)+2)))
        c.xview_moveto(0); c.yview_moveto(0)

    def draw_scaling(self,n,p,b,d):
        self.scale.delete(*self.scale.get_children()); tasks=task_graph(n); groups=sorted({1,2,3,4,b}); ps=sorted(set(range(1,7))|{p}); points={}
        for bank in groups:
            t1,_=simulate(tasks,1,bank,d); points[bank]=[]
            for proc in ps:
                tp,_=simulate(tasks,proc,bank,d); s=t1/tp if tp else None; points[bank].append((proc,tp)); self.scale.insert('','end',values=(proc,bank,t1,tp,fmt(s),fmt(s/proc*100 if s is not None else None)),tags=('current',) if (proc,bank)==(p,b) else ())
        self.scale.tag_configure('current',background='#d9e9fa'); best=min((tp,proc,bank) for bank,rows in points.items() for proc,tp in rows)
        self.scale_info.set(f'Серед досліджених конфігурацій мінімальний час — {best[0]} тактів (ПЕ={best[1]}, банки={best[2]}). Це не оцінка вартості обладнання.')
        self.scale_points=points
        self.render_scaling()

    def render_scaling(self):
        c=self.scale_canvas; c.delete('all'); points=self.scale_points
        w,h=c.winfo_width(),c.winfo_height()
        if not points or w<140 or h<120: return
        ps=sorted({proc for rows in points.values() for proc,_ in rows})
        high=max((tp for rows in points.values() for _,tp in rows),default=1) or 1
        step=max(1,math.ceil(high/5)); ymax=step*math.ceil(high/step)
        colors=['#2563eb','#159669','#b45309','#8b5cf6','#be185d']
        font=('Segoe UI',9)
        c.create_text(w/2,13,text='Час виконання залежно від кількості ПЕ',font=('Segoe UI',10,'bold'),width=w-12)
        per_row=max(1,min(len(points),(w-16)//84)); legend_rows=math.ceil(len(points)/per_row)
        for i,bank in enumerate(points):
            row,col=divmod(i,per_row); x=10+col*(w-20)/per_row; y=37+row*18
            color=colors[i%len(colors)]; c.create_line(x,y,x+15,y,fill=color,width=3)
            c.create_text(x+19,y,text=f'Банки: {bank}',anchor='w',font=font,fill=color)
        x0=43; x1=w-20; ytop=48+18*(legend_rows-1)+12; y0=h-47
        if y0-ytop<20: return
        def py(v): return y0-v/ymax*(y0-ytop)
        def px(proc): return x0+(proc-min(ps))/max(max(ps)-min(ps),1)*(x1-x0)
        c.create_text(8,ytop-10,text='Tₚ',anchor='w',font=font)
        for v in range(0,ymax+1,step):
            y=py(v); c.create_line(x0,y,x1,y,fill='#e5e9ef')
            c.create_text(x0-7,y,text=str(v),anchor='e',font=font)
        c.create_line(x0,ytop,x0,y0,x1,y0,fill='#78889b',width=1)
        last_label=-1000
        for proc in ps:
            x=px(proc); c.create_line(x,y0,x,y0+4,fill='#78889b')
            if x-last_label>=17 or proc==max(ps):
                c.create_text(x,y0+13,text=str(proc),font=font); last_label=x
        c.create_text((x0+x1)/2,h-12,text='Кількість процесорних елементів',font=font)
        for i,(bank,rows) in enumerate(points.items()):
            color=colors[i%len(colors)]; xy=[(px(proc),py(tp)) for proc,tp in rows]
            for a,bp in zip(xy,xy[1:]): c.create_line(*a,*bp,fill=color,width=2)
            for x,y in xy: c.create_oval(x-3,y-3,x+3,y+3,fill=color,outline=color)

    def export(self):
        if not self.results: self.summary.set('Спочатку виконайте дослідження.'); return
        path=filedialog.asksaveasfilename(defaultextension='.csv',filetypes=[('CSV','*.csv')],initialfile='lab6_results.csv')
        if not path: return
        try:
            p=self.config[1]
            with open(path,'w',encoding='utf-8-sig',newline='') as file:
                writer=csv.writer(file,delimiter=';'); writer.writerow(['Метод','№','Форма','Перетворення','Крок','Операції','Висота','Ширина','T1','Tp','S','E,%','S0'])
                for name,r in self.results.items():
                    for i,f in enumerate(r.forms,1):
                        s=f.speed(); writer.writerow([name,i,display_expr(f.tree),f.source,f.depth,f.operations,f.h,f.width,f.t1,f.tp,fmt(s),fmt(s/p*100 if s is not None else None),fmt(r.forms[0].t1/f.tp if f.tp else None)])
            self.summary.set('CSV збережено: '+path)
        except OSError as e: self.summary.set('Помилка експорту: '+str(e))


def fmt(v): return '—' if v is None else f'{v:.3f}'


def self_test():
    for name,s in EXAMPLES.items():
        n=parse(s); simplify(n)
        a=search(n,3,1,DEFAULT,4,150); b=search(n,3,1,DEFAULT,4,60,True)
        for result in (a,b):
            for f in result.forms:
                ok,_,msg=verify(n,f.tree,8)
                assert ok,(name,display_expr(f.tree),msg)
            assert result.best.tp<=result.forms[0].tp
        print(name,'|',a.forms[0].tp,'->',a.best.tp,b.best.tp,'|',len(a.forms),len(b.forms))
    for s in ('a/(b-b)','a/0','a++b','a//b','2v','a+(b','a+','()','a**b'):
        try: simplify(parse(s))
        except ValueError: continue
        raise AssertionError('Не виявлено помилку: '+s)
    t=task_graph(parse('a*b+c*d')); assert simulate(t,3,1,DEFAULT)[0]==simulate(t,3,1,DEFAULT,True)[0]
    print('Усі автоматичні перевірки пройдено.')


if __name__=='__main__':
    import sys
    if '--test' in sys.argv: self_test()
    else:
        root=tk.Tk(); App(root); root.mainloop()




