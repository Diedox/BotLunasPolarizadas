# Bot de Citas para Lunas Polarizadas PNP

Este es un programa automatizado (bot) desarrollado en Python utilizando **Playwright**. Su función es ingresar al sistema de reserva de citas para trámites de lunas oscurecidas de la Policía Nacional del Perú (PNP) y verificar continuamente si hay nuevos cupos disponibles.

Cuando detecta un cupo (cuando la opción deja de decir "Sin Cupos"), la computadora emitirá un sonido de alarma constante para avisarte.

## Requisitos previos

Para ejecutar este bot necesitas tener instalado en tu computadora:
1. [Python](https://www.python.org/downloads/) (Versión 3.9 o superior). Asegúrate de marcar la casilla **"Add python.exe to PATH"** durante la instalación.

## Instalación rápida (Windows)

He preparado un script para hacer la instalación automáticamente:

1. Da doble clic en el archivo `instalar.bat`.
2. Verás que se abre una consola negra que descargará todas las librerías necesarias. Esto puede tomar un par de minutos, ten paciencia.

*(Si prefieres hacerlo manual, mira la sección de "Instalación manual" abajo).*

## Uso

Antes de ejecutar, completa tu archivo `.env` con tus credenciales:

```env
DNI=12345678
CLAVE=tu_clave_aqui
SEDE=LIMA-LA VICTORIA
CHECK_INTERVAL_SECONDS=30
TIPO_DOCUMENTO=DNI
```

`SEDE`, `CHECK_INTERVAL_SECONDS` y `TIPO_DOCUMENTO` son opcionales.

1. Abre tu terminal (Símbolo del sistema o PowerShell).
2. Navega hasta la carpeta del proyecto.
3. Ejecuta el script principal con el siguiente comando:

```bash
.\venv\Scripts\python.exe main.py
```

### ¿Qué hace el bot?

- Inicia sesión automáticamente con `DNI` y `CLAVE` del `.env`.
- Guarda tu sesión en `state.json` para reutilizarla.
- Si la sesión expira, vuelve a iniciar sesión de forma automática.
- Funciona en segundo plano (navegador invisible).
- Ingresará cada 30 segundos al sistema (configurable por `.env`).
- Buscará tu trámite pendiente, entrará al formulario de cita y seleccionará la sede "LIMA-LA VICTORIA".
- Revisará si hay cupos. Si hay, sonará la alarma. Si no hay, esperará el intervalo configurado y volverá a intentar.

Para detener el bot en cualquier momento, selecciona la ventana de la terminal y presiona `Ctrl + C`.

---

## Instalación manual (Opcional)

Si `instalar.bat` falla, puedes instalar todo manualmente desde la terminal:

```bash
# 1. Crear entorno virtual
python -m venv venv

# 2. Instalar librerías
.\venv\Scripts\python.exe -m pip install -r requirements.txt

# 3. Instalar los navegadores de Playwright
.\venv\Scripts\playwright.exe install chromium
```

## Notas de seguridad
El archivo `state.json` (que se genera automáticamente) contiene tu sesión iniciada. **No lo compartas ni lo subas a internet**, ya que alguien más podría acceder a tu sesión de la PNP. Este archivo ya está ignorado en `.gitignore`.

El archivo `.env` también contiene datos sensibles (`DNI` y `CLAVE`). **No lo compartas ni lo subas a internet**.
