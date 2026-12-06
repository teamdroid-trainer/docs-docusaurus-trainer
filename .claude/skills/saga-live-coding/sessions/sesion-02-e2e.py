"""End-to-end check of session 2, run by scripts/replay.py against the replayed services.

run(urls) gets {'accounts': 'http://localhost:18081', 'transfers': ..., 'red-pagos': ...}
and raises AssertionError on the first broken expectation.
"""
import json
import time
import urllib.error
import urllib.request


def call(method, url, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.loads(r.read() or b'null')
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b'null')


def wait_status(t, transfer_id, wanted, seconds=40):
    status = None
    for _ in range(seconds * 2):
        _, body = call('GET', f'{t}/transfers/{transfer_id}')
        status = body['status']
        if status == wanted:
            return body
        time.sleep(0.5)
    raise AssertionError(f'transfer {transfer_id} is {status}, expected {wanted}')


def balance(a, number):
    _, body = call('GET', f'{a}/accounts/{number}')
    return float(body['availableBalance']), float(body['reservedBalance'])


def run(urls):
    a, t = urls['accounts'], urls['transfers']

    # Saga, camino feliz: COMPLETED, 001-0001 queda en 900 disponible y 0 reservado
    code, body = call('POST', f'{t}/transfers',
                      {'sourceAccount': '001-0001', 'targetAccount': '002-1234567890', 'amount': 100})
    assert code == 202 and body['status'] == 'INITIATED', (code, body)
    done = wait_status(t, body['transferId'], 'COMPLETED')
    assert done['networkReference'].startswith('RP-'), done
    assert balance(a, '001-0001') == (900.0, 0.0), balance(a, '001-0001')
    print('e2e saga happy path: COMPLETED, 001-0001 900/0')

    # Saga con FAIL-: sin compensación (sesión 3) la reserva queda en FUNDS_RESERVED
    code, body = call('POST', f'{t}/transfers',
                      {'sourceAccount': '001-0001', 'targetAccount': 'FAIL-002-1234567890', 'amount': 50})
    assert code == 202, (code, body)
    wait_status(t, body['transferId'], 'FUNDS_RESERVED')
    time.sleep(5)
    wait_status(t, body['transferId'], 'FUNDS_RESERVED', seconds=1)
    assert balance(a, '001-0001') == (850.0, 50.0), balance(a, '001-0001')
    print('e2e saga FAIL-: stays FUNDS_RESERVED, 50 reserved')

    # Sin saga, camino feliz
    code, body = call('POST', f'{t}/transfers/without-saga',
                      {'sourceAccount': '001-0002', 'targetAccount': '002-1234567890', 'amount': 10})
    assert code < 300 and body['status'] == 'COMPLETED', (code, body)
    print('e2e without saga: COMPLETED')

    # Sin saga con SLOW-: 504 PAYMENT_NETWORK_TIMEOUT
    code, body = call('POST', f'{t}/transfers/without-saga',
                      {'sourceAccount': '001-0002', 'targetAccount': 'SLOW-002-1234567890', 'amount': 10})
    assert code == 504 and body['code'] == 'PAYMENT_NETWORK_TIMEOUT', (code, body)
    print('e2e without saga SLOW-: 504 PAYMENT_NETWORK_TIMEOUT')
