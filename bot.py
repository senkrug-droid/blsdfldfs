# bot.py
import asyncio
import logging
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    ReplyKeyboardMarkup, KeyboardButton,
    InlineKeyboardMarkup, InlineKeyboardButton,
    Message, CallbackQuery
)
from aiogram.utils.keyboard import ReplyKeyboardBuilder, InlineKeyboardBuilder

import config
from db import *

# Логирование
logging.basicConfig(level=logging.INFO)

# Глобальные переменные, бот создадим в main()
bot = None
dp = Dispatcher()

# ======================= Состояния для админки =======================
class AdminStates(StatesGroup):
    waiting_for_category = State()
    waiting_for_name = State()
    waiting_for_description = State()
    waiting_for_price = State()
    waiting_for_photo = State()
    editing_product_id = State()
    editing_field = State()
    waiting_for_about = State()
    waiting_for_contacts = State()

# ======================= Клавиатуры =======================
def main_user_menu():
    builder = ReplyKeyboardBuilder()
    builder.add(KeyboardButton(text="🛒 Каталог"))
    builder.add(KeyboardButton(text="🛍 Корзина"))
    builder.add(KeyboardButton(text="ℹ️ О нас"))
    builder.add(KeyboardButton(text="📞 Контакты"))
    builder.adjust(2)
    return builder.as_markup(resize_keyboard=True)

def admin_menu():
    builder = ReplyKeyboardBuilder()
    builder.add(KeyboardButton(text="➕ Добавить товар"))
    builder.add(KeyboardButton(text="📋 Все товары"))
    builder.add(KeyboardButton(text="⚙️ Настройки"))
    builder.add(KeyboardButton(text="🏠 В главное меню"))
    builder.adjust(2)
    return builder.as_markup(resize_keyboard=True)

# ======================= Хранилище корзин =======================
cart = {}

# ======================= Базовые команды =======================
@dp.message(Command("start"))
async def cmd_start(message: Message):
    if message.from_user.id == config.ADMIN_ID:
        await message.answer("Админ-панель активирована.", reply_markup=admin_menu())
    else:
        await message.answer("Добро пожаловать в магазин сборок ПК!", reply_markup=main_user_menu())

@dp.message(F.text == "🏠 В главное меню")
async def to_main_menu(message: Message):
    if message.from_user.id == config.ADMIN_ID:
        await message.answer("Вы в главном меню.", reply_markup=main_user_menu())
    else:
        await message.answer("Главное меню.", reply_markup=main_user_menu())

# ======================= КАТАЛОГ =======================
@dp.message(F.text == "🛒 Каталог")
async def show_categories(message: Message):
    categories = await get_categories()
    if not categories:
        await message.answer("Каталог пока пуст.")
        return
    builder = InlineKeyboardBuilder()
    for cat in categories:
        builder.add(InlineKeyboardButton(text=cat, callback_data=f"cat_{cat}"))
    builder.adjust(2)
    await message.answer("Выберите категорию:", reply_markup=builder.as_markup())

@dp.callback_query(F.data.startswith("cat_"))
async def show_products_in_category(callback: CallbackQuery):
    category = callback.data[4:]
    products = await get_products_by_category(category)
    if not products:
        await callback.message.answer("В этой категории пока нет товаров.")
        await callback.answer()
        return
    for prod in products:
        prod_id, name, desc, price, photo = prod
        text = f"<b>{name}</b>\n{desc}\nЦена: <b>{price}₽</b>"
        kb = InlineKeyboardBuilder()
        kb.add(InlineKeyboardButton(text="В корзину", callback_data=f"addtocart_{prod_id}"))
        kb.add(InlineKeyboardButton(text="Подробнее", callback_data=f"info_{prod_id}"))
        if photo:
            await callback.message.answer_photo(photo, caption=text, parse_mode="HTML", reply_markup=kb.as_markup())
        else:
            await callback.message.answer(text, parse_mode="HTML", reply_markup=kb.as_markup())
    await callback.answer()

@dp.callback_query(F.data.startswith("info_"))
async def product_info(callback: CallbackQuery):
    prod_id = int(callback.data.split("_")[1])
    prod = await get_product(prod_id)
    if prod:
        _, cat, name, desc, price, photo = prod
        text = f"<b>{name}</b>\nКатегория: {cat}\n{desc}\nЦена: {price}₽"
        await callback.message.answer(text, parse_mode="HTML")
    await callback.answer()

# ======================= КОРЗИНА =======================
@dp.callback_query(F.data.startswith("addtocart_"))
async def add_to_cart(callback: CallbackQuery):
    prod_id = int(callback.data.split("_")[1])
    user_id = callback.from_user.id
    cart.setdefault(user_id, {})
    cart[user_id][prod_id] = cart[user_id].get(prod_id, 0) + 1
    await callback.answer("Товар добавлен в корзину ✅")
    await callback.message.answer("Товар добавлен! 🛒")

@dp.message(F.text == "🛍 Корзина")
async def show_cart(message: Message):
    user_id = message.from_user.id
    items = cart.get(user_id, {})
    if not items:
        await message.answer("Корзина пуста.")
        return
    text_parts = ["<b>Ваша корзина:</b>"]
    total = 0
    kb = InlineKeyboardBuilder()
    for prod_id, qty in items.items():
        prod = await get_product(prod_id)
        if prod:
            _, _, name, _, price, _ = prod
            subtotal = price * qty
            total += subtotal
            text_parts.append(f"{name} x{qty} = {subtotal}₽")
            kb.add(InlineKeyboardButton(text=f"❌ Удалить {name}", callback_data=f"removecart_{prod_id}"))
    text_parts.append(f"\n<b>Итого: {total}₽</b>")
    kb.add(InlineKeyboardButton(text="📝 Оформить заказ", callback_data="checkout"))
    kb.adjust(1)
    await message.answer("\n".join(text_parts), parse_mode="HTML", reply_markup=kb.as_markup())

@dp.callback_query(F.data.startswith("removecart_"))
async def remove_from_cart(callback: CallbackQuery):
    prod_id = int(callback.data.split("_")[1])
    user_id = callback.from_user.id
    if user_id in cart and prod_id in cart[user_id]:
        del cart[user_id][prod_id]
    await callback.answer("Удалено из корзины.")
    await show_cart(callback.message)

@dp.callback_query(F.data == "checkout")
async def checkout(callback: CallbackQuery):
    user_id = callback.from_user.id
    items = cart.get(user_id, {})
    if not items:
        await callback.answer("Корзина пуста!")
        return
    text = f"🛎 <b>Новый заказ!</b>\nОт пользователя: @{callback.from_user.username or 'без username'} (ID: {user_id})\n\n"
    total = 0
    for prod_id, qty in items.items():
        prod = await get_product(prod_id)
        if prod:
            name, price = prod[2], prod[4]
            subtotal = price * qty
            total += subtotal
            text += f"{name} x{qty} = {subtotal}₽\n"
    text += f"\n<b>Сумма: {total}₽</b>"
    await bot.send_message(config.ADMIN_ID, text, parse_mode="HTML")
    cart[user_id] = {}
    await callback.message.answer("Заказ оформлен! Менеджер скоро свяжется с вами.")
    await callback.answer()

# ======================= ИНФО СТРАНИЦЫ =======================
@dp.message(F.text == "ℹ️ О нас")
async def about(message: Message):
    about_text = await get_setting("about")
    await message.answer(about_text)

@dp.message(F.text == "📞 Контакты")
async def contacts(message: Message):
    contacts_text = await get_setting("contacts")
    await message.answer(contacts_text)

# ======================= АДМИНКА =======================
def is_admin(user_id: int) -> bool:
    return user_id == config.ADMIN_ID

@dp.message(F.text == "➕ Добавить товар", StateFilter(None))
async def add_product_start(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    await message.answer("Введите категорию (например, Игровые, Офисные):")
    await state.set_state(AdminStates.waiting_for_category)

@dp.message(AdminStates.waiting_for_category)
async def process_category(message: Message, state: FSMContext):
    await state.update_data(category=message.text)
    await message.answer("Введите название сборки:")
    await state.set_state(AdminStates.waiting_for_name)

@dp.message(AdminStates.waiting_for_name)
async def process_name(message: Message, state: FSMContext):
    await state.update_data(name=message.text)
    await message.answer("Введите описание:")
    await state.set_state(AdminStates.waiting_for_description)

@dp.message(AdminStates.waiting_for_description)
async def process_description(message: Message, state: FSMContext):
    await state.update_data(description=message.text)
    await message.answer("Введите цену (целое число):")
    await state.set_state(AdminStates.waiting_for_price)

@dp.message(AdminStates.waiting_for_price)
async def process_price(message: Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("Цена должна быть числом. Попробуйте снова:")
        return
    await state.update_data(price=int(message.text))
    await message.answer("Отправьте фото товара (или нажмите /skip для пропуска):")
    await state.set_state(AdminStates.waiting_for_photo)

@dp.message(AdminStates.waiting_for_photo, F.photo)
async def process_photo(message: Message, state: FSMContext):
    photo_id = message.photo[-1].file_id
    data = await state.get_data()
    await add_product(data['category'], data['name'], data['description'], data['price'], photo_id)
    await message.answer("✅ Товар добавлен с фото!")
    await state.clear()

@dp.message(AdminStates.waiting_for_photo, Command("skip"))
async def skip_photo(message: Message, state: FSMContext):
    data = await state.get_data()
    await add_product(data['category'], data['name'], data['description'], data['price'])
    await message.answer("✅ Товар добавлен без фото.")
    await state.clear()

@dp.message(F.text == "📋 Все товары")
async def list_all_products(message: Message):
    if not is_admin(message.from_user.id):
        return
    categories = await get_categories()
    if not categories:
        await message.answer("Товаров нет.")
        return
    for cat in categories:
        products = await get_products_by_category(cat)
        await message.answer(f"<b>Категория: {cat}</b>", parse_mode="HTML")
        for prod in products:
            prod_id, name, desc, price, photo = prod
            text = f"ID: {prod_id}\n{name} - {price}₽"
            kb = InlineKeyboardBuilder()
            kb.add(InlineKeyboardButton(text="✏️ Редактировать", callback_data=f"editprod_{prod_id}"))
            kb.add(InlineKeyboardButton(text="🗑 Удалить", callback_data=f"delprod_{prod_id}"))
            if photo:
                await message.answer_photo(photo, caption=text, reply_markup=kb.as_markup())
            else:
                await message.answer(text, reply_markup=kb.as_markup())

@dp.callback_query(F.data.startswith("delprod_"))
async def delete_product_callback(callback: CallbackQuery):
    prod_id = int(callback.data.split("_")[1])
    await delete_product(prod_id)
    await callback.answer("Товар удалён.")
    await callback.message.delete()

@dp.callback_query(F.data.startswith("editprod_"))
async def edit_product_start(callback: CallbackQuery, state: FSMContext):
    prod_id = int(callback.data.split("_")[1])
    await state.update_data(editing_product_id=prod_id)
    kb = InlineKeyboardBuilder()
    kb.add(InlineKeyboardButton(text="Категория", callback_data="editfield_category"))
    kb.add(InlineKeyboardButton(text="Название", callback_data="editfield_name"))
    kb.add(InlineKeyboardButton(text="Описание", callback_data="editfield_description"))
    kb.add(InlineKeyboardButton(text="Цена", callback_data="editfield_price"))
    kb.add(InlineKeyboardButton(text="Фото", callback_data="editfield_photo"))
    kb.adjust(2)
    await callback.message.answer("Что будем менять?", reply_markup=kb.as_markup())
    await callback.answer()

@dp.callback_query(F.data.startswith("editfield_"))
async def choose_field_to_edit(callback: CallbackQuery, state: FSMContext):
    field = callback.data.split("_")[1]
    await state.update_data(editing_field=field)
    prompts = {
        "category": "Введите новую категорию:",
        "name": "Введите новое название:",
        "description": "Введите новое описание:",
        "price": "Введите новую цену (число):",
        "photo": "Отправьте новое фото:"
    }
    await callback.message.answer(prompts[field])
    await state.set_state(AdminStates.editing_field)
    await callback.answer()

@dp.message(AdminStates.editing_field)
async def apply_edit_field(message: Message, state: FSMContext):
    data = await state.get_data()
    prod_id = data['editing_product_id']
    field = data['editing_field']
    prod = await get_product(prod_id)
    if not prod:
        await message.answer("Товар не найден.")
        await state.clear()
        return
    cat, name, desc, price, photo = prod[1], prod[2], prod[3], prod[4], prod[5]
    if field == "category":
        cat = message.text
    elif field == "name":
        name = message.text
    elif field == "description":
        desc = message.text
    elif field == "price":
        if not message.text.isdigit():
            await message.answer("Цена должна быть числом. Попробуйте снова:")
            return
        price = int(message.text)
    elif field == "photo":
        if message.photo:
            photo = message.photo[-1].file_id
        else:
            await message.answer("Отправьте фото как изображение.")
            return
    await update_product(prod_id, cat, name, desc, price, photo)
    await message.answer("✅ Товар обновлён.")
    await state.clear()

@dp.message(F.text == "⚙️ Настройки")
async def settings_menu(message: Message):
    if not is_admin(message.from_user.id):
        return
    kb = InlineKeyboardBuilder()
    kb.add(InlineKeyboardButton(text="ℹ️ О нас", callback_data="set_about"))
    kb.add(InlineKeyboardButton(text="📞 Контакты", callback_data="set_contacts"))
    await message.answer("Что изменить?", reply_markup=kb.as_markup())

@dp.callback_query(F.data == "set_about")
async def set_about_start(callback: CallbackQuery, state: FSMContext):
    await callback.message.answer("Введите новый текст для раздела «О нас»:")
    await state.set_state(AdminStates.waiting_for_about)
    await callback.answer()

@dp.message(AdminStates.waiting_for_about)
async def save_about(message: Message, state: FSMContext):
    await set_setting("about", message.text)
    await message.answer("Текст «О нас» обновлён.")
    await state.clear()

@dp.callback_query(F.data == "set_contacts")
async def set_contacts_start(callback: CallbackQuery, state: FSMContext):
    await callback.message.answer("Введите новые контакты:")
    await state.set_state(AdminStates.waiting_for_contacts)
    await callback.answer()

@dp.message(AdminStates.waiting_for_contacts)
async def save_contacts(message: Message, state: FSMContext):
    await set_setting("contacts", message.text)
    await message.answer("Контакты обновлены.")
    await state.clear()

# ======================= ЗАПУСК =======================
async def main():
    global bot
    # Попытка использовать прокси, если задан в config.py
    try:
        from aiohttp_socks import ProxyConnector
        from aiogram.client.session.aiohttp import AiohttpSession
        if hasattr(config, 'PROXY_URL') and config.PROXY_URL:
            connector = ProxyConnector.from_url(config.PROXY_URL)
            session = AiohttpSession(proxy=connector)
            bot = Bot(token=config.BOT_TOKEN, session=session)
        else:
            bot = Bot(token=config.BOT_TOKEN)
    except ImportError:
        bot = Bot(token=config.BOT_TOKEN)

    await init_db()
    print("Бот запущен")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())