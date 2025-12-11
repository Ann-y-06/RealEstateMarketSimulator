import tkinter as tk
from tkinter import ttk, messagebox
import socket

# --- КОНФІГУРАЦІЯ ПІДКЛЮЧЕННЯ ---
SERVER_IP = '127.0.0.1' # Локальна адреса (Localhost)
SERVER_PORT = 8080      # Порт, який слухає C++ сервер

# --- ВІЗУАЛЬНИЙ СТИЛЬ (Кольорова палітра Lavender/Violet) ---
COLORS = {
    "bg_main": "#f3e5f5",       # Основний світлий фон вікна
    "bg_panel": "#ffffff",      # Білий фон для панелей інструментів
    "primary": "#8e44ad",       # Основний акцентний колір (фіолетовий)
    "primary_hover": "#9b59b6", # Колір кнопки при наведенні
    "secondary": "#e1bee7",     # Фон заголовків таблиці
    "text": "#4a235a",          # Колір тексту
    "accent": "#d2b4de",        # Колір виділення рядка в таблиці
    "danger": "#c0392b",        # Червоний колір для критичних дій (видалення)
    "success": "#27ae60",       # Зелений колір (пошук, успіх)
    "warning": "#f39c12"        # Помаранчевий (для логів)
}

class ModernRealEstateApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Агенція нерухомості 'Smart Estate'")
        
        # Налаштування повноекранного режиму для зручності роботи
        self.root.state('zoomed')
        self.root.configure(bg=COLORS["bg_main"])

        # Змінна стану: зберігає останню команду запиту до сервера (GET_ALL або SORT)
        # Це потрібно, щоб при оновленні фільтрів ми знали, з яким набором даних працюємо
        self.last_source_cmd = "GET_ALL"

        # Ініціалізація компонентів
        self.setup_styles()   # Налаштування стилів віджетів (CSS-like)
        self.build_ui()       # Побудова графічного інтерфейсу
        self.apply_filters()  # Завантаження початкових даних при старті

    def setup_styles(self):
        """Налаштування кастомних стилів для таблиці та полів вводу"""
        style = ttk.Style()
        style.theme_use('clam') # Використання сучасної теми 'clam' як основи
        
        # Стилізація таблиці (Treeview)
        style.configure("Custom.Treeview", 
                        background="white", 
                        fieldbackground="white", 
                        rowheight=30, # Збільшена висота рядка для читабельності
                        borderwidth=0)
        
        # Стилізація заголовків таблиці
        style.configure("Custom.Treeview.Heading", 
                        background=COLORS["secondary"], 
                        font=("Segoe UI", 9, "bold"), 
                        relief="flat")
        
        # Кольори виділеного рядка
        style.map("Custom.Treeview", 
                  background=[('selected', COLORS["accent"])], 
                  foreground=[('selected', 'black')])
        
        style.configure("TEntry", padding=5)

    def create_label(self, parent, text):
        """Допоміжний метод для швидкого створення стилізованих підписів"""
        tk.Label(parent, text=text, font=("Segoe UI", 10, "bold"), 
                 bg=COLORS["bg_panel"], fg=COLORS["text"]).pack(anchor="w", pady=(5, 2))

    def build_ui(self):
        """Побудова основної розмітки вікна (Ліва панель + Права таблиця)"""
        
        # Головний контейнер з відступами
        main_container = tk.Frame(self.root, bg=COLORS["bg_main"])
        main_container.pack(fill="both", expand=True, padx=20, pady=20)

        # === ЛІВА ПАНЕЛЬ (Керування) ===
        left_panel = tk.Frame(main_container, bg=COLORS["bg_panel"], width=340)
        left_panel.pack(side="left", fill="y", padx=(0, 20))
        left_panel.pack_propagate(False) # Забороняємо панелі стискатися
        
        ctrl_frame = tk.Frame(left_panel, bg=COLORS["bg_panel"], padx=20, pady=20)
        ctrl_frame.pack(fill="both", expand=True)

        # 1. Велика кнопка додавання
        tk.Button(ctrl_frame, text="➕ ДОДАТИ НОВУ УГОДУ", 
                  bg=COLORS["primary"], fg="white", activebackground=COLORS["primary_hover"],
                  font=("Segoe UI", 11, "bold"), relief="flat", cursor="hand2", pady=12,
                  command=self.open_add_window).pack(fill="x", pady=(0, 15))

        ttk.Separator(ctrl_frame, orient='horizontal').pack(fill='x', pady=10)

        # === БЛОК ФІЛЬТРІВ ===
        tk.Label(ctrl_frame, text="🔍 Пошук та Фільтри", font=("Segoe UI", 12, "bold"), 
                 bg=COLORS["bg_panel"], fg=COLORS["primary"]).pack(anchor="w", pady=(5, 10))

        # Фільтр ціни (Min - Max)
        self.create_label(ctrl_frame, "Ціна ($):")
        price_frame = tk.Frame(ctrl_frame, bg=COLORS["bg_panel"])
        price_frame.pack(fill="x", pady=(0, 10))
        
        self.entry_min = ttk.Entry(price_frame, width=10)
        self.entry_min.pack(side="left", fill="x", expand=True, padx=(0, 5))
        
        tk.Label(price_frame, text="—", bg=COLORS["bg_panel"]).pack(side="left")
        
        self.entry_max = ttk.Entry(price_frame, width=10)
        self.entry_max.pack(side="left", fill="x", expand=True, padx=(5, 0))

        # Фільтр по місту
        self.create_label(ctrl_frame, "Місто або адреса:")
        self.entry_search_city = ttk.Entry(ctrl_frame)
        self.entry_search_city.pack(fill="x", pady=(0, 10))

        # Випадаючий список: Тип угоди (Всі/Продаж/Оренда)
        self.create_label(ctrl_frame, "Тип угоди:")
        self.filter_deal_var = tk.StringVar(value="Всі")
        self.cb_filter_deal = ttk.Combobox(ctrl_frame, textvariable=self.filter_deal_var, 
                                           values=("Всі", "Продаж", "Оренда"), state="readonly")
        self.cb_filter_deal.pack(fill="x", pady=(0, 10))

        # Випадаючий список: Тип нерухомості (Всі/Будинок/Квартира)
        self.create_label(ctrl_frame, "Тип нерухомості:")
        self.filter_type_var = tk.StringVar(value="Всі")
        self.cb_filter_type = ttk.Combobox(ctrl_frame, textvariable=self.filter_type_var, 
                                           values=("Всі", "Будинок", "Квартира"), state="readonly")
        self.cb_filter_type.pack(fill="x", pady=(0, 15))

        # Кнопки керування фільтрацією
        tk.Button(ctrl_frame, text="Застосувати", bg=COLORS["success"], fg="white", 
                  relief="flat", cursor="hand2", font=("Segoe UI", 10, "bold"), pady=10,
                  command=self.apply_filters).pack(fill="x")

        tk.Button(ctrl_frame, text="✖ Скинути фільтри", bg="#ecf0f1", relief="flat", 
                  cursor="hand2", font=("Segoe UI", 9),
                  command=self.reset_filters).pack(fill="x", pady=5)

        ttk.Separator(ctrl_frame, orient='horizontal').pack(fill='x', pady=15)

        # === БЛОК ІНСТРУМЕНТІВ ===
        tk.Label(ctrl_frame, text="⚙️ Інструменти", font=("Segoe UI", 12, "bold"), 
                 bg=COLORS["bg_panel"], fg=COLORS["primary"]).pack(anchor="w", pady=(5, 10))

        # Сортування
        sort_frame = tk.Frame(ctrl_frame, bg=COLORS["bg_panel"])
        sort_frame.pack(fill="x", pady=5)
        tk.Button(sort_frame, text="⬇ Дешевші", bg="#bdc3c7", relief="flat", width=13,
                  command=lambda: self.set_sort("ASC")).pack(side="left", padx=(0,5), fill="x", expand=True)
        tk.Button(sort_frame, text="⬆ Дорожчі", bg="#bdc3c7", relief="flat", width=13,
                  command=lambda: self.set_sort("DESC")).pack(side="left", fill="x", expand=True)

        # Додаткові функції (Статистика та Логи)
        tk.Button(ctrl_frame, text="📊 Статистика", bg=COLORS["primary"], fg="white", 
                  relief="flat", font=("Segoe UI", 10, "bold"), pady=8,
                  command=self.show_stats).pack(fill="x", pady=(15, 5))
        
        tk.Button(ctrl_frame, text="📜 Системні логи", bg=COLORS["warning"], fg="white", 
                  relief="flat", font=("Segoe UI", 10, "bold"), pady=8,
                  command=self.show_logs).pack(fill="x")

        # === ПРАВА ПАНЕЛЬ (Таблиця даних) ===
        right_panel = tk.Frame(main_container, bg=COLORS["bg_panel"])
        right_panel.pack(side="right", fill="both", expand=True)

        # Налаштування колонок
        cols = ("ID", "ObjType", "DealType", "Address", "Area", "Price", "Dur", "Comm")
        self.tree = ttk.Treeview(right_panel, columns=cols, show="headings", style="Custom.Treeview")
        
        headers = ["ID", "Об'єкт", "Угода", "Адреса", "Площа (м²)", "Ціна ($)", "Термін", "Комісія"]
        widths = [40, 80, 80, 250, 70, 90, 60, 90]
        
        for col, title, w in zip(cols, headers, widths):
            self.tree.heading(col, text=title, anchor="w")
            self.tree.column(col, width=w, anchor="w")

        # Скролбар для таблиці
        sb = ttk.Scrollbar(right_panel, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        # Кнопка видалення (знизу таблиці)
        tk.Button(right_panel, text="Видалити обраний запис 🗑️", bg=COLORS["danger"], fg="white", 
                  font=("Segoe UI", 9, "bold"), relief="flat", cursor="hand2", padx=20, pady=10,
                  command=self.delete_deal).pack(anchor="e", pady=10, padx=20)


    # === ВІКНО ДОДАВАННЯ (POPUP) ===
    def open_add_window(self):
        """Відкриває модальне вікно для створення нової угоди"""
        self.add_win = tk.Toplevel(self.root)
        self.add_win.title("Нова угода")
        self.add_win.geometry("450x700")
        self.add_win.configure(bg=COLORS["bg_panel"])
        self.add_win.resizable(False, False)
        self.add_win.transient(self.root) # Робить вікно залежним від головного
        self.add_win.grab_set()           # Блокує взаємодію з головним вікном до закриття цього

        f = tk.Frame(self.add_win, bg=COLORS["bg_panel"], padx=25, pady=20)
        f.pack(fill="both", expand=True)

        tk.Label(f, text="Деталі угоди", font=("Segoe UI", 16, "bold"), 
                 bg=COLORS["bg_panel"], fg=COLORS["primary"]).pack(pady=(0, 15))

        # Вибір типу угоди
        self._add_label(f, "Тип угоди:")
        self.new_deal_type = tk.StringVar(value="Продаж")
        cb = ttk.Combobox(f, textvariable=self.new_deal_type, values=("Продаж", "Оренда"), state="readonly")
        cb.pack(fill="x", pady=(0, 10))
        # Прив'язка події зміни вибору (щоб показати/сховати поле терміну)
        cb.bind("<<ComboboxSelected>>", self._toggle_add_fields)

        # Вибір типу об'єкта
        self._add_label(f, "Тип об'єкта:")
        self.new_prop_type = tk.StringVar(value="Квартира")
        cb2 = ttk.Combobox(f, textvariable=self.new_prop_type, values=("Квартира", "Будинок"), state="readonly")
        cb2.pack(fill="x", pady=(0, 10))
        # Прив'язка події (щоб показати/сховати номер квартири)
        cb2.bind("<<ComboboxSelected>>", self._toggle_add_fields)

        # Блок адреси (розбитий на поля для зручності)
        grp_addr = tk.LabelFrame(f, text="Адреса", bg=COLORS["bg_panel"], fg=COLORS["text"], padx=10, pady=10)
        grp_addr.pack(fill="x", pady=(0, 10))

        tk.Label(grp_addr, text="Місто:", bg=COLORS["bg_panel"]).pack(anchor="w")
        self.entry_city = ttk.Entry(grp_addr)
        self.entry_city.pack(fill="x", pady=(0, 5))

        tk.Label(grp_addr, text="Вулиця:", bg=COLORS["bg_panel"]).pack(anchor="w")
        self.entry_street = ttk.Entry(grp_addr)
        self.entry_street.pack(fill="x", pady=(0, 5))

        tk.Label(grp_addr, text="Будинок №:", bg=COLORS["bg_panel"]).pack(anchor="w")
        self.entry_house = ttk.Entry(grp_addr)
        self.entry_house.pack(fill="x", pady=(0, 5))

        # Динамічне поле квартири (створюється, але ховається при старті якщо треба)
        self.lbl_apt = tk.Label(grp_addr, text="Квартира №:", bg=COLORS["bg_panel"])
        self.entry_apt = ttk.Entry(grp_addr)

        # Фінансові поля
        self._add_label(f, "Площа (м²):")
        self.entry_area = ttk.Entry(f)
        self.entry_area.pack(fill="x", pady=(0, 5))

        self._add_label(f, "Ціна ($):")
        self.entry_price = ttk.Entry(f)
        self.entry_price.pack(fill="x", pady=(0, 5))

        # Динамічне поле терміну оренди
        self.lbl_dur = tk.Label(f, text="Термін (місяців):", bg=COLORS["bg_panel"], font=("Segoe UI", 9, "bold"))
        self.entry_dur = ttk.Entry(f)

        tk.Button(f, text="ЗБЕРЕГТИ", bg=COLORS["primary"], fg="white", 
                  font=("Segoe UI", 11, "bold"), relief="flat", pady=12,
                  command=self.save_new_deal).pack(side="bottom", fill="x", pady=10)

        # Оновлення видимості полів відповідно до дефолтних значень
        self._toggle_add_fields(None)

    def _add_label(self, parent, text):
        tk.Label(parent, text=text, font=("Segoe UI", 9, "bold"), 
                 bg=COLORS["bg_panel"], fg=COLORS["text"]).pack(anchor="w", pady=(0, 2))

    def _toggle_add_fields(self, event):
        """Логіка динамічного інтерфейсу: ховає/показує поля 'Квартира' та 'Термін'"""
        
        # Якщо обрано "Квартира" -> показуємо поле номеру квартири
        if self.new_prop_type.get() == "Квартира":
            self.lbl_apt.pack(anchor="w")
            self.entry_apt.pack(fill="x")
        else:
            self.lbl_apt.pack_forget()
            self.entry_apt.pack_forget()
            
        # Якщо обрано "Оренда" -> показуємо поле терміну оренди
        if self.new_deal_type.get() == "Оренда":
            self.lbl_dur.pack(anchor="w", pady=(5, 2))
            self.entry_dur.pack(fill="x")
        else:
            self.lbl_dur.pack_forget()
            self.entry_dur.pack_forget()

    def save_new_deal(self):
        """Збір даних, валідація та відправка на сервер"""
        
        # 1. Мапінг даних (UA інтерфейс -> ENG протокол)
        deal = "SALE" if self.new_deal_type.get() == "Продаж" else "RENT"
        prop = "HOUSE" if self.new_prop_type.get() == "Будинок" else "APT"
        
        # 2. Очищення вводу від символу '|', щоб не зламати протокол
        city = self.entry_city.get().strip().replace("|", " ")
        street = self.entry_street.get().strip().replace("|", " ")
        house = self.entry_house.get().strip().replace("|", " ")
        
        if not (city and street and house):
            messagebox.showwarning("!", "Заповніть адресу: Місто, Вулиця, Будинок")
            self.add_win.lift()
            return

        # 3. Формування рядка адреси
        full_addr = f"м. {city}, {street}, {house}"
        if prop == "APT":
            apt = self.entry_apt.get().strip().replace("|", " ")
            if not apt:
                messagebox.showwarning("!", "Введіть номер квартири")
                self.add_win.lift()
                return
            full_addr += f", кв. {apt}"

        area = self.entry_area.get().strip()
        price = self.entry_price.get().strip()
        
        if not (area and price):
            messagebox.showwarning("!", "Введіть площу та ціну")
            self.add_win.lift()
            return

        # 4. Формування повідомлення протоколу
        # Формат: TYPE|PROP|ADDR|AREA|PRICE(|DUR)
        msg = f"{deal}|{prop}|{full_addr}|{area}|{price}"
        if deal == "RENT":
            dur = self.entry_dur.get().strip()
            if not dur:
                messagebox.showwarning("!", "Введіть термін оренди")
                self.add_win.lift()
                return
            msg += f"|{dur}"

        # 5. Відправка на сервер
        resp = self.send_req(msg)
        if "Success" in resp:
            self.add_win.destroy()
            self.apply_filters() # Оновлення таблиці
            messagebox.showinfo("Успіх", "Угоду додано!")
        else:
            messagebox.showerror("Помилка", resp)
            self.add_win.lift()

    # --- МЕРЕЖА ---
    def send_req(self, msg):
        """Низькорівнева робота з сокетами"""
        try:
            # Створення TCP сокета
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            # Підключення до сервера
            s.connect((SERVER_IP, SERVER_PORT))
            # Відправка повідомлення (кодування в байти)
            s.send(msg.encode('utf-8'))
            # Отримання відповіді (буфер 8192 байт)
            resp = s.recv(8192).decode('utf-8')
            s.close()
            return resp
        except: return "Error: Connection Failed"

    # --- ДОДАТКОВІ ФУНКЦІЇ ---
    def show_logs(self):
        """Запит логів з сервера і відображення у вікні"""
        logs = self.send_req("GET_LOGS")
        win = tk.Toplevel(self.root)
        win.title("Системні логи")
        win.geometry("600x400")
        txt = tk.Text(win, wrap="word", padx=10, pady=10)
        txt.pack(fill="both", expand=True)
        txt.insert("1.0", logs)
        txt.config(state="disabled") # Лише для читання

    def show_stats(self):
        """Показ фінансової статистики"""
        messagebox.showinfo("Статистика", self.send_req("GET_STATS"))

    def set_sort(self, order):
        """Зміна сортування (ASC/DESC)"""
        self.last_source_cmd = f"SORT|{order}"
        self.apply_filters()

    def reset_filters(self):
        """Очищення полів фільтрації та скидання до стану 'Всі'"""
        self.entry_min.delete(0, tk.END)
        self.entry_max.delete(0, tk.END)
        self.entry_search_city.delete(0, tk.END)
        self.filter_deal_var.set("Всі")
        self.filter_type_var.set("Всі")
        
        # ВАЖЛИВО: Скидаємо команду на базову, щоб прибрати серверне сортування
        self.last_source_cmd = "GET_ALL"
        self.apply_filters()

    def apply_filters(self):
        """Головна функція оновлення даних: Запит -> Парсинг -> Фільтрація -> Відображення"""
        
        # 1. Запит даних з сервера
        raw_data = self.send_req(self.last_source_cmd)
        
        # 2. Очищення старої таблиці
        for r in self.tree.get_children(): self.tree.delete(r)

        if "EMPTY" in raw_data or "Error" in raw_data: return

        # 3. Парсинг відповіді
        data_rows = []
        rows = raw_data.split(';') # Розбиваємо на окремі записи
        for r in rows:
            if not r: continue
            c = r.split('|') # Розбиваємо запис на поля
            if len(c) < 6: continue
            data_rows.append(c)

        # ВИПРАВЛЕННЯ СОРТУВАННЯ: 
        # Якщо натиснуто "Скинути" (GET_ALL), примусово сортуємо за ID локально,
        # бо сервер може пам'ятати попередній стан сортування за ціною.
        if self.last_source_cmd == "GET_ALL":
            data_rows.sort(key=lambda x: int(x[1]))

        # 4. Отримання значень локальних фільтрів
        try:
            p_min = float(self.entry_min.get()) if self.entry_min.get() else 0
            p_max = float(self.entry_max.get()) if self.entry_max.get() else 999999999
        except ValueError: p_min, p_max = 0, 999999999
        
        city_filter = self.entry_search_city.get().strip().lower()
        
        ui_deal = self.filter_deal_var.get()
        target_deal = "SALE" if ui_deal == "Продаж" else "RENT"
        
        ui_prop = self.filter_type_var.get()
        target_prop = "HOUSE" if ui_prop == "Будинок" else "APT"

        # 5. Фільтрація і відображення
        for c in data_rows:
            # c = [TYPE, ID, PROP, ADDR, AREA, PRICE, (DUR), COMM]
            deal_code = c[0]
            prop_code = c[2]
            address = c[3]
            price = float(c[5])

            # Логіка фільтрації
            if ui_deal != "Всі" and deal_code != target_deal: continue
            if ui_prop != "Всі" and prop_code != target_prop: continue
            if not (p_min <= price <= p_max): continue
            if city_filter and city_filter not in address.lower(): continue

            # Мапінг для користувача (ENG -> UA)
            display_obj = "🏠 Будинок" if prop_code == "HOUSE" else "🏢 Кв."
            display_deal = "Продаж" if deal_code == "SALE" else "Оренда"
            
            comm = c[-1] # Комісія завжди в кінці
            dur = "-"
            # Якщо оренда, витягуємо термін (передостанній елемент)
            if deal_code == "RENT" and len(c) > 6:
                 dur = f"{c[6]} міс"

            vals = (c[1], display_obj, display_deal, address, f"{c[4]} м²", f"${price}", dur, f"${comm}")
            self.tree.insert("", "end", values=vals)

    def delete_deal(self):
        """Видалення запису"""
        sel = self.tree.selection()
        if not sel: return
        # Отримуємо ID з обраного рядка
        did = self.tree.item(sel[0])['values'][0]
        if messagebox.askyesno("Видалення", f"Видалити запис №{did}?"):
            self.send_req(f"DELETE|{did}")
            self.apply_filters() # Оновлюємо таблицю

if __name__ == "__main__":
    root = tk.Tk()
    app = ModernRealEstateApp(root)
    root.mainloop()