import asyncio
import os
import socket
import tempfile
import threading
import time
import flet as ft
import flet_audio as fta
import flet_audio_recorder as ftr

UDP_PORT = 50005
BUFFER_SIZE = 65507

def get_local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('10.255.255.255', 1))
        IP = s.getsockname()[0]
    except Exception:
        IP = '127.0.0.1'
    finally:
        s.close()
    return IP

async def main(page: ft.Page):
    page.title = "Walkie-Talkie Offline"
    page.theme_mode = ft.ThemeMode.DARK
    page.vertical_alignment = ft.MainAxisAlignment.CENTER
    page.horizontal_alignment = ft.CrossAxisAlignment.CENTER
    page.padding = 20

    my_ip = get_local_ip()
    temp_dir = tempfile.gettempdir()
    out_file = os.path.join(temp_dir, "ptt_send.wav")
    in_file = os.path.join(temp_dir, "ptt_recv.wav")
    is_recording = False

    # Servicios nativos de audio en Flet 1.0
    audio_player = fta.Audio(src=in_file, autoplay=False)
    audio_recorder = ftr.AudioRecorder()

    ip_badge = ft.Container(
        content=ft.Text(f"Tu IP: {my_ip}", color=ft.Colors.GREEN_400, weight=ft.FontWeight.BOLD, size=15),
        bgcolor=ft.Colors.GREY_900,
        padding=ft.Padding.symmetric(horizontal=16, vertical=8),
        border_radius=12
    )

    target_ip_input = ft.TextField(
        label="IP Destino (255.255.255.255 = Todos)",
        value="255.255.255.255",
        text_align=ft.TextAlign.CENTER,
        width=310,
        border_radius=10
    )

    status_text = ft.Text("🟢 ESCUCHANDO", size=20, weight=ft.FontWeight.BOLD, color=ft.Colors.GREEN_400)
    info_text = ft.Text("Listo para recibir mensajes", size=13, color=ft.Colors.GREY_400)

    # Bucle asíncrono para recibir audio por UDP sin bloquear la interfaz
    async def listen_udp():
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(('', UDP_PORT))
        sock.setblocking(False)
        loop = asyncio.get_running_loop()

        while True:
            try:
                data, addr = await loop.sock_recvfrom(sock, BUFFER_SIZE)
                if addr[0] != my_ip and not is_recording and len(data) > 44:
                    with open(in_file, "wb") as f:
                        f.write(data)
                    
                    status_text.value = f"🔊 RECIBIENDO DE {addr[0]}"
                    status_text.color = ft.Colors.AMBER_400
                    page.update()

                    audio_player.src = f"{in_file}?t={time.time()}"
                    await audio_player.play()

                    await asyncio.sleep(2.5)
                    if not is_recording:
                        status_text.value = "🟢 ESCUCHANDO"
                        status_text.color = ft.Colors.GREEN_400
                        page.update()
            except Exception:
                await asyncio.sleep(0.05)

    page.run_task(listen_udp)

    async def on_press(e):
        nonlocal is_recording
        if is_recording:
            return
        is_recording = True
        ptt_button.bgcolor = ft.Colors.RED_700
        ptt_button.scale = 0.94
        status_text.value = "🔴 HABLANDO..."
        status_text.color = ft.Colors.RED_400
        info_text.value = "Suelta el botón para enviar"
        page.update()

        await audio_recorder.start_recording(
            output_path=out_file,
            configuration=ftr.AudioRecorderConfiguration(
                encoder=ftr.AudioEncoder.WAV,
                sample_rate=16000,
                channels=1
            )
        )

    async def on_release(e):
        nonlocal is_recording
        if not is_recording:
            return
        is_recording = False
        await audio_recorder.stop_recording()

        ptt_button.bgcolor = ft.Colors.GREEN_700
        ptt_button.scale = 1.0
        status_text.value = "📤 ENVIANDO..."
        status_text.color = ft.Colors.BLUE_400
        page.update()

        await asyncio.sleep(0.15)

        try:
            if os.path.exists(out_file):
                with open(out_file, "rb") as f:
                    audio_bytes = f.read()

                if len(audio_bytes) > BUFFER_SIZE:
                    audio_bytes = audio_bytes[:BUFFER_SIZE]

                dest = target_ip_input.value.strip() or "255.255.255.255"
                sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
                sock.sendto(audio_bytes, (dest, UDP_PORT))
                sock.close()
                info_text.value = f"Enviado a {dest}"
        except Exception as ex:
            info_text.value = f"Error al enviar: {ex}"

        status_text.value = "🟢 ESCUCHANDO"
        status_text.color = ft.Colors.GREEN_400
        page.update()

    button_circle = ft.Container(
        content=ft.Text(
            "MANTENER\nPARA HABLAR",
            size=19,
            weight=ft.FontWeight.BOLD,
            text_align=ft.TextAlign.CENTER,
            color=ft.Colors.WHITE,
        ),
        width=200,
        height=200,
        bgcolor=ft.Colors.GREEN_700,
        border_radius=100,
        alignment=ft.Alignment.CENTER,
        animate_scale=ft.Animation(100, ft.AnimationCurve.EASE_OUT),
    )

    ptt_button = ft.GestureDetector(
        content=button_circle,
        on_tap_down=on_press,
        on_tap_up=on_release,
        on_long_press_start=on_press,
        on_long_press_end=on_release,
    )

    page.add(
        ft.Text("📻 Walkie-Talkie", size=28, weight=ft.FontWeight.BOLD),
        ip_badge,
        ft.Divider(height=10, color=ft.Colors.TRANSPARENT),
        target_ip_input,
        ft.Divider(height=20, color=ft.Colors.TRANSPARENT),
        status_text,
        info_text,
        ft.Divider(height=15, color=ft.Colors.TRANSPARENT),
        ptt_button,
        ft.Divider(height=15, color=ft.Colors.TRANSPARENT),
        ft.Text("100% Offline por Wi-Fi local", size=12, color=ft.Colors.GREY_500)
    )

ft.run(main)
