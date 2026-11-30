# Laboratorio del curso «Administración de Linux»

[Русская версия](README.md)

Este kit lo usa el estudiante del curso de Hexlet «Administración de Linux» y funciona dentro de una Ubuntu 24.04 LTS independiente y desechable con systemd. Contiene una aplicación HTTP preparada y herramientas para preparar los estados de práctica. No es necesario escribir ni modificar código Python para completar el curso.

## Instalación

El kit se clona dentro del invitado directamente en _/opt/linux-lab_. Git y Python 3 forman parte de la imagen de Ubuntu.

```bash
sudo git clone https://github.com/hexlet-components/linux-administration-lab.git /opt/linux-lab
sudo python3 /opt/linux-lab/lab.py check environment
```

Una versión actualizada del kit se obtiene con el mismo Git.

```bash
sudo git -C /opt/linux-lab pull
```

El archivo _COURSE_LAB_ y la ubicación exacta de instalación protegen de ejecutar por accidente la preparación en otro sistema. No comprueban la existencia de una copia de seguridad. El kit está destinado únicamente a una VM de práctica que pueda recrearse.

## Preparación y comprobación

Antes de la tarea se llama a `prepare` con su slug. El comando muestra primero los objetos que va a reemplazar. Repetir la llamada recupera el estado inicial de esa tarea y puede eliminar el resultado del intento anterior.

```bash
sudo python3 /opt/linux-lab/lab.py prepare permissions
sudo python3 /opt/linux-lab/lab.py check permissions
```

El comando `check` lee el estado de los archivos, usuarios, servicios y sockets. Comprueba el contenido y los permisos independientemente del historial de comandos escritos. Si se cumplen los criterios, el comando imprime `CHECK COMPLETE` y devuelve el código 0. Ante el primer criterio incumplido, imprime `FAIL` y devuelve 1. Los comandos habituales de comprobación del sistema pueden dejar entradas en el registro del sistema.

La comprobación enumera las acciones que deben confirmarse manualmente. No demuestra el acceso SSH desde el host, la aplicación del bloqueo del firewall a una conexión nueva, la restauración de una instantánea de la VM ni el funcionamiento después de un reinicio real. Un informe no vacío solo confirma la presencia de sus observaciones; su contenido se evalúa según la tarea.

La lista de slugs está disponible en la ayuda.

```bash
python3 /opt/linux-lab/lab.py --help
python3 /opt/linux-lab/lab.py prepare --help
```

## Aplicación y procesos de práctica

La aplicación _app.py_ lee el archivo indicado por `LAB_DATA` y lo entrega mediante HTTP en `/`. La solicitud `/health` devuelve `ok` y una dirección desconocida recibe 404. `LAB_BIND` define la dirección de escucha y `LAB_PORT` el puerto. Los valores predeterminados son `127.0.0.1`, `8080` y _/var/lib/hexlet-status/message.txt_. Un error al leer el archivo o un puerto incorrecto impiden el inicio. La aplicación sirve como ejemplo de práctica y no está destinada a un servidor público.

La demostración de señales se inicia en la primera terminal del invitado después de preparar la tarea.

```bash
sudo python3 /opt/linux-lab/lab.py prepare processes-and-signals
python3 /opt/linux-lab/process_demo.py run
```

La segunda terminal permite examinar al proceso padre y al hijo por su PID en _/run/linux-lab-processes/_. El proceso hijo termina por sí solo después de 300 segundos. Las demostraciones de recursos tienen límites independientes.

```bash
sudo python3 /opt/linux-lab/lab.py demo cpu
sudo python3 /opt/linux-lab/lab.py demo stop
```

La demostración de CPU funciona durante un máximo de 120 segundos. `demo stop` termina únicamente los procesos registrados de _worker.py_ del kit instalado. La demostración del archivo eliminado abierto requiere que la imagen loop de práctica esté montada. Retiene 16 MiB durante un máximo de 300 segundos.

```bash
sudo python3 /opt/linux-lab/lab.py demo deleted-open
sudo python3 /opt/linux-lab/lab.py demo stop
```

## Alcance de los cambios

El kit utiliza sus propias cuentas `labadmin`, `labwriter`, `labviewer`, `laboperator`, `hexlet-status`, el grupo `labshared` y sus propias rutas de práctica. Conserva las claves SSH y los permisos sudo del usuario de administración `ubuntu`. La preparación de SSH conserva las claves de usuario ya instaladas.

El experimento `demo space` escribe un archivo de tamaño limitado y `demo inodes` crea una cantidad limitada de archivos vacíos hasta el ENOSPC esperado. Ambos comprueban el archivo de respaldo y utilizan únicamente _/mnt/linux-lab-data/trash_. Se describen en la tarea sobre el espacio en disco.

La preparación de la tarea `file-system` reemplaza el archivo normal _/var/lib/linux-lab/disk.img_ de 128 MiB. La preparación de `disk-usage` y `persistent-mounts` además crea ext4 y monta ese archivo en _/mnt/linux-lab-data_. Antes de escribir datos desechables se comprueba el archivo de respaldo del dispositivo loop. No se formatean dispositivos del sistema. De _/etc/fstab_ solo se elimina la entrada de ese archivo de práctica y su punto de montaje.

La preparación de `dns` reemplaza únicamente la línea de _/etc/hosts_ con la marca `# linux-lab-dns`. La preparación de `firewall` instala UFW si falta y conserva las reglas existentes. La preparación de `supervisor` habilita e inicia el servicio cron del paquete. APT instala las dependencias necesarias para los paquetes. La preparación de `system-updates` instala `unattended-upgrades` y `needrestart` si faltan, sin una actualización general del sistema ni un cambio en la política de mantenimiento.

Los comandos `break` y `reset` corresponden únicamente al servicio propio y reemplazan su configuración, sus datos y su unidad. No restauran toda la VM. Antes de los experimentos con el arranque, SSH y el firewall, el curso exige un procedimiento de reversión probado en el host.
