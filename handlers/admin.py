from __future__ import annotations

import logging
from typing import Optional

from aiogram import Router, F, Bot
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database.repositories import ChannelRepo, MovieRepo
from handlers.states import (
    AddMovieStates,
    DeleteMovieStates,
    AddChannelStates,
    RemoveChannelStates,
)
from keyboards.inline import admin_panel_keyboard, cancel_keyboard, confirm_keyboard
from services.movie_service import (
    upload_movie_to_storage,
    create_movie,
    delete_movie,
    get_stats,
)
from utils.helpers import generate_unique_code, format_views
from utils.redis_client import invalidate_channels_cache

logger = logging.getLogger(__name__)
router = Router(name="admin")


def is_admin(user_id: int) -> bool:
    return user_id in settings.admin_ids_list


# ─── Admin Filter ─────────────────────────────────────────────────────────────

class AdminFilter:
    async def __call__(self, message: Message) -> bool:
        return is_admin(message.from_user.id)


# ─── /admin ───────────────────────────────────────────────────────────────────

@router.message(Command("admin"))
async def cmd_admin(message: Message) -> None:
    if not is_admin(message.from_user.id):
        await message.answer("❌ Access denied.")
        return
    await message.answer(
        "🎛 <b>Admin Panel</b>\n\nSelect an action:",
        reply_markup=admin_panel_keyboard(),
        parse_mode="HTML",
    )


# ─── /stats ───────────────────────────────────────────────────────────────────

@router.message(Command("stats"))
async def cmd_stats(message: Message, session: AsyncSession) -> None:
    if not is_admin(message.from_user.id):
        return
    await _send_stats(message, session)


@router.callback_query(F.data == "admin:stats")
async def cb_stats(callback: CallbackQuery, session: AsyncSession) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Access denied.", show_alert=True)
        return
    await _send_stats(callback.message, session)
    await callback.answer()


async def _send_stats(message: Message, session: AsyncSession) -> None:
    stats = await get_stats(session)
    top_searched = stats["top_searched"]

    top_txt = ""
    for i, (query, cnt) in enumerate(top_searched, 1):
        top_txt += f"  {i}. <code>{query}</code> — {cnt}x\n"

    text = (
        "📊 <b>Bot Statistics</b>\n\n"
        f"👥 Total Users: <b>{stats['total_users']:,}</b>\n"
        f"📅 Daily Active: <b>{stats['daily_active']:,}</b>\n"
        f"🎬 Total Movies: <b>{stats['total_movies']:,}</b>\n"
        f"🔍 Total Searches: <b>{stats['total_searches']:,}</b>\n\n"
        f"🔥 <b>Top Searched:</b>\n{top_txt or '  — none yet —'}"
    )
    await message.answer(text, parse_mode="HTML")


# ═══════════════════════════════════════════════════════════════════════════════
#  ADD MOVIE FSM
# ═══════════════════════════════════════════════════════════════════════════════

@router.message(Command("add_movie"))
async def cmd_add_movie(message: Message, state: FSMContext) -> None:
    if not is_admin(message.from_user.id):
        return
    await _start_add_movie(message, state)


@router.callback_query(F.data == "admin:add_movie")
async def cb_add_movie(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Access denied.", show_alert=True)
        return
    await callback.answer()
    await _start_add_movie(callback.message, state)


async def _start_add_movie(message: Message, state: FSMContext) -> None:
    await state.set_state(AddMovieStates.waiting_for_video)
    await message.answer(
        "🎬 <b>Add New Movie</b>\n\n"
        "Step 1/5: Send me the video file.\n\n"
        "⚠️ <i>It will be stored in the private storage channel.</i>",
        reply_markup=cancel_keyboard(),
        parse_mode="HTML",
    )


@router.message(AddMovieStates.waiting_for_video, F.video | F.document)
async def receive_video(message: Message, state: FSMContext, bot: Bot) -> None:
    """Receive video, upload to storage channel, extract file_id."""
    status_msg = await message.answer("⏳ Uploading to storage channel...")

    try:
        file_id, storage_msg_id = await upload_movie_to_storage(bot, message)
    except Exception as e:
        logger.error(f"Storage upload failed: {e}", exc_info=True)
        await status_msg.edit_text(
            "❌ Failed to upload to storage channel.\n"
            "Make sure the bot is an admin in the storage channel."
        )
        return

    await state.update_data(
        file_id=file_id,
        storage_message_id=storage_msg_id,
    )
    await state.set_state(AddMovieStates.waiting_for_title)
    await status_msg.edit_text(
        "✅ Video uploaded to storage!\n\n"
        "Step 2/5: Send me the movie <b>title</b>:",
        parse_mode="HTML",
    )



@router.message(AddMovieStates.waiting_for_video)
async def receive_video_wrong_type(message: Message, state: FSMContext) -> None:
    """Handle wrong input (non-video) when expecting a video file."""
    await message.answer(
        "⚠️ Please send a <b>video file</b> or <b>document</b>.\n\nPress ❌ Cancel to abort.",
        reply_markup=cancel_keyboard(),
        parse_mode="HTML",
    )


@router.message(AddMovieStates.waiting_for_title, F.text)
async def receive_title(message: Message, state: FSMContext) -> None:
    title = message.text.strip()[:512]
    if len(title) < 2:
        await message.answer("⚠️ Title too short. Please enter a proper title.")
        return

    # Auto-generate a unique code suggestion
    suggested_code = generate_unique_code()
    await state.update_data(title=title)
    await state.set_state(AddMovieStates.waiting_for_code)
    await message.answer(
        f"Step 3/5: Enter a <b>unique code</b> for this movie.\n\n"
        f"💡 Suggested: <code>{suggested_code}</code>\n"
        f"(Reply with the code or type your own. Use only A-Z, 0-9.)",
        reply_markup=cancel_keyboard(),
        parse_mode="HTML",
    )


@router.message(AddMovieStates.waiting_for_code, F.text)
async def receive_code(message: Message, state: FSMContext, session: AsyncSession) -> None:
    import re
    code = message.text.strip().upper()

    if not re.match(r"^[A-Z0-9]{3,20}$", code):
        await message.answer(
            "⚠️ Invalid code. Use only letters A-Z and digits 0-9 (3-20 characters)."
        )
        return

    repo = MovieRepo(session)
    if await repo.code_exists(code):
        await message.answer(f"⚠️ Code <code>{code}</code> already exists. Choose another.", parse_mode="HTML")
        return

    await state.update_data(unique_code=code)
    await state.set_state(AddMovieStates.waiting_for_description)
    await message.answer(
        "Step 4/5: Send a short <b>description</b> (or /skip):",
        reply_markup=cancel_keyboard(),
        parse_mode="HTML",
    )


@router.message(AddMovieStates.waiting_for_description, F.text)
async def receive_description(message: Message, state: FSMContext) -> None:
    text = message.text.strip()
    description = None if text == "/skip" else text[:1000]
    await state.update_data(description=description)
    await state.set_state(AddMovieStates.waiting_for_year)
    await message.answer(
        "Step 5/5: Enter the <b>release year</b> (or /skip):",
        reply_markup=cancel_keyboard(),
        parse_mode="HTML",
    )


@router.message(AddMovieStates.waiting_for_year, F.text)
async def receive_year(message: Message, state: FSMContext) -> None:
    text = message.text.strip()
    year = None
    if text != "/skip":
        try:
            year = int(text)
            if not (1888 <= year <= 2100):
                raise ValueError
        except ValueError:
            await message.answer("⚠️ Invalid year. Please enter a 4-digit year or /skip.")
            return

    await state.update_data(year=year)
    await state.set_state(AddMovieStates.waiting_for_genre)
    await message.answer(
        "Optional: Enter the <b>genre</b> (or /skip):\n\n"
        "<i>e.g. Action, Drama, Comedy, Sci-Fi</i>",
        reply_markup=cancel_keyboard(),
        parse_mode="HTML",
    )


@router.message(AddMovieStates.waiting_for_genre, F.text)
async def receive_genre(message: Message, state: FSMContext) -> None:
    text = message.text.strip()
    genre = None if text == "/skip" else text[:256]
    await state.update_data(genre=genre)
    await state.set_state(AddMovieStates.confirming)

    data = await state.get_data()
    summary = (
        "📋 <b>Movie Summary</b>\n\n"
        f"🎬 <b>Title:</b> {data['title']}\n"
        f"🔑 <b>Code:</b> <code>{data['unique_code']}</code>\n"
        f"📝 <b>Description:</b> {data.get('description') or '—'}\n"
        f"📅 <b>Year:</b> {data.get('year') or '—'}\n"
        f"🎭 <b>Genre:</b> {data.get('genre') or '—'}\n\n"
        "Confirm to save this movie?"
    )
    await message.answer(
        summary,
        reply_markup=confirm_keyboard("add_movie", data["unique_code"]),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("confirm:add_movie:"))
async def confirm_add_movie(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Access denied.", show_alert=True)
        return

    data = await state.get_data()
    await state.clear()

    try:
        movie = await create_movie(
            session=session,
            title=data["title"],
            unique_code=data["unique_code"],
            file_id=data["file_id"],
            storage_message_id=data.get("storage_message_id"),
            description=data.get("description"),
            year=data.get("year"),
            genre=data.get("genre"),
            duration=data.get("duration"),
            added_by=callback.from_user.id,
        )
        await callback.message.edit_text(
            f"✅ <b>Movie added successfully!</b>\n\n"
            f"🎬 <b>{movie.title}</b>\n"
            f"🔑 Code: <code>{movie.unique_code}</code>",
            parse_mode="HTML",
        )
    except Exception as e:
        logger.error(f"Failed to save movie: {e}", exc_info=True)
        await callback.message.edit_text(f"❌ Failed to save movie: {e}")

    await callback.answer()


# ═══════════════════════════════════════════════════════════════════════════════
#  DELETE MOVIE FSM
# ═══════════════════════════════════════════════════════════════════════════════

@router.message(Command("delete_movie"))
async def cmd_delete_movie(message: Message, state: FSMContext) -> None:
    if not is_admin(message.from_user.id):
        return
    await _start_delete_movie(message, state)


@router.callback_query(F.data == "admin:del_movie")
async def cb_delete_movie(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Access denied.", show_alert=True)
        return
    await callback.answer()
    await _start_delete_movie(callback.message, state)


async def _start_delete_movie(message: Message, state: FSMContext) -> None:
    await state.set_state(DeleteMovieStates.waiting_for_code)
    await message.answer(
        "🗑 <b>Delete Movie</b>\n\nEnter the unique code of the movie to delete:",
        reply_markup=cancel_keyboard(),
        parse_mode="HTML",
    )


@router.message(DeleteMovieStates.waiting_for_code, F.text)
async def receive_delete_code(message: Message, state: FSMContext, session: AsyncSession) -> None:
    code = message.text.strip().upper()
    repo = MovieRepo(session)
    movie = await repo.get_by_code(code)

    if not movie:
        await message.answer(f"❌ No active movie with code <code>{code}</code>.", parse_mode="HTML")
        return

    await state.update_data(code=code)
    await state.set_state(DeleteMovieStates.confirming)
    await message.answer(
        f"⚠️ Are you sure you want to delete:\n\n"
        f"🎬 <b>{movie.title}</b> (<code>{movie.unique_code}</code>)\n\n"
        f"This will mark it inactive. The file in storage channel is kept.",
        reply_markup=confirm_keyboard("del_movie", code),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("confirm:del_movie:"))
async def confirm_delete_movie(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Access denied.", show_alert=True)
        return

    data = await state.get_data()
    code = data.get("code") or callback.data.split(":", 2)[2]
    await state.clear()

    success = await delete_movie(session, code)
    if success:
        await callback.message.edit_text(
            f"✅ Movie with code <code>{code}</code> has been deleted.",
            parse_mode="HTML",
        )
    else:
        await callback.message.edit_text("❌ Movie not found or already deleted.")

    await callback.answer()


# ═══════════════════════════════════════════════════════════════════════════════
#  ADD CHANNEL FSM
# ═══════════════════════════════════════════════════════════════════════════════

@router.message(Command("add_channel"))
async def cmd_add_channel(message: Message, state: FSMContext) -> None:
    if not is_admin(message.from_user.id):
        return
    await _start_add_channel(message, state)


@router.callback_query(F.data == "admin:add_channel")
async def cb_add_channel(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Access denied.", show_alert=True)
        return
    await callback.answer()
    await _start_add_channel(callback.message, state)


async def _start_add_channel(message: Message, state: FSMContext) -> None:
    await state.set_state(AddChannelStates.waiting_for_channel_id)
    await message.answer(
        "📢 <b>Add Required Channel</b>\n\n"
        "Step 1/3: Send the <b>channel ID</b>.\n\n"
        "💡 <i>To get channel ID: forward a message from your channel to @userinfobot</i>\n"
        "Format: <code>-1001234567890</code>",
        reply_markup=cancel_keyboard(),
        parse_mode="HTML",
    )


@router.message(AddChannelStates.waiting_for_channel_id, F.text)
async def receive_channel_id(message: Message, state: FSMContext, bot: Bot) -> None:
    text = message.text.strip()
    try:
        channel_id = int(text)
    except ValueError:
        await message.answer("⚠️ Invalid format. Send a numeric channel ID like <code>-1001234567890</code>.", parse_mode="HTML")
        return

    # Try to get channel info
    try:
        chat = await bot.get_chat(channel_id)
        channel_name = chat.title or "Unknown"
    except Exception:
        channel_name = f"Channel {channel_id}"

    await state.update_data(channel_id=channel_id, channel_name=channel_name)
    await state.set_state(AddChannelStates.waiting_for_channel_name)
    await message.answer(
        f"Step 2/3: Detected name: <b>{channel_name}</b>\n\n"
        "Enter a display name (or /keep to use detected name):",
        reply_markup=cancel_keyboard(),
        parse_mode="HTML",
    )


@router.message(AddChannelStates.waiting_for_channel_name, F.text)
async def receive_channel_name(message: Message, state: FSMContext) -> None:
    text = message.text.strip()
    if text != "/keep":
        await state.update_data(channel_name=text[:256])
    await state.set_state(AddChannelStates.waiting_for_invite_link)
    await message.answer(
        "Step 3/3: Send the <b>invite link</b> for this channel:\n\n"
        "<i>Format: https://t.me/+xxxx or https://t.me/channelname</i>",
        reply_markup=cancel_keyboard(),
        parse_mode="HTML",
    )


@router.message(AddChannelStates.waiting_for_invite_link, F.text)
async def receive_invite_link(message: Message, state: FSMContext) -> None:
    link = message.text.strip()
    if not link.startswith("https://t.me/"):
        await message.answer("⚠️ Invalid link format. Must start with https://t.me/")
        return

    await state.update_data(invite_link=link)
    await state.set_state(AddChannelStates.confirming)

    data = await state.get_data()
    await message.answer(
        f"📋 <b>Channel Summary</b>\n\n"
        f"🆔 ID: <code>{data['channel_id']}</code>\n"
        f"📢 Name: <b>{data['channel_name']}</b>\n"
        f"🔗 Link: {data['invite_link']}\n\n"
        "Confirm to add this channel?",
        reply_markup=confirm_keyboard("add_channel", str(data["channel_id"])),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("confirm:add_channel:"))
async def confirm_add_channel(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Access denied.", show_alert=True)
        return

    data = await state.get_data()
    await state.clear()

    repo = ChannelRepo(session)
    if await repo.exists(data["channel_id"]):
        await callback.message.edit_text("⚠️ This channel is already added.")
        await callback.answer()
        return

    await repo.add(
        channel_id=data["channel_id"],
        channel_name=data["channel_name"],
        invite_link=data["invite_link"],
        added_by=callback.from_user.id,
    )
    await invalidate_channels_cache()

    await callback.message.edit_text(
        f"✅ Channel <b>{data['channel_name']}</b> added to required subscriptions!",
        parse_mode="HTML",
    )
    await callback.answer()


# ═══════════════════════════════════════════════════════════════════════════════
#  REMOVE CHANNEL FSM
# ═══════════════════════════════════════════════════════════════════════════════

@router.message(Command("remove_channel"))
async def cmd_remove_channel(message: Message, state: FSMContext, session: AsyncSession) -> None:
    if not is_admin(message.from_user.id):
        return
    await _start_remove_channel(message, state, session)


@router.callback_query(F.data == "admin:rm_channel")
async def cb_remove_channel(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Access denied.", show_alert=True)
        return
    await callback.answer()
    await _start_remove_channel(callback.message, state, session)


async def _start_remove_channel(message: Message, state: FSMContext, session: AsyncSession) -> None:
    repo = ChannelRepo(session)
    channels = await repo.get_all_active()

    if not channels:
        await message.answer("📭 No required channels configured yet.")
        return

    lines = ["📢 <b>Active Required Channels:</b>\n"]
    for ch in channels:
        lines.append(f"• <code>{ch.channel_id}</code> — {ch.channel_name}")

    lines.append("\nSend the channel ID to remove:")
    await state.set_state(RemoveChannelStates.waiting_for_channel_id)
    await message.answer("\n".join(lines), reply_markup=cancel_keyboard(), parse_mode="HTML")


@router.message(RemoveChannelStates.waiting_for_channel_id, F.text)
async def receive_remove_channel_id(message: Message, state: FSMContext, session: AsyncSession) -> None:
    try:
        channel_id = int(message.text.strip())
    except ValueError:
        await message.answer("⚠️ Invalid channel ID.")
        return

    repo = ChannelRepo(session)
    if not await repo.exists(channel_id):
        await message.answer(f"❌ Channel <code>{channel_id}</code> not found.", parse_mode="HTML")
        return

    await state.update_data(channel_id=channel_id)
    await state.set_state(RemoveChannelStates.confirming)
    await message.answer(
        f"⚠️ Remove channel <code>{channel_id}</code> from required subscriptions?",
        reply_markup=confirm_keyboard("rm_channel", str(channel_id)),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("confirm:rm_channel:"))
async def confirm_remove_channel(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Access denied.", show_alert=True)
        return

    data = await state.get_data()
    channel_id = data.get("channel_id") or int(callback.data.split(":", 2)[2])
    await state.clear()

    repo = ChannelRepo(session)
    removed = await repo.remove(channel_id)
    await invalidate_channels_cache()

    if removed:
        await callback.message.edit_text(
            f"✅ Channel <code>{channel_id}</code> removed from requirements.",
            parse_mode="HTML",
        )
    else:
        await callback.message.edit_text("❌ Channel not found.")
    await callback.answer()
