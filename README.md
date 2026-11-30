<div align="center">

<a href="https://hexlet.io/?utm_source=github&utm_medium=link&utm_campaign=linux-administration-lab">
    <picture>
        <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/Hexlet/brand-assets/master/images/svg/hexlet_wordmark_white_rus.svg">
        <img src="https://raw.githubusercontent.com/Hexlet/brand-assets/master/images/svg/hexlet_wordmark_primary_rus.svg" alt="Хекслет" height="64">
    </picture>
</a>

# Учебная лаборатория курса «Администрирование Linux»

[![CI](https://github.com/hexlet-components/linux-administration-lab/actions/workflows/main.yml/badge.svg)](https://github.com/hexlet-components/linux-administration-lab/actions/workflows/main.yml)
[![Check](https://github.com/hexlet-components/linux-administration-lab/actions/workflows/check.yml/badge.svg)](https://github.com/hexlet-components/linux-administration-lab/actions/workflows/check.yml)

</div>

[Versión en español](README.es.md)

Компонент создаёт и поддерживает команда [Хекслета](https://hexlet.io/?utm_source=github&utm_medium=link&utm_campaign=linux-administration-lab), образовательного проекта.

Комплект нужен студенту курса Хекслета [«Администрирование Linux»](https://ru.hexlet.io/courses/linux-administration). Он работает внутри отдельной расходной Ubuntu 24.04 LTS с systemd и содержит готовое HTTP-приложение и подготовку учебных состояний. Для прохождения курса код Python писать и изменять не требуется. Уроки ссылаются на имена заданий, пути в _/opt/linux-lab_, учебные аккаунты и вывод `check`, поэтому их изменение расходится с текстом курса.

## Установка

Комплект клонируется внутри гостя сразу в _/opt/linux-lab_. Git и Python 3 входят в образ Ubuntu.

```bash
sudo git clone https://github.com/hexlet-components/linux-administration-lab.git /opt/linux-lab
sudo python3 /opt/linux-lab/lab.py check environment
```

Обновлённый комплект забирается той же командой Git.

```bash
sudo git -C /opt/linux-lab pull
```

Файл _COURSE_LAB_ и точное место установки защищают от случайного запуска подготовки на другой системе. Они не проверяют наличие резервной копии. Комплект предназначен только для учебной VM, которую можно пересоздать.

## Подготовка и проверка

Перед заданием вызывается `prepare` с его слагом. Команда сначала показывает объекты, которые она заменяет. Повторный вызов возвращает исходное состояние этого задания и может убрать результат предыдущей попытки.

```bash
sudo python3 /opt/linux-lab/lab.py prepare permissions
sudo python3 /opt/linux-lab/lab.py check permissions
```

Команда `check` читает состояние файлов, пользователей, служб и сокетов. Она проверяет содержимое и права независимо от истории набранных команд. При выполненных критериях команда выводит `CHECK COMPLETE` и возвращает код 0. При первом невыполненном критерии она выводит `FAIL` и возвращает 1. Обычные системные команды проверки могут оставить записи в системном журнале.

Проверка перечисляет действия, которые нужно подтвердить вручную. Она не доказывает вход по SSH с хоста, применение запрета firewall к новому соединению, восстановление снимка VM или работу после настоящей перезагрузки. Непустой отчёт подтверждает только наличие ваших наблюдений, его содержание оценивается по заданию.

Список слагов доступен в справке.

```bash
python3 /opt/linux-lab/lab.py --help
python3 /opt/linux-lab/lab.py prepare --help
```

## Приложение и учебные процессы

Приложение _app.py_ читает файл, заданный `LAB_DATA`, и отдаёт его по HTTP на `/`. Запрос `/health` возвращает `ok`, неизвестный адрес получает 404. `LAB_BIND` задаёт адрес прослушивания, `LAB_PORT` задаёт порт. Значения по умолчанию равны `127.0.0.1`, `8080` и _/var/lib/hexlet-status/message.txt_. Ошибка чтения файла или некорректный порт мешает запуску. Приложение служит учебным примером и не предназначено для публичного сервера.

Демонстрация сигналов запускается в первом гостевом терминале после подготовки задания.

```bash
sudo python3 /opt/linux-lab/lab.py prepare processes-and-signals
python3 /opt/linux-lab/process_demo.py run
```

Второй терминал позволяет исследовать родителя и дочерний процесс по PID в _/run/linux-lab-processes/_. Дочерний процесс завершается сам через 300 секунд. Демонстрации ресурсов ограничены отдельно.

```bash
sudo python3 /opt/linux-lab/lab.py demo cpu
sudo python3 /opt/linux-lab/lab.py demo stop
```

Демонстрация CPU работает не более 120 секунд. `demo stop` завершает только записанные процессы _worker.py_ из установленного комплекта. Демонстрация удалённого открытого файла требует подключённого учебного loop-образа. Она удерживает 16 MiB не более 300 секунд.

```bash
sudo python3 /opt/linux-lab/lab.py demo deleted-open
sudo python3 /opt/linux-lab/lab.py demo stop
```

## Границы изменений

Комплект использует собственные аккаунты `labadmin`, `labwriter`, `labviewer`, `laboperator`, `hexlet-status`, группу `labshared` и собственные учебные пути. Он сохраняет SSH-ключи и права sudo пользователя `ubuntu`. Подготовка SSH сохраняет уже установленные пользовательские ключи.

Опыт `demo space` записывает ограниченный файл, а `demo inodes` создаёт ограниченное число пустых файлов до ожидаемого ENOSPC. Оба проверяют backing file и используют только _/mnt/linux-lab-data/trash_. Они описаны в задании про место на диске.

Подготовка задания `file-system` заменяет regular file _/var/lib/linux-lab/disk.img_ размером 128 MiB. Подготовка `disk-usage` и `persistent-mounts` дополнительно создаёт ext4 и монтирует этот файл в _/mnt/linux-lab-data_. Проверка backing file loop-устройства предшествует записи расходных данных. Форматирование системных устройств не выполняется. Из _/etc/fstab_ удаляется только запись этого учебного файла и его точки монтирования.

Подготовка `dns` заменяет только строку _/etc/hosts_ с меткой `# linux-lab-dns`. Подготовка `firewall` устанавливает UFW при его отсутствии и оставляет существующие правила. Подготовка `supervisor` включает и запускает пакетную службу cron. Нужные пакетам зависимости устанавливает APT. Подготовка `system-updates` устанавливает недостающие `unattended-upgrades` и `needrestart`, без общего обновления системы и смены политики обслуживания.

Команды `break` и `reset` относятся только к собственной службе и заменяют её конфигурацию, данные и unit. Они не восстанавливают всю VM. Перед опытами с загрузкой, SSH и firewall курс требует испытанного способа отката на хосте.

## Разработка

Что делает каждая команда `prepare` и `check`, описано в [контракте заданий](docs/CONTRACT.md). Сквозной прогон всех заданий в Ubuntu 24.04 записан в [отчёте авторского прогона](docs/AUTHOR_REPORT.md). Изменение задания сверяется с контрактом и уроком, который на него ссылается.

```sh
mise run setup
mise run test
```

`mise run test` гоняет smoke-тесты, которые систему не меняют. Это справка `lab.py`, отказ защиты вне учебной VM, ответы `app.py` и компиляция скриптов под Python 3.12. Сами `prepare` и `check` проверяются только в расходной VM. `make <задача>` вызывает ту же задачу mise.

## Проверки

`mise run check` гоняет тот же набор, что CI. Это разметка, опечатки, ссылки, workflows, ruff с правилами авторского прогона и ty.
