# -*- coding: utf-8 -*-
"""Проверка стартовой позиции Уровня Смертных после фикса:
flipped=true + зеркальная свита белого лагеря.
Ожидание: все 48 пешек могут ходить навстречу противнику."""
import io
import sys

SIZE = 72
COLS, ROWS = 8, 6


def suite_for(color):
    f = 1 if color == 'w' else -1
    return [
        (0, 0, 'K'),
        (f, 0, 'Q'),
        (-f, 0, 'R'),
        (0, -1, 'B'),
        (0, 1, 'N'),
        (f, -1, 'P'),
    ]


def setup():
    board = [[None] * SIZE for _ in range(SIZE)]
    idx = 0
    for cr in range(ROWS):
        for cc in range(COLS):
            color = 'w' if cr < ROWS / 2 else 'b'
            centerR = int((cr + 0.5) * SIZE / ROWS)
            centerC = int((cc + 0.5) * SIZE / COLS)
            owner = 'V%d' % idx
            for dr, dc, t in suite_for(color):
                r, c = centerR + dr, centerC + dc
                if 0 <= r < SIZE and 0 <= c < SIZE:
                    board[r][c] = {'type': t, 'color': color, 'owner': owner}
            idx += 1
    return board


def pawn_moves(board, r, c, flipped=True):
    p = board[r][c]
    up = (p['color'] == 'w') != flipped
    d = -1 if up else 1
    nr = r + d
    res = []
    if not (0 <= nr < SIZE):
        return res
    if board[nr][c] is None:
        res.append((nr, c))
    for dc in (-1, 1):
        if 0 <= c + dc < SIZE:
            t = board[nr][c + dc]
            if t and t['color'] != p['color']:
                res.append((nr, c + dc))
    return res


board = setup()
ok = True
stuck = {'w': 0, 'b': 0}
total = {'w': 0, 'b': 0}
wrong_dir = []
for r in range(SIZE):
    for c in range(SIZE):
        p = board[r][c]
        if not p or p['type'] != 'P':
            continue
        total[p['color']] += 1
        mv = pawn_moves(board, r, c)
        if not mv:
            stuck[p['color']] += 1
            ok = False
        else:
            # пешка должна идти навстречу: w вниз (+1), b вверх (-1)
            for nr, nc in mv:
                if p['color'] == 'w' and nr < r:
                    wrong_dir.append((r, c, nr, nc))
                if p['color'] == 'b' and nr > r:
                    wrong_dir.append((r, c, nr, nc))

# короли на месте (48), кластеры не наезжают друг на друга
kings = sum(1 for r in range(SIZE) for c in range(SIZE)
            if board[r][c] and board[r][c]['type'] == 'K')
pieces = sum(1 for r in range(SIZE) for c in range(SIZE) if board[r][c])

print('пешки: w=%d b=%d · заблокированы: w=%d b=%d' % (total['w'], total['b'], stuck['w'], stuck['b']))
print('короли-наместники: %d (ожидается 48)' % kings)
print('всего фигур: %d (ожидается 288)' % pieces)
print('пешки не в свою сторону: %d' % len(wrong_dir))

# примеры
print('пример: пешка w кластера cr=0 (7,3) ->', pawn_moves(board, 7, 3))
print('пример: пешка b кластера cr=3 (41,3) ->', pawn_moves(board, 41, 3))

if ok and kings == 48 and pieces == 288 and not wrong_dir:
    print('RESULT: OK — все пешки ходят навстречу противнику')
    sys.exit(0)
print('RESULT: FAIL')
sys.exit(1)