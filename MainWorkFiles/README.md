# Финальное задание. Python и PostgreSQL в Kubernetes

Скопируйте папку `final` целиком в домашний каталог на Ubuntu, например в `~/rvs-final`. Команды ниже выполняются в Bash из этой папки. Понадобятся Python 3, Docker для сборки и kubectl с доступом через VPN к учебному кластеру. Если собираете образ на другом компьютере, туда достаточно перенести первые четыре файла из таблицы.

| Файл относительно ~/rvs-final | Для чего нужен |
|---|---|
| app.py | HTTP-сервер. Docker скопирует его в /app/app.py |
| requirements.txt | Драйвер PostgreSQL для образа |
| Dockerfile | Инструкция сборки |
| .dockerignore | Ограничивает набор файлов для сборки |
| create_secret.py | Запустите на машине с kubectl для создания Secret |
| k8s/postgres.yaml | PostgreSQL, внутренний Service и каталог данных на выбранной ноде |
| k8s/app.yaml | Настройки приложения, Deployment и внешний доступ через NodePort |
| k8s/ingress.yaml | Маршрут Traefik по имени сайта |
| load_test.py | Запустите на клиенте, с которого доступен HTTP-адрес |

### 1. Подставьте свои значения

Выполните `cd ~/rvs-final`, затем `kubectl get nodes -o wide -L kubernetes.io/hostname`. Найдите свою готовую ноду, значение её метки hostname и доступный по VPN IP.

- В `k8s/postgres.yaml` замените `node-NN` значением метки. В пути `/var/lib/student-NN-postgres` укажите собственный отдельный каталог для новой базы. Kubernetes создаст его на указанной ноде. Файлы проекта туда копировать не требуется.
- В `k8s/app.yaml` замените `your-login/myapp:3.0` полным именем своего публичного образа. Порт приложения в комплекте — 8000, порт Service — 80.
- В `k8s/ingress.yaml` замените `student-NN.local` своим согласованным именем сайта. Проверьте класс командой `kubectl get ingressclass` и при необходимости замените `traefik`.

### 2. Соберите образ и разверните проект

В первых двух строках задайте свой namespace и то же имя образа, которое записали в app.yaml.

```bash
NS=student-NN
IMAGE=your-login/myapp:3.0
docker login
docker build -t "$IMAGE" .
docker push "$IMAGE"
kubectl get namespace "$NS"
```

Если namespace ещё нет и по правилам курса вы создаёте его сами, выполните `kubectl create namespace "$NS"`. Для новой базы один раз создайте Secret. Скрипт запросит имя базы, имя пользователя и пароль. При повторном развёртывании с той же базой используйте её существующий Secret.

```bash
python3 create_secret.py "$NS"
kubectl -n "$NS" apply -f k8s/postgres.yaml
kubectl -n "$NS" rollout status deployment/postgres --timeout=180s
kubectl -n "$NS" apply -f k8s/app.yaml -f k8s/ingress.yaml
kubectl -n "$NS" rollout status deployment/application --timeout=180s
kubectl -n "$NS" get pods,svc,ingress -o wide
```

### 3. Проверьте результат

Укажите доступный IP ноды. Следующие четыре команды curl рассчитаны на пустую базу. Первый запрос сохраняет 20 и возвращает 21 (HTTP 200). Повтор получает 409. Для 19 тоже ожидается 409, поскольку 20 уже сохранено. Для значения вне диапазона ожидается 400.

```bash
read -rp 'IP ноды: ' NODE_IP
PORT=$(kubectl -n "$NS" get svc application -o jsonpath='{.spec.ports[0].nodePort}')
URL="http://$NODE_IP:$PORT"
curl -i "$URL/increment" -H 'Content-Type: application/json' -d '{"number":20}'
curl -i "$URL/20"
curl -i "$URL/19"
curl -i "$URL/increment" -H 'Content-Type: application/json' -d '{"number":1000001}'
kubectl -n "$NS" logs deployment/application --tail=20
```

Для отдельной проверки Ingress введите адрес HTTP-входа **контроллера Traefik** с портом, если он нестандартный, и имя сайта из ingress.yaml. При тех же данных ожидается 409 с текстом о повторе числа 20.

```bash
read -rp 'Адрес Traefik (http://адрес:порт): ' INGRESS_URL
read -rp 'Имя сайта: ' SITE
curl -i -H "Host: $SITE" "$INGRESS_URL/20"
```

Для проверки сохранности данных в своём учебном namespace перезапустите PostgreSQL через `kubectl -n "$NS" rollout restart deployment/postgres`, дождитесь готовности командой из шага 2 и повторите `curl -i "$URL/20"`. Ответ 409 подтверждает, что запись сохранилась.

Для нагрузочной проверки согласуйте размер серии. Пример из методички — `python3 load_test.py "$URL/increment" 200 10`. Скрипт отправляет 200 разных чисел в 10 потоках и печатает коды ответов, скорость и время. На пустой базе ожидаются 200 успешных ответов. Предыдущие записи могут дать 409. Для сдачи проверьте доступ также с компьютера преподавателя через VPN.
