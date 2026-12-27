# -*- coding: utf-8 -*-
# Быстрая проверка баланса скобок в JS-файле (замена node --check)
import io, sys

def check(path):
    src = io.open(path, encoding='utf-8').read()
    pairs = {')': '(', ']': '[', '}': '{'}
    in_str = None
    esc = False
    in_cmt = False
    in_bcmt = False
    i = 0
    line = 1
    stack = []
    prev = ''
    while i < len(src):
        ch = src[i]
        if ch == '\n':
            line += 1
        if in_cmt:
            if ch == '\n':
                in_cmt = False
        elif in_bcmt:
            if prev == '*' and ch == '/':
                in_bcmt = False
        elif in_str:
            if esc:
                esc = False
            elif ch == '\\':
                esc = True
            elif ch == in_str:
                in_str = None
        else:
            if ch == '/' and i + 1 < len(src) and src[i + 1] == '/':
                in_cmt = True
                i += 1
            elif ch == '/' and i + 1 < len(src) and src[i + 1] == '*':
                in_bcmt = True
                i += 1
            elif ch in '"\'`':
                in_str = ch
            elif ch in '([{':
                stack.append((ch, line))
            elif ch in ')]}':
                if not stack or stack[-1][0] != pairs[ch]:
                    print('MISMATCH', ch, 'at line', line, 'stack top', stack[-1] if stack else None)
                    return False
                stack.pop()
        prev = ch
        i += 1
    if stack:
        print('UNCLOSED', stack[-5:])
        return False
    print('BALANCE_OK', path)
    return True

ok = all(check(p) for p in sys.argv[1:])
sys.exit(0 if ok else 1)