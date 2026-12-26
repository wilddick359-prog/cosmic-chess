#!/usr/bin/env bash
# Тест сетевого API: лобби, боты, «Начать Игру», вызов, join поверх бота,
# роли player/host, снимки и намерения хода.
set -e
BASE=http://127.0.0.1:8765
J() { python -c "import sys,json;d=json.load(sys.stdin);print($1)"; }

echo "--- create A (хост, ник) ---"
A=$(curl -s -X POST $BASE/api/lobby/create -H "Content-Type: application/json" -d '{"name":"Алиса"}')
echo "$A"
AC=$(echo "$A" | J "d['code']")
AT=$(echo "$A" | J "d['token']")

echo "--- start A (Начать Игру!!! — сразу боты) ---"
curl -s -X POST $BASE/api/lobby/start -H "Content-Type: application/json" -d "{\"code\":\"$AC\",\"token\":\"$AT\"}"
echo

echo "--- create B ---"
B=$(curl -s -X POST $BASE/api/lobby/create -H "Content-Type: application/json" -d '{"name":"Борис"}')
echo "$B"
BC=$(echo "$B" | J "d['code']")
BT=$(echo "$B" | J "d['token']")
curl -s -X POST $BASE/api/lobby/bots -H "Content-Type: application/json" -d "{\"code\":\"$BC\",\"token\":\"$BT\"}" > /dev/null
echo "bots B filled"

echo "--- lobbies (ready + slots) ---"
curl -s $BASE/api/lobbies | J "json.dumps([{k:v for k,v in l.items() if k!='slots'} for l in d['lobbies']], ensure_ascii=False)"

echo "--- join B поверх бота (живой игрок занимает слот бота) ---"
C=$(curl -s -X POST $BASE/api/lobby/join -H "Content-Type: application/json" -d "{\"code\":\"$BC\",\"name\":\"Вера\"}")
echo "$C"
CT=$(echo "$C" | J "d['token']")
CS=$(echo "$C" | J "d['slot']")

echo "--- challenge B from A ---"
CH=$(curl -s -X POST $BASE/api/challenge -H "Content-Type: application/json" -d "{\"code\":\"$AC\",\"token\":\"$AT\",\"target\":\"$BC\"}")
echo "$CH"
D=$(echo "$CH" | J "d['duel']")

echo "--- host (симулятор) poll: старт ---"
curl -s "$BASE/api/duel/poll?duel=$D&role=host&token=$AT&code=$AC&slot=0&v=-1" | J "str(d['ok'])+' intents='+str(len(d['intents']))"

echo "--- push state (симулятор) ---"
curl -s -X POST $BASE/api/duel/push -H "Content-Type: application/json" -d "{\"duel\":\"$D\",\"code\":\"$AC\",\"token\":\"$AT\",\"state\":{\"x\":1}}" > /dev/null
echo "pushed"

echo "--- player poll (игрок A, слот 0) получает снимок ---"
curl -s "$BASE/api/duel/poll?duel=$D&role=player&token=$AT&code=$AC&slot=0&v=0" | J "str(d['ok'])+' side='+str(d.get('side'))+' ver='+str(d['version'])"

echo "--- player poll (игрок B/Вера, её слот) получает снимок ---"
curl -s "$BASE/api/duel/poll?duel=$D&role=player&token=$CT&code=$BC&slot=$CS&v=0" | J "str(d['ok'])+' side='+str(d.get('side'))+' ver='+str(d['version'])"

echo "--- player intent (Вера шлёт ход) ---"
curl -s -X POST $BASE/api/duel/intent -H "Content-Type: application/json" -d "{\"duel\":\"$D\",\"token\":\"$CT\",\"code\":\"$BC\",\"slot\":$CS,\"intent\":{\"fromRow\":1,\"fromCol\":1,\"toRow\":2,\"toCol\":2}}"
echo

echo "--- host poll получает намерение ---"
curl -s "$BASE/api/duel/poll?duel=$D&role=host&token=$AT&code=$AC&slot=0&v=1" | J "str(d['intents'])"

echo "--- чужой токен отклоняется ---"
curl -s "$BASE/api/duel/poll?duel=$D&role=player&token=WRONG&code=$BC&slot=$CS&v=0" | J "str(d.get('error'))"

echo
echo "ALL TESTS PASSED"