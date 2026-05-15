from __future__ import annotations

import random
import string
import re
from typing import Optional


def generate_unique_code(length: int = 8) -> str:
    """Generate a random alphanumeric code for a movie."""
    chars = string.ascii_uppercase + string.digits
    return "".join(random.choices(chars, k=length))


def format_duration(seconds: Optional[int]) -> str:
    if not seconds:
        return "Unknown"
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h}h {m}m"
    return f"{m}m {s}s"


def format_views(views: int) -> str:
    if views >= 1_000_000:
        return f"{views / 1_000_000:.1f}M"
    if views >= 1_000:
        return f"{views / 1_000:.1f}K"
    return str(views)


def sanitize_query(text: str) -> str:
    """Strip dangerous characters from search input."""
    return re.sub(r"[^\w\s\-\.\,\!\?\(\)]", "", text).strip()[:200]


def escape_md(text: str) -> str:
    """Escape MarkdownV2 special characters."""
    special = r"\_*[]()~`>#+-=|{}.!"
    return "".join(f"\\{c}" if c in special else c for c in text)


def build_movie_caption(movie) -> str:
    """Build a rich MarkdownV2 caption for a movie."""
    lines = [f"🎬 *{escape_md(movie.title)}*"]
    if movie.year:
        lines.append(f"📅 Year: {escape_md(str(movie.year))}")
    if movie.genre:
        lines.append(f"🎭 Genre: {escape_md(movie.genre)}")
    if movie.duration:
        lines.append(f"⏱ Duration: {escape_md(format_duration(movie.duration))}")
    if movie.description:
        lines.append(f"\n📝 _{escape_md(movie.description)}_")
    lines.append(f"\n👁 Views: {escape_md(format_views(movie.views))}")
    lines.append(f"🔑 Code: `{escape_md(movie.unique_code)}`")
    return "\n".join(lines)
