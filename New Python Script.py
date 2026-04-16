
import asyncio
import re
from datetime import datetime, timedelta

from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, ChatPermissions, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from aiogram.filters import Command


TOKEN = "8794362321:AAGq3AGFoI7MzdmMqYXdPuBMuvVTLpXpa74"

# Хранилище пользователей на капче
captcha_users = {}


def full_permissions():
    return ChatPermissions(
        can_send_messages=True,
        can_send_audios=True,
        can_send_documents=True,
        can_send_photos=True,
        can_send_videos=True,
        can_send_video_notes=True,
        can_send_voice_notes=True,
        can_send_polls=True,
        can_send_other_messages=True,
        can_add_web_page_previews=True,
        can_change_info=False,
        can_invite_users=True,
        can_pin_messages=False
    )


def parse_time(time_str: str):
    allowed_times = {
        "10m": timedelta(minutes=10),
        "1h": timedelta(hours=1),
        "5h": timedelta(hours=5),
        "1d": timedelta(days=1)
    }
    return allowed_times.get(time_str.lower())


async def captcha_timeout(chat_id: int, user_id: int):
    await asyncio.sleep(60)

    if user_id in captcha_users:
        try:
            await bot.ban_chat_member(chat_id=chat_id, user_id=user_id)
        finally:
            del captcha_users[user_id]


# --- КАПЧА ПРИ ВХОДЕ ---
@dp.message(F.new_chat_members)
async def new_member(message: Message):
    for user in message.new_chat_members:
        # Ограничиваем пользователя
        await bot.restrict_chat_member(
            chat_id=message.chat.id,
            user_id=user.id,
            permissions=ChatPermissions(can_send_messages=False)
        )

        # Кнопка
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="тык", callback_data=f"captcha_{user.id}")]
        ])

        msg = await message.answer(
            "Добро пожаловать в нашу группу!\n"
            "При вступлении обязательно ознакомьтесь с правилами\n"
            "Что бы написать в чате, нажми на кнопку снизу",
            reply_markup=keyboard
        )

        captcha_users[user.id] = {
            "message_id": msg.message_id,
            "task": asyncio.create_task(captcha_timeout(message.chat.id, user.id))
        }


# --- ОБРАБОТКА КНОПКИ ---
@dp.callback_query(F.data.startswith("captcha_"))
async def captcha_check(callback: CallbackQuery):
    user_id = int(callback.data.split("_")[1])

    if callback.from_user.id != user_id:
        return await callback.answer("Это не твоя кнопка")

    if user_id not in captcha_users:
        return await callback.answer("Доступ открыт!")

    # Снимаем ограничения
    await bot.restrict_chat_member(
        chat_id=callback.message.chat.id,
        user_id=user_id,
        permissions=full_permissions()
    )

    # Удаляем сообщение
    await callback.message.delete()

    # Убираем из списка
    task = captcha_users[user_id]["task"]
    task.cancel()
    del captcha_users[user_id]

    await callback.answer("Доступ открыт!")


# --- МУТ ---
@dp.message(Command("mute"))
async def mute_user(message: Message):
    if message.from_user.id not in [admin.user.id for admin in await bot.get_chat_administrators(message.chat.id)]:
        return

    if not message.reply_to_message:
        return await message.reply("Ответь на сообщение пользователя.")

    args = message.text.split(maxsplit=2)

    if len(args) < 2:
        return await message.reply("Формат: /mute 10m причина")

    time_str = args[1]
    reason = args[2] if len(args) > 2 else "без причины"

    delta = parse_time(time_str)
    if not delta:
        return await message.reply("Доступное время: 10m, 1h, 5h, 1d")

    user_id = message.reply_to_message.from_user.id
    until_date = datetime.now() + delta

    await bot.restrict_chat_member(
        chat_id=message.chat.id,
        user_id=user_id,
        permissions=ChatPermissions(can_send_messages=False),
        until_date=until_date
    )

    await message.answer(
        f"Пользователь замучен.\n"
        f"Время: {time_str}\n"
        f"Причина: {reason}"
    )


# --- АНМУТ ---
@dp.message(Command("unmute"))
async def unmute_user(message: Message):
    if not message.reply_to_message:
        return

    user_id = message.reply_to_message.from_user.id

    await bot.restrict_chat_member(
        chat_id=message.chat.id,
        user_id=user_id,
        permissions=full_permissions()
    )

    await message.answer("Пользователь размучен.")


# --- БАН ---
@dp.message(Command("ban"))
async def ban_user(message: Message):
    if not message.reply_to_message:
        return

    args = message.text.split(maxsplit=1)
    reason = args[1] if len(args) > 1 else "без причины"

    user_id = message.reply_to_message.from_user.id

    await bot.ban_chat_member(chat_id=message.chat.id, user_id=user_id)
    await message.answer(
        f"Пользователь забанен.\n"
        f"Причина: {reason}"
    )


# --- АНБАН ---
@dp.message(Command("unban"))
async def unban_user(message: Message):
    if not message.reply_to_message:
        return

    user_id = message.reply_to_message.from_user.id

    await bot.unban_chat_member(chat_id=message.chat.id, user_id=user_id)
    await message.answer("Пользователь разбанен.")


# --- ЗАПУСК ---
async def main():
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
