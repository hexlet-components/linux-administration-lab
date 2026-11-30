# AGENTS.md

Репозиторий создан из шаблона `hexlet-components/component-template`. Шаблон ставит общий слой проверок из [dev-quality-gates](https://github.com/mokevnin/dev-quality-gates): mise, hk, commitlint, rumdl, typos, lychee, jactionlint и betterleaks. Проверки под стек репозитория шаблон не знает, их добавляет первая настройка.

## Комплект

Код комплекта выполняется в госте Ubuntu 24.04 от root и ставится в _/opt/linux-lab_ клоном этого репозитория, поэтому он остаётся на стандартной библиотеке Python 3.12 без зависимостей. Имена заданий, учебные пути и аккаунты, вывод `check` и метка `COURSE_LAB` используются в уроках курса `linux_administration_course` из hexlet-exercise-kit и меняются вместе с ними. Поведение каждой команды описано в `docs/CONTRACT.md`.

`mise run test` запускает smoke-тесты из `tests/`, они систему не меняют. `prepare` и `check` проверяются только в расходной VM. Перед завершением правки проходит `mise run check`.
