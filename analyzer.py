import argparse
import glob
import os
import re
import sys
from pathlib import Path


def find_latest_report() -> str | None:
    patterns = [
        "utils/test results/*.txt",
        "test results/*.txt",
        "*.txt",
    ]
    candidates = []
    for pattern in patterns:
        for path in glob.glob(pattern):
            try:
                with open(path, "r", encoding="utf-8", errors="ignore") as f:
                    head = f.read(300)
                if "ZAPRET TEST REPORT" in head:
                    candidates.append(path)
            except OSError:
                continue
    if not candidates:
        return None
    return max(candidates, key=os.path.getmtime)


def parse_report(file_path: str) -> list[dict]:
    text = Path(file_path).read_text(encoding="utf-8", errors="ignore")
    blocks = re.split(r"(?=^Config:\s+)", text, flags=re.MULTILINE)
    results = []

    for block in blocks:
        header = re.match(r"^Config:\s+(.+?)\s+\(Type:\s+(.+?)\)", block)
        if not header:
            continue

        config_name = header.group(1).strip()
        config_type = header.group(2).strip()
        ok_count = len(re.findall(r":OK\b", block))
        err_count = len(re.findall(r":ERROR\b", block))
        unsup_count = len(re.findall(r":UNSUP\b", block))
        timeouts = len(re.findall(r"Ping:\s+Timeout", block))

        pings = [int(p) for p in re.findall(r"Ping:\s+(\d+)\s+ms", block)]
        avg_ping = round(sum(pings) / len(pings)) if pings else 9999

        yt_web = "OK" if re.search(r"YouTubeWeb\s+:\s+HTTP:OK\s+TLS1\.2:OK\s+TLS1\.3:OK", block) else "FAIL"
        discord = "OK" if re.search(r"DiscordMain\s+:\s+HTTP:OK\s+TLS1\.2:OK\s+TLS1\.3:OK", block) else "FAIL"

        # Рейтинг: +10 за OK, -15 за ERROR, -20 за Timeout
        score = (ok_count * 10) - (err_count * 15) - (timeouts * 20)

        results.append({
            "name": config_name,
            "type": config_type,
            "score": score,
            "ok": ok_count,
            "err": err_count,
            "unsup": unsup_count,
            "timeout": timeouts,
            "ping": avg_ping,
            "yt": yt_web,
            "dc": discord,
        })

    return sorted(results, key=lambda x: (-x["score"], x["ping"]))


def print_table(results: list[dict], source_file: str) -> None:
    if not results:
        print("Не удалось найти конфигурации в файле отчёта.")
        return

    print(f"\nФайл отчёта: {source_file}")
    print(f"{'МЕСТО':<6} | {'КОНФИГ':<26} | {'ОЧКИ':<6} | {'OK':<4} | {'ERR':<4} | {'YT':<4} | {'DC':<4} | {'СР. ПИНГ'}")
    print("-" * 86)

    for idx, r in enumerate(results, 1):
        medal = "#1" if idx == 1 else "#2" if idx == 2 else "#3" if idx == 3 else f"#{idx}"
        ping_str = f"{r['ping']} ms" if r["ping"] < 9999 else "N/A"
        print(
            f"{medal:<6} | {r['name']:<26} | {r['score']:<6} | "
            f"{r['ok']:<4} | {r['err']:<4} | {r['yt']:<4} | {r['dc']:<4} | {ping_str}"
        )

    best = results[0]
    print(f"\nРекомендуемый конфиг: {best['name']} (Очки: {best['score']}, Средний пинг: {best['ping']} ms)\n")


def export_markdown(results: list[dict], out_path: str) -> None:
    lines = [
        "# Результаты анализа Zapret Test Report\n",
        "| Место | Конфиг | Очки | OK | ERR | YouTube Web | Discord | Ср. пинг |",
        "| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for idx, r in enumerate(results, 1):
        ping_str = f"{r['ping']} ms" if r["ping"] < 9999 else "N/A"
        lines.append(
            f"| #{idx} | `{r['name']}` | **{r['score']}** | {r['ok']} | {r['err']} | {r['yt']} | {r['dc']} | {ping_str} |"
        )
    Path(out_path).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Markdown-отчёт сохранён в: {out_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Анализатор отчётов тестирования Zapret")
    parser.add_argument("report", nargs="?", help="Путь к .txt файлу отчёта (опционально: ищет сам)")
    parser.add_argument("--md", help="Сохранить таблицу результатов в Markdown-файл")
    args = parser.parse_args()

    report_path = args.report or find_latest_report()
    if not report_path or not os.path.exists(report_path):
        print("Файл отчёта не найден. Укажите путь вручную: python analyzer.py report.txt")
        sys.exit(1)

    results = parse_report(report_path)
    print_table(results, report_path)

    if args.md:
        export_markdown(results, args.md)


if __name__ == "__main__":
    main()
