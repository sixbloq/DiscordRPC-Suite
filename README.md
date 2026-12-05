# Discord RPC Suite

Rich Presence ligero y configurable para Discord en **Windows y Linux**. Permite mostrar
imágenes, mensajes rotativos, reglas por aplicación y variables dinámicas desde una interfaz
oscura; el servicio que queda en segundo plano no tiene ventana y consume unos 20–25 MB de RAM.

La interfaz solo se abre cuando quieres cambiar algo. El servicio sigue corriendo, recarga la
configuración automáticamente y arranca con el sistema si lo activas.

---

## Tabla de contenidos

- [Características](#características)
- [Cómo funciona](#cómo-funciona)
- [Requisitos](#requisitos)
- [Instalación](#instalación)
- [Primeros pasos](#primeros-pasos)
- [La interfaz](#la-interfaz)
- [Variables](#variables)
- [Reglas por aplicación](#reglas-por-aplicación)
- [Imágenes, botones y límites de Discord](#imágenes-botones-y-límites-de-discord)
- [Datos y archivos](#datos-y-archivos)
- [Respaldo y traslado](#respaldo-y-traslado)
- [Inicio automático](#inicio-automático)
- [Discord por Snap o Flatpak](#discord-por-snap-o-flatpak)
- [Solución de problemas](#solución-de-problemas)
- [Desinstalación](#desinstalación)
- [Estructura del proyecto](#estructura-del-proyecto)
- [Desarrollo](#desarrollo)
- [Limitaciones conocidas](#limitaciones-conocidas)
- [Licencia](#licencia)

---

## Características

- **Servicio sin ventana**: se ejecuta en segundo plano y no necesita la interfaz abierta.
- **Recarga en caliente**: al guardar cambios, el servicio los aplica en segundos sin reiniciarse.
- **Mensajes rotativos**: alterna varias líneas cada cierto intervalo (mínimo 15 s).
- **Reglas por aplicación**: cambia la presencia según los procesos abiertos.
- **Variables dinámicas**: hora, fecha, día, aplicación activa, uptime, CPU y RAM.
- **Vista previa en vivo**: imita la tarjeta de Discord mientras editas.
- **Pausa rápida**: oculta la presencia sin detener el servicio.
- **Respaldo**: exporta e importa toda la configuración en JSON.
- **Inicio automático**: registro de Windows o `.desktop` en Linux.
- **Multiplataforma**: Discord nativo, Snap y Flatpak (Flatpak no probado).
- **Sin dependencias de interfaz**: la GUI usa Tkinter, incluido en Python.

---

## Cómo funciona

```text
┌────────────────┐   guarda    ┌──────────────┐   lee    ┌──────────────────┐
│ gui.py (Tk)    │ ──────────→ │ config.json  │ ───────→ │ presence.py      │
│ ventana        │             └──────────────┘          │ servicio oculto  │
└────────────────┘                                       └────────┬─────────┘
        ▲                                                         │ IPC
        │ lee                                                     ▼
┌────────────────┐                                         ┌──────────────┐
│ status.json    │ ←────────────────────────────────────── │   Discord    │
│ estado y PID   │                                         │  (escritorio)│
└────────────────┘                                         └──────────────┘
```

La interfaz no mantiene la conexión de Rich Presence: solo escribe la configuración, lee el
estado que publica el servicio y, si hay internet, consulta los datos públicos de tu
aplicación para mostrar nombres e imágenes. Por eso puedes cerrar la ventana y la presencia
sigue activa.

---

## Requisitos

| | Requisito |
|---|---|
| **Sistema** | Windows 10/11 o Linux con entorno gráfico |
| **Python** | 3.9 o superior |
| **Discord** | Aplicación de escritorio abierta (no funciona desde el navegador) |
| **Linux** | `tkinter` para la interfaz |

Paquetes de `tkinter` en Linux:

```bash
# Debian / Ubuntu
sudo apt install python3-tk python3-venv

# Fedora
sudo dnf install python3-tkinter

# Arch
sudo pacman -S tk
```

Las dependencias de Python (`pypresence`, `psutil` y `Pillow`) se instalan solas en el
entorno virtual la primera vez que ejecutas el lanzador.

---

## Instalación

### Windows

1. Instala Python desde [python.org](https://www.python.org/downloads/) marcando
   **Add python.exe to PATH**.
2. Descomprime el proyecto en una carpeta fija.
3. Haz doble clic en `run_windows.bat`.

### Linux

```bash
chmod +x run_linux.sh
./run_linux.sh
```

El lanzador comprueba `python3` y `tkinter`, crea `.venv` si no existe, instala las
dependencias y abre la interfaz.

> La primera ejecución tarda un poco más porque prepara el entorno virtual. Después es
> instantánea.

---

## Primeros pasos

1. Entra en el [Developer Portal](https://discord.com/developers/applications) y crea una
   **New Application**. El nombre será el que aparezca como “Jugando a…”.
2. Copia el **Application ID**.
3. En *Rich Presence → Art Assets*, sube las imágenes que quieras usar.
4. Abre la interfaz, pega el Application ID y configura mensajes, imágenes y reglas.
5. Ve a **Sistema → Instalar e iniciar**.

La primera vez, *Instalar e iniciar* guarda la configuración, activa el inicio automático e
inicia el servicio. A partir de ahí puedes cerrar la interfaz.

Para cambiar algo, vuelve a abrirla, edita y pulsa **Guardar**; el servicio recarga la
configuración en unos segundos.

---

## La interfaz

### Vista previa

Panel derecho con una tarjeta que imita cómo se ve tu presencia en Discord: imágenes, textos,
botones y tiempo transcurrido. Se actualiza mientras escribes. Si seleccionas un mensaje o una
regla, la vista previa muestra ese elemento en lugar de la rotación.

### General

- Application ID (se valida y se consultan tus assets).
- Imagen grande y pequeña, con sus textos.
- Intervalo de rotación y tiempo transcurrido.
- Hasta 2 botones con texto y URL.

### Mensajes

Lista de mensajes que rotan en orden. Puedes agregar, editar, **duplicar**, eliminar y
reordenar. Cada mensaje tiene dos líneas: `details` y `state`.

### Reglas

Presencia automática según las aplicaciones abiertas. Incluye un selector de procesos activos
y plantillas para VS Code, Unity, VRChat, Albion Online, OBS y Wireshark. También se pueden
duplicar reglas.

### Sistema

- Estado de las dependencias.
- Estado real del servicio y de la conexión con Discord.
- Qué se está mostrando ahora mismo.
- Estado del inicio automático.
- Instalación, control manual, registro y carpeta de configuración.
- **Exportar / Importar configuración**.

### Pausa rápida

La casilla **Presencia activa**, junto a *Guardar*, oculta tu presencia sin detener el
servicio. Al reactivarla, vuelve en unos segundos. El estado se guarda en la configuración.

---

## Variables

Se pueden usar en `details`, `state` y en los textos de las imágenes:

| Variable | Valor |
|---|---|
| `{hora}` | Hora actual (`HH:MM`) |
| `{fecha}` | Fecha (`DD/MM/AAAA`) |
| `{dia}` | Día de la semana |
| `{app}` | Nombre de la regla activa (vacío si no hay ninguna) |
| `{uptime}` | Tiempo que lleva encendido el equipo |
| `{cpu}` | Uso de CPU |
| `{ram}` | Uso de RAM |

Ejemplo:

```text
Línea 1: Programando
Línea 2: {hora} · CPU {cpu}
```

Las variables desconocidas se dejan tal cual.

---

## Reglas por aplicación

Cada regla tiene un nombre, uno o varios procesos y sus propias líneas (y, opcionalmente,
imágenes). Cuando uno de esos procesos está abierto, la regla reemplaza la rotación de
mensajes; al cerrarlo, vuelve la rotación.

- Gana **la primera regla de la lista** que coincida.
- El tiempo transcurrido cuenta desde que se abrió la aplicación.
- Los nombres de proceso no distinguen mayúsculas ni `.exe`.
- Se admite `*` como comodín: `chrome*`, `python*`.
- El botón **Elegir…** muestra los procesos abiertos para no adivinar nombres.
- Los cambios se detectan en unos segundos, pero Discord no permite actualizar más de una vez
  cada 15 s.
- Si la regla deja una imagen vacía, se usa la de la pestaña *General*.

---

## Imágenes, botones y límites de Discord

| Elemento | Límite |
|---|---|
| `details` / `state` | 2–128 caracteres (o vacío) |
| Texto de imagen | 128 caracteres |
| Texto de botón | 32 caracteres |
| Botones | Máximo 2, con URL `http://` o `https://` |
| Intervalo | Mínimo 15 segundos |
| URL de imagen | `https`, menos de 256 caracteres |

Notas:

- **GIFs**: como *Art Asset* solo se muestra el primer fotograma. Una URL directa a un `.gif`
  a veces anima en el cliente de escritorio, pero no está garantizado. La vista previa siempre
  los muestra estáticos.
- **Botones**: tú no ves tus propios botones; los demás usuarios sí.
- **Assets nuevos**: pueden tardar unos minutos en aparecer tras subirlos.
- La consulta del nombre de la aplicación y de los assets usa internet. Sin conexión, todo lo
  demás sigue funcionando y la vista previa simplemente no muestra esas imágenes.

---

## Datos y archivos

| Contenido | Windows | Linux |
|---|---|---|
| Configuración, registro, estado y PID | `%APPDATA%\DiscordRPC\` | `~/.config/discord-rpc/` |
| Inicio automático | `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` | `~/.config/autostart/discord-rpc.desktop` |

Archivos dentro de la carpeta de configuración:

| Archivo | Uso |
|---|---|
| `config.json` | Toda la configuración (incluye `enabled` para la pausa) |
| `status.json` | Estado publicado por el servicio (`connected`, `waiting_discord`, `waiting_config`, `paused`, `error`) |
| `presence.log` | Registro del servicio (se recorta al superar 100 KB) |
| `presence.pid` | PID del servicio en ejecución |

En Linux se respeta `XDG_CONFIG_HOME`; en Windows, `APPDATA`.

---

## Respaldo y traslado

- **Sistema → Exportar configuración…** guarda un JSON con Application ID, mensajes, reglas,
  botones, imágenes y pausa.
- **Sistema → Importar configuración…** lo restaura en otro equipo o tras reinstalar. Pide
  confirmación y reemplaza la configuración actual.

La configuración normal se guarda sola al pulsar *Guardar*. Exportar es útil antes de hacer
cambios grandes o para mover el proyecto a otro equipo.

---

## Inicio automático

Actívalo desde **Sistema → Instalar e iniciar** o con **Activar inicio**.

- **Windows:** crea el valor `DiscordRPC` en `HKCU\...\Run`.
- **Linux:** crea `~/.config/autostart/discord-rpc.desktop`.

Para quitarlo, usa **Quitar inicio** o **Desinstalar**.

---

## Discord por Snap o Flatpak

Estos Discord crean su socket IPC en una subcarpeta de `$XDG_RUNTIME_DIR`. El servicio crea
solo los enlaces necesarios.

- **Snap:** soportado.
- **Flatpak:** usa el mismo mecanismo, pero no está probado. Si no conecta, dale permiso al
  socket:

```bash
flatpak override --user --filesystem=xdg-run/app/com.discordapp.Discord com.discordapp.Discord
```

---

## Solución de problemas

| Problema | Qué revisar |
|---|---|
| No aparece el estado en Discord | *Sistema → Conexión* y *Ver registro*. Comprueba que Discord esté abierto y que en *Ajustes → Privacidad de la actividad* esté activado **Compartir tu actividad**. |
| El servicio está activo pero sin conexión | Discord puede estar arrancando. Espera unos segundos; el servicio reintenta solo. |
| Una regla no se activa | Usa **Elegir…** en la regla para copiar el nombre exacto del proceso. Revisa también el orden: gana la primera regla que coincida. |
| El Application ID no se valida | Debe ser un número de 17 a 20 dígitos. Cópialo del Developer Portal sin espacios. |
| Las imágenes no aparecen | Los assets nuevos tardan unos minutos. Verifica el nombre exacto o usa una URL `https` directa. |
| `Missing tkinter` en Linux | Instala el paquete `python3-tk` (o su equivalente) y vuelve a abrir. |
| Error `externally-managed-environment` al instalar dependencias | Abre la aplicación con `run_linux.sh`, que usa `.venv`, y vuelve a intentarlo. |
| Moví la carpeta del proyecto | Borra `.venv`, ejecuta de nuevo el lanzador y pulsa *Instalar e iniciar* para que el inicio automático apunte a la ruta nueva. |
| El servicio no arranca | Revisa `presence.log` y que `pypresence` esté instalado (`Sistema → Dependencias`). |

El botón **Ver registro** muestra las últimas 200 líneas del servicio.

---

## Desinstalación

1. Abre la interfaz y ve a **Sistema → Desinstalar**. Eso detiene el servicio y quita el inicio
   automático.
2. Cierra la interfaz.
3. Borra la carpeta del proyecto y, si quieres, la carpeta de configuración:
   - Windows: `%APPDATA%\DiscordRPC\`
   - Linux: `~/.config/discord-rpc/`

La desinstalación conserva la configuración por si vuelves a instalarlo.

---

## Estructura del proyecto

```text
DiscordRPC-Suite/
├── gui.py            Interfaz Tkinter: pestañas, diálogos y vista previa
├── theme.py          Tema oscuro de ttk y barra de título en Windows
├── netinfo.py        Consultas opcionales a Discord (app, assets, imágenes)
├── presence.py       Servicio de Rich Presence (sin interfaz)
├── engine.py         Variables, reglas por proceso y construcción de la actividad
├── common.py         Configuración, estado, registro, PID y control del proceso
├── autostart.py      Inicio automático en Windows y Linux
├── run_linux.sh      Lanzador para Linux (crea .venv e instala dependencias)
├── run_windows.bat   Lanzador para Windows
└── requirements.txt  pypresence, psutil y Pillow
```

| Módulo | Responsabilidad |
|---|---|
| `gui.py` | Ventana principal, validación, vista previa, exportar/importar y control del servicio |
| `presence.py` | Bucle del servicio: conexión, rotación, reglas, pausa y estado |
| `engine.py` | Lógica pura y compartida; no importa `pypresence` |
| `common.py` | Rutas, carga/guardado de configuración, log y gestión del proceso |
| `netinfo.py` | Descargas en hilos aparte para no bloquear la interfaz |

---

## Desarrollo

El proyecto no necesita instalación para trabajar en el código:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python gui.py      # interfaz
.venv/bin/python presence.py # servicio (sin ventana)
```

Comprobación rápida de sintaxis:

```bash
.venv/bin/python -m py_compile common.py engine.py presence.py autostart.py \
    netinfo.py theme.py gui.py
```

Notas de diseño:

- `engine.py` no depende de `pypresence`, así que la vista previa y el servicio comparten
  exactamente la misma lógica.
- La configuración se escribe de forma atómica (`*.tmp` + `os.replace`).
- El servicio detecta cambios por fecha de modificación de `config.json`.
- El registro se recorta solo a 100 KB para no crecer sin límite.
- No hay tests automatizados; las comprobaciones son manuales (sintaxis, arranque de la GUI
  y servicio con configuración temporal).

---

## Limitaciones conocidas

- Requiere la aplicación de escritorio de Discord; no funciona desde el navegador.
- Discord limita las actualizaciones a una cada 15 segundos.
- Los botones no son visibles para el propio usuario.
- Los GIF como *Art Asset* solo muestran el primer fotograma.
- Flatpak funciona con el mismo mecanismo que Snap, pero no está probado.
- No hay soporte de bandeja del sistema: la interfaz se abre y se cierra manualmente.

---

## Licencia

Este proyecto no incluye una licencia explícita. Si vas a publicarlo o distribuirlo, añade un
archivo `LICENSE` con la licencia que prefieras (MIT, Apache-2.0, GPL-3.0, etc.).
