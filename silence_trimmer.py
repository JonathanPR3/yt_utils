import os
from pydub import AudioSegment
from pydub.silence import detect_nonsilent

SUPPORTED_FORMATS = (".mp3", ".wav", ".m4a", ".ogg", ".flac", ".aac")


def load_audio(path: str) -> tuple[AudioSegment, str]:
    ext = os.path.splitext(path)[1].lower().lstrip(".")
    if ext == "m4a":
        ext = "mp4"
    return AudioSegment.from_file(path), ext


def trim_silence(audio: AudioSegment, silence_thresh: int, min_silence_ms: int, padding_ms: int) -> AudioSegment:
    chunks = detect_nonsilent(
        audio,
        min_silence_len=min_silence_ms,
        silence_thresh=silence_thresh,
    )

    if not chunks:
        print("  No se detectó audio — el archivo puede estar completamente en silencio.")
        return audio

    segments = []
    for start, end in chunks:
        start = max(0, start - padding_ms)
        end = min(len(audio), end + padding_ms)
        segments.append(audio[start:end])

    return sum(segments)


def process_file(path: str, output_dir: str, silence_thresh: int, min_silence_ms: int, padding_ms: int) -> None:
    filename = os.path.basename(path)
    name, ext = os.path.splitext(filename)
    output_path = os.path.join(output_dir, f"{name}_trimmed{ext}")

    print(f"\nProcesando: {filename}")
    original, fmt = load_audio(path)
    original_duration = len(original) / 1000

    trimmed = trim_silence(original, silence_thresh, min_silence_ms, padding_ms)
    trimmed_duration = len(trimmed) / 1000
    saved = original_duration - trimmed_duration

    export_fmt = "mp3" if ext.lower() == ".mp3" else fmt
    trimmed.export(output_path, format=export_fmt)

    print(f"  Duración original : {original_duration:.1f}s")
    print(f"  Duración resultante: {trimmed_duration:.1f}s")
    print(f"  Silencio recortado : {saved:.1f}s ({(saved/original_duration)*100:.1f}%)")
    print(f"  Guardado en        : {output_path}")


def get_files_from_input(raw: str) -> list[str]:
    raw = raw.strip().strip('"').strip("'")

    if os.path.isfile(raw):
        if any(raw.lower().endswith(ext) for ext in SUPPORTED_FORMATS):
            return [raw]
        else:
            print(f"Formato no soportado. Formatos válidos: {', '.join(SUPPORTED_FORMATS)}")
            return []

    if os.path.isdir(raw):
        files = [
            os.path.join(raw, f)
            for f in os.listdir(raw)
            if any(f.lower().endswith(ext) for ext in SUPPORTED_FORMATS)
        ]
        if not files:
            print("No se encontraron archivos de audio en esa carpeta.")
        return sorted(files)

    print("Ruta no válida.")
    return []


def ask_int(prompt: str, default: int) -> int:
    raw = input(prompt).strip()
    if raw == "":
        return default
    try:
        return int(raw)
    except ValueError:
        print(f"Entrada inválida, usando valor por defecto: {default}")
        return default


def main() -> None:
    print("=== Silence Trimmer — Recortador de silencios ===\n")
    print("Formatos soportados:", ", ".join(SUPPORTED_FORMATS))
    print("Puedes arrastrar un archivo o carpeta aquí directamente.\n")

    raw_input = input("Ruta del archivo o carpeta: ").strip()
    files = get_files_from_input(raw_input)
    if not files:
        return

    print(f"\n{len(files)} archivo(s) encontrado(s).")

    print("\n--- Configuración (Enter para usar el valor por defecto) ---")
    silence_thresh = ask_int(
        "Umbral de silencio en dB [-40 por defecto, sube si corta demasiado, baja si corta poco]: -",
        40,
    )
    silence_thresh = -abs(silence_thresh)

    min_silence_ms = ask_int(
        "Duración mínima de silencio a cortar en ms [500 por defecto]: ",
        500,
    )

    padding_ms = ask_int(
        "Padding a dejar en cada extremo en ms [100 por defecto, para que no suene cortado]: ",
        100,
    )

    raw_path = raw_input.strip().strip('"').strip("'")
    if os.path.isfile(raw_path):
        output_dir = os.path.dirname(raw_path)
    else:
        output_dir = os.path.join(raw_path, "trimmed")

    os.makedirs(output_dir, exist_ok=True)
    print(f"\nArchivos de salida en: {output_dir}")

    for path in files:
        try:
            process_file(path, output_dir, silence_thresh, min_silence_ms, padding_ms)
        except Exception as e:
            print(f"  Error procesando {os.path.basename(path)}: {e}")

    print("\nListo.")


if __name__ == "__main__":
    main()
