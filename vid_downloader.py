import yt_dlp
import os

OUTPUT_DIR = r"D:\Rolitas\Mock_Material"


def get_playlist_entries(url: str) -> list[dict]:
    opts = {"quiet": True, "extract_flat": True, "skip_download": True}
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)
    return info.get("entries", [])


def download_videos(url: str, entries: list[dict], count: int | None, audio_only: bool) -> None:
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    playlist_end = count if count else None

    if audio_only:
        opts = {
            "outtmpl": os.path.join(OUTPUT_DIR, "%(playlist_index)s - %(title)s.%(ext)s"),
            "format": "bestaudio/best",
            "postprocessors": [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "320",
            }],
            "playlistend": playlist_end,
            "ignoreerrors": True,
            "quiet": False,
            "no_warnings": False,
        }
    else:
        opts = {
            "outtmpl": os.path.join(OUTPUT_DIR, "%(playlist_index)s - %(title)s.%(ext)s"),
            "format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
            "merge_output_format": "mp4",
            "playlistend": playlist_end,
            "ignoreerrors": True,
            "quiet": False,
            "no_warnings": False,
        }

    with yt_dlp.YoutubeDL(opts) as ydl:
        ydl.download([url])


def main() -> None:
    print("=== YouTube Playlist Downloader ===\n")

    url = input("Introduce el link de la playlist: ").strip()
    if not url:
        print("No se introdujo ninguna URL. Saliendo.")
        return

    print("\nObteniendo info de la playlist...")
    try:
        entries = get_playlist_entries(url)
    except Exception as e:
        print(f"Error al obtener la playlist: {e}")
        return

    total = len(entries)
    print(f"Videos encontrados en la playlist: {total}")

    raw = input(f"¿Cuántos videos deseas descargar? [Enter para todos ({total})]: ").strip()

    if raw == "":
        count = None
        print(f"\nDescargando todos los {total} videos...")
    else:
        try:
            count = int(raw)
            if count <= 0:
                print("El número debe ser mayor a 0.")
                return
            count = min(count, total)
            print(f"\nDescargando los primeros {count} videos...")
        except ValueError:
            print("Entrada inválida. Debe ser un número entero.")
            return

    mode = input("¿Descargar video o solo audio? [v = video / a = audio, Enter para video]: ").strip().lower()
    if mode == "a":
        audio_only = True
        print("\nModo: solo audio (MP3 320kbps)")
    else:
        audio_only = False
        print("\nModo: video (MP4 mejor calidad)")

    print(f"Destino: {OUTPUT_DIR}\n")

    try:
        download_videos(url, entries, count, audio_only)
        print("\nDescarga completada.")
    except Exception as e:
        print(f"Error durante la descarga: {e}")


if __name__ == "__main__":
    main()
