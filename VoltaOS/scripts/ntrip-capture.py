#!/usr/bin/env python3
"""Record N-TRIP USB serial input and timestamped, operator-confirmed actions."""

import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import re
import select
import stat
import termios
import time
import tty
import subprocess


BASELINE = (
    "평지에 완전히 정차하고 주차 브레이크를 채우세요.",
    "변속기를 P에 두고 엔진은 끈 상태에서 트립 모듈에 전원이 들어오는 ACC 또는 ON 상태로 두세요.",
    "문과 트렁크를 모두 닫고 전조등·미등·비상등을 끄세요.",
    "순정 오디오 전원을 켜고 AUX를 선택하세요. 볼륨은 최저·최고 사이의 편한 값으로 두세요.",
)

ACTIONS = (
    ("volume_up", "순정 볼륨을 한 칸만 올리세요."),
    ("volume_restore", "순정 볼륨을 한 칸 내려 원래대로 돌리세요."),
    ("driver_door_open", "운전석 문만 여세요. 변속기는 P에 두세요."),
    ("driver_door_close", "운전석 문을 닫으세요."),
    ("passenger_door_open", "조수석 문만 여세요. 변속기는 P에 두세요."),
    ("passenger_door_close", "조수석 문을 닫으세요."),
    ("tail_lamps_on", "미등만 켜세요."),
    ("headlamps_on", "미등 위치에서 전조등 위치로 바꾸세요."),
    ("lamps_off", "전조등과 미등을 모두 끄세요."),
)


def choose_port(requested):
    usb = subprocess.run(["lsusb"], capture_output=True, text=True, check=False)
    if usb.stdout:
        print(usb.stdout, end="")
    choices = sorted(Path("/dev/serial/by-id").glob("*"))
    if not choices:
        choices = sorted(Path("/dev").glob("ttyUSB*")) + sorted(Path("/dev").glob("ttyACM*"))
    if requested is None:
        if not choices:
            raise OSError("USB 시리얼 포트가 없습니다. 위 lsusb 목록으로 장치를 식별하세요.")
        for index, path in enumerate(choices, start=1):
            print(f"{index}. {path}")
        answer = input("트립 모듈의 포트 번호를 입력하세요: ").strip()
        if not answer.isdecimal() or not 1 <= int(answer) <= len(choices):
            raise ValueError("표시된 포트 번호를 입력해야 합니다.")
        requested = choices[int(answer) - 1]
    port = Path(requested).resolve(strict=True)
    if (port.parent != Path("/dev") or not re.fullmatch(r"tty(?:USB|ACM)\d+", port.name)
            or not stat.S_ISCHR(port.stat().st_mode)):
        raise ValueError("확인된 USB 시리얼 문자 장치만 열 수 있습니다.")
    return port


def open_port(port):
    fd = os.open(port, os.O_RDONLY | os.O_NOCTTY | os.O_NONBLOCK)
    try:
        tty.setraw(fd, termios.TCSANOW)
        settings = termios.tcgetattr(fd)
        settings[2] &= ~(termios.PARENB | termios.CSTOPB | termios.HUPCL
                         | getattr(termios, "CRTSCTS", 0))
        settings[2] |= termios.CLOCAL | termios.CREAD
        settings[4:6] = [termios.B115200, termios.B115200]
        termios.tcsetattr(fd, termios.TCSANOW, settings)
    except BaseException:
        os.close(fd)
        raise
    return fd


def capture(fd, output):
    total = 0

    def record(event, **fields):
        row = dict(event=event, time=datetime.now().astimezone().isoformat(timespec="milliseconds"),
                   monotonic_ns=time.monotonic_ns(), **fields)
        print(json.dumps(row, ensure_ascii=False), file=output, flush=True)

    def read_ready():
        nonlocal total
        try:
            data = os.read(fd, 4096)
        except BlockingIOError:
            return
        if not data:
            raise OSError("USB 시리얼 장치가 분리됐거나 연결이 끊겼습니다.")
        total += len(data)
        record("rx", hex=data.hex())

    def sample(seconds):
        deadline = time.monotonic() + seconds
        while (remaining := deadline - time.monotonic()) > 0:
            readable, _, _ = select.select([fd], [], [], remaining)
            if readable:
                read_ready()

    def confirm(step, text, optional=False):
        choices = "Yes / Skip / Quit" if optional else "Yes / Quit"
        while True:
            record("prompt", step=step, instruction=text)
            print(f"\n{text} [{choices}]: ", end="", flush=True)
            while True:
                readable, _, _ = select.select([0, fd], [], [])
                if fd in readable:
                    read_ready()
                if 0 in readable:
                    break
            line = input().strip().lower()
            if line in {"yes", "y", "예", "네"}:
                record("confirmed", step=step)
                return True
            if line in {"quit", "q", "종료"}:
                raise KeyboardInterrupt
            if optional and line in {"skip", "s", "건너뛰기"}:
                record("skipped", step=step)
                return False

    record("start", baud=115200, format="8N1")
    reason = "complete"
    try:
        confirm("baseline", "\n".join(BASELINE) + "\n위 기준 상태를 모두 맞췄나요?")
        print("조작하지 않고 10초간 기준 데이터를 기록합니다.", flush=True)
        record("baseline_start")
        sample(10)
        record("baseline_end", bytes_received=total)
        if total == 0:
            print("기준 구간에서 수신된 바이트가 없습니다. 초기 통신이나 전원 상태에 따라 이럴 수 있습니다.")
        for repeat in range(1, 4):
            print(f"\n기본 동작 대조 {repeat}/3", flush=True)
            for label, description in ACTIONS:
                confirm(f"{label}_{repeat}", description + " 완료하면 Yes를 입력하세요.")
                sample(2)

        if confirm("gear_opt_in", "평지에서 주차 브레이크와 풋브레이크를 유지한 채 "
                   "엔진을 끄고 정상 조작으로 P에서 R로 옮길 수 있나요? "
                   "조건이 안 되면 Skip을 입력하세요. 변속 잠금을 해제하지 마세요.", optional=True):
            for repeat in range(1, 4):
                confirm(f"gear_reverse_{repeat}", "풋브레이크를 유지하고 R로 옮긴 뒤 Yes를 입력하세요.")
                sample(2)
                confirm(f"gear_park_{repeat}", "풋브레이크를 유지하고 P로 복귀한 뒤 Yes를 입력하세요.")
                sample(2)
    except (KeyboardInterrupt, EOFError):
        reason = "operator_stopped"
        print("\n기록을 중지했습니다.")
    except OSError as error:
        reason = "device_error"
        record("device_error", message=str(error))
        raise
    finally:
        record("end", reason=reason, bytes_received=total)
        print(f"\n총 {total}바이트 수신")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", help="확인한 USB 시리얼 장치 경로")
    args = parser.parse_args()
    print("N-TRIP 수신 기록. USB 시리얼 열기와 설정만 하고 차량 데이터나 ACK는 보내지 않습니다.")
    if input("트립 모듈에서 LS800T로 가던 USB를 Pi에 연결했나요? [Yes / Quit]: ").strip().lower() not in {
        "yes", "y", "예", "네"
    }:
        return
    port = choose_port(args.device)
    directory = Path.home() / "ntrip-captures"
    directory.mkdir(mode=0o700, exist_ok=True)
    path = directory / (datetime.now().strftime("%Y%m%d-%H%M%S-%f") + ".jsonl")
    fd = open_port(port)
    try:
        with path.open("x", encoding="utf-8") as output:
            print(json.dumps({"event": "device", "port": str(port)}), file=output, flush=True)
            print(f"저장 파일 {path}")
            capture(fd, output)
    finally:
        os.close(fd)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as exc:
        raise SystemExit(str(exc))
