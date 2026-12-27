# -*- coding: utf-8 -*-
import io

src = io.open('game.js', encoding='utf-8').read()
stack = []
pairs = {')': '(', ']': '[', '}': '{'}
in_str = None
esc = False
in_line_c = False
in_block_c = False
i = 0
while i < len(src):
    ch = src[i]
    if in_line_c:
        if ch == '\n':
            in_line_c = False
    elif in_block_c:
        if ch == '*' and i + 1 < len(src) and src[i + 1] == '/':
            in_block_c = False
            i += 1
    elif in_str:
        if esc:
            esc = False
        elif ch == '\\':
            esc = True
        elif ch == in_str:
            in_str = None
    else:
        if ch in ('"', "'", '`'):
            in_str = ch
        elif ch == '/' and i + 1 < len(src) and src[i + 1] == '/':
            in_line_c = True
            i += 1
        elif ch == '/' and i + 1 < len(src) and src[i + 1] == '*':
            in_block_c = True
            i += 1
        elif ch in '([{':
            stack.append(ch)
        elif ch in ')]}':
            if not stack or stack[-1] != pairs[ch]:
                print('MISMATCH at', i, repr(src[max(0, i - 60):i + 20]))
                break
            stack.pop()
    i += 1
print('game.js brackets:', 'OK' if not stack else 'UNBALANCED ' + str(stack))

for need in ['class NetClient', 'const NET_ROSTER', 'enterDuel(', 'applyDuelIntent(',
             'buildSnapshot(', 'applySnapshot(', 'menu-network', 'net-back-room',
             'net-code-big', 'myDuelOwner', 'onDuelCellClick', 'checkDuelGameEnd',
             'PIECES[r.type]', 'entityInfo']:
    print(('FOUND   ' if need in src else 'MISSING '), need)

for bad in ['GlobalBoard', 'RankSystem', 'RANKS', 'PLAYERS', 'turnCycle',
            'NET_ROSTER_OLD', 'Паша', 'Жека', 'Мама', 'Брат', 'Эрнест']:
    if bad in src:
        print('FORBIDDEN PRESENT:', bad)
print('forbidden check done')