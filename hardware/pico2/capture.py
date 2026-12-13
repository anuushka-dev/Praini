"""Request a Pico 2 GPIO test over an explicitly selected serial port."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import secrets
import sys
import time


OUTPUT_DIR = Path(__file__).resolve().parents[2] / "output" / "pico2"
PAYLOAD = OUTPUT_DIR / "pulse.bin"
SAMPLES = "0101010"
RESPONSE = re.compile(
    rb"PRAINI ([0-9a-f]{16}) ([0-9a-f]{64}) ([0-9a-fA-F]{16}) ([0-9]+) ([01]{7})\r?\n"
)


def exchange(device, challenge, timeout):
    """Send only a challenge and read one bounded ASCII line, including its newline."""
    device.reset_input_buffer()
    request = f"PRAINI {challenge}\n".encode("ascii")
    deadline = time.monotonic() + timeout
    if device.write(request) != len(request):
        raise OSError("Incomplete challenge write")
    line = bytearray()
    while len(line) < 256:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("Timed out waiting for a complete Pico 2 response")
        if remaining < device.timeout:
            device.timeout = remaining
        byte = device.read(1)
        if time.monotonic() >= deadline:
            raise TimeoutError("Timed out waiting for a complete Pico 2 response")
        line.extend(byte)
        if byte == b"\n":
            match = RESPONSE.fullmatch(line)
            if not match:
                raise ValueError("Malformed Pico 2 response")
            nonce, digest, board, elapsed, samples = (part.decode("ascii") for part in match.groups())
            return dict(nonce=nonce, payload_sha256=digest, board_id=board,
                        elapsed_us=int(elapsed), samples=samples)
    raise ValueError("Pico 2 response too long")


def capture(port, payload=PAYLOAD, output=None, timeout=12.0, *, serial_factory=None):
    if not port or not port.strip():
        raise ValueError("Specify a serial port such as COM5")
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("Timeout must be a positive finite number of seconds")
    payload = Path(payload).resolve(strict=True)
    data = payload.read_bytes()
    if not data:
        raise ValueError("The local pulse binary is empty")
    expected = hashlib.sha256(data).hexdigest()
    if serial_factory is None:
        try:
            from serial import Serial as serial_factory
        except ImportError as error:
            raise RuntimeError("Install pyserial in this Python environment to use the serial port") from error

    now = datetime.now(timezone.utc)
    path = Path(output) if output is not None else OUTPUT_DIR / f"capture-{now:%Y%m%dT%H%M%S%fZ}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    challenge = secrets.token_hex(8)
    checks = dict(format=False, challenge=False, payload_sha256=False, gpio3=False)
    report = dict(time_utc=now.isoformat(), port=port, challenge=challenge,
                  payload_path=str(payload), expected_sha256=expected, expected_samples=SAMPLES,
                  response=None, checks=checks, passed=False)
    # Reserve the log before starting the test. Existing evidence is never overwritten.
    with path.open("x", encoding="utf-8") as log:
        try:
            with serial_factory(port=port, baudrate=115200, timeout=0.2,
                                write_timeout=min(2.0, timeout)) as device:
                result = exchange(device, challenge, timeout)
            report["response"] = result
            checks.update(format=True, challenge=result["nonce"] == challenge,
                          payload_sha256=result["payload_sha256"] == expected,
                          gpio3=result["samples"] == SAMPLES)
            # elapsed_us is a firmware measurement, not a timing threshold.
            report["passed"] = all(checks.values())
            if not report["passed"]:
                report["error"] = "Failed checks: " + ", ".join(k for k, ok in checks.items() if not ok)
        except (OSError, ValueError) as error:
            report["error"] = str(error)
        json.dump(report, log, indent=2)
        log.write("\n")
    return path, report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True, help="Explicit serial port, e.g. COM5")
    parser.add_argument("--payload", type=Path, default=PAYLOAD, help="Local pulse binary to verify")
    parser.add_argument("--output", type=Path, help="New JSON filename, defaults to a UTC timestamp")
    parser.add_argument("--timeout", type=float, default=12, help="Response deadline in seconds (default 12)")
    args = parser.parse_args(argv)
    try:
        path, report = capture(args.port, args.payload, args.output, args.timeout)
    except (OSError, RuntimeError, ValueError) as error:
        parser.exit(2, f"Capture unavailable: {error}\n")
    print(f"Log {path}")
    if not report["passed"]:
        print(f"FAIL  {report['error']}", file=sys.stderr)
        return 1
    result = report["response"]
    print(f"PASS  Board {result['board_id']}  GPIO3 {result['samples']}  "
          f"Firmware elapsed {result['elapsed_us']} us")
    return 0


if __name__ == "__main__":
    sys.exit(main())
