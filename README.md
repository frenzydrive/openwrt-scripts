# OpenWrt Scripts

## 🇷🇺 Русская версия

Набор скриптов для автоматической настройки и кастомизации роутеров на базе OpenWrt.

Этот репозиторий содержит модульные скрипты, которые упрощают выполнение распространённых задач настройки, таких как установка тем интерфейса, добавление переводов LuCI и настройка специфичных функций роутеров.

Основная цель проекта — предоставить удобную **установку популярных конфигураций OpenWrt одной командой**.

---

# Возможности

На данный момент реализованы следующие функции:

## Установка темы LuCI Argon

Автоматически устанавливает:

- luci-theme-argon  
- luci-app-argon-config  
- русский перевод страницы конфигурации Argon  

Это позволяет быстро изменить внешний вид веб-интерфейса OpenWrt.

---

## Настройка Extroot

Автоматически настраивает **Extroot** в OpenWrt для переноса overlay-раздела на внешний USB-накопитель.

Скрипт:

- проверяет текущее состояние Extroot
- устанавливает недостающие пакеты
- подготавливает и форматирует внешний накопитель
- переносит overlay на USB-накопитель
- настраивает автоматическое монтирование `/overlay`
- применяет дополнительные параметры для уменьшения износа флешки

Это позволяет расширить доступное пространство для установки пакетов и снизить нагрузку на внутреннюю память роутера.

---

## Установка плагина PassWall2 
 
Автоматически устанавливает и настраивает **PassWall2** для OpenWrt.

---

## Switch Manager для Cudy TR3000

[LuCI Switch Manager](https://github.com/frenzydrive/luci-app-switch-manager)
управляет боковым переключателем через веб-интерфейс **Система → Switch Manager**.

- Динамический список установленных приложений и VPN-интерфейсов.
- Действия ON/OFF, синхронизация при загрузке, инверсия и LED-индикация.
- Статусы выбранных целей и журнал последних событий.

Установщик выбирает пакет из [последнего релиза](https://github.com/frenzydrive/luci-app-switch-manager/releases/latest)
и проверяет SHA256. Поддерживаемые модели — Cudy TR3000 v1 и v1 U-Boot mod
(`cudy,tr3000-v1`, `cudy,tr3000-v1-ubootmod`), архитектура aarch64_cortex-a53.
Для стабильной OpenWrt 24.10 используется IPK/opkg, для 25.12 — APK/apk.
В релизе v0.2.0 пакеты собраны для 24.10.5 и 25.12.7 соответственно.
Другие ветки и модели установщик не поддерживает автоматически.

PassWall2 для отдельной установки Switch Manager не требуется.
Установка не запускает и не останавливает выбранный VPN-клиент.
После установки выбери нужную цель и действия в LuCI, затем нажми «Сохранить и применить».
При новой установке действия выключены. При обновлении сохраняется UCI-конфигурация.

**Переход со старого обработчика.** Работай через локальное LAN-подключение
и не перемещай переключатель во время установки. После успешной установки
файлы `/etc/hotplug.d/button/10-vpn-switch*` (включая резервные копии)
переносятся в отдельную папку `/etc/openwrt-scripts/switch-manager-backups/migration.*`.
Её точный путь выводится в терминале. Старое поведение PassWall2 не назначается
автоматически. Другие привязки BTN_0 не удаляются, обнаруженный конфликт останавливает миграцию.

Для отката сначала отключи действия Switch Manager в LuCI и примени настройки.
При необходимости восстанови один исходный обработчик из резервной папки в
`/etc/hotplug.d/button/`, не возвращай туда файлы `.bak.*`.
Не включай два обработчика одновременно.

---

# Структура репозитория

## assets/

Содержит файлы, которые устанавливаются на роутер.

Например:

- IPK пакеты  
- файлы переводов LuCI  
- конфигурационные скрипты  

## modules/

Скрипты установки, которые скачивают файлы из `assets` и размещают их в нужных местах системы.

Каждый модуль выполняет одну конкретную задачу.

---

# Установка

Модули можно установить напрямую из GitHub.

Расширение внутренней памяти роутера на usb флешку

```
cd /tmp && wget -O extroot.sh https://raw.githubusercontent.com/frenzydrive/openwrt-scripts/main/modules/extroot_new.sh && chmod +x extroot.sh && sh extroot.sh
```

единый установочный скрипт

```
cd /tmp && wget -O install_all.sh https://raw.githubusercontent.com/frenzydrive/openwrt-scripts/main/modules/install_all.sh && chmod +x install_all.sh && sh install_all.sh
```

Опции общего установщика (после загрузки `install_all.sh`)

```sh
sh install_all.sh --switch-only
sh install_all.sh --no-switch
sh install_all.sh --passwall-only
sh install_all.sh --argon-only
```

`--switch-only` устанавливает только Switch Manager, без изменения DNS,
часового пояса, темы и PassWall2. Без параметров Switch Manager добавляется
на поддерживаемых моделях. `--no-switch` пропускает этот модуль.
Существующие параметры `--passwall-only`, `--argon-only` и `--no-mods` сохранены.
Старая ссылка `modules/install_vpn_switch.sh` перенаправляет на новый установщик.

установка темы Argon

```
cd /tmp && wget -O install_argon.sh https://raw.githubusercontent.com/frenzydrive/openwrt-scripts/main/modules/install_argon.sh && chmod +x install_argon.sh && sh install_argon.sh
```

установка темы Proton2026
```
cd /tmp && wget -qO- https://raw.githubusercontent.com/ChesterGoodiny/luci-theme-proton2025/main/install.sh | sh
```

установка темы Proton2026 с виджетами
```
cd /tmp && wget -qO- https://raw.githubusercontent.com/ChesterGoodiny/luci-theme-proton2025/main/install.sh | WITH_DASHBOARD=1 sh
```

Установка и обновление Switch Manager (Cudy TR3000 v1)

```
cd /tmp && wget -O install_switch_manager.sh https://raw.githubusercontent.com/frenzydrive/openwrt-scripts/main/modules/install_switch_manager.sh && chmod +x install_switch_manager.sh && sh install_switch_manager.sh
```

установка Passwall2

```
cd /tmp && wget -O install_passwall2.sh https://raw.githubusercontent.com/frenzydrive/openwrt-scripts/main/modules/install_passwall2_universal.sh && chmod +x install_passwall2.sh && sh install_passwall2.sh
```

обновление Passwall2

```
cd /tmp && wget -O update_passwall2.sh https://raw.githubusercontent.com/frenzydrive/openwrt-scripts/main/modules/update_passwall2_universal.sh && chmod +x update_passwall2.sh && sh update_passwall2.sh
```

Мод для интерфейса Passwall2

```
cd /tmp && wget -O install_passwall2_mod.sh https://raw.githubusercontent.com/frenzydrive/openwrt-scripts/main/modules/install_passwall2_mod.sh && chmod +x install_passwall2_mod.sh && sh install_passwall2_mod.sh
```

---

# Планируемые возможности

Репозиторий находится в активной разработке. Планируется добавить:

- единый установочный скрипт
- автоматические скрипты настройки роутера
- системные твики OpenWrt
- дополнительные кастомизации LuCI
- помощники настройки VPN
- функции для конкретных моделей роутеров

---

# Будущий установщик одной командой

В будущем планируется поддержка установки одной командой:

```
rm -f openwrt-scripts.sh && \
wget https://raw.githubusercontent.com/frenzydrive/openwrt-scripts/main/openwrt-scripts.sh && \
chmod 755 openwrt-scripts.sh && \
sh openwrt-scripts.sh
```

Этот скрипт будет предоставлять меню установки для всех доступных модулей.

---

# Совместимость

Протестировано с:

- OpenWrt
- Cudy TR3000
- Passwall2

Работа на других роутерах возможна, но не гарантируется.

---

# License

MIT License

---

---

# 🇬🇧 English Version

A collection of scripts for automatic configuration and customization of OpenWrt-based routers.

This repository contains modular scripts that simplify common setup tasks such as installing themes, applying UI translations, and configuring router-specific features.

The goal of this project is to provide a convenient **one-command setup** for frequently used OpenWrt configurations.

---

# Features

Current functionality includes:

## LuCI Argon Theme Installation

Automatically installs:

- luci-theme-argon
- luci-app-argon-config
- Russian translation for Argon configuration page

This allows quick customization of the OpenWrt web interface.

---

## Extroot Setup

Automatically configures **Extroot** in OpenWrt to move the overlay partition to an external USB storage device.

The script:

- checks the current Extroot status
- installs missing packages
- prepares and formats the external storage device
- copies the overlay to USB storage
- configures automatic mounting of `/overlay`
- applies additional options to reduce flash wear

This makes it possible to expand the available space for package installation and reduce wear on the router's internal storage.

---

## PassWall2 Installation

Automatically installs and configures **PassWall2** for OpenWrt.

---

## Switch Manager for Cudy TR3000

[LuCI Switch Manager](https://github.com/frenzydrive/luci-app-switch-manager)
configures the side switch in **System → Switch Manager**.

- Dynamic discovery of installed applications and VPN interfaces.
- ON/OFF actions, boot synchronization, inversion and LED presets.
- Selected target status and recent event history.

The installer selects a package from the [latest release](https://github.com/frenzydrive/luci-app-switch-manager/releases/latest)
and checks its SHA256 digest. Supported boards are Cudy TR3000 v1 and v1 U-Boot mod
(`cudy,tr3000-v1`, `cudy,tr3000-v1-ubootmod`), architecture aarch64_cortex-a53.
Stable OpenWrt 24.10 uses IPK/opkg and 25.12 uses APK/apk. Release v0.2.0
was built for 24.10.5 and 25.12.7 respectively. Other branches and boards
are outside the automatic installer's compatibility range.

Standalone Switch Manager installation does not require PassWall2.
Installation does not start or stop the chosen VPN client. Open LuCI,
select a target and actions, then click Save & Apply.
Fresh installations use monitor mode. Upgrades preserve existing UCI settings.

**Legacy migration.** Use a local LAN connection and leave the switch untouched
during installation. After the new package is installed successfully,
`/etc/hotplug.d/button/10-vpn-switch*` files, including old backup copies,
are moved to `/etc/openwrt-scripts/switch-manager-backups/migration.*`.
The exact directory is printed. The old PassWall2 binding is not assigned
automatically. Other BTN_0 bindings are left untouched and detected conflicts
stop migration.

To revert, first disable Switch Manager actions in LuCI and apply the settings.
If needed, restore one original handler to `/etc/hotplug.d/button/` from the
backup directory. Never restore `.bak.*` files to the active directory or run
both handlers together.

---

# Repository Structure

## assets/

Contains files that will be installed on the router.

Examples:

- IPK packages
- LuCI translation files
- configuration scripts

## modules/

Installation scripts that download assets and deploy them to the correct locations in the system.

Each module performs one specific task.

---

# Installation

Modules can be installed directly from GitHub.

Expanding the router's internal memory using a USB flash drive

```
cd /tmp && wget -O extroot.sh https://raw.githubusercontent.com/frenzydrive/openwrt-scripts/main/modules/extroot.sh && chmod +x extroot.sh && sh extroot.sh
```

Full installer

```sh
cd /tmp && wget -O install_all.sh https://raw.githubusercontent.com/frenzydrive/openwrt-scripts/main/modules/install_all.sh && sh install_all.sh
```

Available options (after downloading the script)

```sh
sh install_all.sh --switch-only
sh install_all.sh --no-switch
sh install_all.sh --passwall-only
sh install_all.sh --argon-only
```

`--switch-only` installs Switch Manager alone, without changing DNS, timezone,
theme or PassWall2. A normal run adds Switch Manager on supported boards.
`--no-switch` skips this module. Existing `--passwall-only`, `--argon-only`
and `--no-mods` options remain available.
The old `modules/install_vpn_switch.sh` entry point forwards to the new installer.

Install Argon theme

```
cd /tmp && wget -O install_argon.sh https://raw.githubusercontent.com/frenzydrive/openwrt-scripts/main/modules/install_argon.sh && chmod +x install_argon.sh && sh install_argon.sh
```

Install Proton2026 Theme only
```
cd /tmp && wget -qO- https://raw.githubusercontent.com/ChesterGoodiny/luci-theme-proton2025/main/install.sh | sh
```

Install Proton2026 Theme with dashboard widgets
```
cd /tmp && wget -qO- https://raw.githubusercontent.com/ChesterGoodiny/luci-theme-proton2025/main/install.sh | WITH_DASHBOARD=1 sh
```

Install or update Switch Manager (Cudy TR3000 v1)

```
cd /tmp && wget -O install_switch_manager.sh https://raw.githubusercontent.com/frenzydrive/openwrt-scripts/main/modules/install_switch_manager.sh && chmod +x install_switch_manager.sh && sh install_switch_manager.sh
```

Install Passwall2

```
cd /tmp && wget -O install_passwall2.sh https://raw.githubusercontent.com/frenzydrive/openwrt-scripts/main/modules/install_passwall2.sh && chmod +x install_passwall2.sh && sh install_passwall2.sh
```

Update Passwall2

```
cd /tmp && wget -O update_passwall2.sh https://raw.githubusercontent.com/frenzydrive/openwrt-scripts/main/modules/update_passwall2.sh && chmod +x update_passwall2.sh && sh update_passwall2.sh
```

---

---

# Planned Features

This repository is under active development. Planned additions include:

- unified installation script
- automatic router setup scripts
- OpenWrt system tweaks
- additional LuCI customization
- VPN configuration helpers
- router-specific features

---

# Future One-Command Installer

The long-term goal is to support installation using a single command like:

```
rm -f openwrt-scripts.sh && \
wget https://raw.githubusercontent.com/frenzydrive/openwrt-scripts/main/openwrt-scripts.sh && \
chmod 755 openwrt-scripts.sh && \
sh openwrt-scripts.sh
```

This script will provide a menu-driven installer for all available modules.

---

# Compatibility

Tested with:

- OpenWrt
- Cudy TR3000
- Passwall2

Other routers may work but are not guaranteed.

---

# License

MIT License

---

## Installer tests / Проверка установщика

```sh
python3 -m unittest discover -s tests -v
```

Tests use a temporary filesystem and simulated package managers, downloads,
and UCI. They do not modify the host network or install real packages.
