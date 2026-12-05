import asyncio
import json
import os
import time
import flet as ft
import flet_audio as fta
import flet_audio_recorder as ftr
import websockets

async def main(page: ft.Page):
    page.title = "Walkie Talkie"
    page.theme_mode = ft.ThemeMode.DARK
    page.bgcolor = "#121417"
    page.vertical_alignment = ft.MainAxisAlignment.CENTER
    page.horizontal_alignment = ft.CrossAxisAlignment.CENTER
    page.padding = 20

    temp_dir = os.getenv("TMPDIR") or os.getenv("TEMP") or "."
    ruta_salida = os.path.join(temp_dir, "ptt_enviar.m4a")
    ruta_config = os.path.join(temp_dir, "walkie_config.json")

    config = {}
    if os.path.exists(ruta_config):
        try:
            with open(ruta_config, "r", encoding="utf-8") as f:
                config = json.load(f)
        except Exception:
            config = {}

    def guardar_config():
        try:
            with open(ruta_config, "w", encoding="utf-8") as f:
                json.dump(config, f)
        except Exception:
            pass

    modo_guardado = config.get("modo_red", "local")
    direccion_guardada = config.get("direccion_srv", "192.168.1.100:8765")
    canal_actual = config.get("canal_guardado", "Canal 1")

    grabando = False
    canal_ocupado = False
    ws_conexion = None
    tarea_red = None

    recorder = ftr.AudioRecorder()
    player = fta.Audio(autoplay=False)
    page.services.extend([recorder, player])

    txt_conexion = ft.Text("⚪ Sin conectar", size=13, color=ft.Colors.GREY_400)
    txt_canal = ft.Text(
        f"Banda: {canal_actual}",
        size=22,
        weight=ft.FontWeight.BOLD,
        color=ft.Colors.CYAN_400,
    )
    txt_estado = ft.Text(
        "Configura tu conexión y presiona Conectar",
        size=14,
        color=ft.Colors.GREY_400,
        text_align=ft.TextAlign.CENTER,
    )

    icono_ptt = ft.Icon(ft.Icons.MIC, size=65, color=ft.Colors.WHITE)
    texto_ptt = ft.Text(
        "MANTENER\nPARA HABLAR",
        text_align=ft.TextAlign.CENTER,
        weight=ft.FontWeight.BOLD,
        size=14,
        color=ft.Colors.WHITE,
    )

    boton_ptt = ft.Container(
        content=ft.Column(
            [icono_ptt, texto_ptt],
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        width=200,
        height=200,
        border_radius=100,
        bgcolor=ft.Colors.GREY_800,
        alignment=ft.Alignment.CENTER,
       shadow=ft.BoxShadow(blur_radius=20, color="#8A000000"),

    )

    def actualizar_ui_libre():
        boton_ptt.bgcolor = ft.Colors.GREEN_700
        icono_ptt.name = ft.Icons.MIC
        texto_ptt.value = "MANTENER\nPARA HABLAR"
        txt_estado.value = "Canal libre — Mantén presionado para hablar"
        txt_estado.color = ft.Colors.GREY_400
        page.update()

    def actualizar_ui_ocupado():
        boton_ptt.bgcolor = ft.Colors.AMBER_800
        icono_ptt.name = ft.Icons.VOLUME_UP
        texto_ptt.value = "CANAL\nOCUPADO"
        txt_estado.value = "⏳ Un compañero está hablando..."
        txt_estado.color = ft.Colors.AMBER_400
        page.update()

    def construir_url():
        dir_limpia = (
            input_direccion.value.strip()
            .replace("ws://", "")
            .replace("wss://", "")
            .replace("http://", "")
            .replace("https://", "")
        )
        if selector_modo.value == "local":
            if ":" not in dir_limpia:
                dir_limpia += ":8765"
            return f"ws://{dir_limpia}"
        else:
            return f"wss://{dir_limpia}"

    async def bucle_red(url_objetivo):
        nonlocal ws_conexion, canal_ocupado
        while True:
            try:
                txt_conexion.value = f"🟡 Conectando a {url_objetivo}..."
                txt_conexion.color = ft.Colors.AMBER_400
                page.update()

                async with websockets.connect(url_objetivo, max_size=5_000_000) as ws:
                    ws_conexion = ws
                    txt_conexion.value = "🟢 En línea"
                    txt_conexion.color = ft.Colors.GREEN_400
                    await ws.send(
                        json.dumps({"accion": "unirse", "canal": canal_actual})
                    )
                    actualizar_ui_libre()

                    async for mensaje in ws:
                        if isinstance(mensaje, str):
                            datos = json.loads(mensaje)
                            estado = datos.get("estado")
                            if estado == "ocupado":
                                canal_ocupado = True
                                actualizar_ui_ocupado()
                            elif estado == "libre":
                                canal_ocupado = False
                                if not grabando:
                                    actualizar_ui_libre()

                        elif isinstance(mensaje, bytes):
                            archivo_rx = os.path.join(
                                temp_dir, f"rx_{int(time.time() * 1000)}.m4a"
                            )
                            with open(archivo_rx, "wb") as f:
                                f.write(mensaje)

                            txt_estado.value = "🔊 Escuchando transmisión..."
                            txt_estado.color = ft.Colors.CYAN_400
                            page.update()

                            player.src = archivo_rx
                            player.update()
                            await player.play()

            except asyncio.CancelledError:
                break
            except Exception:
                ws_conexion = None
                boton_ptt.bgcolor = ft.Colors.GREY_800
                txt_conexion.value = "🔴 Sin conexión — Reintentando..."
                txt_conexion.color = ft.Colors.RED_400
                txt_estado.value = "Revisa la IP/URL o que el servidor esté encendido"
                page.update()
                await asyncio.sleep(3)

    def al_cambiar_modo(e):
        if selector_modo.value == "local":
            input_direccion.label = "IP Local de tu PC (ej. 192.168.1.15:8765)"
            input_direccion.hint_text = "192.168.1.15:8765"
        else:
            input_direccion.label = "URL en la Nube / Túnel (sin https://)"
            input_direccion.hint_text = "ejemplo.a.free.pinggy.link"
        page.update()

    selector_modo = ft.RadioGroup(
        value=modo_guardado,
        on_change=al_cambiar_modo,
        content=ft.Row(
            [
                ft.Radio(value="local", label="Local (Wi-Fi)"),
                ft.Radio(value="distancia", label="A distancia (Internet)"),
            ],
            alignment=ft.MainAxisAlignment.CENTER,
        ),
    )

    input_direccion = ft.TextField(
        value=direccion_guardada,
        label=(
            "IP Local de tu PC (ej. 192.168.1.15:8765)"
            if modo_guardado == "local"
            else "URL en la Nube / Túnel (sin https://)"
        ),
        width=290,
        text_size=14,
        dense=True,
    )

    async def conectar_servidor(e=None):
        nonlocal tarea_red, ws_conexion
        if not input_direccion.value.strip():
            return

        config["modo_red"] = selector_modo.value
        config["direccion_srv"] = input_direccion.value.strip()
        guardar_config()

        if tarea_red and not tarea_red.done():
            tarea_red.cancel()
        if ws_conexion:
            try:
                await ws_conexion.close()
            except Exception:
                pass
            ws_conexion = None

        url_final = construir_url()
        tarea_red = page.run_task(bucle_red, url_final)

    btn_conectar = ft.Button(
        "Conectar",
        icon=ft.Icons.WIFI_TETHERING,
        on_click=conectar_servidor,
    )
    panel_formulario = ft.Container(
        content=ft.Column(
            [
                selector_modo,
                input_direccion,
                btn_conectar,
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=8,
        ),
        padding=12,
        border_radius=12,
        bgcolor="#1C2026",
    )

    async def cambiar_canal(e):
        nonlocal canal_actual
        canal_actual = e.control.value
        txt_canal.value = f"Banda: {canal_actual}"
        config["canal_guardado"] = canal_actual
        guardar_config()
        if ws_conexion:
            await ws_conexion.send(
                json.dumps({"accion": "unirse", "canal": canal_actual})
            )
        page.update()

    selector_canal = ft.Dropdown(
        label="Banda / Canal",
        value=canal_actual,
        width=220,
        dense=True,
        options=[
            ft.dropdown.Option("Canal 1"),
            ft.dropdown.Option("Canal 2"),
            ft.dropdown.Option("Canal 3"),
            ft.dropdown.Option("Canal 4"),
        ],
        on_select=cambiar_canal,
    )

    async def iniciar_transmision(e):
        nonlocal grabando
        if grabando or canal_ocupado or not ws_conexion:
            return

        if not await recorder.has_permission():
            txt_estado.value = "⚠️ Permiso de micrófono denegado"
            txt_estado.color = ft.Colors.AMBER_400
            page.update()
            return

        grabando = True
        await ws_conexion.send(json.dumps({"accion": "ocupar", "canal": canal_actual}))

        boton_ptt.bgcolor = ft.Colors.RED_600
        icono_ptt.name = ft.Icons.GRAPHIC_EQ
        texto_ptt.value = "HABLANDO..."
        txt_estado.value = f"🔴 Transmitiendo en {canal_actual}..."
        txt_estado.color = ft.Colors.RED_400
        page.update()

        await recorder.start_recording(ruta_salida)

    async def detener_transmision(e):
        nonlocal grabando
        if not grabando:
            return

        grabando = False
        ruta_guardada = await recorder.stop_recording()
    async def detener_transmision(e):
        nonlocal grabando
        if not grabando:
            return

        grabando = False
        ruta_guardada = await recorder.stop_recording()
        ruta_final = ruta_guardada or ruta_salida

        if ws_conexion and os.path.exists(ruta_final):
            with open(ruta_final, "rb") as f:
                audio_bytes = f.read()
            if len(audio_bytes) > 100:
                await ws_conexion.send(audio_bytes)
            else:
                await ws_conexion.send(
                    json.dumps({"accion": "liberar", "canal": canal_actual})
                )
        elif ws_conexion:
            await ws_conexion.send(
                json.dumps({"accion": "liberar", "canal": canal_actual})
            )

        actualizar_ui_libre()

    area_ptt = ft.GestureDetector(
        content=boton_ptt,
        on_tap_down=iniciar_transmision,
        on_tap_up=detener_transmision,
        on_pan_end=detener_transmision,
    )

    page.add(
        txt_conexion,
        panel_formulario,
        ft.Divider(height=10, color=ft.Colors.TRANSPARENT),
        txt_canal,
        selector_canal,
        ft.Container(height=10),
        area_ptt,
        ft.Container(height=10),
        txt_estado,
    )

    await conectar_servidor()

ft.run(main)
