import tkinter as tk
from tkinter import scrolledtext, ttk
import copy
from collections import deque

STATE_OPERAND = 0
STATE_OPERATOR = 1

def analyze_expression(expr):
    errors = []
    tokens = []
    i = 0
    n = len(expr)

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
            valid = all(c in '0123456789abcdefABCDEF' for c in digits) if is_hex else all(c in '01' for c in digits)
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
                if t_type == 'BRACKET' and t_val in '([{' and prev_tok and prev_tok[0] == 'ID':
                    is_func = True
                if is_func:
                    op_sym = '()' if t_val == '(' else ('[]' if t_val == '[' else '{}')
                    processed_tokens.append(('OP', op_sym, t_pos))
                else:
                    processed_tokens.append(('OP', '*', t_pos))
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
        if self.value in ('()', '[]', '{}'): return f"{self.left}({self.right})"
        if self.left and self.right:
            return f"({self.left}{self.value}{self.right})"
        elif self.left:
            return f"{self.value}{self.left}"
        return str(self.value)


def get_precedence(op):
    if op in ('+', '-'): return 1
    if op in ('*', '/', '%', '//'): return 2
    if op in ('^', '**'): return 3
    if op in ('++', '--'): return 4
    if op in ('()', '[]', '{}'): return 5
    return 0


def is_number(s):
    try:
        float(s)
        return True
    except (ValueError, TypeError):
        return False


def is_fully_numeric(node):
    if not node: return True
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
    if node.value == '++': return left + right
    if node.value == '--': return left - 1
    return 0


def build_ast(tokens):
    output, ops = [], []

    def process_op():
        op_node = ASTNode(ops.pop()[1])
        if op_node.value in ('++', '--'):
            if len(output) > 0: op_node.left = output.pop()
        else:
            if len(output) > 0: op_node.right = output.pop()
            if len(output) > 0:
                op_node.left = output.pop()
            elif op_node.value in ('-', '+'):
                op_node.left = ASTNode('0')
        output.append(op_node)

    for t_type, t_val, t_pos in tokens:
        if t_type in ('NUM', 'ID'):
            output.append(ASTNode(t_val))
        elif t_type == 'OP':
            while ops and ops[-1][0] == 'OP' and get_precedence(ops[-1][1]) >= get_precedence(t_val):
                process_op()
            ops.append((t_type, t_val))
        elif t_type == 'BRACKET' and t_val in '([{':
            ops.append((t_type, t_val))
        elif t_type == 'BRACKET' and t_val in ')]}':
            while ops and ops[-1][1] not in '([{': process_op()
            if ops: ops.pop()
    while ops: process_op()
    return output[0] if output else None


def are_ast_equal(n1, n2):
    if n1 is None and n2 is None: return True
    if n1 is None or n2 is None: return False
    return n1.value == n2.value and are_ast_equal(n1.left, n2.left) and are_ast_equal(n1.right, n2.right)


def simplify_ast(node):
    if not node or not hasattr(node, 'value'): return node
    node.left = simplify_ast(node.left)
    node.right = simplify_ast(node.right)
    left_val = getattr(node.left, 'value', None)
    right_val = getattr(node.right, 'value', None)
    if node.value == '-' and node.left and node.right:
        if are_ast_equal(node.left, node.right): return ASTNode('0')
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
            if getattr(node.right.left, 'value', None) in ('0', '0.0'): return node.right.right
    elif node.value == '*':
        if left_val in ('0', '0.0') or right_val in ('0', '0.0'): return ASTNode('0')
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


def find_zero_divisions(node, errors=None):

    if errors is None:
        errors = []
    if node is None:
        return errors
    if node.value == '/' and node.right is not None:
        denominator = simplify_ast(copy.deepcopy(node.right))
        if (denominator is not None and denominator.left is None
                and denominator.right is None and denominator.value in ('0', '0.0')):
            errors.append(f"Ділення на 0 у термі '{node}'")
    find_zero_divisions(node.left, errors)
    find_zero_divisions(node.right, errors)
    return errors


def expand_brackets(node, current_sign=1):
    if not node: return []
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
    return ASTNode(op, build_balanced_symmetric(items[:mid], op), build_balanced_symmetric(items[mid:], op))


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


def optimize_ast(node):
    if not isinstance(node, ASTNode):
        return node

    if node.value == '/' and node.left and node.left.value == '/':
        denominators = []
        current = node
        while current and current.value == '/' and current.left and current.left.value == '/':
            denominators.append(current.right)
            current = current.left
        denominators.append(current.right)
        numerator = optimize_ast(current.left)
        denoms = [optimize_ast(n) for n in reversed(denominators)]
        return ASTNode('/', numerator, build_balanced_symmetric(denoms, '*'))

    if node.value in ('+', '-'):
        terms = expand_brackets(node, 1)
        if len(terms) > 2:
            if all(sign == 1 for _, sign in terms):
                return build_balanced_symmetric([n for n, _ in terms], '+')
            if terms[0][1] == 1 and all(sign == -1 for _, sign in terms[1:]):
                return ASTNode('-', terms[0][0], build_balanced_symmetric(
                    [n for n, _ in terms[1:]], '+'))
            first_node, first_sign = terms[0]
            res = first_node if first_sign > 0 else ASTNode('-', ASTNode('0'), first_node)
            for t, sign in terms[1:]:
                res = ASTNode('+' if sign == 1 else '-', res, t)
            return res

    if node.value == '*':
        chain = flatten_op(node, '*')
        if len(chain) > 2:
            return build_balanced_symmetric([optimize_ast(n) for n in chain], '*')
    node.left = optimize_ast(node.left)
    node.right = optimize_ast(node.right)
    return node


def get_levels(node):
    levels = {}

    def traverse(n):
        if not n or not n.left and not n.right: return 0
        left_h = traverse(n.left)
        right_h = traverse(n.right)
        h = max(left_h, right_h) + 1
        levels.setdefault(h, []).append(str(n))
        return h

    total_height = traverse(node)
    return levels, total_height

def tree_to_string(node):
    if not node: return ""
    if not node.left and not node.right: return str(node.value)
    return f"({tree_to_string(node.left)}{node.value}{tree_to_string(node.right)})"


def count_operations(node):
    if not node or not getattr(node, 'left', None) and not getattr(node, 'right', None): return 0
    return 1 + count_operations(node.left) + count_operations(node.right)


def get_add_terms(node, sign=1):
    if not node: return []
    if node.value == '+':
        return get_add_terms(node.left, sign) + get_add_terms(node.right, sign)
    elif node.value == '-':
        if getattr(node.left, 'value', None) == '0':
            return get_add_terms(node.right, -sign)
        return get_add_terms(node.left, sign) + get_add_terms(node.right, -sign)
    else:
        return [(sign, node)]


def get_mul_factors(node, is_div=False):
    if not node: return []
    if node.value == '*':
        return get_mul_factors(node.left, is_div) + get_mul_factors(node.right, is_div)
    elif node.value == '/':
        return get_mul_factors(node.left, is_div) + get_mul_factors(node.right, not is_div)
    else:
        return [(is_div, node)]


def build_chain(items, op):
    if not items: return None
    if len(items) == 1: return copy.deepcopy(items[0])
    curr = copy.deepcopy(items[0])
    for n in items[1:]:
        curr = ASTNode(op, curr, copy.deepcopy(n))
    return curr


def build_mul_tree(factors):
    if not factors: return ASTNode('1')
    nums = [f for is_div, f in factors if not is_div]
    dens = [f for is_div, f in factors if is_div]
    num_tree = build_chain(nums, '*') if nums else ASTNode('1')
    if not dens: return num_tree
    den_tree = build_chain(dens, '*')
    return ASTNode('/', num_tree, den_tree)


def build_add_tree(terms):
    if not terms: return ASTNode('0')
    curr = None
    for s, n in terms:
        node_copy = copy.deepcopy(n)
        if curr is None:
            if s == 1:
                curr = node_copy
            else:
                curr = ASTNode('-', ASTNode('0'), node_copy)
        else:
            op = '+' if s == 1 else '-'
            curr = ASTNode(op, curr, node_copy)
    return curr


def get_deep_factorizations(terms):

    if len(terms) <= 1:
        return []

    term_factors = [(s, node, get_mul_factors(node)) for s, node in terms]
    all_factors = {}
    for idx, (_, _, facts) in enumerate(term_factors):
        for is_den, fac in facts:
            key = (is_den, tree_to_string(fac))
            if key[1] not in ('1', '1.0', '0', '0.0'):
                all_factors.setdefault(key, set()).add(idx)

    candidates = sorted(all_factors.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    variants, seen = [], set()
    for (is_den, key_repr), idx_set in candidates:
        if len(idx_set) < 2:
            continue
        matching = sorted(idx_set)
        factor_node = next(copy.deepcopy(fac) for flag, fac in term_factors[matching[0]][2]
                           if flag == is_den and tree_to_string(fac) == key_repr)
        sign0 = term_factors[matching[0]][0]
        inside = []
        for idx in matching:
            sign, _, facts = term_factors[idx]
            rest, taken = [], False
            for flag, fac in facts:
                if not taken and flag == is_den and tree_to_string(fac) == key_repr:
                    taken = True
                else:
                    rest.append((flag, fac))
            inside.append((sign * sign0, build_mul_tree(rest)))
        inner = build_add_tree(inside)
        grouped = ASTNode('/', inner, factor_node) if is_den else ASTNode('*', factor_node, inner)
        rest = [(s, n) for i, (s, n, _) in enumerate(term_factors) if i not in idx_set]
        rest.append((sign0, grouped))
        combined = build_add_tree(rest)
        signature = tree_to_string(combined)
        if signature not in seen:
            seen.add(signature)
            variants.append(combined)
    return variants


def apply_associative_step(node):
    if not node: return []
    variants = []

    if node.left:
        for l_var in apply_associative_step(node.left):
            new_node = copy.deepcopy(node)
            new_node.left = l_var
            variants.append(new_node)
    if node.right:
        for r_var in apply_associative_step(node.right):
            new_node = copy.deepcopy(node)
            new_node.right = r_var
            variants.append(new_node)

    if node.value in ('+', '-'):
        terms = get_add_terms(node, 1)
        if len(terms) > 1:
            deep_vars = get_deep_factorizations(terms)
            variants.extend(deep_vars)

    return variants



def canonical_signature(node):

    if node is None:
        return ('NONE',)
    if node.value in ('+', '-') and node.left is not None and node.right is not None:
        terms = get_add_terms(node)
        return ('SUM', tuple(sorted(
            (sign, canonical_signature(term)) for sign, term in terms
        )))
    if node.value == '*' and node.left is not None and node.right is not None:
        factors = flatten_op(node, '*')
        return ('PRODUCT', tuple(sorted(canonical_signature(f) for f in factors)))
    if node.left is not None or node.right is not None:
        return (node.value, canonical_signature(node.left), canonical_signature(node.right))
    return ('ATOM', str(node.value))


def tidy_ast(node):

    if node is None:
        return None
    node.left = tidy_ast(node.left)
    node.right = tidy_ast(node.right)

    def zero(n):
        return n is not None and n.left is None and n.right is None and n.value in ('0', '0.0')

    def one(n):
        return n is not None and n.left is None and n.right is None and n.value in ('1', '1.0')

    if node.value == '+':
        if zero(node.left):
            return node.right
        if zero(node.right):
            return node.left
    elif node.value == '-':
        if zero(node.right):
            return node.left
        if zero(node.left) and node.right is not None and node.right.value == '-' and zero(node.right.left):
            return node.right.right
    elif node.value == '*':
        if one(node.left):
            return node.right
        if one(node.right):
            return node.left
    elif node.value == '/':
        if one(node.right):
            return node.left

    if node.value in ('+', '-') and node.left is not None and node.right is not None:
        terms = get_add_terms(node)
        if terms and terms[0][0] < 0 and any(sign > 0 for sign, _ in terms):
            positive = [(s, term) for s, term in terms if s > 0]
            negative = [(s, term) for s, term in terms if s < 0]
            return build_add_tree(positive + negative)
    return node

def generate_equivalent_forms(initial_ast, max_forms=150, max_seconds=4.0):
    import heapq
    import time
    start = time.monotonic()
    root = tidy_ast(optimize_ast(copy.deepcopy(initial_ast)))
    visited = {tree_to_string(root)}
    displayed = set()
    priority = []
    serial = 0
    heapq.heappush(priority, (count_operations(root), get_levels(root)[1], serial,
                              initial_ast, '0_INIT'))
    forms = []
    max_states = max_forms * 12

    while priority and len(forms) < max_forms and time.monotonic() - start < max_seconds:
        _, _, _, curr_ast, _ = heapq.heappop(priority)
        balanced = tidy_ast(optimize_ast(copy.deepcopy(curr_ast)))
        _, height = get_levels(balanced)
        canonical = canonical_signature(balanced)
        if canonical not in displayed:
            displayed.add(canonical)
            forms.append({'ast': balanced, 'expr': tree_to_string(balanced),
                          'code': ('0_INIT' if not forms else f'{len(forms)}A'), 'height': height,
                          'ops': count_operations(balanced)})
        if time.monotonic() - start >= max_seconds:
            break
        for candidate in apply_associative_step(curr_ast):
            if time.monotonic() - start >= max_seconds:
                break
            candidate = tidy_ast(optimize_ast(candidate))
            signature = tree_to_string(candidate)
            if signature in visited or len(visited) >= max_states:
                continue
            visited.add(signature)
            serial += 1
            heapq.heappush(priority, (count_operations(candidate),
                     get_levels(candidate)[1], serial, candidate, f'{serial}A'))
    return forms

class AnalyzerAppLR3:
    def __init__(self, root):
        self.root = root
        self.root.title("ПЗКС ЛР-3 - Закон Асоціативний (ab + ac = a(b+c))")
        self.root.geometry("1200x750")

        frame_top = tk.Frame(root)
        frame_top.pack(pady=10, fill=tk.X, padx=10)

        tk.Label(frame_top, text="Тести:").pack(side=tk.LEFT)
        self.test_selector = ttk.Combobox(frame_top, width=90)
        self.test_selector['values'] = [
            "A1: a*b+a*c+b*c",
            "A2: a*(b-2)+c*(b-2)",
            "A3: a*b-2*a+b*c-c*2",
            "A4: a/b-c/b+2/b",
            "A5: a/(b-1)-c/(b-1)+2/(b-1)-t",
            "A6: a-b*k+b*t-f*f*5.9+f*q+g*f*5.9-g*q-f/(d+q-w)-g/(d+q-w)",
            "A7: a-b*k+b*t-b*f*f*5.9+b*f*q+b*g*f*5.9-b*g*q-b*w/p+b*y*m/p-b*y/p-x*x/(d+q-w)+3*x/(d+q-w)+3*x/(d+q-w)+3*3/(d+q-w)"
        ]
        self.test_selector.current(0)
        self.test_selector.pack(side=tk.LEFT, padx=10)
        self.test_selector.bind("<<ComboboxSelected>>", lambda e: self.on_select())

        self.expr_entry = tk.Entry(root, font=("Consolas", 14))
        self.expr_entry.pack(fill=tk.X, padx=10, pady=5)

        tk.Button(root, text="Знайти еквівалентні форми", command=self.run_optimization, bg="#e0a899",
                  font=("Arial", 11, "bold")).pack(pady=5)

        self.result_text = scrolledtext.ScrolledText(root, font=("Consolas", 12), bg="#1e1e1e", fg="#d4d4d4")
        self.result_text.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        self.on_select()

    def on_select(self):
        val = self.test_selector.get()
        expr = val.split(": ", 1)[1] if ": " in val else val
        self.expr_entry.delete(0, tk.END)
        self.expr_entry.insert(0, expr)

    def run_optimization(self):
        expr = self.expr_entry.get()
        self.result_text.delete(1.0, tk.END)

        errs, tokens = analyze_expression(expr)
        if errs:
            self.result_text.insert(tk.END, "Виявлено лексичні/синтаксичні помилки.\n")
            for _, msg in errs:
                self.result_text.insert(tk.END, f" - {msg}\n")
            return

        ast_root = build_ast(tokens)

        initial_zero_div_errors = find_zero_divisions(ast_root)
        if initial_zero_div_errors:
            self.result_text.insert(tk.END, "ПОМИЛКА ОБЧИСЛЕНЬ:\n")
            for err in initial_zero_div_errors:
                self.result_text.insert(tk.END, f" - {err}\n")
            return

        is_numeric = is_fully_numeric(ast_root)
        numeric_result = None
        if is_numeric:
            try:
                val = eval_ast(ast_root)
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

        self.result_text.insert(tk.END, "Генерую форми...\nПошук обмежений за кількістю форм...\n")
        self.root.update()

        forms = generate_equivalent_forms(ast_root)
        self.result_text.delete(1.0, tk.END)

        if not forms:
            self.result_text.insert(tk.END, "Неможливо згенерувати форми.\n")
            return

        best_form = min(forms, key=lambda x: (x['height'], x['ops']))

        report = f"АСОЦІАТИВНИЙ ЗАКОН (Винесення за дужки)\n"
        report += f"Побудовано різних форм, без перестановок доданків: {len(forms)}\n\n"

        for idx, f in enumerate(forms, 1):
            badge = " [НАЙКРАЩА ІЗ ЗНАЙДЕНИХ]" if f == best_form else ""
            report += f"Форма #{idx} [{f['code']}]{badge}\n"
            report += f"Вираз: {f['expr']}\n"
            report += f"Висота: {f['height']} | Операцій: {f['ops']}\n"
            report += "-" * 100 + "\n"

        report += f"\nНАЙКРАЩА ІЗ ЗНАЙДЕНИХ ФОРМА:\n"
        report += f"Вираз: {best_form['expr']}\n"
        report += f"Початкова висота: {forms[0]['height']} -> Нова висота: {best_form['height']}\n"
        report += f"Початкові операції: {forms[0]['ops']} -> Нові операції: {best_form['ops']}\n\n"

        levels, _ = get_levels(best_form['ast'])
        for i, level in enumerate(sorted(levels.keys())):
            report += f"Ярус {i + 1} (ширина = {len(levels[level])}): {', '.join(levels[level])}\n"

        if is_numeric and numeric_result is not None:
            report += f"\n-> Числовий результат обчислення: {numeric_result}\n"

        self.result_text.insert(tk.END, report)


if __name__ == "__main__":
    root = tk.Tk()
    app = AnalyzerAppLR3(root)
    root.mainloop()

