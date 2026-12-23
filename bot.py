import asyncio
import logging
import os
from aiohttp import web
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import Message, CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

if not TOKEN:
    raise RuntimeError("Укажи BOT_TOKEN в файле .env")

logging.basicConfig(level=logging.INFO)
bot = Bot(TOKEN)
dp = Dispatcher()

SERVICES = {
    "exocad": "Установка Exocad",
    "hyperdent": "Настройка HyperDent",
    "blender": "Blender for Dental / IBAR",
    "strategies": "Корректировка CAM-стратегий",
    "other": "Другая задача",
}

class RequestForm(StatesGroup):
    name = State()
    contact = State()
    details = State()

def main_menu():
    kb = InlineKeyboardBuilder()
    kb.button(text="🦷 Оставить заявку", callback_data="new_request")
    kb.button(text="💻 Услуги", callback_data="services")
    kb.button(text="💰 Прайс / стоимость", callback_data="price")
    kb.button(text="ℹ️ О CAD/CAM Assistant", callback_data="about")
    kb.adjust(1)
    return kb.as_markup()

def service_menu():
    kb = InlineKeyboardBuilder()
    for key, title in SERVICES.items():
        kb.button(text=title, callback_data=f"service:{key}")
    kb.button(text="⬅️ В главное меню", callback_data="home")
    kb.adjust(1)
    return kb.as_markup()

@dp.message(CommandStart())
async def start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "Привет! 👋 Это CAD/CAM Assistant — помощь с Dental CAD/CAM.\n\n"
        "Здесь можно выбрать услугу и отправить заявку. Мы свяжемся с тобой.",
        reply_markup=main_menu()
    )

@dp.callback_query(F.data == "home")
async def home(call: CallbackQuery, state: FSMContext):
    await state.clear()
    await call.message.edit_text("Главное меню:", reply_markup=main_menu())
    await call.answer()

@dp.callback_query(F.data == "services")
async def services(call: CallbackQuery):
    text = (
        "🦷 *Услуги CAD/CAM Assistant*\n\n"
        "• Установка Exocad\n"
        "• Настройка Blender for Dental / IBAR\n"
        "• Настройка HyperDent\n"
        "• Корректировка и проверка CAM-стратегий\n"
        "• Помощь с библиотеками и рабочими процессами\n\n"
        "Выбери услугу, чтобы оставить заявку."
    )
    await call.message.edit_text(text, parse_mode="Markdown", reply_markup=service_menu())
    await call.answer()

@dp.callback_query(F.data == "price")
async def price(call: CallbackQuery):
    await call.message.edit_text(
        "💰 Стоимость зависит от задачи и сложности.\n"
        "Напиши, что нужно сделать — уточним объём работ и назовём цену.",
        reply_markup=main_menu()
    )
    await call.answer()

@dp.callback_query(F.data == "about")
async def about(call: CallbackQuery):
    await call.message.edit_text(
        "CAD/CAM Assistant — удалённая и локальная помощь по Dental CAD/CAM: "
        "установка, настройка программ и поддержка CAM-процессов.",
        reply_markup=main_menu()
    )
    await call.answer()

@dp.callback_query(F.data == "new_request")
async def new_request(call: CallbackQuery, state: FSMContext):
    await state.set_state(RequestForm.name)
    await call.message.answer("Как к тебе обращаться?")
    await call.answer()

@dp.callback_query(F.data.startswith("service:"))
async def choose_service(call: CallbackQuery, state: FSMContext):
    key = call.data.split(":", 1)[1]
    await state.update_data(service=SERVICES.get(key, "Другая задача"))
    await state.set_state(RequestForm.name)
    await call.message.answer(
        f"Выбрано: {SERVICES.get(key, 'Другая задача')}.\nКак к тебе обращаться?"
    )
    await call.answer()

@dp.message(RequestForm.name)
async def get_name(message: Message, state: FSMContext):
    await state.update_data(name=message.text.strip())
    await state.set_state(RequestForm.contact)
    await message.answer("Оставь контакт для связи: Telegram @username или номер телефона.")

@dp.message(RequestForm.contact)
async def get_contact(message: Message, state: FSMContext):
    await state.update_data(contact=message.text.strip())
    await state.set_state(RequestForm.details)
    await message.answer("Кратко опиши задачу: программа, версия, станок и что требуется сделать.")

@dp.message(RequestForm.details)
async def get_details(message: Message, state: FSMContext):
    data = await state.get_data()
    service = data.get("service", "Не выбрана")
    username = f"@{message.from_user.username}" if message.from_user.username else "не указан"
    admin_text = (
        "🆕 *Новая заявка CAD/CAM Assistant*\n\n"
        f"*Услуга:* {service}\n"
        f"*Имя:* {data.get('name', '-')}\n"
        f"*Контакт:* {data.get('contact', '-')}\n"
        f"*Задача:* {message.text.strip()}\n"
        f"*Telegram:* {username}\n"
        f"*User ID:* `{message.from_user.id}`"
    )
    if ADMIN_ID:
        await bot.send_message(ADMIN_ID, admin_text, parse_mode="Markdown")
    await message.answer(
        "✅ Заявка отправлена!\n"
        "Спасибо. Если контакт указан верно, с тобой свяжутся.",
        reply_markup=main_menu()
    )
    await state.clear()

async def health(request):
    return web.Response(text="CAD/CAM Assistant is running")

async def start_health_server():
    app = web.Application()
    app.router.add_get("/", health)
    app.router.add_get("/health", health)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.getenv("PORT", "10000"))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    logging.info("Health server listening on port %s", port)
    return runner

async def main():
    runner = await start_health_server()
    try:
        await dp.start_polling(bot)
    finally:
        await runner.cleanup()
        await bot.session.close()

if __name__ == "__main__":
    asyncio.run(main())
