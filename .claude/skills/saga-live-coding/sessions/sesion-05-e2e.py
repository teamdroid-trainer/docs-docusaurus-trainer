"""End-to-end check of session 5, run by scripts/replay.py against the replayed services.

    python replay.py <guide> <backend> 5 --services red-pagos --profile orchestration

run(urls) gets {'orchestrator': 'http://localhost:18083', 'accounts': ..., 'transfers': ...,
'red-pagos': ...} and raises AssertionError on the first broken expectation.
accounts and transfers run with the orchestration profile. Kafka messages are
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


def transfer(o, source, target, amount):
    return call('POST', f'{o}/transfers', {'sourceAccount': source, 'targetAccount': target, 'amount': amount})


def steps(o, transfer_id):
    code, body = call('GET', f'{o}/sagas/{transfer_id}/steps')
    assert code == 200, (code, body)
    return body


def check_steps(o, transfer_id, expected):
    """expected: [(command, destination, status, reply), ...] in the order they were sent."""
    rows = steps(o, transfer_id)
    got = [(r['command'], r['destination'], r['status'], r['reply']) for r in rows]
    assert got == expected, got
    for r in rows:
        # los payloads son el JSON exacto que viajó: llevan su "type" y el id de correlación
        assert r['commandPayload']['type'] == r['command'], r
        assert r['commandPayload']['transferId'] == transfer_id, r
        assert r['replyPayload']['type'] == r['reply'], r
        assert r['replyPayload']['transferId'] == transfer_id, r
        assert r['durationMs'] is not None and r['durationMs'] >= 0, r
    return rows


def run(urls):
    o, t, a = urls['orchestrator'], urls['transfers'], urls['accounts']

    # Camino feliz: COMPLETED, y la auditoría tiene un registro por paso
    before, _ = balance(a, '001-0001')
    code, saga = transfer(o, '001-0001', '002-1234567890', 100.00)
    assert code == 200 and saga['status'] == 'COMPLETED', (code, saga)
    check_steps(o, saga['transferId'], [
        ('InitiateTransfer', 'transfers.commands', 'SUCCEEDED', 'TransferInitiated'),
        ('ReserveFunds', 'accounts.commands', 'SUCCEEDED', 'FundsReserved'),
        ('CreditTransfer', 'transfers.commands', 'SUCCEEDED', 'TransferCredited'),
        ('ConfirmDebit', 'accounts.commands', 'SUCCEEDED', 'DebitConfirmed'),
        ('CompleteTransfer', 'transfers.commands', 'SUCCEEDED', 'TransferCompleted')])
    assert balance(a, '001-0001') == (before - 100.0, 0.0), balance(a, '001-0001')
    print('  happy path: 200 COMPLETED, 5 audited steps, 001-0001 debited 100.00')
    before -= 100.0

    # FAIL-: la red rechaza el crédito; el orquestador deshace en orden inverso
    code, saga = transfer(o, '001-0001', 'FAIL-002-1234567890', 100.00)
    assert code == 200 and saga['status'] == 'COMPENSATED', (code, saga)
    _, tr = call('GET', f'{t}/transfers/{saga["transferId"]}')
    assert tr['status'] == 'COMPENSATED', tr
    assert balance(a, '001-0001') == (before, 0.0), balance(a, '001-0001')
    check_steps(o, saga['transferId'], [
        ('InitiateTransfer', 'transfers.commands', 'SUCCEEDED', 'TransferInitiated'),
        ('ReserveFunds', 'accounts.commands', 'SUCCEEDED', 'FundsReserved'),
        ('CreditTransfer', 'transfers.commands', 'FAILED', 'CreditRejected'),
        ('ReleaseFunds', 'accounts.commands', 'SUCCEEDED', 'FundsReleased'),
        ('CompensateTransfer', 'transfers.commands', 'SUCCEEDED', 'TransferCompensated')])
    print('  FAIL-: 200 COMPENSATED, reservation released, transfer COMPENSATED, 5 audited steps')

    # Sin saldo: accounts rechaza la reserva; no hay nada que deshacer, la saga termina FAILED
    code, saga = transfer(o, '001-0003', '002-1234567890', 500.00)
    assert code == 200 and saga['status'] == 'FAILED', (code, saga)
    _, tr = call('GET', f'{t}/transfers/{saga["transferId"]}')
    assert tr['status'] == 'FAILED', tr
    assert balance(a, '001-0003') == (50.0, 0.0), balance(a, '001-0003')
    check_steps(o, saga['transferId'], [
        ('InitiateTransfer', 'transfers.commands', 'SUCCEEDED', 'TransferInitiated'),
        ('ReserveFunds', 'accounts.commands', 'FAILED', 'FundsRejected'),
        ('FailTransfer', 'transfers.commands', 'SUCCEEDED', 'TransferFailed')])
    print('  insufficient funds: 200 FAILED, transfer FAILED, 001-0003 untouched, 3 audited steps')

    # Idempotencia: el mismo ReserveFunds dos veces reserva una sola vez
    available, reserved = balance(a, '001-0002')
    transfer_id = str(uuid.uuid4())
    duplicate = {'type': 'ReserveFunds', 'messageId': str(uuid.uuid4()), 'transferId': transfer_id,
                 'sourceAccount': '001-0002', 'amount': 10}
    produce('accounts.commands', transfer_id, duplicate)
    produce('accounts.commands', transfer_id, duplicate)
    for _ in range(40):
        if balance(a, '001-0002')[1] > reserved:
            break
        time.sleep(0.5)
    time.sleep(4)
    assert balance(a, '001-0002') == (available - 10.0, reserved + 10.0), balance(a, '001-0002')
    print('  duplicate ReserveFunds: reserved once')

    # Liberar la reserva de la demo con un ReleaseFunds (otro messageId): el saldo vuelve
    produce('accounts.commands', transfer_id, {'type': 'ReleaseFunds', 'messageId': str(uuid.uuid4()),
                                               'transferId': transfer_id})
    for _ in range(40):
        if balance(a, '001-0002') == (available, reserved):
            break
        time.sleep(0.5)
    assert balance(a, '001-0002') == (available, reserved), balance(a, '001-0002')
    print('  ReleaseFunds of the demo reservation: balance back')

    # DLQ: confirmar el débito de una transferencia sin reserva falla en cada intento
    orphan = str(uuid.uuid4())
    produce('accounts.commands', orphan, {'type': 'ConfirmDebit', 'messageId': str(uuid.uuid4()),
                                          'transferId': orphan})
    topic_contains('accounts.commands.dlq', orphan)
    print('  unprocessable ConfirmDebit: retried and parked in accounts.commands.dlq')

    # Los pasos de una saga que no existe
    code, _ = call('GET', f'{o}/sagas/does-not-exist/steps')
    assert code == 404, code
    print('  steps of an unknown saga: 404')
