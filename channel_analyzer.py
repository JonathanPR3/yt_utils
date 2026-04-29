import os
import sys
from collections import Counter
from datetime import datetime, timezone

from dotenv import load_dotenv
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

load_dotenv()

API_KEY = os.getenv("YOUTUBE_API_KEY")
if not API_KEY:
    print("Error: YOUTUBE_API_KEY no encontrada en .env")
    sys.exit(1)

youtube = build("youtube", "v3", developerKey=API_KEY)


# ── Helpers de API ────────────────────────────────────────────────────────────

def resolve_channel_id(raw: str) -> str | None:
    raw = raw.strip()

    if raw.startswith("UC") and len(raw) == 24:
        return raw

    if "youtube.com/channel/" in raw:
        return raw.split("/channel/")[1].split("/")[0]

    handle = None
    if "youtube.com/@" in raw:
        handle = raw.split("/@")[1].split("/")[0]
    elif raw.startswith("@"):
        handle = raw.lstrip("@")
    else:
        handle = raw.lstrip("@")

    try:
        resp = youtube.channels().list(
            part="id",
            forHandle=handle,
        ).execute()
        items = resp.get("items", [])
        if items:
            return items[0]["id"]
    except HttpError:
        pass

    return None


def get_channel_data(channel_id: str) -> dict | None:
    resp = youtube.channels().list(
        part="contentDetails,snippet,statistics",
        id=channel_id,
    ).execute()
    items = resp.get("items", [])
    return items[0] if items else None


def get_all_video_ids(playlist_id: str) -> list[str]:
    video_ids = []
    page_token = None

    while True:
        params = {"part": "contentDetails", "playlistId": playlist_id, "maxResults": 50}
        if page_token:
            params["pageToken"] = page_token

        resp = youtube.playlistItems().list(**params).execute()
        for item in resp.get("items", []):
            video_ids.append(item["contentDetails"]["videoId"])

        page_token = resp.get("nextPageToken")
        if not page_token:
            break

    return video_ids


def get_video_details(video_ids: list[str]) -> list[dict]:
    details = []
    for i in range(0, len(video_ids), 50):
        batch = video_ids[i : i + 50]
        resp = youtube.videos().list(
            part="snippet,statistics", id=",".join(batch)
        ).execute()
        details.extend(resp.get("items", []))
    return details


def parse_video(item: dict) -> dict:
    snippet = item.get("snippet", {})
    stats = item.get("statistics", {})

    published = snippet.get("publishedAt", "")
    age_days = 0
    if published:
        pub_date = datetime.fromisoformat(published.replace("Z", "+00:00"))
        age_days = max((datetime.now(timezone.utc) - pub_date).days, 1)

    views = int(stats.get("viewCount", 0))
    likes = int(stats.get("likeCount", 0))
    comments = int(stats.get("commentCount", 0))
    engagement = ((likes + comments) / views * 100) if views > 0 else 0

    return {
        "id": item["id"],
        "title": snippet.get("title", ""),
        "published": published[:10],
        "age_days": age_days,
        "views": views,
        "likes": likes,
        "comments": comments,
        "engagement": round(engagement, 2),
        "view_rate": round(views / age_days, 1),
        "tags": snippet.get("tags", []),
    }


# ── Módulo 1: Análisis de canal ───────────────────────────────────────────────

def analyze_channel(channel_input: str) -> None:
    print("\nResolviendo canal...")
    channel_id = resolve_channel_id(channel_input)
    if not channel_id:
        print("No se pudo encontrar el canal. Verifica la URL o @handle.")
        return

    data = get_channel_data(channel_id)
    if not data:
        print("Canal no encontrado.")
        return

    snippet = data["snippet"]
    stats = data["statistics"]
    playlist_id = data["contentDetails"]["relatedPlaylists"]["uploads"]

    subs = int(stats.get("subscriberCount", 0))
    total_views = int(stats.get("viewCount", 0))
    video_count = int(stats.get("videoCount", 0))

    print(f"\n{'=' * 55}")
    print(f"  Canal       : {snippet['title']}")
    print(f"  Suscriptores: {subs:,}")
    print(f"  Vistas tot. : {total_views:,}")
    print(f"  Videos      : {video_count:,}")
    print(f"{'=' * 55}")

    print("\nObteniendo todos los videos (puede tardar un momento)...")
    video_ids = get_all_video_ids(playlist_id)
    print(f"Videos encontrados: {len(video_ids)} — obteniendo estadísticas...")

    raw = get_video_details(video_ids)
    videos = sorted([parse_video(v) for v in raw], key=lambda x: x["views"], reverse=True)

    avg_views = sum(v["views"] for v in videos) // len(videos) if videos else 0
    avg_eng = sum(v["engagement"] for v in videos) / len(videos) if videos else 0

    print(f"\n--- Resumen ---")
    print(f"  Promedio de vistas / video : {avg_views:,}")
    print(f"  Engagement promedio        : {avg_eng:.2f}%")

    print(f"\n--- Top 10 videos por vistas ---")
    for i, v in enumerate(videos[:10], 1):
        print(
            f"  {i:2}. {v['views']:>9,} vistas | {v['engagement']:>5.1f}% eng "
            f"| {v['view_rate']:>6.0f} v/día | {v['title'][:52]}"
        )

    print(f"\n--- Top 5 por engagement ---")
    by_eng = sorted(videos, key=lambda x: x["engagement"], reverse=True)
    for i, v in enumerate(by_eng[:5], 1):
        print(f"  {i}. {v['engagement']:>5.1f}%  | {v['views']:>9,} vistas | {v['title'][:55]}")

    all_tags = [tag for v in videos[:25] for tag in v["tags"]]
    if all_tags:
        top_tags = Counter(all_tags).most_common(12)
        print(f"\n--- Tags más frecuentes en tus Top 25 videos ---")
        for tag, count in top_tags:
            bar = "█" * count
            print(f"  {count:2}x  {bar:<12}  {tag}")

    underperformers = sorted(
        [v for v in videos if v["views"] < avg_views * 0.35 and v["age_days"] > 45],
        key=lambda x: x["view_rate"],
    )
    if underperformers:
        print(f"\n--- Videos con mayor oportunidad de mejora ---")
        print(f"  (bajo el 35% del promedio, con más de 45 días publicados)")
        for v in underperformers[:6]:
            print(f"  • {v['views']:>7,} vistas | {v['age_days']:>4}d | {v['title'][:60]}")


# ── Módulo 2: Buscador de oportunidades ──────────────────────────────────────

def find_opportunities(keyword: str) -> None:
    print(f"\nAnalizando mercado para: '{keyword}'...")

    resp = youtube.search().list(
        part="snippet",
        q=keyword,
        type="video",
        maxResults=25,
        order="viewCount",
    ).execute()

    items = resp.get("items", [])
    if not items:
        print("No se encontraron resultados.")
        return

    video_ids = [item["id"]["videoId"] for item in items]
    videos = [parse_video(v) for v in get_video_details(video_ids)]

    avg_views = sum(v["views"] for v in videos) / len(videos) if videos else 0
    avg_age = sum(v["age_days"] for v in videos) / len(videos) if videos else 0
    avg_eng = sum(v["engagement"] for v in videos) / len(videos) if videos else 0

    # Score: demanda alta (vistas) + contenido viejo (gap sin cubrir) = oportunidad
    demand = min(avg_views / 80_000, 10)
    gap = min(avg_age / 300, 5)
    score = demand + gap

    level = "ALTA" if score >= 7 else "MEDIA" if score >= 4 else "BAJA"
    level_icon = {"ALTA": ">>", "MEDIA": ">>", "BAJA": "--"}[level]

    print(f"\n{'=' * 55}")
    print(f"  Keyword            : {keyword}")
    print(f"  Videos analizados  : {len(videos)}")
    print(f"  Vistas prom. (top) : {avg_views:,.0f}")
    print(f"  Edad prom. contenido: {avg_age:.0f} días ({avg_age / 365:.1f} años)")
    print(f"  Engagement prom.   : {avg_eng:.2f}%")
    print(f"  Oportunidad        : {score:.1f}/15  [{level_icon} {level}]")
    print(f"{'=' * 55}")

    print(f"\n  Top videos encontrados:")
    for i, v in enumerate(videos[:10], 1):
        print(
            f"  {i:2}. {v['views']:>9,} vistas | {v['age_days']:>4}d | "
            f"{v['engagement']:.1f}% eng | {v['title'][:48]}"
        )

    print()
    if level == "ALTA":
        print(f"  Hay mucha demanda para '{keyword}' y el contenido tiene")
        print(f"  {avg_age:.0f} días en promedio — un video actualizado puede posicionarse bien.")
    elif level == "MEDIA":
        print(f"  Oportunidad moderada. Vale la pena si ya tienes el producto disponible.")
    else:
        print(f"  Competencia reciente o demanda baja. Considera una variante más específica.")

    print(f"\n  Sugerencias de keywords relacionados:")
    variants = [
        f"{keyword} 2025",
        f"review {keyword}",
        f"¿vale la pena {keyword}?",
        f"{keyword} unboxing",
        f"mejor {keyword}",
    ]
    for v in variants:
        print(f"    • {v}")


# ── Main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    print("=== YouTube Channel Analyzer ===\n")
    print("  1. Analizar mi canal")
    print("  2. Buscar oportunidades de contenido")

    choice = input("\nElige una opción [1/2]: ").strip()

    if choice == "1":
        channel = input("URL o @handle de tu canal (ej: @micanal): ").strip()
        if not channel:
            print("No se introdujo ningún canal.")
            return
        try:
            analyze_channel(channel)
        except HttpError as e:
            print(f"Error de API: {e}")

    elif choice == "2":
        keyword = input("Producto o categoría a analizar (ej: silla gamer, micrófono usb): ").strip()
        if not keyword:
            print("No se introdujo ningún keyword.")
            return
        try:
            find_opportunities(keyword)
        except HttpError as e:
            print(f"Error de API: {e}")

    else:
        print("Opción no válida.")


if __name__ == "__main__":
    main()
