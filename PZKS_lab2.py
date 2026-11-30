import tkinter as tk
from tkinter import scrolledtext, ttk

STATE_OPERAND = 0
STATE_OPERATOR = 1


def analyze_expression(expr):
    errors = []
    tokens = []
    i = 0
    n = len(expr)

    # ЛЕКСИЧНИЙ АНАЛІЗ
    while i < n:
        ch = expr[i]
        if ch.isspace():
            i += 1
            continue

        if i + 1 < n and expr[i:i + 2] in ("**", "//", "++", "--", "==", "!=", "<=", ">="):
            tokens.append(('OP', expr[i:i + 2], i))
            i += 2
            continue

        if ch in "+-*/%^&|!<>=":
            tokens.append(('OP', ch, i))
            i += 1
            continue

        if ch in "()[]{}":
            tokens.append(('BRACKET', ch, i))
            i += 1
            continue

        if ch == ',':
            tokens.append(('COMMA', ch, i))
            i += 1
            continue

        if ch in ('"', "'"):
            quote = ch
            start_pos = i
            i += 1
            while i < n and expr[i] != quote:
                i += 1
            if i < n: i += 1
            errors.append((start_pos, f"Рядкові константи не підтримуються на позиції {start_pos}"))
            tokens.append(('ID', 'str', start_pos))
            continue

        if ch == '0' and i + 1 < n and expr[i + 1] in 'xXbB':
            start_pos = i
            prefix = expr[i:i + 2]
            i += 2
            val = prefix
            while i < n and (expr[i].isalnum() or expr[i] == '_'):
                val += expr[i]
                i += 1
            is_hex = prefix.lower() == '0x'
            digits = val[2:]

            if is_hex:
                valid = all(c in '0123456789abcdefABCDEF' for c in digits)
            else:
                valid = all(c in '01' for c in digits)

            if not digits or not valid:
                kind = "шістнадцяткової" if is_hex else "двійкової"
                errors.append((start_pos, f"Некоректний формат {kind} константи '{val}' на позиції {start_pos}"))
            tokens.append(('NUM', val, start_pos))
            continue

        if ch.isdigit() or (ch == '.' and i + 1 < n and expr[i + 1].isdigit()):
            start_pos = i
            val = ""
            while i < n and (expr[i].isalnum() or expr[i] == '.' or expr[i] == '_'):
                val += expr[i]
                i += 1

            has_letters = any(c.isalpha() or c == '_' for c in val)

            if has_letters:
                if val.endswith(('b', 'B')) and all(c in '01' for c in val[:-1]):
                    tokens.append(('NUM', val, start_pos))
                elif val.endswith(('h', 'H')) and all(c in '0123456789abcdefABCDEF' for c in val[:-1]):
                    tokens.append(('NUM', val, start_pos))
                else:
                    num_part = ""
                    idx = 0
                    while idx < len(val) and (val[idx].isdigit() or val[idx] == '.'):
                        num_part += val[idx]
                        idx += 1

                    if num_part.count('.') > 1:
                        errors.append((start_pos, f"Зайва десяткова крапка в дробовому числі '{num_part}'"))
                    if num_part:
                        tokens.append(('NUM', num_part, start_pos))

                    id_part = val[idx:]
                    if id_part:
                        tokens.append(('ID', id_part, start_pos + idx))
            else:
                if val.count('.') > 1:
                    errors.append((start_pos, f"Зайва десяткова крапка в дробовому числі на позиції {start_pos}"))
                tokens.append(('NUM', val, start_pos))
            continue

        if ch.isalpha() or ch == '_':
            start_pos = i
            val = ""
            while i < n and (expr[i].isalnum() or expr[i] == '_'):
                val += expr[i]
                i += 1
            tokens.append(('ID', val, start_pos))
            continue

        errors.append((i, f"Невідомий символ або некоректний оператор '{ch}' на позиції {i}"))
        i += 1

    # СИНТАКСИЧНИЙ АНАЛІЗ
    state = STATE_OPERAND
    stack = []
    processed_tokens = []
    prev_tok = None

    for idx, tok in enumerate(tokens):
        t_type, t_val, t_pos = tok
        next_tok = tokens[idx + 1] if idx + 1 < len(tokens) else None

        if state == STATE_OPERAND:
            if t_type in ('NUM', 'ID'):
                state = STATE_OPERATOR
            elif t_type == 'OP':
                if t_val in ('+', '-', '++', '--'):
                    if t_val in ('++', '--'):
                        if not next_tok or next_tok[0] != 'ID':
                            errors.append((t_pos,
                                           f"Префіксний оператор '{t_val}' повинен стояти безпосередньо перед змінною на позиції {t_pos}"))
                else:
                    if prev_tok and prev_tok[0] == 'OP':
                        errors.append(
                            (t_pos, f"Неочікуваний оператор '{t_val}' після '{prev_tok[1]}' на позиції {t_pos}"))
                    else:
                        errors.append(
                            (t_pos, f"Некоректний початок виразу: неочікуваний оператор '{t_val}' на позиції {t_pos}"))
            elif t_type == 'BRACKET' and t_val in '([{':
                is_func = bool(prev_tok and prev_tok[0] in ('ID', 'NUM'))
                stack.append((t_val, t_pos, is_func))
            elif t_type == 'BRACKET' and t_val in ')]}':
                if prev_tok and prev_tok[0] == 'OP':
                    errors.append(
                        (t_pos, f"Неочікуваний токен '{t_val}' після оператора '{prev_tok[1]}' на позиції {t_pos}"))
                if not stack:
                    errors.append((t_pos, f"Закриваюча дужка '{t_val}' не має парної відкриваючої на позиції {t_pos}"))
                else:
                    open_ch, open_pos, is_func = stack.pop()
                    if (open_ch == '(' and t_val != ')') or (open_ch == '[' and t_val != ']'):
                        errors.append((t_pos,
                                       f"Невідповідність дужок: відкрита '{open_ch}', закрита '{t_val}' на позиції {t_pos}"))

                    if prev_tok and prev_tok[1] in '([{':
                        if not is_func:
                            errors.append((t_pos, f"Порожні дужки () не допускаються на позиції {t_pos}"))
                        else:
                            # Додаємо порожній аргумент для функцій без параметрів типу func()
                            processed_tokens.append(('ID', '', t_pos))

                    elif prev_tok and prev_tok[0] == 'COMMA':
                        errors.append((t_pos, f"Пропущено аргумент функції, знайдено '{t_val}' на позиції {t_pos}"))
                state = STATE_OPERATOR
            elif t_type == 'COMMA':
                errors.append((t_pos, f"Неочікуваний токен ',' на позиції {t_pos}"))

            processed_tokens.append(tok)

        elif state == STATE_OPERATOR:
            if t_type == 'OP':
                if t_val in ('++', '--'):
                    if prev_tok and prev_tok[0] != 'ID':
                        errors.append((t_pos,
                                       f"Постфіксний оператор '{t_val}' повинен стояти безпосередньо після змінної на позиції {t_pos}"))
                else:
                    state = STATE_OPERAND
                processed_tokens.append(tok)
            elif t_type == 'BRACKET' and t_val in ')]}':
                if not stack:
                    errors.append((t_pos, f"Закриваюча дужка '{t_val}' не має парної відкриваючої на позиції {t_pos}"))
                else:
                    open_ch, open_pos, is_func = stack.pop()
                    if (open_ch == '(' and t_val != ')') or (open_ch == '[' and t_val != ']'):
                        errors.append((t_pos,
                                       f"Невідповідність дужок: відкрита '{open_ch}', закрита '{t_val}' на позиції {t_pos}"))
                processed_tokens.append(tok)
            elif t_type == 'COMMA':
                in_func = any(is_fn for _, _, is_fn in stack)
                if not in_func:
                    errors.append((t_pos, f"Кома поза списком аргументів функції на позиції {t_pos}"))
                state = STATE_OPERAND
                processed_tokens.append(tok)
            elif t_type in ('NUM', 'ID') or (t_type == 'BRACKET' and t_val in '([{'):
                is_func = False

                # ВИПРАВЛЕННЯ: Якщо перед дужкою стоїть назва масиву чи функції, застосовуємо високопріоритетний оператор
                if t_type == 'BRACKET' and t_val in '([{' and prev_tok and prev_tok[0] == 'ID':
                    is_func = True

                if is_func:
                    op_sym = '()' if t_val == '(' else ('[]' if t_val == '[' else '{}')
                    processed_tokens.append(('OP', op_sym, t_pos))
                else:
                    processed_tokens.append(('OP', '*', t_pos))  # Неявне множення типу 2(x)

                processed_tokens.append(tok)

                if t_type == 'BRACKET' and t_val in '([{':
                    stack.append((t_val, t_pos, is_func))
                    state = STATE_OPERAND
                else:
                    state = STATE_OPERATOR

        prev_tok = tok

    if state == STATE_OPERAND and tokens:
        last_name = prev_tok[1] if prev_tok else "початку"
        errors.append((n, f"Неочікуваний кінець виразу після '{last_name}'"))

    while stack:
        open_ch, open_pos, _ = stack.pop()
        errors.append((open_pos, f"Відкриваюча дужка '{open_ch}' не має парної закриваючої на позиції {open_pos}"))

    return sorted(errors, key=lambda x: x[0]), processed_tokens


class ASTNode:
    def __init__(self, value, left=None, right=None):
        self.value = value
        self.left = left
        self.right = right

    def __str__(self):
        # ВИПРАВЛЕННЯ: Красивий вивід функцій та масивів у текстовий звіт
        if self.value == '()':
            return f"{self.left}({self.right})"
        if self.value == '[]':
            return f"{self.left}[{self.right}]"
        if self.value == '{}':
            return f"{self.left}{{{self.right}}}"

        if self.left and self.right:
            return f"({self.left} {self.value} {self.right})"
        elif self.left:
            return f"{self.value}{self.left}"
        return str(self.value)


def get_precedence(op):
    if op in ('+', '-'): return 1
    if op in ('*', '/', '%', '//'): return 2
    if op in ('^', '**'): return 3
    if op in ('++', '--'): return 4
    if op in ('()', '[]', '{}'): return 5  # НАЙВИЩИЙ пріоритет для прив'язки функцій
    return 0


def is_number(s):
    try:
        float(s)
        return True
    except (ValueError, TypeError):
        return False


def is_fully_numeric(node):
    if not node:
        return True
    if node.value in ('+', '-', '*', '/', '++', '--', '**', '//', '%', '^', '()', '[]', '{}'):
        return is_fully_numeric(node.left) and is_fully_numeric(node.right)
    return is_number(node.value)


def eval_ast(node):
    if not node: return None
    if is_number(node.value): return float(node.value)

    left = eval_ast(node.left)
    right = eval_ast(node.right)

    if left is None: left = 0
    if right is None: right = 0

    if node.value == '+': return left + right
    if node.value == '-': return left - right
    if node.value == '*': return left * right
    if node.value == '/':
        if right == 0: raise ValueError("Ділення на 0")
        return left / right
    if node.value == '++': return left + 1
    if node.value == '--': return left - 1
    return 0


def build_ast(tokens):
    output = []
    ops = []

    def process_op():
        op_node = ASTNode(ops.pop()[1])
        if op_node.value in ('++', '--'):
            if len(output) > 0:
                op_node.left = output.pop()
        else:
            if len(output) > 0:
                op_node.right = output.pop()
            if len(output) > 0:
                op_node.left = output.pop()
            elif op_node.value in ('-', '+'):
                op_node.left = ASTNode('0')
        output.append(op_node)

    for t_type, t_val, t_pos in tokens:
        if t_type in ('NUM', 'ID'):
            output.append(ASTNode(t_val))
        elif t_type == 'OP':
            while (ops and ops[-1][0] == 'OP' and
                   get_precedence(ops[-1][1]) >= get_precedence(t_val)):
                process_op()
            ops.append((t_type, t_val))
        elif t_type == 'BRACKET' and t_val in '([{':
            ops.append((t_type, t_val))
        elif t_type == 'BRACKET' and t_val in ')]}':
            while ops and ops[-1][1] not in '([{':
                process_op()
            if ops:
                ops.pop()

    while ops:
        process_op()

    return output[0] if output else None


def expand_brackets(node, current_sign=1):
    if not node:
        return []
    if node.value == '+':
        return expand_brackets(node.left, current_sign) + expand_brackets(node.right, current_sign)
    elif node.value == '-':
        if node.left and getattr(node.left, 'value', None) == '0':
            return expand_brackets(node.right, -current_sign)
        return expand_brackets(node.left, current_sign) + expand_brackets(node.right, -current_sign)
    else:
        return [(optimize_ast(node), current_sign)]


def balance_chain_binary(items, base_op, inv_op):
    if not items: return None
    if len(items) == 1: return items[0]
    if len(items) == 2: return ASTNode(base_op, items[0], items[1])
    mid = len(items) // 2
    left_node = balance_chain_binary(items[:mid], base_op, inv_op)
    right_node = build_balanced_symmetric(items[mid:], inv_op)
    return ASTNode(base_op, left_node, right_node)


def build_balanced_symmetric(items, op):
    if len(items) == 1: return items[0]
    if len(items) == 2: return ASTNode(op, items[0], items[1])
    mid = len(items) // 2
    return ASTNode(op, build_balanced_symmetric(items[:mid], op),
                   build_balanced_symmetric(items[mid:], op))


def flatten_op(node, op):
    nodes = []
    if node.left and node.left.value == op:
        nodes.extend(flatten_op(node.left, op))
    else:
        nodes.append(node.left)
    if node.right and node.right.value == op:
        nodes.extend(flatten_op(node.right, op))
    else:
        nodes.append(node.right)
    return nodes


def are_ast_equal(n1, n2):
    if n1 is None and n2 is None: return True
    if n1 is None or n2 is None: return False
    return n1.value == n2.value and are_ast_equal(n1.left, n2.left) and are_ast_equal(n1.right, n2.right)


def simplify_ast(node):
    if not node or not hasattr(node, 'value'):
        return node

    node.left = simplify_ast(node.left)
    node.right = simplify_ast(node.right)

    left_val = getattr(node.left, 'value', None)
    right_val = getattr(node.right, 'value', None)

    if node.value == '-' and node.left and node.right:
        if are_ast_equal(node.left, node.right):
            return ASTNode('0')

    if node.left and node.right and is_number(left_val) and is_number(right_val):
        try:
            val = eval(f"{left_val} {node.value} {right_val}")
            val = int(val) if val == int(val) else round(val, 6)
            return ASTNode(str(val))
        except ZeroDivisionError:
            pass

    if node.value == '+':
        if left_val in ('0', '0.0'): return node.right
        if right_val in ('0', '0.0'): return node.left
    elif node.value == '-':
        if right_val in ('0', '0.0'): return node.left
        if left_val in ('0', '0.0') and right_val == '-':
            if getattr(node.right.left, 'value', None) in ('0', '0.0'):
                return node.right.right
    elif node.value == '*':
        if left_val in ('0', '0.0') or right_val in ('0', '0.0'):
            return ASTNode('0')
        if left_val in ('1', '1.0'): return node.right
        if right_val in ('1', '1.0'): return node.left
    elif node.value == '/':
        if left_val in ('0', '0.0'): return ASTNode('0')
        if right_val in ('1', '1.0'): return node.left

    if node.value in ('+', '-') and right_val and is_number(right_val):
        c2 = float(right_val)
        if node.left and node.left.value in ('+', '-') and getattr(node.left.right, 'value', None) and is_number(
                node.left.right.value):
            c1 = float(node.left.right.value)
            val1 = c1 if node.left.value == '+' else -c1
            val2 = c2 if node.value == '+' else -c2
            new_c = val1 + val2
            new_c = int(new_c) if new_c == int(new_c) else round(new_c, 4)
            if new_c == 0:
                return node.left.left
            elif new_c > 0:
                return ASTNode('+', node.left.left, ASTNode(str(new_c)))
            else:
                return ASTNode('-', node.left.left, ASTNode(str(abs(new_c))))

    return node


def optimize_ast(node):
    if not node or not isinstance(node, ASTNode):
        return node

    if node.value == '/' and node.left and node.left.value == '/':
        chain = flatten_op(node, '/')
        chain = [optimize_ast(n) for n in chain]
        return balance_chain_binary(chain, '/', '*')

    if node.value in ('+', '-'):
        terms = expand_brackets(node, 1)
        if len(terms) > 2:
            if all(s == 1 for _, s in terms):
                return build_balanced_symmetric([t for t, _ in terms], '+')
            if terms[0][1] == 1 and all(s == -1 for _, s in terms[1:]):
                items = [terms[0][0]] + [t for t, _ in terms[1:]]
                return balance_chain_binary(items, '-', '+')

            res = terms[0][0]
            for t, sign in terms[1:]:
                res = ASTNode('+' if sign == 1 else '-', res, t)
            return res

    if node.value == '*':
        chain = flatten_op(node, '*')
        if len(chain) > 2:
            chain = [optimize_ast(n) for n in chain]
            return build_balanced_symmetric(chain, '*')

    node.left = optimize_ast(node.left)
    node.right = optimize_ast(node.right)
    return node


def find_zero_divisions(node, errors=None):
    if errors is None:
        errors = []
    if not node:
        return errors

    find_zero_divisions(node.left, errors)
    if node.value == '/' and getattr(node.right, 'value', None) in ('0', '0.0'):
        errors.append(f"Ділення на 0 у термі '{node}'")
    find_zero_divisions(node.right, errors)

    return errors


def get_levels(node):
    levels = {}

    def traverse(n):
        if not n or not n.left and not n.right:
            return 0
        left_h = traverse(n.left)
        right_h = traverse(n.right)
        h = max(left_h, right_h) + 1
        levels.setdefault(h, []).append(str(n))
        return h

    total_height = traverse(node)
    return levels, total_height


def draw_ast(canvas, node, x, y, dx, dy, scale=1.0):
    if not node:
        return

    line_width = max(1, int(2 * scale))

    if node.left:
        canvas.create_line(x, y, x - dx, y + dy, fill="#888888", width=line_width)
        draw_ast(canvas, node.left, x - dx, y + dy, dx * 0.55, dy, scale)
    if node.right:
        canvas.create_line(x, y, x + dx, y + dy, fill="#888888", width=line_width)
        draw_ast(canvas, node.right, x + dx, y + dy, dx * 0.55, dy, scale)

    radius = 16 * scale
    canvas.create_oval(x - radius, y - radius, x + radius, y + radius,
                       fill="#2d2d2d", outline="#4a90e2", width=line_width)

    font_size = max(6, int(12 * scale))
    canvas.create_text(x, y, text=str(node.value), fill="white", font=("Consolas", font_size, "bold"))


class AnalyzerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("ПЗКС ЛР-2 - Паралельне дерево розбору")
        self.root.geometry("1000x700")
        self.current_ast = None

        frame_top = tk.Frame(root)
        frame_top.pack(pady=10, fill=tk.X, padx=10)

        tk.Label(frame_top, text="Вираз:").pack(side=tk.LEFT)
        self.test_selector = ttk.Combobox(frame_top, width=90)
        self.test_selector['values'] = [
            "M1: a+b+c+d+e+f+g+h",
            "M2: a-b-c-d-e-f-g-h",
            "M3: a/b/c/d/e/f/g/h",
            "M4: a*(b-4)-2*b*c-c*d-a*c*d/e/f/g-g-h-i-j",
            "P1: a+(b+c+d+(e+f)+g)+h",
            "P2: a-((b-c-d)-(e-f)-g)-h",
            "E1: 5040/8/7/6/5/4/3/2",
            "E2: 10-9-8-7-6-5-4-3-2-1",
            "E3: 64-(32-16)-8-(4-2-1)",
            "S1: -(-i)/1.0+0-0*k*h+2-4.8/2+1*e/2",
            "S2: a*2/0+b/(b+b*0-1*b)-1/(c*2*4.76*(1-2+1))"
        ]
        self.test_selector.current(0)
        self.test_selector.pack(side=tk.LEFT, padx=10)
        self.test_selector.bind("<<ComboboxSelected>>", self.on_test_select)

        self.expr_entry = tk.Entry(root, font=("Consolas", 14))
        self.expr_entry.pack(fill=tk.X, padx=10, pady=5)

        btn_frame = tk.Frame(root)
        btn_frame.pack(pady=5)

        tk.Button(btn_frame, text="Побудувати яруси", command=self.check_expression, bg="lightblue",
                  font=("Arial", 11, "bold")).pack(side=tk.LEFT, padx=10)
        tk.Button(btn_frame, text="Візуалізувати дерево", command=self.show_tree_gui, bg="lightgreen",
                  font=("Arial", 11, "bold")).pack(side=tk.LEFT, padx=10)

        self.result_text = scrolledtext.ScrolledText(root, font=("Consolas", 12), bg="#1e1e1e", fg="#d4d4d4")
        self.result_text.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        self.on_test_select(None)

    def on_test_select(self, event):
        val = self.test_selector.get()
        expr = val.split(": ", 1)[1] if ": " in val else val
        self.expr_entry.delete(0, tk.END)
        self.expr_entry.insert(0, expr)
        self.check_expression()

    def check_expression(self):
        expr = self.expr_entry.get()
        self.result_text.delete(1.0, tk.END)
        self.current_ast = None

        errors, processed_tokens = analyze_expression(expr)
        if errors:
            self.result_text.insert(tk.END, "Виявлено помилки. Виправте вираз.\n")
            for _, msg in errors:
                self.result_text.insert(tk.END, f" - {msg}\n")
            return

        ast_root = build_ast(processed_tokens)
        is_numeric = is_fully_numeric(ast_root)
        numeric_result = None

        if is_numeric:
            try:
                val = eval_ast(ast_root)
                if val is not None:
                    numeric_result = int(val) if val == int(val) else round(val, 6)
            except ValueError:
                pass
        else:
            ast_root = simplify_ast(ast_root)

        zero_div_errors = find_zero_divisions(ast_root)
        if zero_div_errors:
            self.result_text.insert(tk.END, "ПОМИЛКА ОБЧИСЛЕНЬ:\n")
            for err in zero_div_errors:
                self.result_text.insert(tk.END, f" - {err}\n")
            return

        self.current_ast = optimize_ast(ast_root)
        levels, height = get_levels(self.current_ast)

        report = f"-> Дерево паралельної форми: {self.current_ast}\n"
        report += f"-> Висота дерева паралельної форми: {height}\n\n"

        for i, level in enumerate(sorted(levels.keys())):
            width = len(levels[level])
            expressions = ", ".join(levels[level])
            report += f"Ярус {i + 1} (ширина = {width}): {expressions}\n"

        if is_numeric and numeric_result is not None:
            report += f"\n-> Числовий результат обчислення: {numeric_result}\n"

        self.result_text.insert(tk.END, report)

    def show_tree_gui(self):
        if not self.current_ast:
            return

        tree_win = tk.Toplevel(self.root)
        tree_win.title("Графічне представлення AST")
        tree_win.geometry("1000x700")

        canvas_frame = tk.Frame(tree_win)
        canvas_frame.pack(fill=tk.BOTH, expand=True)

        h_scroll = tk.Scrollbar(canvas_frame, orient=tk.HORIZONTAL)
        h_scroll.pack(side=tk.BOTTOM, fill=tk.X)
        v_scroll = tk.Scrollbar(canvas_frame, orient=tk.VERTICAL)
        v_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        canvas = tk.Canvas(canvas_frame, bg="#1e1e1e", xscrollcommand=h_scroll.set, yscrollcommand=v_scroll.set)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        h_scroll.config(command=canvas.xview)
        v_scroll.config(command=canvas.yview)

        self.zoom_level = 1.0

        def redraw():
            canvas.delete("all")
            draw_ast(canvas, self.current_ast, 0, 40 * self.zoom_level, 500 * self.zoom_level, 80 * self.zoom_level,
                     self.zoom_level)
            bbox = canvas.bbox("all")
            if bbox:
                canvas.config(scrollregion=(bbox[0] - 100, bbox[1] - 100, bbox[2] + 100, bbox[3] + 100))

        def on_mousewheel(event):
            if event.delta > 0:
                self.zoom_level *= 1.1
            else:
                self.zoom_level /= 1.1
            redraw()

        def on_zoom_in(event):
            self.zoom_level *= 1.1
            redraw()

        def on_zoom_out(event):
            self.zoom_level /= 1.1
            redraw()

        tree_win.bind("<MouseWheel>", on_mousewheel)
        tree_win.bind("<Button-4>", on_zoom_in)
        tree_win.bind("<Button-5>", on_zoom_out)

        def move_start(event):
            canvas.scan_mark(event.x, event.y)

        def move_drag(event):
            canvas.scan_dragto(event.x, event.y, gain=1)

        canvas.bind("<ButtonPress-1>", move_start)
        canvas.bind("<B1-Motion>", move_drag)

        redraw()


if __name__ == "__main__":
    root = tk.Tk()
    app = AnalyzerApp(root)
    root.mainloop()