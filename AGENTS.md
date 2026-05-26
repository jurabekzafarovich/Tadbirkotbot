# AGENTS.md

Bu fayl loyiha ustida ishlovchi AI kodlash agentlar (Claude Code, Cursor, Copilot, Aider va h.k.) uchun yagona kontekst manbai. Har qanday kod yozishdan **oldin** shu hujjat to'liq o'qilishi **shart**.

---

## 1\. Loyiha haqida

**Nomi:** Biznes Boshqaruv Telegram Bot (`tadbir-bot`)

**Maqsad:** Bitta tadbirkorga tegishli barcha biznes yo'nalishlarini bitta Telegram bot orqali markazlashgan, real-vaqtli boshqarish. Tadbirkor (OWNER) hamma narsani ko'radi. Menejerlar faqat **o'zlariga biriktirilgan** nuqtalarni boshqaradi.

**Asosiy tamoyil:** Bot **proaktiv** — muhim hodisalar haqida o'zi xabar beradi. Hech narsa e'tibordan chetda qolmaydi.

---

## 2\. Texnologiyalar to'plami (majburiy, o'zgartirma)

| Qatlam | Texnologiya |
| :---- | :---- |
| Til | Python 3.11+ |
| Bot freymvorki | `aiogram` 3.x (async, FSM) |
| Ma'lumotlar bazasi | PostgreSQL 15+ |
| ORM | SQLAlchemy 2.x async (`asyncpg`) |
| Migratsiyalar | Alembic |
| Kesh / FSM / rate limit | Redis 7 |
| Rejalashtirilgan vazifalar | APScheduler |
| Konfiguratsiya | `pydantic-settings` \+ `.env` |
| Validatsiya / DTO | Pydantic v2 |
| Loglar | `structlog` JSON formatda |
| Test | `pytest` \+ `pytest-asyncio` \+ `factory-boy` |
| Linting / format | `ruff` \+ `mypy --strict` |
| Konteyner | Docker \+ docker-compose |

---

## 3\. Rivojlanish tartibi (Sprint rejasi)

Modullar quyidagi tartibda quriladi. Keyingi modul faqat oldingi **to'liq tugagach** boshlanadi. Har bir sprint oxirida barcha testlar yashil, prod deployga tayyor bo'lishi shart.

Sprint 1 → Admin paneli       (foydalanuvchilar, rollar, ruxsatlar)

Sprint 2 → Menejerlar tizimi  (invite, kirish, dinamik menyu)

Sprint 3 → Do'konlar          (inventar, savdo, xarajatlar)

Sprint 4 → Ijara uylar        (shartnoma, to'lov, kommunal)

Sprint 5 → Mashina ijarasi    (shartnoma, texnik nazorat)

Sprint 6 → Restoran           (menyu, buyurtmalar, kassa)

**Qoida:** Har bir sprint o'z migration, service, handler, test va bildirishnomalarini o'z ichiga oladi. "Keyinroq yozaman" degan narsa yo'q.

---

## 4\. Sprint 1 — Admin paneli

**Maqsad:** OWNER botni ishga tushirgach, tizimni to'liq sozlay olsin. Boshqa hech kim hali kira olmaydi.

### 4.1 Funksiyalar

**Foydalanuvchilarni boshqarish**

- Yangi foydalanuvchi qo'shish (ism, telefon, rol tanlash)  
- Bir martalik invite link generatsiya qilish (24 soat amal qiladi)  
- Foydalanuvchini ko'rish / bloklash / blokdan chiqarish  
- Foydalanuvchi rolini o'zgartirish  
- Barcha foydalanuvchilar ro'yxati (rol bo'yicha filter)

**Biznes nuqtalarini boshqarish**

- Yangi nuqta qo'shish (turi \+ nomi \+ manzil)  
- Nuqtani faollashtirish / arxivlash  
- Nuqtaga menejer biriktirish / o'chirish  
- Barcha nuqtalar ro'yxati (tur bo'yicha filter)

**Tizim sozlamalari**

- Katta xarajat limiti belgilash (bildirishnoma chegarasi)  
- Bildirishnoma vaqtlarini sozlash (kunlik xulosa soati)  
- DB backup so'rash

### 4.2 Ma'lumotlar bazasi

class User:

    id                  : int          (PK)

    telegram\_id         : bigint       (UNIQUE, nullable — invite kutilayotganda)

    full\_name           : str

    phone               : str | None

    role                : Role

    is\_active           : bool         (default: True)

    invited\_by          : int | None   (FK → User)

    created\_at          : datetime

class InviteToken:

    id                  : int          (PK)

    token               : str          (UUID, UNIQUE)

    created\_for\_role    : Role

    created\_by          : int          (FK → User)

    used\_by             : int | None   (FK → User)

    expires\_at          : datetime

    used\_at             : datetime | None

class BusinessUnit:

    id                  : int          (PK)

    type                : str          (CHECK: shop|restaurant|property|car)

    name                : str

    address             : str | None

    is\_active           : bool         (default: True)

    created\_at          : datetime

class UserBusinessAccess:

    id                  : int          (PK)

    user\_id             : int          (FK → User)

    business\_unit\_id    : int          (FK → BusinessUnit)

    granted\_by          : int          (FK → User)

    granted\_at          : datetime

    (UNIQUE: user\_id \+ business\_unit\_id)

class SystemSettings:

    id                  : int          (PK, always 1\)

    big\_expense\_limit   : int          (so'mda, default: 5\_000\_000)

    daily\_summary\_hour  : int          (default: 21\)

    quiet\_start         : int          (default: 22\)

    quiet\_end           : int          (default: 8\)

    updated\_at          : datetime

### 4.3 FSM holatlari

class AddUserStates(StatesGroup):

    waiting\_full\_name   \= State()

    waiting\_phone       \= State()

    waiting\_role        \= State()

    waiting\_units       \= State()    \# checkbox tanlash

    confirm             \= State()

class AddUnitStates(StatesGroup):

    waiting\_type        \= State()

    waiting\_name        \= State()

    waiting\_address     \= State()

    confirm             \= State()

### 4.4 OWNER bosh menyusi

/start → 🏠 Bosh menyu (OWNER)

├── 📊 Umumiy hisobot

├── 🏪 Do'konlar

├── 🍽️ Restoranlar

├── 🏠 Ijara uylar

├── 🚗 Ijara mashinalar

└── ⚙️ Sozlamalar

    ├── 👥 Foydalanuvchilar

    │   ├── Ro'yxat (rol bo'yicha filter)

    │   ├── Yangi qo'shish → invite link

    │   └── \[Foydalanuvchi\] → ko'rish / bloklash / rol / ruxsatlar

    ├── 🏢 Biznes nuqtalar

    │   ├── Ro'yxat

    │   ├── Yangi qo'shish

    │   └── \[Nuqta\] → tahrirlash / arxivlash / menejerlar

    ├── 🔔 Bildirishnomalar

    └── 💾 Backup

### 4.5 Testlar (Sprint 1 uchun minimal)

tests/integration/

├── test\_owner\_only\_access.py      \# OWNER bo'lmagan → admin panelga kira olmaydi

├── test\_invite\_flow.py            \# Token generatsiya, foydalanish, muddati o'tish

├── test\_unit\_access\_grant.py      \# Ruxsat berish va tekshirish

└── test\_system\_settings.py

---

## 5\. Sprint 2 — Menejerlar tizimi

**Maqsad:** Menejer invite link orqali botga kirsin va faqat o'z nuqtasini ko'rsin.

### 5.1 Funksiyalar

**Kirish jarayoni**

- `/start {token}` → token tekshiruvi → profilni to'ldirish  
- Token muddati o'tgan yoki ishlatilgan → xato xabari  
- Muvaffaqiyatli kirish → OWNER ga xabar (yangi menejer qo'shildi)

**Menejer interfeysi**

- Dinamik bosh menyu: faqat biriktirilgan nuqtalar ko'rinadi  
- Bir menejer bir nechta nuqtaga biriktirilgan bo'lishi mumkin  
- Profil: ism, telefon, biriktirilgan nuqtalar ro'yxati

**Ruxsatlar**

- Menejer boshqa nuqtaga kirishga urinsa → "Ruxsat yo'q" \+ OWNER ga xabar  
- OWNER menejerning ruxsatlarini istalgan vaqt o'zgartirishi mumkin  
- Ruxsat o'chirilsa → menejerga xabar yuboriladi

### 5.2 Middleware

\# app/bot/middlewares/auth.py

class AuthMiddleware(BaseMiddleware):

    async def \_\_call\_\_(self, handler, event, data):

        telegram\_id \= event.from\_user.id

        user \= await user\_repo.get\_by\_telegram\_id(telegram\_id)

        if not user:

            \# /start {token} bo'lsa — invite flow ga yo'naltir

            \# aks holda — "Siz ro'yxatdan o'tmagansiz"

            return await reject(event)

        if not user.is\_active:

            return await send\_blocked\_message(event)

        data\["user"\] \= user

        return await handler(event, data)

\# app/bot/middlewares/access.py

class AccessMiddleware(BaseMiddleware):

    async def \_\_call\_\_(self, handler, event, data):

        user: User \= data\["user"\]

        unit\_id: int | None \= extract\_unit\_id(event)

        if user.role \== Role.OWNER:

            return await handler(event, data)   \# OWNER hamma joyga kiradi

        if unit\_id and not await access\_repo.has\_access(user.id, unit\_id):

            await notify\_owner\_about\_attempt(user, unit\_id)

            return await send\_no\_access\_message(event)

        return await handler(event, data)

### 5.3 Dinamik menyu generatsiyasi

\# app/bot/keyboards/manager\_menu.py

async def build\_manager\_menu(user: User, db) \-\> InlineKeyboardMarkup:

    units \= await access\_repo.get\_user\_units(user.id, db)

    ICONS \= {"shop": "🏪", "restaurant": "🍽️",

             "property": "🏠", "car": "🚗"}

    buttons \= \[

        \[InlineKeyboardButton(

            text=f"{ICONS\[u.type\]} {u.name}",

            callback\_data=UnitCallback(unit\_id=u.id, action="dashboard").pack()

        )\]

        for u in units

    \]

    buttons.append(\[

        InlineKeyboardButton(text="👤 Profil", callback\_data="profile")

    \])

    return InlineKeyboardMarkup(inline\_keyboard=buttons)

### 5.4 Rollar ruxsat matritsasi

| Operatsiya | OWNER | MANAGER | ACCOUNTANT | STAFF |
| :---- | :---- | :---- | :---- | :---- |
| Admin paneli | ✅ | ❌ | ❌ | ❌ |
| Barcha nuqtalarni ko'rish | ✅ | ❌ o'zinikini | ✅ faqat o'qish | ❌ |
| Foydalanuvchi qo'shish | ✅ | ❌ | ❌ | ❌ |
| Moliyaviy hisobot | ✅ | ✅ o'zinikini | ✅ hammasini | ❌ |
| Mahsulot / menyu qo'shish | ✅ | ✅ | ❌ | ❌ |
| Savdo / buyurtma kiritish | ✅ | ✅ | ❌ | ✅ |
| To'lovni o'chirish | ✅ | ❌ | ❌ | ❌ |
| Shartnoma tuzish | ✅ | ✅ o'zinikiga | ❌ | ❌ |
| Audit log ko'rish | ✅ hammasini | ✅ o'zinikini | ❌ | ❌ |

---

## 6\. Sprint 3 — Do'konlar

**Maqsad:** OWNER va do'kon menejeri inventarni, savdoni va xarajatlarni boshqarsin.

### 6.1 Funksiyalar

**Inventar**

- Mahsulot qo'shish: nomi, SKU, kategoriya, o'lchov birligi, sotish narxi, sotib olish narxi  
- Minimal zaxira belgilash — chegara oshilganda darhol bildirishnoma  
- Kirim: qancha, qaysi mahsulot, sabab (xarid / qaytarilgan / tuzatish)  
- Chiqim: mahsulot, miqdor, sabab  
- Inventarizatsiya hisoboti — hozirgi zaxira holati (Excel yuklab olish)  
- Kategoriya va SKU bo'yicha qidirish

**Savdo**

- Smena ochish (kassir, boshlanish vaqti)  
- Yangi savdo: mahsulotlar tanlash \+ miqdor \+ to'lov turi (naqd/karta/muddatli)  
- Savdoni bekor qilish (sababi bilan, OWNER xabar oladi)  
- Smena yopish: faktik naqd pul miqdori \+ kassa hisoboti  
- Bugungi savdolar tarixi  
- Savdo chekini ko'rish

**Xarajatlar**

- Xarajat kiritish: kategoriya, summa, izoh, sana  
- Kategoriyalar: ijara, kommunal, ish haqi, ta'mirlash, reklama, boshqa  
- Oylik xarajatlar ro'yxati \+ kategoriyalar bo'yicha taqsimot  
- Katta xarajat (`> SystemSettings.big_expense_limit`) → darhol OWNER xabar

**Hisobot**

- Bugungi: tushum / xarajat / foyda / savdolar soni  
- Oylik: kunlik dinamika \+ top mahsulotlar \+ dead stock  
- Excel yuklab olish

### 6.2 Ma'lumotlar bazasi

class Product:

    id, shop\_id         : int

    name                : str

    sku                 : str | None    (UNIQUE per shop)

    category            : str

    unit                : str           (dona, kg, litr, metr...)

    price\_sell          : int           (so'mda)

    price\_buy           : int

    stock               : int           (default: 0\)

    min\_stock           : int           (default: 0\)

    is\_active           : bool

class Sale:

    id, shop\_id         : int

    total               : int

    payment\_method      : str           (cash|card|credit)

    shift\_id            : int           (FK → Shift)

    created\_at          : datetime

    created\_by          : int           (FK → User)

    is\_cancelled        : bool

    cancel\_reason       : str | None

class SaleItem:

    id, sale\_id         : int

    product\_id          : int

    qty                 : int

    price\_at\_sale       : int

    cost\_at\_sale        : int           (foyda hisobi uchun)

class Shift:

    id, shop\_id         : int

    opened\_by           : int           (FK → User)

    closed\_by           : int | None

    opened\_at           : datetime

    closed\_at           : datetime | None

    opening\_cash        : int

    closing\_cash        : int | None

    cash\_diff           : int | None    (hisoblangan vs faktik)

class StockMovement:

    id, product\_id      : int

    type                : str           (in|out|adjustment|return)

    qty                 : int

    reason              : str

    created\_at          : datetime

    created\_by          : int

class ShopExpense:

    id, shop\_id         : int

    category            : str

    amount              : int

    description         : str | None

    expense\_date        : date

    created\_at          : datetime

    created\_by          : int

### 6.3 Bildirishnomalar (do'kon)

| Trigger | Kim | Qachon |
| :---- | :---- | :---- |
| `product.stock <= product.min_stock` | OWNER \+ do'kon MANAGER | darhol |
| Savdo bekor qilindi | OWNER | darhol |
| Kassa farqi `> 50 000 so'm` | OWNER \+ MANAGER | smena yopilganda |
| Katta xarajat | OWNER | darhol |
| Do'kon bugun 0 savdo (ish kuni, 20:00 ga qadar) | OWNER | 22:00 |
| Kunlik do'kon xulosasi | MANAGER | 21:00 |
| Kunlik umumiy xulosa | OWNER | 21:00 |

---

## 7\. Sprint 4 — Ijara uylar

**Maqsad:** Har bir uyning holati, ijarachi va to'lovlari nazorat ostida bo'lsin. Hech bir to'lov kechikmasin, hech bir shartnoma e'tibordan chetda qolmasin.

### 7.1 Funksiyalar

**Uylar**

- Uy qo'shish: nomi, manzil, xona soni, maydon, oylik narxi, depozit  
- Holat: `bo'sh / ijarada / ta'mirda`  
- Bo'sh uylar ro'yxati  
- Uy kartasi: hozirgi ijarachi, shartnoma muddati, oxirgi to'lov

**Ijarachilar**

- Ijarachi qo'shish: ism, telefon, passport (shifrlangan)  
- Ijarachi tarixi: qaysi uyda qachon yashagan  
- Ijarachi qidirish (ism yoki telefon bo'yicha)

**Shartnomalar**

- Yangi shartnoma: uy \+ ijarachi \+ boshlanish/tugash sanasi \+ oylik summa \+ depozit \+ to'lov kuni  
- Shartnomani uzaytirish (yangi tugash sanasi)  
- Muddatidan oldin yopish (sabab \+ depozit qaytarish belgisi)  
- Faol / yakunlangan / bekor qilingan shartnomalar ro'yxati

**To'lovlar**

- To'lov qabul qilish: shartnoma \+ qaysi oy \+ summa \+ usul (naqd/bank/karta)  
- To'lovlar tarixi (oy bo'yicha, shartnoma bo'yicha)  
- Qarzlar hisobi: kim qancha qoldirgan  
- Depozit qaytarish jarayoni (tasdiqlash bilan)

**Kommunal xarajatlar**

- Kiritish: uy \+ tur (gaz/suv/elektr/internet/boshqa) \+ summa \+ oy  
- Kim to'laydi (ijarachi / owner) belgilash  
- Oylik kommunal hisobot

**Ta'mirlash**

- Ta'mirlash ishi qo'shish: tavsif \+ taxminiy xarajat  
- Holat: `ochiq / jarayonda / bajarildi`  
- Xarajat kiritish (bajarilganda)

### 7.2 Ma'lumotlar bazasi

class Property(BusinessUnit):      \# type \= "property"

    rooms               : int

    area\_m2             : float

    monthly\_rent        : int

    deposit\_amount      : int

    status              : str       (free|rented|maintenance)

class Tenant:

    id                  : int

    full\_name           : str

    phone\_encrypted     : bytes     (Fernet)

    passport\_encrypted  : bytes     (Fernet)

    notes               : str | None

    created\_at          : datetime

class RentalContract:

    id                  : int

    property\_id         : int       (FK → Property)

    tenant\_id           : int       (FK → Tenant)

    start\_date          : date

    end\_date            : date

    monthly\_rent        : int

    deposit             : int

    payment\_day         : int       (1–28, oyning nechanchi kuni)

    status              : str       (active|completed|cancelled)

    created\_at          : datetime

    created\_by          : int

class RentPayment:

    id                  : int

    contract\_id         : int       (FK → RentalContract)

    period\_month        : date      (har oyning 1-kuni, masalan 2026-05-01)

    amount              : int

    paid\_at             : datetime

    method              : str       (cash|bank|card)

    notes               : str | None

    created\_by          : int

class UtilityBill:

    id                  : int

    property\_id         : int

    type                : str       (gas|electricity|water|internet|other)

    amount              : int

    period\_month        : date

    paid\_by             : str       (tenant|owner)

    paid                : bool

    paid\_at             : datetime | None

class MaintenanceRequest:

    id                  : int

    property\_id         : int

    description         : str

    status              : str       (open|in\_progress|done)

    estimated\_cost      : int | None

    actual\_cost         : int | None

    created\_at          : datetime

    resolved\_at         : datetime | None

    created\_by          : int

### 7.3 Bildirishnomalar (ijara uylar)

| Trigger | Kim | Qachon |
| :---- | :---- | :---- |
| To'lov kuni bugun | OWNER \+ uy MANAGER | 09:00 |
| To'lov 3 kun kechikdi | OWNER \+ uy MANAGER | har kuni 10:00 |
| To'lov 7+ kun kechikdi | OWNER | har kuni 10:00 (🔴) |
| Shartnoma tugashiga 30 kun | OWNER | 09:00 |
| Shartnoma tugashiga 14 kun | OWNER \+ MANAGER | 09:00 |
| Shartnoma tugashiga 7 kun | OWNER \+ MANAGER | 09:00 (🔴) |
| Shartnoma tugdi, yangilanmadi | OWNER | tugash kunida 09:00 (🔴) |
| Ta'mirlash xarajati katta | OWNER | darhol |

---

## 8\. Sprint 5 — Mashina ijarasi

**Maqsad:** Har bir mashinaning qaerdaligi, kim ijarada, muddati, texnik holati nazorat ostida bo'lsin.

### 8.1 Funksiyalar

**Mashinalar parki**

- Mashina qo'shish: rusumi, modeli, yili, rang, davlat raqami, VIN  
- Kunlik ijara narxi va depozit belgilash  
- Holat: `bo'sh / ijarada / texnik xizmatda / ta'mirda`  
- Sug'urta muddati va texnik ko'rik muddatini kiritish  
- Bo'sh mashinalar ro'yxati

**Shartnomalar**

- Yangi shartnoma: mashina \+ ijarachi \+ boshlanish/tugash \+ kunlik narx \+ depozit  
- Mashinani topshirishda holat: kilometraj, yoqilg'i darajasi, shikastlar, foto  
- Mashinani qaytarib olishda holat: xuddi shu ko'rsatkichlar, farq hisobi  
- Muddatidan oldin qaytarish (qolgan kunlar qaytarilsinmi — tasdiqlash)  
- Muddatni uzaytirish

**To'lovlar**

- To'lov kiritish: miqdor, usul, tavsif (avans / kun hisobi / oylik)  
- Kechikib qaytarish uchun jarima hisoblash (avtomatik)  
- To'lovlar tarixi

**Texnik nazorat**

- Sug'urta muddati → 14/7 kun qolganda ogohlantirish  
- Texnik ko'rik muddati → 14/7 kun qolganda ogohlantirish  
- Texnik xizmat tarixi: tur, tavsif, xarajat, kilometraj, sana

### 8.2 Ma'lumotlar bazasi

class Car(BusinessUnit):           \# type \= "car"

    make                : str       (Chevrolet, Hyundai...)

    model               : str

    year                : int

    plate\_number        : str       (UNIQUE)

    vin                 : str | None

    color               : str

    daily\_rate          : int

    deposit\_amount      : int

    status              : str       (free|rented|service|repair)

    insurance\_until     : date

    tech\_inspection\_until: date

    current\_mileage     : int

class CarRentalContract:

    id                  : int

    car\_id              : int       (FK → Car)

    tenant\_id           : int       (FK → Tenant)  \# ijara uylar bilan umumiy

    start\_date          : date

    end\_date            : date

    daily\_rate          : int

    deposit             : int

    total\_expected      : int       (hisoblangan)

    status              : str       (active|completed|cancelled)

    created\_at          : datetime

    created\_by          : int

class CarPayment:

    id, contract\_id     : int

    amount              : int

    paid\_at             : datetime

    method              : str

    period\_description  : str       (masalan: "01.05–10.05.2026")

class CarCondition:

    id, contract\_id     : int

    event\_type          : str       (handover|return)

    mileage             : int

    fuel\_level          : int       (0–100 foiz)

    damages             : str | None

    photos\_json         : list\[str\] (Telegram file\_id lar)

    created\_at          : datetime

    created\_by          : int

class CarServiceLog:

    id, car\_id          : int

    type                : str       (oil|tires|brakes|annual|repair|other)

    description         : str

    cost                : int

    mileage\_at          : int

    service\_date        : date

    created\_by          : int

### 8.3 Bildirishnomalar (mashina ijarasi)

| Trigger | Kim | Qachon |
| :---- | :---- | :---- |
| Qaytarish muddati bugun | OWNER \+ mashina MANAGER | 09:00 |
| Mashina qaytarilmadi (muddati o'tdi) | OWNER \+ MANAGER | har 6 soatda (🔴) |
| Sug'urta tugashiga 14 kun | OWNER | 09:00 |
| Sug'urta tugashiga 7 kun | OWNER \+ MANAGER | 09:00 (🔴) |
| Sug'urta tugadi | OWNER | 09:00 (🔴🔴) |
| Texnik ko'rik muddati 14 kun | OWNER | 09:00 |
| Texnik ko'rik muddati 7 kun | OWNER \+ MANAGER | 09:00 (🔴) |
| Katta ta'mirlash xarajati | OWNER | darhol |

---

## 9\. Sprint 6 — Restoran

**Maqsad:** Har bir restorandagi menyu, buyurtmalar, ingredientlar va kunlik kassa nazorat ostida bo'lsin.

### 9.1 Funksiyalar

**Menyu**

- Taom qo'shish: nomi, kategoriya, narxi, taxminiy tannarxi  
- Taomni vaqtincha o'chirish ("bugun yo'q")  
- Menyu rentabellik hisoboti (narx \- tannarx \= foyda %)

**Ingredientlar**

- Ingredient qo'shish: nomi, o'lchov birligi, minimal zaxira, narxi  
- Zaxirani yangilash (kirim)  
- Minimal zaxiraga yetganda → darhol bildirishnoma

**Buyurtmalar**

- Yangi buyurtma: stol raqami \+ taomlar tanlash  
- Holat yangilash: `yangi → tayyorlanmoqda → tayyor → to'landi`  
- Bekor qilish (sababi bilan)  
- Faol buyurtmalar ro'yxati (jonli)  
- Smena buyurtmalari tarixi

**Kassa**

- Smena ochish: boshlanish naqdi  
- Smena yopish: naqd \+ karta faktik summa kiritish  
- Avtomatik: kassa farqi hisoblanadi (hisoblangan vs faktik)  
- Tushum \= naqd \+ karta, xarajat ayiriladi → kun foydasi

**Hisobot**

- Bugungi: buyurtmalar soni, tushum, o'rtacha chek  
- Oylik: kunlik dinamika, top taomlar  
- Menyu rentabellik jadvali

### 9.2 Ma'lumotlar bazasi

class Restaurant(BusinessUnit):    \# type \= "restaurant"

    cuisine\_type        : str | None

class MenuItem:

    id, restaurant\_id   : int

    name                : str

    category            : str

    price               : int

    cost\_estimate       : int       (tannarx)

    is\_available        : bool      (default: True)

class Ingredient:

    id, restaurant\_id   : int

    name                : str

    unit                : str

    stock               : float

    min\_stock           : float

    price\_per\_unit      : int

class Order:

    id, restaurant\_id   : int

    table\_number        : int | None

    status              : str       (new|cooking|ready|paid|cancelled)

    payment\_method      : str | None

    total               : int

    shift\_id            : int

    created\_at          : datetime

    created\_by          : int

    cancel\_reason       : str | None

class OrderItem:

    id, order\_id        : int

    menu\_item\_id        : int

    qty                 : int

    price\_at\_order      : int

class RestaurantShift:

    id, restaurant\_id   : int

    opened\_by           : int

    closed\_by           : int | None

    opened\_at           : datetime

    closed\_at           : datetime | None

    opening\_cash        : int

    closing\_cash\_actual : int | None

    closing\_card\_actual : int | None

    cash\_diff           : int | None

### 9.3 Bildirishnomalar (restoran)

| Trigger | Kim | Qachon |
| :---- | :---- | :---- |
| Ingredient `min_stock` ga yetdi | OWNER \+ restoran MANAGER | darhol |
| Buyurtma 20+ daqiqa `cooking` da | MANAGER | darhol |
| Kassa farqi `> 100 000 so'm` | OWNER | smena yopilganda (🔴) |
| Tushum o'rtachadan −50% past | OWNER | 22:00 |
| Kunlik restoran xulosasi | MANAGER | 21:00 |

---

## 10\. Umumiy bildirishnomalar (barcha sprintlarda)

### 10.1 Kunlik xulosa (21:00, har kuni)

**OWNER oladi** — barcha bizneslar bo'yicha:

📊 Kunlik xulosa — 25.05.2026

🏪 Do'konlar:

  • Chilonzor: 4 250 000 so'm tushum / 320 000 so'm xarajat

  • Yunusobod: 2 100 000 so'm tushum / 180 000 so'm xarajat

🍽️ Restoranlar:

  • Markaz: 6 800 000 so'm / 32 ta buyurtma

🏠 Ijara uylar:

  • 12 ta faol shartnoma / 2 ta kechikkan to'lov ⚠️

🚗 Mashinalar:

  • 5 ta ijarada / 3 ta bo'sh

  • 1 ta sug'urta 7 kunda tugaydi ⚠️

━━━━━━━━━━━━━━━

💰 Jami tushum: 13 150 000 so'm

💸 Jami xarajat: 500 000 so'm

📈 Kun foydasi: 12 650 000 so'm

**MANAGER oladi** — faqat o'z nuqtasi bo'yicha qisqa xulosa.

### 10.2 Bildirishnoma formati

\[DARAJA\] SARLAVHA

🏢 Obyekt: \<nomi\>

📅 Sana: DD.MM.YYYY HH:MM

📝 Tafsilot: ...

\[🔘 Batafsil\] \[🔘 Bajardim\]

Daraja belgilari:

- 🟢 Ma'lumot  
- 🟡 Diqqat  
- 🔴 Shoshilinch

---

## 11\. Loyiha tuzilmasi

tadbir-bot/

├── app/

│   ├── bot/

│   │   ├── handlers/

│   │   │   ├── common/           \# /start, invite flow, profil

│   │   │   ├── admin/            \# Sprint 1: foydalanuvchilar, nuqtalar, sozlamalar

│   │   │   ├── shops/            \# Sprint 3

│   │   │   ├── rentals/          \# Sprint 4

│   │   │   ├── cars/             \# Sprint 5

│   │   │   ├── restaurants/      \# Sprint 6

│   │   │   └── finance/          \# OWNER umumiy hisobot (Sprint 3 dan boshlab)

│   │   ├── keyboards/

│   │   │   ├── owner\_menu.py

│   │   │   ├── manager\_menu.py   \# dinamik

│   │   │   └── \[har bo'lim uchun\]

│   │   ├── states/               \# FSM — har bo'lim uchun alohida fayl

│   │   ├── middlewares/

│   │   │   ├── auth.py

│   │   │   ├── access.py

│   │   │   ├── throttling.py

│   │   │   └── db\_session.py

│   │   └── filters/

│   │       ├── role\_filter.py

│   │       └── access\_filter.py

│   ├── core/

│   │   ├── config.py

│   │   ├── logger.py

│   │   ├── exceptions.py

│   │   └── constants.py

│   ├── db/

│   │   ├── models/              \# alohida fayl har bo'lim uchun

│   │   ├── repositories/        \# GenericRepository\[T\] \+ ixtisoslashgan

│   │   └── session.py

│   ├── services/                \# Biznes logika — handler dan ajratilgan

│   ├── schedulers/              \# APScheduler jobs — har bo'lim uchun

│   ├── utils/

│   │   ├── formatters.py        \# pul, sana formatlash

│   │   ├── datetime\_helpers.py  \# Toshkent TZ (Asia/Tashkent)

│   │   ├── pagination.py        \# 8 ta element, « 1/5 »

│   │   ├── crypto.py            \# Fernet encrypt/decrypt

│   │   └── report\_builder.py   \# Excel (openpyxl) / PDF (reportlab)

│   └── main.py

├── migrations/                  \# Alembic

├── tests/

│   ├── unit/services/

│   ├── integration/

│   └── conftest.py

├── docker/

│   ├── Dockerfile

│   └── docker-compose.yml

├── .env.example

├── pyproject.toml

└── AGENTS.md

---

## 12\. Kod qoidalari

- **Handler ichida biznes logika yo'q.** Handler: input → validatsiya → servis → javob.  
- **Async hamma joyda.** `requests` → `httpx`. `time.sleep` → `asyncio.sleep`.  
- **Repository pattern.** DB ga to'g'ridan-to'g'ri so'rov yozilmaydi.  
- **DTO.** Servislar orasida faqat Pydantic model. SQLAlchemy modeli handlerga chiqmaydi.  
- **Type hints majburiy** barcha `public` funksiyalarda.  
- **Magic string yo'q** — `app/core/constants.py` da.  
- **Loglar** — `print()` taqiqlangan, faqat `structlog`.  
- **Migratsiyalar** — har bir model o'zgarishi uchun alohida. Nom: `add_min_stock_to_products`.  
- **Pul** — doim `int` (tiyin emas, so'm). Hisob-kitob butun son.  
- **Vaqt zonasi** — foydalanuvchiga `Asia/Tashkent`, DBda UTC.  
- **Sana formati** — foydalanuvchiga `DD.MM.YYYY`, DBda ISO 8601\.  
- **Commits:** Conventional Commits o'zbek tilida ham yozilishi mumkin.

---

## 13\. Xavfsizlik

- **Kirish:** faqat OWNER tasdiqlagan `telegram_id`. Birinchi OWNER — `.env` dagi `OWNER_TELEGRAM_ID`.  
- **Invite:** bir martalik UUID token, 24 soat amal qiladi.  
- **Shifrlash:** passport, telefon — `cryptography.Fernet`.  
- **Sirlar:** tokenlar faqat `.env` da. Kodga hech qachon.  
- **Rate limit:** 1 foydalanuvchi \= 1 so'rov/sekund.  
- **SQL injection:** faqat SQLAlchemy ORM/Core. To'g'ridan-to'g'ri SQL taqiqlangan.  
- **Logda PII yo'q:** passport, to'liq telefon logga tushmaydi.  
- **Audit log:** har bir muhim o'zgarish (to'lov, shartnoma, inventar, o'chirish) yoziladi.  
- **Backup:** har kuni PostgreSQL dump → S3-compatible storage.

---

## 14\. AI agent uchun qoidalar

1. **Yangi handler yozganda:** `RoleFilter` \+ `AccessMiddleware` — majburiy.  
2. **Yangi operatsiya qo'shganda:** 5.4 ruxsat matritasini yangilang.  
3. **Yangi bildirishnoma qo'shganda:** tegishli sprintning trigger jadvaliga qo'shing. Faqat `NotificationsService` orqali yuboring.  
4. **Yangi DB maydoni qo'shganda:** Alembic migratsiya \+ shu hujjatni yangilash.  
5. **Sprint tartibiga rioya qiling.** Sprint 3 kodi Sprint 1 ning servislari tayyor bo'lmasa yozilmaydi.  
6. **Hech qachon:** `print()`, `os.getenv()`, to'g'ridan-to'g'ri `bot.send_message` (NotificationsService orqali), handler ichida SQL so'rov.  
7. **Har doim:** N+1 ni tekshiring, indekslarni tekshiring, test yozing.

---

**Versiya:** 3.0 **Oxirgi yangilanish:** 2026-05-25  
