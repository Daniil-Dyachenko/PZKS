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

                # Розпізнаємо функцію для ID перед дужкою
                if t_type == 'BRACKET' and t_val in '([{' and prev_tok and prev_tok[0] == 'ID':
                    is_func = True

                if is_func:
                    # Вставляємо токен функції/масиву
                    op_sym = '()' if t_val == '(' else ('[]' if t_val == '[' else '{}')
                    processed_tokens.append(('OP', op_sym, t_pos))
                else:
                    # Вставляємо стандартне неявне множення (наприклад, 2(x) або 2x)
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


class AnalyzerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("ПЗКС ЛР1 - Лексичний та синтаксичний аналізатор")
        self.root.geometry("1000x700")

        frame_top = tk.Frame(root)
        frame_top.pack(pady=10, fill=tk.X, padx=10)

        tk.Label(frame_top, text="Оберіть тест або введіть свій вираз:").pack(side=tk.LEFT)
        self.test_selector = ttk.Combobox(frame_top, width=90)

        self.test_selector['values'] = [
            "7*x-A[++i*(8*j)/7]/(y-x-1+k/2)-sin(a-pi/B[7*y-2])",
            "Одиночний 1: *a + nb -",
            "Одиночний 2: a ++ nb /* k -+/ g",
            "Одиночний 3: a^b$c - d#h + q%t + !b&(z|t)",
            "Одиночний 4: x + var1 + var_2 + _var_3 + var#4 + var!5 + 6var_ + $7 + ?8",
            "Одиночний 5: 125 + 2nb - 0xAB * 0x0R + 0b010 * 0b20 + ABh * 0Rh + 010b*20b",
            "Одиночний 6: 0.71/0.72.3 + .3 + 127.0.0.1*8. + 6.07ab - 9f.89hgt",
            "Одиночний 7: )a+b( -(g+h)(g-k))*()) + (-b(t-2*x*(5) + A[7][2-x]",
            "Одиночний 8: 2(t) - f2(t) + g()/h(2, )*func(-t/q, f(4-t), -(x+2)*(y-2))",
            "Загальний 1: /a*b**c + m)*a*b + a*c - a*smn(j*k/m + m",
            "Загальний 2: -cos(-&t))/(*(*f)(127.0.0.1, \"/dev/null\", (t==0)?4more_errors:b^2) - .5",
            "Загальний 3: //(*0)- an*0p(a+b)-1.000.5//6(*f(-b, 1.8-0*(2-6) %1 + (++a)/(6x^2+4x-1) + d/dt*(smn(at+q)/(4cos(at)-ht^2)",
            "Загальний 4: -(-5x((int*)exp())/t - 3.14.15k/(2x^2-5x-1)*y - A[N*(i++)+j]",
            "Загальний 5: -(-exp(3et/4.0.2, 2i-1)/L + )((void*)*f()) + ((i++) + (++i/(i--))/k//) + 6.000.500.5",
            "Загальний 6: **f(*k, -p+1, ))2.1.1 + 1.8q((-5x ++ i)",
            "Загальний 7: /.1(2x^2-5x+7)-(-i)+ (j++)/0 - )(*f)(2, 7-x, )/q + send(-(2x+7)/A[j, i], 127.0.0.1 ) + )/",
            "Загальний 8: *101*1#(t-q)(t+q)//dt - (int*)f(8t, -(k/h)A[i+6.]), exp(), ))(t-k*8.00.1/.0"
        ]
        self.test_selector.current(0)
        self.test_selector.pack(side=tk.LEFT, padx=10)
        self.test_selector.bind("<<ComboboxSelected>>", self.on_test_select)

        self.expr_entry = tk.Entry(root, font=("Consolas", 14))
        self.expr_entry.pack(fill=tk.X, padx=10, pady=5)

        tk.Button(root, text="Перевірити", command=self.check_expression, bg="lightblue",
                  font=("Arial", 12, "bold")).pack(pady=5)

        self.result_text = scrolledtext.ScrolledText(root, font=("Consolas", 12), bg="#1e1e1e", fg="#d4d4d4",
                                                     wrap=tk.NONE)
        self.result_text.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        self.on_test_select(None)

    def on_test_select(self, event):
        val = self.test_selector.get()
        if val != "Власний вираз":
            expr = val.split(": ", 1)[1] if ": " in val else val
            self.expr_entry.delete(0, tk.END)
            self.expr_entry.insert(0, expr)
            self.check_expression()

    def check_expression(self):
        expr = self.expr_entry.get()
        self.result_text.delete(1.0, tk.END)

        if not expr:
            return

        errors, processed_tokens = analyze_expression(expr)

        pos_line = "".join(str(i % 10) for i in range(len(expr)))
        point_chars = [" "] * (len(expr) + 1)

        for pos, _ in errors:
            if pos < len(point_chars):
                point_chars[pos] = "^"
        point_line = "".join(point_chars)

        report = f"[pos]   {pos_line}\n"
        report += f"[expr]  {expr}\n"
        report += f"[point] {point_line}\n\n"

        if not errors:
            report += "Вираз коректний. Помилок не виявлено.\n"
            report += f"\n[Токени (з виділеними функціями та неявним множенням)]:\n{processed_tokens}\n"
        else:
            report += f"Виявлено помилок: {len(errors)}\n\n"
            for _, msg in errors:
                report += f" - {msg}\n"

        self.result_text.insert(tk.END, report)


if __name__ == "__main__":
    root = tk.Tk()
    app = AnalyzerApp(root)
    root.mainloop()