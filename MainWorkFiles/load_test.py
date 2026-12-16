import argparse
import json
import math
import random
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

def main():
      parser = argparse.ArgumentParser()
      parser.add_argument("url")
      parser.add_argument("total", nargs="?", type=int, default=200)
      parser.add_argument("workers", nargs="?", type=int, default=10)
      parser.add_argument("host", nargs="?")
      args = parser.parse_args()
      if not 1 <= args.total <= 500001 or args.workers < 1:
             parser.error("Нужно от 1 до 500001 запросов и положительное число потоков.")
      start = random.randint(0, 1000000 - 2 * (args.total - 1))
      headers = {"Content-Type": "application/json"}
      if args.host:
             headers["Host"] = args.host

      def send(index):
             body = json.dumps({"number": start + 2 * index}).encode()
             request = Request(args.url, data=body, headers=headers)
             begin = time.perf_counter()
             try:
                   with urlopen(request, timeout=15) as response:
                          response.read()
                          result = response.status
             except HTTPError as error:
                   result = error.code
                   error.close()
             except (URLError, OSError) as error:
                   result = type(error).__name__
             return result, time.perf_counter() - begin

      begin = time.perf_counter()
      with ThreadPoolExecutor(max_workers=args.workers) as pool:

             results = list(pool.map(send, range(args.total)))
      elapsed = time.perf_counter() - begin
      times = sorted(duration for _, duration in results)
      print(f"Адрес: {args.url}, первое число: {start}, шаг: 2")
      print(f"Запросов: {args.total}, параллельность: {args.workers}")
      print("Ответы:", dict(Counter(code for code, _ in results)))
      print(f"Всего: {elapsed:.3f} с, {args.total / elapsed:.1f} запросов/с")
      print(f"Среднее: {sum(times) / len(times):.3f} с, "

                f"p95: {times[math.ceil(0.95 * len(times)) - 1]:.3f} с, "
                f"максимум: {times[-1]:.3f} с")

if __name__ == "__main__":
      main()
