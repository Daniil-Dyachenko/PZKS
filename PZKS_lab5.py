from __future__ import annotations

import ast
from dataclasses import dataclass
import tkinter as tk
from tkinter import ttk, filedialog
from typing import Optional
import re
import heapq
import math


@dataclass
class ExprNode:
    value: str
    left: Optional['ExprNode'] = None
    right: Optional['ExprNode'] = None


def tokenize(expression: str) -> list[str]:
    """Перевірка лексем із позиціями та нормалізація неявного множення.
    """
    if not expression.strip():
        raise ValueError('Введи арифметичний вираз.')

    raw: list[tuple[str, str, int]] = []  # (тип, нормалізоване значення, позиція)
    errors: list[str] = []
    i = 0
    n = len(expression)
    number = re.compile(r'(?:\d+(?:\.\d*)?|\.\d+)\Z', re.ASCII)
    name = re.compile(r'[A-Za-z_][A-Za-z_0-9]*\Z', re.ASCII)
    while i < n:
        ch = expression[i]
        if ch.isspace():
            i += 1
            continue
        if expression[i:i+2] in ('++', '--', '**', '//'):
            errors.append(f'Непідтримуваний оператор «{expression[i:i+2]}» на позиції {i+1}.')
            i += 2
            continue
        if ch in '+-*/()':
            raw.append(('OP' if ch in '+-*/' else ('LP' if ch == '(' else 'RP'), ch, i+1))
            i += 1
            continue
        if ch.isascii() and (ch.isdigit() or (ch == '.' and i+1 < n and expression[i+1].isascii() and expression[i+1].isdigit())):
            start = i
            while i < n and expression[i].isascii() and (expression[i].isalnum() or expression[i] in '._'):
                i += 1
            val = expression[start:i]
            normalized = None
            if number.fullmatch(val):
                normalized = str(int(val)) if '.' not in val else val
            elif re.fullmatch(r'0[xX][0-9A-Fa-f]+', val):
                normalized = str(int(val, 16))
            elif re.fullmatch(r'0[bB][01]+', val):
                normalized = str(int(val, 2))
            elif re.fullmatch(r'[01]+[bB]', val):
                normalized = str(int(val[:-1], 2))
            elif re.fullmatch(r'[0-9A-Fa-f]+[hH]', val):
                normalized = str(int(val[:-1], 16))
            if normalized is None:
                errors.append(f'Некоректна числова константа або ідентифікатор «{val}» на позиції {start+1}.')
            else:
                raw.append(('NUM', normalized, start+1))
            continue
        if ch.isascii() and (ch.isalpha() or ch == '_'):
            start = i
            while i < n and expression[i].isascii() and (expression[i].isalnum() or expression[i] == '_'):
                i += 1
            val = expression[start:i]
            if not name.fullmatch(val):
                errors.append(f'Некоректний ідентифікатор «{val}» на позиції {start+1}.')
            elif val.lower() in ('sin', 'cos', 'log', 'exp', 'sqrt') and expression[i:].lstrip().startswith('('):
                errors.append(f'Функція «{val}» на позиції {start+1} не підтримується моделлю ЛР5.')
            else:
                raw.append(('ID', val, start+1))
            continue
        if ch == '.' or ch == ',':
            errors.append(f'Некоректний десятковий запис або роздільник «{ch}» на позиції {i+1}.')
        else:
            errors.append(f'Невідомий символ «{ch}» на позиції {i+1}.')
        i += 1

    if errors:
        raise ValueError('Лексичні помилки:\n• ' + '\n• '.join(errors))
    if not raw:
        raise ValueError('Не знайдено коректних лексем.')

    normalized: list[tuple[str, str, int]] = []
    for token in raw:
        if normalized:
            a = normalized[-1][0]
            b = token[0]
            if a in ('NUM', 'ID', 'RP') and b in ('NUM', 'ID', 'LP') and not (a == b == 'NUM'):
                normalized.append(('OP', '*', token[2]))
        normalized.append(token)

    expected_operand = True
    stack: list[int] = []
    prev_type = None
    errors = []
    for typ, val, pos in normalized:
        if typ == 'LP':
            if not expected_operand:
                errors.append(f'Пропущено оператор перед «(» на позиції {pos}.')
            stack.append(pos)
            expected_operand = True
        elif typ == 'RP':
            if not stack:
                errors.append(f'Зайва закривальна дужка на позиції {pos}.')
            else:
                stack.pop()
            if expected_operand:
                errors.append(f'Порожні дужки або пропущений операнд перед «)» на позиції {pos}.')
            expected_operand = False
        elif typ == 'OP':
            if expected_operand:
                # Унарні +/- — тільки на початку виразу або після '('.
                if val not in ('+', '-') or prev_type not in (None, 'LP'):
                    errors.append(f'Неочікуваний оператор «{val}» на позиції {pos}. Для унарного знака використай дужки.')
            else:
                expected_operand = True
        else:
            if not expected_operand:
                errors.append(f'Пропущено оператор перед «{val}» на позиції {pos}.')
            expected_operand = False
        prev_type = typ
    for pos in stack:
        errors.append(f'Незакрита дужка «(» на позиції {pos}.')
    if expected_operand:
        errors.append('Вираз не може завершуватися оператором або відкривальною дужкою.')
    if errors:
        raise ValueError('Синтаксичні помилки:\n• ' + '\n• '.join(dict.fromkeys(errors)))
    return [val for _, val, _ in normalized]


def parse_expression(expression: str) -> ExprNode:
    prepared = ' '.join(tokenize(expression))
    try:
        pyroot = ast.parse(prepared, mode='eval').body
    except SyntaxError as exc:
        raise ValueError('Синтаксична помилка: перевір дужки та послідовність операторів.') from exc

    def convert(n):
        if isinstance(n, ast.BinOp):
            symbols = {ast.Add: '+', ast.Sub: '-', ast.Mult: '*', ast.Div: '/'}
            op = symbols.get(type(n.op))
            if op is None:
                raise ValueError('Дозволені операції тільки +, -, * і /.')
            return ExprNode(op, convert(n.left), convert(n.right))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return ExprNode('-', ExprNode('0'), convert(n.operand))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.UAdd):
            return convert(n.operand)
        if isinstance(n, ast.Name):
            return ExprNode(n.id)
        if isinstance(n, ast.Constant) and type(n.value) in (int, float):
            return ExprNode(str(n.value))
        raise ValueError('Дозволені імена змінних, числа, дужки та операції + - * /.')

    return convert(pyroot)

def copy_tree(node: ExprNode) -> ExprNode:
    return ExprNode(node.value,
                    copy_tree(node.left) if node.left is not None else None,
                    copy_tree(node.right) if node.right is not None else None)


def expression_from_tree(node: ExprNode) -> str:
    if node.left is None and node.right is None:
        return node.value
    if node.left is None or node.right is None:
        raise ValueError('Неповний вузол у дереві операцій.')
    return f'({expression_from_tree(node.left)}{node.value}{expression_from_tree(node.right)})'

def number_value(text: str):
    try:
        v = float(text)
        return v if math.isfinite(v) else None
    except (ValueError, TypeError, OverflowError):
        return None


def canonical_number(value: float) -> str:
    if value == 0:
        return '0'
    if value.is_integer():
        return str(int(value))
    return format(value, '.15g')


def simplify_lr2(node: ExprNode) -> ExprNode:
    """Згортка констант, X-X, нейтральні елементи.
    """
    if node.left is None and node.right is None:
        return ExprNode(node.value)
    if node.left is None or node.right is None:
        raise ValueError('Неповний вузол арифметичного дерева.')
    left = simplify_lr2(node.left)
    right = simplify_lr2(node.right)
    op = node.value
    lv = number_value(left.value) if left.left is None else None
    rv = number_value(right.value) if right.left is None else None
    if op == '-' and expression_from_tree(left) == expression_from_tree(right):
        return ExprNode('0')
    if lv is not None and rv is not None and not (op == '/' and rv == 0):
        try:
            v = {'+': lambda: lv+rv, '-': lambda: lv-rv,
                 '*': lambda: lv*rv, '/': lambda: lv/rv}[op]()
            if math.isfinite(v):
                return ExprNode(canonical_number(v))
        except (ValueError, ZeroDivisionError, OverflowError):
            pass
    if op == '+':
        if lv == 0: return right
        if rv == 0: return left
    if op == '-':
        if rv == 0: return left
    if op == '*':
        if lv == 0 or rv == 0: return ExprNode('0')
        if lv == 1: return right
        if rv == 1: return left
    if op == '/':
        if rv == 1: return left
    return ExprNode(op, left, right)


def find_zero_divisions(node: ExprNode) -> list[str]:
    """Знаходить явне та приховане ділення на 0 (X-X, 2-2, 0*X)."""
    errors = []
    def visit(n):
        if n.left is None and n.right is None:
            return
        if n.left is not None: visit(n.left)
        if n.right is not None: visit(n.right)
        if n.value == '/' and n.right is not None:
            simplified_denominator = simplify_lr2(n.right)
            value = number_value(simplified_denominator.value) if simplified_denominator.left is None else None
            if value == 0:
                errors.append(f'Ділення на нуль у виразі {expression_from_tree(n)} ' 
                              f'(знаменник {expression_from_tree(n.right)} зводиться до 0).')
    visit(node)
    return errors


def validated_trees(expression: str, optimize: bool) -> tuple[ExprNode, ExprNode]:
    """Загальна перевірка для ОБОХ режимів і вибір дерева для Dataflow."""
    original = parse_expression(expression)
    mistakes = find_zero_divisions(original)
    if mistakes:
        raise ValueError('Помилки обчислень:\n• ' + '\n• '.join(mistakes))
    if optimize:
        reduced = simplify_lr2(original)
        selected = balance_lr2_style(reduced)
    else:
        selected = copy_tree(original)
    mistakes = find_zero_divisions(selected)
    if mistakes:
        raise ValueError('Помилки після перетворень:\n• ' + '\n• '.join(mistakes))
    return original, selected


def tree_stats(node: ExprNode) -> tuple[int, int, int]:
    """Кількість операцій, висота ярусів та максимальна кількість вузлів ярусу."""
    if node.left is None and node.right is None:
        return 0, 0, 0
    graph = task_graph(node)
    height = max(t.level for t in graph)
    return len(graph), height, max(sum(t.level == level for t in graph) for level in range(1, height+1))


def balance_lr2_style(node: ExprNode) -> ExprNode:
    def height(n):
        return 0 if n.left is None else 1 + max(height(n.left), height(n.right))

    def balanced(items, op):
        if not items:
            raise ValueError('Не можна побудувати дерево з порожнього списку.')
        queue = [(height(item), i, item) for i, item in enumerate(items)]
        heapq.heapify(queue)
        next_id = len(queue)
        while len(queue) > 1:
            h1, _, a = heapq.heappop(queue)
            h2, _, b = heapq.heappop(queue)
            merged = ExprNode(op, a, b)
            heapq.heappush(queue, (max(h1, h2)+1, next_id, merged))
            next_id += 1
        return queue[0][2]

    def collect_sum(n, sign=1):
        if n.value == '+' and n.left is not None:
            return collect_sum(n.left,sign)+collect_sum(n.right,sign)
        if n.value == '-' and n.left is not None:
            return collect_sum(n.left,sign)+collect_sum(n.right,-sign)
        return [(optimize(n),sign)]

    def collect_mul(n):
        if n.value == '*' and n.left is not None:
            return collect_mul(n.left)+collect_mul(n.right)
        return [optimize(n)]

    def collect_div_chain(n):
        ds=[]
        cur=n
        while cur.value=='/' and cur.left is not None and cur.left.value=='/':
            ds.append(optimize(cur.right))
            cur=cur.left
        ds.append(optimize(cur.right))
        numerator=optimize(cur.left)
        return ExprNode('/',numerator,balanced(list(reversed(ds)),'*'))

    def optimize(n):
        if n.left is None and n.right is None:
            return ExprNode(n.value)
        if n.value in ('+','-'):
            signed=collect_sum(n)
            pos=[term for term,sgn in signed if sgn==1]
            neg=[term for term,sgn in signed if sgn==-1]
            if pos and neg:
                return ExprNode('-',balanced(pos,'+'),balanced(neg,'+'))
            if neg:
                return ExprNode('-',ExprNode('0'),balanced(neg,'+'))
            return balanced(pos,'+')
        if n.value=='*':
            return balanced(collect_mul(n),'*')
        if n.value=='/' and n.left is not None and n.left.value=='/':
            return collect_div_chain(n)
        if n.value in ('/','+', '-', '*') and n.left is not None and n.right is not None:
            return ExprNode(n.value,optimize(n.left),optimize(n.right))
        raise ValueError(f'Непідтримуваний вузол дерева {n.value}')

    candidate = optimize(node)
    if tree_stats(candidate)[1] > tree_stats(node)[1]:
        return copy_tree(node)
    return candidate


@dataclass(frozen=True)
class Task:
    tid: int
    op: str
    deps: tuple[int, ...]
    level: int
    text: str
    has_initial_operand: bool


def task_graph(root: ExprNode, include_node_map: bool = False):
    """Операції отримують індекси за ярусом (від листків) і зліва направо."""
    records = []
    leaf = [0]

    def collect(n):
        if n.left is None and n.right is None:
            leaf[0] += 1
            return (0, float(leaf[0]), n.value, None)
        if n.value not in '+-*/' or n.left is None or n.right is None:
            raise ValueError('Кожна арифметична операція повинна мати два операнди.')
        l = collect(n.left)
        r = collect(n.right)
        level = 1 + max(l[0], r[0])
        x = (l[1] + r[1]) / 2
        record = {'node': n, 'level': level, 'x': x,
                  'text': f'({l[2]} {n.value} {r[2]})',
                  'children': (l[3], r[3])}
        records.append(record)
        return (level, x, record['text'], record)

    collect(root)
    ordered = sorted(records, key=lambda r: (r['level'], r['x']))
    for i, record in enumerate(ordered, 1):
        record['tid'] = i
    tasks = [Task(r['tid'], r['node'].value,
                  tuple(c['tid'] for c in r['children'] if c is not None),
                  r['level'], r['text'],
                  any(c is None for c in r['children'])) for r in ordered]
    if include_node_map:
        return tasks, {id(r['node']): r['tid'] for r in ordered}
    return tasks


@dataclass
class Runtime:
    task: Task
    phase: str = 'WAIT'
    pe: Optional[int] = None
    bank: Optional[int] = None
    remaining: int = 0
    result_pe: Optional[int] = None
    read_info: str = ''


@dataclass
class Simulation:
    total: int
    history: list[dict]
    placements: dict[int, int]
    tasks: list[Task]


def simulate(tasks: list[Task], pe_count: int, banks: int, durations: dict[str, int],
             priority: str = 'id') -> Simulation:
    """Точне за тактами моделювання R -> E -> W.
    """
    if not (1 <= pe_count <= 64 and 1 <= banks <= 64):
        raise ValueError('Кількість процесорів і банків має бути від 1 до 64.')
    if any(v < 1 for v in durations.values()):
        raise ValueError('Час кожної операції, читання та запису має бути >= 1.')
    runs = {t.tid: Runtime(t) for t in tasks}
    by_id = {t.tid: t for t in tasks}
    history = []
    descendants = {t.tid: set() for t in tasks}
    for t in reversed(tasks):
        for d in t.deps:
            descendants[d].add(t.tid)
            descendants[d].update(descendants[t.tid])

    for tick in range(1, 10001):
        if all(r.phase == 'DONE' for r in runs.values()):
            break
        pe_busy = {r.pe for r in runs.values() if r.pe is not None and r.phase != 'DONE'}
        bank_busy = {r.bank for r in runs.values() if r.bank is not None and r.phase in ('READ', 'WRITE')}
        pe_rows = ['·'] * pe_count
        bank_rows = ['·'] * banks
        notes = []

        for r in sorted(runs.values(), key=lambda z: z.task.tid):
            if r.phase == 'WAIT_WRITE':
                free_bank = next((b for b in range(1, banks + 1) if b not in bank_busy), None)
                if free_bank is not None:
                    r.phase = 'WRITE'
                    r.bank = free_bank
                    r.remaining = durations['WRITE']
                    bank_busy.add(free_bank)

        ready = [r for r in runs.values() if r.phase == 'WAIT' and
                 all(runs[d].phase == 'DONE' for d in r.task.deps)]
        if priority == 'critical':
            ready.sort(key=lambda r: (-len(descendants[r.task.tid]), r.task.tid))
        else:
            ready.sort(key=lambda r: r.task.tid)

        for r in ready:
            free_pes = [p for p in range(1, pe_count + 1) if p not in pe_busy]
            if not free_pes:
                break
            chosen = min(free_pes, key=lambda p: (-sum(runs[d].result_pe == p for d in r.task.deps), p))
            remote = [d for d in r.task.deps if runs[d].result_pe != chosen]
            needs_read = r.task.has_initial_operand or bool(remote)
            if needs_read:
                free_bank = next((b for b in range(1, banks + 1) if b not in bank_busy), None)
                if free_bank is None:
                    continue
                r.phase = 'READ'
                r.remaining = durations['READ']
                r.bank = free_bank
                sources = []
                if r.task.has_initial_operand:
                    sources.append('вхідні дані')
                if remote:
                    sources.append('результати ' + ', '.join('R'+str(d) for d in remote))
                r.read_info = '; '.join(sources)
                bank_busy.add(free_bank)
            else:
                r.phase = 'EXEC'
                r.remaining = durations[r.task.op]
                r.read_info = 'локальні регістри'
                notes.append(f'R{r.task.tid}: без читання (локальні операнди на П{chosen})')
            r.pe = chosen
            pe_busy.add(chosen)

        for r in runs.values():
            ident = f'{r.task.tid}'
            if r.phase == 'READ':
                pe_rows[r.pe - 1] = f'R{ident}'
                bank_rows[r.bank - 1] = f'R{ident}'
            elif r.phase == 'EXEC':
                pe_rows[r.pe - 1] = f'E{ident}'
            elif r.phase == 'WRITE':
                pe_rows[r.pe - 1] = f'W{ident}'
                bank_rows[r.bank - 1] = f'W{ident}'
            elif r.phase == 'WAIT_WRITE':
                pe_rows[r.pe - 1] = f'оч.W{ident}'

        history.append({'tick': tick, 'pes': pe_rows, 'banks': bank_rows, 'notes': notes})
        for r in runs.values():
            if r.phase in ('READ', 'EXEC', 'WRITE'):
                r.remaining -= 1
                if r.remaining == 0:
                    if r.phase == 'READ':
                        r.bank = None
                        r.phase = 'EXEC'
                        r.remaining = durations[r.task.op]
                    elif r.phase == 'EXEC':
                        r.phase = 'WAIT_WRITE'
                    else:
                        r.result_pe = r.pe
                        r.bank = None
                        r.pe = None
                        r.phase = 'DONE'
    else:
        raise RuntimeError('Перевищено 10000 тактів. Перевір параметри моделі.')

    return Simulation(len(history), history, {tid: r.result_pe for tid, r in runs.items()}, tasks)


EXAMPLES = [
    ('ЛР2 · М1: 8 доданків', 'a+b+c+d+e+f+g+h'),
    ('ЛР2 · М2: ланцюг віднімань', 'a-b-c-d-e-f-g-h'),
    ('ЛР2 · М3: ланцюг ділень', 'a/b/c/d/e/f/g/h'),
    ('ЛР2 · М4: змішані операції', 'a*(b-4)-2*b*c-c*d-a*c*d/e/f/g-g-h-i-j'),
    ('ЛР2 · P1: вкладені суми', 'a+(b+c+d+(e+f)+g)+h'),
    ('ЛР2 · P2: вкладені різниці', 'a-((b-c-d)-(e-f)-g)-h'),
    ('ЛР4 · Д1: балансування', 'a*(b+c-1)*d'),
    ('ЛР4 · Д2: дві дужки', '(a-c)*(b-k+1)'),
    ('ЛР4 · Д3: послідовне ділення', '(1-d)/(a+b-2)/e'),
    ('ЛР4 · Д4: складний вираз', 'a-b*(k-t)-(f-g)*(f*5.9-q)-(f+g)/(d+q-w)'),
    ('ЛР4 · Д5: великий вираз', 'a-b*(k-t+(f-g)*(f*5.9-q)+(w-y*(m-1))/p)-(x-3)*(x+3)/(d+q-w)'),
    ('ЛР3 · А1: сума добутків', 'a*b+a*c+b*c'),
    ('ЛР3 · А2: спільний множник', 'a*(b-2)+c*(b-2)'),
    ('Dataflow · незалежні гілки', 'a*b+c*d+e/f-g'),
    ('Dataflow · три довгі ділення', 'a/b+c/d+e/f'),

]



class DataflowApp:
    COLORS = {'R': '#beddf7', 'E': '#bce7bd', 'W': '#ffc88d', 'WAIT': '#e5e7eb'}

    def __init__(self, root):
        self.root = root
        root.title('ПЗКС — ЛР5 | Dataflow')
        root.geometry('1210x790')
        root.minsize(850, 570)
        self._last_text = ''
        self._last = None
        self.expression = tk.StringVar(value=EXAMPLES[6][1])
        self.pes = tk.StringVar(value='3')
        self.banks = tk.StringVar(value='1')
        self.timing = {s: tk.StringVar(value=str(v)) for s, v in
                       {'+': 1, '-': 1, '*': 2, '/': 4, 'READ': 1, 'WRITE': 1}.items()}
        self.priority = tk.StringVar(value='За номером задачі')
        self.choice = tk.StringVar(value=EXAMPLES[6][0])
        self.tree_mode = tk.StringVar(value='Оптимізація за ЛР2')
        self.tree_view = tk.StringVar(value='Для Dataflow')
        self._model_trees = None
        self.build_widgets()
        self.simulate_clicked()

    def build_widgets(self):
        top = ttk.Frame(self.root, padding=12)
        top.pack(fill='x')
        ttk.Label(top, text='Лабораторна робота №5 · Система Dataflow', font=('Arial', 17, 'bold')).pack(anchor='w')
        ttk.Label(top, text='Варіант: 3 процесори, 1 банк пам’яті · R → E → W · запуск за готовністю даних').pack(anchor='w', pady=(3, 10))
        exprrow = ttk.Frame(top)
        exprrow.pack(fill='x')
        ttk.Label(exprrow, text='Арифметичний вираз:').pack(side='left')
        entry = ttk.Entry(exprrow, textvariable=self.expression, font=('Consolas', 12))
        entry.pack(side='left', fill='x', expand=True, padx=(9, 6))
        entry.bind('<Return>', lambda _: self.simulate_clicked())
        ttk.Label(exprrow, text='Приклади:').pack(side='left', padx=(2, 5))
        sel = ttk.Combobox(exprrow, textvariable=self.choice,
                           values=[item[0] for item in EXAMPLES], width=37, state='readonly')
        sel.pack(side='left')
        sel.bind('<<ComboboxSelected>>', lambda _: self.expression.set(dict(EXAMPLES)[self.choice.get()]))

        settings = ttk.Frame(top)
        settings.pack(fill='x', pady=10)
        for label, var, width in [('ПЕ', self.pes, 4), ('Банків', self.banks, 4),
                                  ('+ ', self.timing['+'], 3), ('− ', self.timing['-'], 3),
                                  ('× ', self.timing['*'], 3), ('÷ ', self.timing['/'], 3),
                                  ('Read', self.timing['READ'], 3), ('Write', self.timing['WRITE'], 3)]:
            ttk.Label(settings, text=label).pack(side='left')
            ttk.Entry(settings, textvariable=var, width=width).pack(side='left', padx=(3, 12))
        ttk.Combobox(settings, textvariable=self.priority,
                     values=['За номером задачі', 'Критичний шлях'],
                     state='readonly', width=20).pack(side='left')

        modelrow = ttk.Frame(top)
        modelrow.pack(fill='x', pady=(0, 7))
        ttk.Label(modelrow, text='Дерево для ЛР5:').pack(side='left')
        opts = ttk.Combobox(modelrow, textvariable=self.tree_mode,
                            values=['Оптимізація за ЛР2', 'Без оптимізації'],
                            state='readonly', width=23)
        opts.pack(side='left', padx=(7, 16))
        ttk.Label(modelrow, text='Перевірки з ЛР2; у режимі оптимізації також згортка констант.').pack(side='left')

        buttons = ttk.Frame(top)
        buttons.pack(fill='x')
        ttk.Button(buttons, text='Перевірити вираз', command=self.validate_clicked).pack(side='left', padx=(0, 7))
        ttk.Button(buttons, text='▶ Моделювати', command=self.simulate_clicked).pack(side='left')
        ttk.Button(buttons, text='Порівняти 1 / 2 / 3 ПЕ', command=self.compare_clicked).pack(side='left', padx=7)
        ttk.Button(buttons, text='Зберегти таблицю у TXT', command=self.export_clicked).pack(side='left')
        self.metrics = ttk.Label(top, font=('Arial', 11, 'bold'))
        self.metrics.pack(anchor='w', pady=(12, 0))

        self.tabs = ttk.Notebook(self.root)
        self.tabs.pack(fill='both', expand=True, padx=12, pady=(2, 12))
        treeframe = ttk.Frame(self.tabs)
        textframe = ttk.Frame(self.tabs)
        chartframe = ttk.Frame(self.tabs)
        self.tabs.add(treeframe, text='Вхідні дані та дерево')
        self.tabs.add(textframe, text='Операції та таблиця')
        self.tabs.add(chartframe, text='Часова діаграма')

        ttk.Label(treeframe, text='Вхідні дані моделі та дерево операцій',
                  font=('Arial', 12, 'bold')).pack(anchor='w', padx=10, pady=(10, 3))
        self.input_info = tk.Text(treeframe, height=8, wrap='word',
                                  font=('Consolas', 10), bg='#f7f9fc',
                                  relief='flat', padx=10, pady=6)
        self.input_info.pack(fill='x', padx=10, pady=(0, 6))
        viewbar = ttk.Frame(treeframe)
        viewbar.pack(fill='x', padx=10, pady=(0, 3))
        ttk.Label(viewbar, text='Показувати дерево:').pack(side='left')
        ttk.Radiobutton(viewbar, text='Для Dataflow (R1…Rn)', variable=self.tree_view,
                        value='Для Dataflow', command=self.redraw_selected_tree).pack(side='left', padx=(8, 7))
        ttk.Radiobutton(viewbar, text='Початкове', variable=self.tree_view,
                        value='Початкове', command=self.redraw_selected_tree).pack(side='left')
        treeholder = ttk.Frame(treeframe)
        treeholder.pack(fill='both', expand=True, padx=10, pady=(0, 10))
        self.tree_canvas = tk.Canvas(treeholder, background='white', highlightthickness=0)
        tree_scroll_y = ttk.Scrollbar(treeholder, orient='vertical', command=self.tree_canvas.yview)
        tree_scroll_x = ttk.Scrollbar(treeholder, orient='horizontal', command=self.tree_canvas.xview)
        self.tree_canvas.configure(yscrollcommand=tree_scroll_y.set, xscrollcommand=tree_scroll_x.set)
        self.tree_canvas.grid(row=0, column=0, sticky='nsew')
        tree_scroll_y.grid(row=0, column=1, sticky='ns')
        tree_scroll_x.grid(row=1, column=0, sticky='ew')
        treeholder.grid_rowconfigure(0, weight=1)
        treeholder.grid_columnconfigure(0, weight=1)

        self.output = tk.Text(textframe, wrap='none', font=('Consolas', 10))
        self.output.tag_configure('analysis_error', foreground='#b91c1c')
        tscroll_y = ttk.Scrollbar(textframe, orient='vertical', command=self.output.yview)
        tscroll_x = ttk.Scrollbar(textframe, orient='horizontal', command=self.output.xview)
        self.output.configure(yscrollcommand=tscroll_y.set, xscrollcommand=tscroll_x.set)
        self.output.grid(row=0, column=0, sticky='nsew')
        tscroll_y.grid(row=0, column=1, sticky='ns')
        tscroll_x.grid(row=1, column=0, sticky='ew')
        textframe.grid_columnconfigure(0, weight=1)
        textframe.grid_rowconfigure(0, weight=1)

        self.canvas = tk.Canvas(chartframe, background='white', highlightthickness=0)
        vscroll = ttk.Scrollbar(chartframe, orient='vertical', command=self.canvas.yview)
        hscroll = ttk.Scrollbar(chartframe, orient='horizontal', command=self.canvas.xview)
        self.canvas.configure(xscrollcommand=hscroll.set, yscrollcommand=vscroll.set)
        self.canvas.grid(row=0, column=0, sticky='nsew')
        vscroll.grid(row=0, column=1, sticky='ns')
        hscroll.grid(row=1, column=0, sticky='ew')
        chartframe.grid_rowconfigure(0, weight=1)
        chartframe.grid_columnconfigure(0, weight=1)


    def params(self):
        p, b = int(self.pes.get()), int(self.banks.get())
        d = {op: int(var.get()) for op, var in self.timing.items()}
        if p < 1 or b < 1:
            raise ValueError('Кількість процесорів та банків має бути додатною.')
        return p, b, d, ('critical' if self.priority.get() == 'Критичний шлях' else 'id')

    def get_models(self):
        p, b, d, mode = self.params()
        original, selected = validated_trees(
            self.expression.get(), self.tree_mode.get() == 'Оптимізація за ЛР2')
        graph = task_graph(selected)
        if not graph:
            raise ValueError('Після побудови дерева не залишилося арифметичних операцій.')
        result = simulate(graph, p, b, d, mode)
        seq = simulate(graph, 1, b, d, mode)
        return original, selected, graph, result, seq, p, b, d, mode

    def clear_model(self):
        self._last = None
        self._last_text = ''
        self._model_trees = None
        self.metrics.config(text='')
        self.tree_canvas.delete('all')
        self.canvas.delete('all')
        self.input_info.configure(state='normal')
        self.input_info.delete('1.0', 'end')
        self.input_info.configure(state='disabled')

    def simulate_clicked(self):
        try:
            original, selected, graph, result, seq, p, b, d, mode = self.get_models()
            self._model_trees = (original, selected, p, b, d, mode)
            self.redraw_selected_tree()
            speedup = seq.total / result.total
            efficiency = speedup / p
            self.metrics.config(text=(f'T1 = {seq.total} такт.    Tp = {result.total} такт.    '
                                      f'Прискорення S = {speedup:.3f}    '
                                      f'Ефективність E = {efficiency*100:.2f}%'))
            lines = ['ВХІДНІ ДАНІ (ЛР5):',
                     'Джерело дерева: автоматична побудова за принципами ЛР2 (без зовнішнього імпорту)',
                              f'Вхідний вираз: {self.expression.get()}',
                     f'Дерево для Dataflow ({self.tree_mode.get()}): {expression_from_tree(selected)}',
                     f'Тип системи: Dataflow; процесори: {p}; банки пам’яті: {b}',
                     'Час операцій: ' + ', '.join(f'{op}={d[op]}' for op in ('+', '-', '*', '/', 'READ', 'WRITE')),
                     'Числові значення змінних не потрібні: визначається час операцій.',
                     'Перевірено лексику, синтаксис і явні/приховані нульові знаменники.',
                     '',                     'Нумерація: за ярусами (від листків) і зліва направо', '',
                     'ОПЕРАЦІЇ ТА ЗАЛЕЖНОСТІ:', '']
            for t in graph:
                lines.append(f'R{t.tid:<3} ярус {t.level:<2} знак {t.op}   '
                             f'попередники: {(", ".join("R"+str(x) for x in t.deps) or "початкові дані"):<12} '
                             f'вираз: {t.text}')
            lines.extend(['', 'ПОТАКТОВА ТАБЛИЦЯ:',
                          'Позначення: Rn — читання; En — виконання; Wn — запис; оч.Wn — очікування запису', ''])
            headers = ['Такт'] + [f'Б{j}' for j in range(1, b+1)] + [f'П{j}' for j in range(1, p+1)]
            lines.append(' | '.join(f'{h:^9}' for h in headers))
            lines.append('-' * (13*len(headers)))
            for rec in result.history:
                lines.append(' | '.join(f'{str(v):^9}' for v in
                                        [rec['tick']] + rec['banks'] + rec['pes']))
                for note in rec['notes']:
                    lines.append(' '*8 + '↳ ' + note)
            lines.extend(['', f'Час T1 (1 ПЕ): {seq.total} тактів',
                          f'Час Tp ({p} ПЕ): {result.total} тактів',
                          f'Прискорення: {speedup:.4f}',
                          f'Ефективність: {efficiency:.4f} ({efficiency*100:.2f}%)'])
            self._last_text = '\n'.join(lines)
            self._last = result
            self.output.delete('1.0', 'end')
            self.output.insert('1.0', self._last_text)
            self.draw_chart(result, p, b)
        except (ValueError, RuntimeError) as exc:
            self.show_error(exc)

    def show_error(self, exc):
        self.clear_model()
        self.metrics.config(text='Помилка — перевірка не пройдена')
        self.output.delete('1.0', 'end')
        self.output.insert('1.0', 'ВИЯВЛЕНО ПОМИЛКИ\n\n' + str(exc), 'analysis_error')
        self.output.see('1.0')
        self.tabs.select(1)

    def redraw_selected_tree(self):
        if self._model_trees is None:
            return
        original, selected, p, b, d, mode = self._model_trees
        shown = original if self.tree_view.get() == 'Початкове' else selected
        graph, ids = task_graph(shown, include_node_map=True)
        self.draw_tree(shown, ids, graph, p, b, d, mode)

    def draw_tree(self, root: ExprNode, node_ids: dict[int, int],
                  graph: list[Task], p: int, b: int,
                  d: dict[str, int], mode: str):
        original, selected, _, _, _, _ = self._model_trees
        depth = max((t.level for t in graph), default=0)
        o_count, o_depth, o_width = tree_stats(original)
        s_count, s_depth, s_width = tree_stats(selected)
        info = [
            f'Джерело: вхідний вираз, правила ЛР2 | Режим: {self.tree_mode.get()}',
            f'ПОЧАТКОВИЙ ВИРАЗ: {self.expression.get()}',
            f'ДЕРЕВО ДЛЯ DATAFLOW: {expression_from_tree(selected)}',
            f'До оптимізації: операцій {o_count}, ярусів {o_depth}, макс. ширина {o_width}',
            f'Для Dataflow: операцій {s_count}, ярусів {s_depth}, макс. ширина {s_width}',
            f'Архітектура: Dataflow | ПЕ={p} | банки пам’яті={b}',
            f'Тривалість (такти): += {d["+"]}; −= {d["-"]}; ×= {d["*"]}; ÷= {d["/"]}; R={d["READ"]}; W={d["WRITE"]}',
            f'На схемі: {"початкове дерево" if self.tree_view.get() == "Початкове" else "дерево для Dataflow"}; диспетчеризація: {"критичний шлях" if mode == "critical" else "за номером задачі"}.',
        ]
        self.input_info.configure(state='normal')
        self.input_info.delete('1.0', 'end')
        self.input_info.insert('1.0', '\n'.join(info))
        self.input_info.configure(state='disabled')

        canvas = self.tree_canvas
        canvas.delete('all')
        coords: dict[int, tuple[float, float]] = {}
        leaf_count = [0]
        max_depth = [0]
        x_gap, y_gap = 115, 82

        def layout(node: ExprNode, row: int) -> float:
            max_depth[0] = max(max_depth[0], row)
            if node.left is None and node.right is None:
                x = 75 + leaf_count[0] * x_gap
                leaf_count[0] += 1
            else:
                if node.left is None or node.right is None:
                    raise ValueError('Некоректне дерево: один з операндів відсутній.')
                xl = layout(node.left, row + 1)
                xr = layout(node.right, row + 1)
                x = (xl + xr) / 2
            coords[id(node)] = (x, 70 + row * y_gap)
            return x

        layout(root, 0)

        def edges(node: ExprNode):
            x, y = coords[id(node)]
            for child in (node.left, node.right):
                if child is not None:
                    cx, cy = coords[id(child)]
                    canvas.create_line(x, y + 26, cx, cy - 26, fill='#94a3b8', width=2)
                    edges(child)

        def vertices(node: ExprNode):
            x, y = coords[id(node)]
            operation = id(node) in node_ids
            radius = 28 if operation else 24
            canvas.create_oval(x-radius, y-radius, x+radius, y+radius,
                               fill='#dbeafe' if operation else '#e5f5e9',
                               outline='#377bc5' if operation else '#54a46d', width=2)
            if operation:
                canvas.create_text(x, y - 11, text=f'R{node_ids[id(node)]}',
                                   font=('Arial', 10, 'bold'), fill='#15406b')
                canvas.create_text(x, y + 10, text=node.value,
                                   font=('Arial', 14, 'bold'), fill='#15406b')
            else:
                canvas.create_text(x, y, text=node.value[:14],
                                   font=('Consolas', 11, 'bold'), fill='#1d5130')
            for child in (node.left, node.right):
                if child is not None:
                    vertices(child)

        edges(root)
        vertices(root)
        canvas.configure(scrollregion=(0, 0, max(850, 100 + leaf_count[0] * x_gap),
                                       max(390, 150 + max_depth[0] * y_gap)))
        canvas.xview_moveto(0)
        canvas.yview_moveto(0)




    def validate_clicked(self):
        self.clear_model()
        try:
            original, selected = validated_trees(
                self.expression.get(), self.tree_mode.get() == 'Оптимізація за ЛР2')
            original_count, original_height, _ = tree_stats(original)
            selected_count, selected_height, _ = tree_stats(selected)
            self.output.delete('1.0', 'end')
            self.output.insert('1.0',
                'ПЕРЕВІРКА УСПІШНА\n\n'
                'Лексика та синтаксис: помилок не виявлено.\n'
                'Ділення на нуль: не виявлено явних чи доведених символічних випадків.\n'
                'Імена змінних є символічними: їх значення для моделі часу не потрібні.\n\n'
                f'Початкове дерево: {expression_from_tree(original)}\n'
                f'Дерево для Dataflow: {expression_from_tree(selected)}\n'
                f'Операцій: {original_count} → {selected_count}; ярусів: {original_height} → {selected_height}.')
            self.tabs.select(1)
        except (ValueError, RuntimeError) as exc:
            self.show_error(exc)

    def compare_clicked(self):
        try:
            original, selected, graph, result, seq, p, b, d, mode = self.get_models()
            output = [f'Порівняння за сталого числа банків B={b}',
                      f'Вираз: {self.expression.get()}',
                      f'Форма для Dataflow: {expression_from_tree(selected)}', '',
                      f'{"ПЕ":>4} {"Час":>7} {"Прискорення":>14} {"Ефективність":>15}', '-'*48]
            for cp in sorted({1, 2, 3, p}):
                r = simulate(graph, cp, b, d, mode)
                s = seq.total / r.total
                output.append(f'{cp:>4} {r.total:>7} {s:>14.3f} {100*s/cp:>14.2f}%')
            self.output.delete('1.0', 'end')
            self.output.insert('1.0', '\n'.join(output))
            self.tabs.select(1)
        except (ValueError, RuntimeError) as exc:
            self.show_error(exc)

    def export_clicked(self):
        if not self._last_text:
            return
        filename = filedialog.asksaveasfilename(defaultextension='.txt',
                                                filetypes=[('Текст', '*.txt')], initialfile='lr5_dataflow_results.txt')
        if filename:
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(self._last_text)

    def draw_chart(self, sim: Simulation, p: int, b: int):
        c = self.canvas
        c.delete('all')
        unit = 47
        left, top, height = 75, 76, 52
        labels = [f'Б{i}' for i in range(1, b+1)] + [f'П{i}' for i in range(1, p+1)]
        width = left + unit*sim.total + 35
        plot_height = top + height*len(labels) + 85
        c.create_text(left, 23, anchor='nw', text='Dataflow · просторова-часова діаграма', font=('Arial', 15, 'bold'))
        legends = [('R — читання', '#beddf7'), ('E — виконання', '#bce7bd'), ('W — запис', '#ffc88d')]
        for j, (label, color) in enumerate(legends):
            x = left + j*185
            c.create_rectangle(x, 53, x+15, 66, fill=color, outline='#a0a0a0')
            c.create_text(x+22, 59, text=label, anchor='w', font=('Arial', 10))
        for row, label in enumerate(labels):
            y = top + height*row
            c.create_text(left-10, y+height/2, text=label, anchor='e', font=('Arial', 11, 'bold'))
            for j, h in enumerate(sim.history):
                val = (h['banks'][row] if row < b else h['pes'][row-b])
                phase = val[0] if val else ''
                color = self.COLORS.get(phase, '#f8fafc')
                if val.startswith('оч'):
                    color = '#e5e7eb'
                x = left + unit*j
                c.create_rectangle(x, y, x+unit, y+height-6, fill=color, outline='#ddd')
                if val != '·':
                    c.create_text(x+unit/2, y+(height-6)/2, text=val,
                                  font=('Consolas', 10, 'bold'))
        for j in range(sim.total+1):
            x = left + unit*j
            c.create_text(x, top+height*len(labels)+10, text=str(j), anchor='n', font=('Arial', 9))
        c.create_text(left+unit*sim.total/2, top+height*len(labels)+37,
                      text='Час (такти)', font=('Arial', 11))
        c.configure(scrollregion=(0, 0, max(width, 800), plot_height))


def main():
    root = tk.Tk()
    DataflowApp(root)
    root.mainloop()


if __name__ == '__main__':
    main()




