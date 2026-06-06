import asyncio
import winsound
import time
import os
from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeoutError
from dotenv import load_dotenv

STATE_FILE = "state.json"
URL = "https://sistemas.policia.gob.pe/lunasoscurecidas/Solicitud_Menu.aspx"
DEBUG_DIR = "logs"

ALARM_FREQ = 2500  
ALARM_DURATION = 1000 

load_dotenv()


def env_int(name, default):
    value = os.getenv(name, str(default)).strip()
    try:
        return int(value)
    except ValueError:
        print(f"Valor inválido para {name}='{value}'. Se usará {default}.")
        return default

DNI = os.getenv("DNI", "").strip()
CLAVE = (
    os.getenv("CLAVE")
    or os.getenv("PASSWORD")
    or os.getenv("CONTRASENA")
    or ""
).strip()
SEDE_OBJETIVO = os.getenv("SEDE", "LIMA-LA VICTORIA").strip()
CHECK_INTERVAL_SECONDS = env_int("CHECK_INTERVAL_SECONDS", 30)
TIPO_DOCUMENTO = os.getenv("TIPO_DOCUMENTO", "DNI").strip().upper()


def validar_configuracion():
    errores = []
    if not DNI:
        errores.append("- Falta la variable DNI en el archivo .env")
    if not CLAVE:
        errores.append("- Falta la variable CLAVE en el archivo .env")

    if errores:
        mensaje = "\n".join(errores)
        raise RuntimeError(
            "Configuración incompleta. Corrige el .env antes de ejecutar:\n" + mensaje
        )


async def find_visible_locator(page, selectors, timeout=3000):
    for selector in selectors:
        locator = page.locator(selector).first
        try:
            await locator.wait_for(state="visible", timeout=timeout)
            return locator
        except Exception:
            continue
    return None


async def fill_first_visible(page, selectors, value, field_name):
    locator = await find_visible_locator(page, selectors)
    if not locator:
        raise RuntimeError(f"No se encontró el campo de {field_name}.")
    await locator.fill(value)


async def click_first_visible(page, selectors, element_name):
    locator = await find_visible_locator(page, selectors)
    if not locator:
        raise RuntimeError(f"No se encontró {element_name}.")
    await locator.click()


async def sesion_activa(page):
    indicadores = [
        "text=LISTADO DE SOLICITUDES",
        "text=Reservar Cita",
        "text=Cerrar Sesión",
        "button:has-text('Cerrar Sesión')",
        "input[type='submit'][value*='Cerrar Ses' i]",
    ]

    for selector in indicadores:
        locator = page.locator(selector).first
        try:
            if await locator.is_visible(timeout=1200):
                return True
        except Exception:
            continue

    url_actual = page.url.lower()
    if "login" in url_actual:
        return False

    return False


async def extraer_feedback_login(page):
    try:
        mensaje_login = page.locator("#LblMensaje").first
        if await mensaje_login.is_visible(timeout=500):
            texto = (await mensaje_login.inner_text()).strip()
            if texto:
                return [texto]

        mensajes = await page.evaluate(
            """
            () => {
              const keywords = [
                'error', 'incorrect', 'inválid', 'inval', 'clave', 'documento',
                'usuario', 'intente', 'token', 'bloque'
              ];

              const candidates = [...document.querySelectorAll('span, div, label, p')]
                .map(el => (el.innerText || '').trim())
                .filter(Boolean)
                .filter(txt => txt.length <= 240)
                .filter(txt => {
                  const t = txt.toLowerCase();
                  return keywords.some(k => t.includes(k));
                });

              return [...new Set(candidates)].slice(0, 5);
            }
            """
        )
        return mensajes
    except Exception:
        return []


async def guardar_debug_artifacts(page, nombre):
    os.makedirs(DEBUG_DIR, exist_ok=True)
    screenshot_path = os.path.join(DEBUG_DIR, f"{nombre}.png")
    html_path = os.path.join(DEBUG_DIR, f"{nombre}.html")
    await page.screenshot(path=screenshot_path, full_page=True)
    contenido = await page.content()
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(contenido)
    print(f"Debug guardado en: {screenshot_path}")
    print(f"Debug guardado en: {html_path}")


async def abrir_tramite_pendiente(page):
    edit_selectors = [
        "a[title*='Editar' i]",
        "a[id*='Editar' i]",
        "input[value*='Editar' i]",
        "input[type='image'][alt*='acci' i]",
        "img[alt*='Editar' i]",
        "table tr:has(td:has-text('PENDIENTE')) td:last-child input[type='image']",
        "table tr:has(td:has-text('PENDIENTE')) td:last-child a",
        "table tr:has(td:has-text('PENDIENTE')) td:last-child button",
        "table tr td:last-child a",
        "table tr td:last-child button",
    ]
    locator = await find_visible_locator(page, edit_selectors, timeout=6000)
    if locator:
        await locator.click()
        try:
            await page.wait_for_load_state("networkidle", timeout=10000)
        except PlaywrightTimeoutError:
            pass
        return

    fila_pendiente = page.locator("table tr", has=page.locator("td:has-text('PENDIENTE')")).first
    if await fila_pendiente.count() > 0:
        try:
            await fila_pendiente.locator("td:last-child").click(timeout=3000)
            return
        except Exception:
            pass

        elementos = fila_pendiente.locator("td:last-child *")
        cantidad = await elementos.count()
        for i in range(cantidad):
            elem = elementos.nth(i)
            try:
                if await elem.is_visible(timeout=300):
                    await elem.click(timeout=2000)
                    return
            except Exception:
                continue

        try:
            await fila_pendiente.evaluate(
                """
                row => {
                  const cell = row.querySelector('td:last-child');
                  if (!cell) return;
                  const clickable = cell.querySelector('a,button,input,[onclick],i,span,svg') || cell;
                  clickable.click();
                }
                """
            )
            return
        except Exception:
            pass

    raise RuntimeError("No se encontró el botón editar.")


async def seleccionar_tipo_documento(page):
    tipo_selectors = ["#DdlDocumento", "select[name='DdlDocumento']", "select:near(:text('Tipo Documento'))"]
    tipo_select = await find_visible_locator(page, tipo_selectors, timeout=5000)
    if not tipo_select:
        return

    for etiqueta in [TIPO_DOCUMENTO, "DNI"]:
        try:
            await tipo_select.select_option(label=etiqueta)
            print(f"Tipo de documento seleccionado: {etiqueta}")
            return
        except Exception:
            continue

    opciones = await tipo_select.locator("option").all_text_contents()
    for opcion in opciones:
        texto = opcion.strip().upper()
        if texto == TIPO_DOCUMENTO or texto == "DNI":
            await tipo_select.select_option(label=opcion)
            print(f"Tipo de documento seleccionado: {opcion.strip()}")
            return

    print("No se pudo seleccionar tipo de documento por etiqueta. Continuando sin cambio.")


async def login_automatico(page):
    print("Intentando login automático con .env...")
    await page.goto(URL, wait_until="domcontentloaded")

    if await sesion_activa(page):
        print("La sesión ya estaba activa.")
        return True

    dni_selectors = [
        "#TxtCIP",
        "input[name*='dni' i]",
        "input[id*='dni' i]",
        "input[placeholder*='dni' i]",
        "input[placeholder*='documento' i]",
        "input[type='text']",
    ]
    clave_selectors = [
        "#TxtClave",
        "input[name*='clave' i]",
        "input[id*='clave' i]",
        "input[name*='pass' i]",
        "input[id*='pass' i]",
        "input[type='password']",
    ]
    submit_selectors = [
        "#BtnContinuar",
        "input#BtnContinuar",
        "button:has-text('Ingresar')",
        "input[type='submit']",
        "button[type='submit']",
        "a:has-text('Ingresar')",
    ]

    await seleccionar_tipo_documento(page)
    print("Completando campo DNI...")
    await fill_first_visible(page, dni_selectors, DNI, "DNI")
    print("Completando campo clave...")
    await fill_first_visible(page, clave_selectors, CLAVE, "clave")
    print("Enviando formulario de login...")
    await click_first_visible(page, submit_selectors, "el botón de ingreso")

    try:
        await page.wait_for_load_state("networkidle", timeout=15000)
    except PlaywrightTimeoutError:
        pass

    for _ in range(20):
        if await sesion_activa(page):
            print("Login automático exitoso.")
            return True
        await asyncio.sleep(1)

    print(f"Login no confirmado. URL actual: {page.url}")
    feedback = await extraer_feedback_login(page)
    if feedback:
        print("Mensajes detectados en pantalla:")
        for mensaje in feedback:
            print(f"- {mensaje}")
    await guardar_debug_artifacts(page, "login_fallido")

    return False


async def seleccionar_sede(page):
    sede_selectors = [
        "select[name*='sede' i]",
        "select[id*='sede' i]",
        "select",
    ]
    sede_select = await find_visible_locator(page, sede_selectors, timeout=10000)
    if not sede_select:
        raise RuntimeError("No se encontró el selector de sedes.")

    try:
        await sede_select.select_option(label=SEDE_OBJETIVO)
        return
    except Exception:
        pass

    opciones = await sede_select.locator("option").all_text_contents()
    for opcion in opciones:
        if SEDE_OBJETIVO.lower() in opcion.lower():
            await sede_select.select_option(label=opcion)
            return

    raise RuntimeError(f"No se encontró la sede '{SEDE_OBJETIVO}'.")


async def leer_texto_fecha(page):
    fecha_selectors = [
        "select[name*='fecha' i]",
        "select[id*='fecha' i]",
        "select[name*='cita' i]",
        "select[id*='cita' i]",
    ]

    fecha_select = await find_visible_locator(page, fecha_selectors, timeout=5000)

    if not fecha_select:
        selects = page.locator("select")
        cantidad = await selects.count()
        if cantidad < 2:
            raise RuntimeError("No se encontró un selector de fecha de cita.")
        fecha_select = selects.nth(1)

    return await fecha_select.evaluate(
        """
        el => {
            if (!el || !el.options || el.options.length === 0) return "";
            const idx = el.selectedIndex >= 0 ? el.selectedIndex : 0;
            const option = el.options[idx];
            return option ? option.text.trim() : "";
        }
        """
    )


async def garantizar_sesion(context):
    page = await context.new_page()
    await page.goto(URL, wait_until="domcontentloaded")

    if await sesion_activa(page):
        return page

    print("Sesión inválida o expirada. Reintentando login automático...")
    ok = await login_automatico(page)
    if not ok:
        await page.close()
        raise RuntimeError("No se pudo iniciar sesión automáticamente. Revisa DNI/CLAVE.")

    await context.storage_state(path=STATE_FILE)
    print(f"Sesión guardada en {STATE_FILE}.")
    return page

def play_alarm():
    print("\n" + "="*60)
    print("¡ALERTA! ¡Se han encontrado CUPOS DISPONIBLES!")
    print("="*60 + "\n")
    for _ in range(10):
        winsound.Beep(ALARM_FREQ, ALARM_DURATION)
        time.sleep(0.1)

async def check_appointments():
    async with async_playwright() as p:
        print(f"\n[{time.strftime('%H:%M:%S')}] Iniciando revisión automática...")
        browser = await p.chromium.launch(headless=True)
        if os.path.exists(STATE_FILE):
            context = await browser.new_context(storage_state=STATE_FILE)
        else:
            context = await browser.new_context()

        try:
            page = await garantizar_sesion(context)

            print("Buscando el trámite pendiente (botón editar)...")
            await abrir_tramite_pendiente(page)

            print("Haciendo clic en 'Reservar Cita'...")
            reservar_selectors = [
                "a:has-text('Reservar Cita')",
                "button:has-text('Reservar Cita')",
                "input[type='submit'][value*='Reservar Cita' i]",
                "input[type='button'][value*='Reservar Cita' i]",
                "text=Reservar Cita",
            ]
            await click_first_visible(page, reservar_selectors, "'Reservar Cita'")

            print(f"Seleccionando la sede '{SEDE_OBJETIVO}'...")
            await seleccionar_sede(page)
            
            await asyncio.sleep(3)

            print("Verificando disponibilidad de fechas...")
            selected_fecha_text = await leer_texto_fecha(page)

            if not selected_fecha_text:
                print("Resultado: No hay una fecha seleccionada aún. Se reintentará en el siguiente ciclo.")
                return False

            if "Sin Cupos" not in selected_fecha_text:
                print(f"¡ÉXITO! Se encontró disponibilidad: {selected_fecha_text}")
                play_alarm()
            else:
                print("Resultado: Aún sale 'Sin Cupos'.")

        except PlaywrightTimeoutError:
            print("Error: La página tardó demasiado en responder o no se encontró un elemento clave.")
            print("El bot lo volverá a intentar en el siguiente ciclo.")
            try:
                await guardar_debug_artifacts(page, "timeout_error")
            except Exception:
                pass
        except Exception as e:
            print(f"Ocurrió un error inesperado: {e}")
            try:
                await guardar_debug_artifacts(page, "error_general")
            except Exception:
                pass
        finally:
            await browser.close()
            
        return False

async def main():
    validar_configuracion()
    print("Iniciando Bot de Lunas Polarizadas...")
    while True:
        await check_appointments()
        print(f"Esperando {CHECK_INTERVAL_SECONDS} segundos para la siguiente revisión...")
        await asyncio.sleep(CHECK_INTERVAL_SECONDS)

if __name__ == "__main__":
    asyncio.run(main())
