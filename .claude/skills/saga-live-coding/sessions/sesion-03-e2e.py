"""End-to-end check of session 3, run by scripts/replay.py against the replayed services.

run(urls) gets {'accounts': 'http://localhost:18081', 'transfers': ..., 'red-pagos': ...}
and raises AssertionError on the first broken expectation. Kafka messages are
produced and read inside the verify-infra Kafka container.
"""
import json
import subprocess
import time
import urllib.error
import urllib.request
import uuid

KAFKA = 'saga-verify-kafka'
BOOTSTRAP = 'kafka:29092'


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


def produce(topic, key, value):
    subprocess.run(['docker', 'exec', '-i', KAFKA, 'kafka-console-producer.sh', '--bootstrap-server', BOOTSTRAP,
                    '--topic', topic, '--property', 'parse.key=true', '--property', 'key.separator=|'],
                   input=f'{key}|{json.dumps(value)}\n', text=True, check=True, capture_output=True)


def topic_contains(topic, text, seconds=60):
    deadline = time.time() + seconds
    while time.time() < deadline:
        out = subprocess.run(['docker', 'exec', KAFKA, 'kafka-console-consumer.sh', '--bootstrap-server', BOOTSTRAP,
                              '--topic', topic, '--from-beginning', '--timeout-ms', '5000'],
                             capture_output=True, text=True).stdout
        if text in out:
            return
        time.sleep(2)
    raise AssertionError(f'{text} never reached {topic}')


def run(urls):
    a, t = urls['accounts'], urls['transfers']

    # Saga, camino feliz por el outbox: COMPLETED, 001-0001 queda en 900/0
    code, body = call('POST', f'{t}/transfers',
                      {'sourceAccount': '001-0001', 'targetAccount': '002-1234567890', 'amount': 100})
    assert code == 202 and body['status'] == 'INITIATED', (code, body)
    done = wait_status(t, body['transferId'], 'COMPLETED')
    assert done['networkReference'].startswith('RP-'), done
    assert balance(a, '001-0001') == (900.0, 0.0), balance(a, '001-0001')
    print('e2e saga happy path: COMPLETED, 001-0001 900/0')

    # Compensación: la red rechaza FAIL-, la reserva vuelve y la saga queda COMPENSATED
    code, body = call('POST', f'{t}/transfers',
                      {'sourceAccount': '001-0001', 'targetAccount': 'FAIL-002-1234567890', 'amount': 50})
    assert code == 202, (code, body)
    done = wait_status(t, body['transferId'], 'COMPENSATED')
    assert 'ACCOUNT_NOT_FOUND' in (done.get('reason') or ''), done
    assert balance(a, '001-0001') == (900.0, 0.0), balance(a, '001-0001')
    print('e2e saga FAIL-: COMPENSATED, 001-0001 back to 900/0')

    # Idempotencia: el mismo TransferRequested dos veces reserva una sola vez
    message_id, transfer_id = str(uuid.uuid4()), str(uuid.uuid4())
    duplicate = {'type': 'TransferRequested', 'messageId': message_id, 'transferId': transfer_id,
                 'sourceAccount': '001-0002', 'targetAccount': '002-1234567890', 'amount': 10}
    produce('transfers.events', transfer_id, duplicate)
    produce('transfers.events', transfer_id, duplicate)
    for _ in range(40):
        if balance(a, '001-0002')[1] > 0:
            break
        time.sleep(0.5)
    time.sleep(4)
    assert balance(a, '001-0002') == (490.0, 10.0), balance(a, '001-0002')
    print('e2e duplicate TransferRequested: reserved once, 001-0002 490/10')

    # DLQ: transfers no conoce esa transferencia; tras los reintentos, FundsReserved va a accounts.events.dlq
    topic_contains('accounts.events.dlq', transfer_id)
    print('e2e unprocessable FundsReserved: retried and parked in accounts.events.dlq')

    # SLOW-: el primer intento termina en timeout; el reintento recibe de red-pagos el crédito ya hecho
    code, body = call('POST', f'{t}/transfers',
                      {'sourceAccount': '001-0002', 'targetAccount': 'SLOW-002-1234567890', 'amount': 10})
    assert code == 202, (code, body)
    wait_status(t, body['transferId'], 'COMPLETED', seconds=60)
    print('e2e saga SLOW-: timeout, then the retry COMPLETED it')

    # Sin saldo: accounts agota los reintentos, aparta el mensaje y la saga se queda INITIATED
    code, body = call('POST', f'{t}/transfers',
                      {'sourceAccount': '001-0003', 'targetAccount': '002-1234567890', 'amount': 500})
    assert code == 202, (code, body)
    topic_contains('transfers.events.dlq', body['transferId'])
    _, done = call('GET', f"{t}/transfers/{body['transferId']}")
    assert done['status'] == 'INITIATED', done
    print('e2e insufficient funds: parked in transfers.events.dlq, transfer stays INITIATED')

    # Sin saga (sesión 2): camino feliz y SLOW- con 504
    code, body = call('POST', f'{t}/transfers/without-saga',
                      {'sourceAccount': '001-0003', 'targetAccount': '002-1234567890', 'amount': 10})
    assert code < 300 and body['status'] == 'COMPLETED', (code, body)
    code, body = call('POST', f'{t}/transfers/without-saga',
                      {'sourceAccount': '001-0003', 'targetAccount': 'SLOW-002-1234567890', 'amount': 10})
    assert code == 504 and body['code'] == 'PAYMENT_NETWORK_TIMEOUT', (code, body)
    print('e2e without saga: COMPLETED, and SLOW- answers 504 PAYMENT_NETWORK_TIMEOUT')
