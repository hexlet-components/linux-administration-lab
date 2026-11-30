# Учебный комплект Linux

Команды выполняются внутри расходной Ubuntu 24.04 LTS от root. Комплект установлен в `/opt/linux-lab`, рядом с `lab.py` находится файл `COURSE_LAB`. Команда `prepare` печатает список заменяемых учебных объектов до изменения. Она возвращает исходное состояние конкретного задания. Команда `check` читает состояние и возвращает 0 при успехе, 1 при невыполненном критерии. Она не меняет файлы и службы. Проверки хостового SSH, снимка VM и внешнего firewall выполняет учащийся отдельно.

```text
sudo python3 /opt/linux-lab/lab.py prepare <slug>
sudo python3 /opt/linux-lab/lab.py check <slug>
sudo python3 /opt/linux-lab/lab.py break <case>
sudo python3 /opt/linux-lab/lab.py reset <case>
sudo python3 /opt/linux-lab/lab.py demo cpu
sudo python3 /opt/linux-lab/lab.py demo deleted-open
sudo python3 /opt/linux-lab/lab.py demo stop
```

| Слаг | prepare | check |
| --- | --- | --- |
| intro | Только сведения о среде | Версия Ubuntu и PID 1 |
| environment | Только сведения о среде | Ubuntu 24.04, systemd PID 1 |
| filesystem-navigation | Создаёт app.env/current.env, message.txt, layout.log, /run/linux-lab-layout/session.txt и /tmp/linux-lab-layout.tmp; ubuntu-owned /srv/linux-lab/layout с incoming/destination/description.txt | Шесть файлов в destination/{etc,var-lib,var-log,run,tmp,srv} совпадают с incoming; destination/etc/current.env имеет относительную цель app.env; /run не требуется после reboot |
| users-and-groups | Не создаёт целевые аккаунты | labadmin home /home/labadmin, bash, main group labadmin, дополнительные sudo+labshared, локальный пароль P для sudo; hexlet-status home /var/lib/hexlet-status, nologin, locked, без sudo/labshared |
| permissions | Создаёт prerequisite аккаунты; message.txt root:hexlet-status0640, parent root:root0700; shared root:root0755 пустой | Сервис читает data, не пишет в parent; viewer не читает; shared root:labshared2770, note.txt labwriter:labshared0660, drafts labwriter:labshared2770 |
| sudo | Создаёт locked laboperator вне sudo; удаляет только /etc/sudoers.d/linux-lab | После опыта разрешение отозвано, оба id вызова запрещены, visudo -c успешен, ubuntu сохраняет sudo; временное разрешение проверяется вручную |
| packages | Создаёт ubuntu-owned /srv/linux-lab/packages, без установки пакетов | lsof+cron installed, joe purged и /etc/joe/joerc отсутствует, report.txt непустой |
| system-updates | Создаёт ubuntu-owned /srv/linux-lab/system-updates; ставит отсутствующие unattended-upgrades+needrestart, без upgrade и смены политики | dpkg --audit чист, unattended-upgrades installed, report.txt непустой; reboot marker информационный |
| processes-and-signals | Останавливает только свои process_demo.py; создаёт ubuntu-owned /run/linux-lab-processes и /srv/linux-lab/processes; очищает pid/events/report | Активных process_demo.py нет, report.txt непустой; наблюдения сигналов проверяются вручную |
| supervisor | Ставит недостающий cron, unmask+enable --now, ubuntu-owned /srv/linux-lab/supervisor | cron active+enabled, report.txt непустой; reboot вручную |
| logging | Создаёт отказ `hexlet-log-demo.service`, app указывает на отсутствующий `/srv/linux-lab/missing.txt` | Служба failed, журнал содержит Startup failed и отсутствующий путь, /srv/linux-lab/logging/report.txt непустой |
| network-basics | Только сведения о среде | Есть loopback и маршрут по умолчанию |
| dns | Добавляет собственную маркированную запись `192.0.2.10 status.lab.invalid` в `/etc/hosts` | Имя status.lab.invalid разрешается в 127.0.0.1 |
| network-tools | Служебный пользователь+данные+конфиг; останавливает свой unit, app не запускает | Foreground app слушает 0.0.0.0:8080, GET / и /health отвечают ожидаемыми данными; host access вручную |
| ssh | Создаёт labadmin и `.ssh`, устанавливает OpenSSH при отсутствии | authorized_keys содержит валидный Ed25519 key, права 700/600 и владельцы labadmin, sshd -t, learner-owned ssh-note.txt непустой; вход с хоста проверяется вручную |
| ssh-access | Сохраняет пользовательские ключи, готовит sshd и account | sshd -t, права `.ssh`, effective maxauthtries3 для labadmin и отсутствие fingerprint /home/ubuntu/linux-admin_ed25519.pub среди authorized_keys; новый отказ с хоста проверяется вручную |
| application-service | Обеспечивает prerequisite service user; удаляет собственные app.env/message.txt, пустые каталоги и unit | hexlet-status active+enabled, User/Group/UMask/EnvironmentFile, владельцы и режимы файлов, socket0.0.0.0:8080, HTTP |
| firewall | Создаёт работающую службу с bind 0.0.0.0; ufw устанавливается, правила не меняются | UFW активен, разрешены 22/tcp и 8080/tcp; внешний запрет/разрешение проверяются вручную |
| monitoring | Готовит приложение; образец OOM в /opt/linux-lab/samples/oom.txt явно обозначен как illustrative | Приложение работает; свой CPU worker уже остановлен |
| file-system | Убирает только своё монтирование/строку fstab, создаёт пустой regular file `/var/lib/linux-lab/disk.img` 128 MiB | Образ ext4 подключён в `/mnt/linux-lab-data`, файл message.txt содержит `Storage survives remount` |
| disk-usage | Готовит ext4 в 128 MiB loop-образе, монтирует; создаёт расходные `filler.bin` 48 MiB и `/mnt/linux-lab-data/trash` | filler/trash/deleted.bin удалены, demo-процесс закрыт, больше половины блоков доступно |
| persistent-mounts | Готовит ext4 loop-образ с message.txt, монтирует, удаляет только свою строку fstab | findmnt --verify, образ подключён, ровно одна запись с loop и nofail |
| backups | Готовит работающую службу, `/var/backups/linux-lab`, неизменяемые `/srv/linux-lab/inputs` | status.tar содержит конфиг/данные, сохранённые содержимое UID/GID/mode соответствуют исходникам |
| restore | Готовит исходную службу и копию status.tar, удаляет только message.txt и останавливает службу | message.txt восстановлен, содержимое/владелец/права верны, HTTP работает |
| schedulers | Готовит работающую службу и неизменяемые inputs; убирает только hexlet-backup.service/.timer | oneshot и timer валидны, таймер включён/активен, archive inputs.tar содержит исходный файл |
| troubleshooting | Готовит исправную службу и копию status.tar | HTTP, права, конфиг и данные исправны |

Проверки перечисляют пределы автоматизации, поэтому успешный `check` не заменяет чек-лист задания.

Cases `configuration`, `data-permissions`, `bind-address`, `missing-data` готовят одну неисправность собственной службы. Команда `break` сначала создаёт исправное независимое состояние и резервную копию. Команда `reset` возвращает исправный учебный набор. Она заменяет app.env, message.txt и свой unit, поэтому пользовательские изменения в этих файлах исчезнут. Учебные аккаунты сохраняются.

Демонстрация CPU длится не более 120 секунд. Демонстрация удалённого открытого файла держит 16 MiB не более 300 секунд и требует подтверждённого loop-монтирования. Команда `demo stop` завершает только записанные PID, у которых командная строка содержит установленный `worker.py`. Пакеты устанавливаются только для заданий, которым они нужны. Команды никогда не меняют SSH-ключи пользователя ubuntu, его sudo, системный диск или глобальную политику UFW.

Для итоговой практики opaque aliases сопоставлены служебно. incident-1=data-permissions, incident-2=configuration, incident-3=bind-address, incident-4=missing-data. Вывод break печатает только переданное имя, без раскрытия конкретного дефекта.

Команда `python3 /opt/linux-lab/process_demo.py run` запускает родителя и child, PID сохраняются в _/run/linux-lab-processes/parent.pid_ и _/run/linux-lab-processes/child.pid_. Child HUP логирует и продолжает, TERM завершает с кодом0, KILL родитель показывает как сигнал. TERM родителя оставляет child жить с другим PPID. Child ограничен300с.

Дополнительные ограниченные опыты `demo space` и `demo inodes` проверяют backing file loop и записывают только в /mnt/linux-lab-data/trash до ожидаемого ENOSPC. Пределы составляют 128 MiB записи и 32768 пустых файлов. Фактическая проверка дала Avail0 при опыте space, затем IFree0 при45MiB доступных блоков в опыте inodes.
