"""End-to-end check of session 4, run by scripts/replay.py against the replayed services.

    python replay.py <guide> <backend> 4 --services red-pagos --profile orchestration

run(urls) gets {'orchestrator': 'http://localhost:18083', 'accounts': ..., 'transfers': ...,
'red-pagos': ...} and raises AssertionError on the first broken expectation.
accounts and transfers run with the orchestration profile.
"""
import json
import time
import urllib.error
import urllib.request


def call(method, url, body=None, timeout=45):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read() or b'null')
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b'null')


def balance(a, number):
    _, body = call('GET', f'{a}/accounts/{number}')
    return float(body['availableBalance']), float(body['reservedBalance'])


def run(urls):
    o, t, a = urls['orchestrator'], urls['transfers'], urls['accounts']

    # Camino feliz: el orquestador dirige los cinco pasos y responde 200 COMPLETED
    before, _ = balance(a, '001-0001')
    started = time.time()
    code, saga = call('POST', f'{o}/transfers',
                      {'sourceAccount': '001-0001', 'targetAccount': '002-1234567890', 'amount': 100.00})
    assert code == 200 and saga['status'] == 'COMPLETED', (code, saga)
    print(f'  happy path: 200 COMPLETED in {time.time() - started:.1f} s')
    transfer_id = saga['transferId']

    _, state = call('GET', f'{o}/sagas/{transfer_id}')
    assert state['status'] == 'COMPLETED', state
    # El orquestador puso el id: transfers registró la transferencia con el mismo
    _, transfer = call('GET', f'{t}/transfers/{transfer_id}')
    assert transfer['status'] == 'COMPLETED' and transfer['networkReference'], transfer
    available, reserved = balance(a, '001-0001')
    assert (available, reserved) == (before - 100.0, 0.0), (before, available, reserved)
    print('  same transferId in transfers (COMPLETED), 001-0001 debited 100.00')

    # Sin saldo: accounts no reserva ni responde; a los 30 s, 202 con RESERVING_FUNDS
    code, saga = call('POST', f'{o}/transfers',
                      {'sourceAccount': '001-0003', 'targetAccount': '002-1234567890', 'amount': 500.00})
    assert code == 202 and saga['status'] == 'RESERVING_FUNDS', (code, saga)
    assert balance(a, '001-0003') == (50.0, 0.0), balance(a, '001-0003')
    print('  insufficient funds: 202 RESERVING_FUNDS after 30 s, 001-0003 untouched')

    # Una saga que no existe
    code, _ = call('GET', f'{o}/sagas/does-not-exist')
    assert code == 404, code
    print('  unknown saga: 404')
