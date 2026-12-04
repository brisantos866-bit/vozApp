import os
import socket
import threading
import time
import tempfile
import flet as ft
import flet_audio as fta
import flet_audio_recorder as ftr

UDP_PORT = 50005
BUFFER_SIZE = 65507  # Tamaño máximo seguro para paquete UDP en Wi-Fi local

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

def main(page: ft.Page):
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

    # Reproductor de audio entrante
    audio_player = fta.Audio(src=in_file, autoplay=False)
    page.overlay.append(audio_player)

    # Grabador de micrófono
    audio_recorder = ftr.AudioRecorder(
        audio_encoder=ftr.AudioEncoder.WAV,
        sample_rate=16000,
        channels_num=1
    )
    page.overlay.append(audio_recorder)

    # Elementos visuales
    ip_badge = ft.Container(
        content=ft.Text(f"Tu IP: {my_ip}", color=ft.Colors.GREEN_400, weight=ft.FontWeight.BOLD, size=15),
        bgcolor=ft.Colors.GREY_900,
        padding=ft.padding.symmetric(horizontal=16, vertical=8),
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

    # Hilo receptor UDP en segundo plano
    def listen_udp():
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(('', UDP_PORT))

        while True:
            try:
                data, addr = sock.recvfrom(BUFFER_SIZE)
                # Ignorar mensajes propios y no interrumpir si estamos grabando
                if addr[0] != my_ip and not is_recording and len(data) > 44:
                    with open(in_file, "wb") as f:
                        f.write(data)
                    
                    status_text.value = f"🔊 RECIBIENDO DE {addr[0]}"
                    status_text.color = ft.Colors.AMBER_400
                    page.update()

                    audio_player.src = f"{in_file}?t={time.time()}"
                    audio_player.update()
                    audio_player.play()

                    time.sleep(2.5)
                    if not is_recording:
                        status_text.value = "🟢 ESCUCHANDO"
                        status_text.color = ft.Colors.GREEN_400
                        page.update()
            except Exception as ex:
                pass

    threading.Thread(target=listen_udp, daemon=True).start()

    # Al presionar el botón (iniciar grabación)
    def on_press(e):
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
        audio_recorder.start_recording(out_file)

    # Al soltar el botón (enviar audio por Wi-Fi)
    def on_release(e):
        nonlocal is_recording
        if not is_recording:
            return
        is_recording = False
        audio_recorder.stop_recording()

        ptt_button.bgcolor = ft.Colors.GREEN_700
        ptt_button.scale = 1.0
        status_text.value = "📤 ENVIANDO..."
        status_text.color = ft.Colors.BLUE_400
        page.update()

        time.sleep(0.15)  # Esperar a que Android cierre el archivo WAV

        try:
            if os.path.exists(out_file):
                with open(out_file, "rb") as f:
                    audio_bytes = f.read()

                # Limitar a 64KB (aprox. 2 segundos de voz nítida por paquete UDP)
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

    ptt_button = ft.Container(
        content=ft.Text("MANTENER\nPARA HABLAR", size=19, weight=ft.FontWeight.BOLD, text_align=ft.TextAlign.CENTER, color=ft.Colors.WHITE),
        width=200,
        height=200,
        bgcolor=ft.Colors.GREEN_700,
        border_radius=100,
        alignment=ft.alignment.center,
        animate_scale=ft.Animation(100, ft.AnimationCurve.EASE_OUT),
        on_tap_down=on_press,
        on_tap_up=on_release,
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

ft.app(target=main)
