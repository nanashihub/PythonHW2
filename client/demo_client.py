"""Интерактивный клиент-демонстрация для бэкенда (запускается на хосте).

Примеры:
    python client/demo_client.py                 # интерактивное меню
    python client/demo_client.py --demo          # автоматический сценарий
    python client/demo_client.py --url http://localhost:8000 --data-dir ./data
"""
import argparse
import getpass
import json
import time
from pathlib import Path

import requests

FINAL_STATUSES = {"succeeded", "failed"}


class ApiClient:
    """Тонкая обёртка над HTTP API бэкенда."""

    def __init__(self, base_url: str) -> None:
        """Запоминает адрес сервиса."""
        self.base_url = base_url.rstrip("/")
        self.token: str | None = None

    def _headers(self) -> dict[str, str]:
        """Заголовки с токеном (если он получен)."""
        if self.token:
            return {"Authorization": f"Bearer {self.token}"}
        return {}

    def request(self, method: str, path: str, **kwargs) -> requests.Response:
        """Выполняет запрос и возвращает ответ."""
        return requests.request(
            method,
            self.base_url + path,
            headers=self._headers(),
            timeout=30,
            **kwargs,
        )

    def login(self, username: str, password: str) -> bool:
        """Аутентифицируется и сохраняет токен."""
        response = self.request(
            "POST",
            "/auth/login",
            json={"username": username, "password": password},
        )
        if response.status_code != 200:
            print("Ошибка входа:", response.json().get("detail"))
            return False
        body = response.json()
        self.token = body["access_token"]
        print(f"Вход выполнен, токен действует до {body['expires_at']} (UTC)")
        return True


class DemoApp:
    """Состояние демонстрации: клиент, список запомненных запусков."""

    def __init__(self, client: ApiClient, data_dir: Path) -> None:
        """Создаёт приложение с пустым списком запусков."""
        self.client = client
        self.data_dir = data_dir
        self.run_ids: list[int] = []

    def launch(self, task_type: str, params: dict) -> int | None:
        """Запускает задачу (не дожидаясь завершения) и запоминает id."""
        response = self.client.request(
            "POST", "/runs", json={"task_type": task_type, "params": params}
        )
        if response.status_code != 202:
            print("Не удалось запустить:", response.status_code,
                  response.text)
            return None
        run_id = response.json()["id"]
        self.run_ids.append(run_id)
        print(f"Запущена задача {task_type}, id запуска = {run_id}")
        return run_id

    def show_task_types(self) -> None:
        """Печатает доступные типы задач и схемы их параметров."""
        response = self.client.request("GET", "/task-types")
        for item in response.json():
            print(f"\n* {item['name']} — {item['title']}")
            print("  ", item["description"])
            props = item["params_schema"].get("properties", {})
            for name, spec in props.items():
                print(f"   параметр {name}: тип={spec.get('type')}, "
                      f"по умолчанию={spec.get('default')}")

    def show_statuses(self) -> None:
        """Печатает статусы всех запомненных запусков."""
        if not self.run_ids:
            print("Запусков пока нет.")
        for run_id in self.run_ids:
            response = self.client.request("GET", f"/runs/{run_id}")
            if response.status_code != 200:
                print(f"#{run_id}: ошибка {response.status_code}")
                continue
            run = response.json()
            print(f"#{run_id:<4} {run['task_type']:<14} "
                  f"{run['status']:<10} прогресс {run['progress']:.0%}")

    def show_results(self) -> None:
        """Печатает результаты завершённых запусков и пути к файлам."""
        for run_id in self.run_ids:
            response = self.client.request("GET", f"/runs/{run_id}/result")
            if response.status_code == 409:
                print(f"#{run_id}: ещё выполняется")
                continue
            body = response.json()
            print(f"\n=== Запуск #{run_id}: {body['status']} ===")
            if body.get("error"):
                print("Ошибка:", body["error"].splitlines()[0])
                continue
            data = dict(body["data"])
            if "tour" in data:
                data["tour"] = f"[{len(data['tour'])} городов]"
            print(json.dumps(data, ensure_ascii=False, indent=2))
            for file in body["files"]:
                local = self.data_dir / file["path"]
                mark = "найден" if local.exists() else "не найден"
                print(f"  файл {file['name']} ({file['size_bytes']} Б)")
                print(f"    в контейнере: /app/data/{file['path']}")
                print(f"    на хосте:     {local} ({mark})")

    def download(self, run_id: int) -> None:
        """Скачивает файлы результата запуска в папку downloads/."""
        response = self.client.request("GET", f"/runs/{run_id}/result")
        if response.status_code != 200:
            print("Результат недоступен:", response.text)
            return
        out_dir = Path("downloads") / str(run_id)
        out_dir.mkdir(parents=True, exist_ok=True)
        for file in response.json()["files"]:
            content = self.client.request("GET", file["download_url"])
            (out_dir / file["name"]).write_bytes(content.content)
            print("Сохранён", out_dir / file["name"])

    def wait_all(self, poll: float = 1.0, timeout: float = 300) -> None:
        """Ждёт завершения всех запомненных запусков, печатая статусы."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            states = [
                self.client.request("GET", f"/runs/{rid}").json()["status"]
                for rid in self.run_ids
            ]
            print("   статусы:", ", ".join(states))
            if all(state in FINAL_STATUSES for state in states):
                return
            time.sleep(poll)


def ask_float(prompt: str, default: float) -> float:
    """Запрашивает число с значением по умолчанию."""
    raw = input(f"{prompt} [{default}]: ").strip()
    return float(raw) if raw else default


def run_scenario(app: DemoApp) -> None:
    """Автоматический сценарий: несколько запусков без ожидания."""
    app.launch("busy_wait", {"duration_seconds": 6})
    app.launch("busy_wait", {"duration_seconds": 3})
    app.launch("tsp_annealing", {})
    app.launch("busy_wait", {"duration_seconds": 2, "fail_at_end": True})
    print("\nСтатусы сразу после запуска (задачи выполняются параллельно):")
    app.show_statuses()
    print("\nЖдём завершения...")
    app.wait_all()
    app.show_results()


def interactive(app: DemoApp) -> None:
    """Интерактивное меню."""
    menu = (
        "\n1. Типы задач\n2. Запустить busy_wait\n"
        "3. Запустить tsp_annealing\n4. Статусы моих запусков\n"
        "5. Результаты запусков\n6. Скачать файлы запуска\n"
        "7. Запустить 3 задачи сразу\n0. Выход"
    )
    while True:
        print(menu)
        choice = input("Выбор: ").strip()
        if choice == "1":
            app.show_task_types()
        elif choice == "2":
            seconds = ask_float("Длительность, сек", 10.0)
            app.launch("busy_wait", {"duration_seconds": seconds})
        elif choice == "3":
            app.launch("tsp_annealing", {})
        elif choice == "4":
            app.show_statuses()
        elif choice == "5":
            app.show_results()
        elif choice == "6":
            app.download(int(input("id запуска: ")))
        elif choice == "7":
            for seconds in (8, 5, 3):
                app.launch("busy_wait", {"duration_seconds": seconds})
        elif choice == "0":
            break


def main() -> None:
    """Разбирает аргументы, выполняет вход и запускает демонстрацию."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--data-dir", default="./data",
                        help="папка данных на хосте (volume контейнера)")
    parser.add_argument("--user")
    parser.add_argument("--password")
    parser.add_argument("--demo", action="store_true")
    args = parser.parse_args()

    client = ApiClient(args.url)
    username = args.user or input("Логин [demo]: ").strip() or "demo"
    password = args.password or getpass.getpass("Пароль [demo]: ") or "demo"
    if not client.login(username, password):
        return
    app = DemoApp(client, Path(args.data_dir))
    if args.demo:
        run_scenario(app)
    else:
        interactive(app)


if __name__ == "__main__":
    main()
