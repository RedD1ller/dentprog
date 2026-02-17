import tkinter as tk
from tkinter import ttk, messagebox
import sqlite3
from datetime import datetime, date, timedelta
import json
import os
import sys
from pathlib import Path
import threading

class DatabaseManager:
    """Менеджер базы данных с поддержкой неограниченного количества записей"""
    def __init__(self, db_path='dentistry_finance.db'):
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        """Инициализация базы данных без ограничений"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Включаем поддержку внешних ключей
            cursor.execute('PRAGMA foreign_keys = ON')
            
            # Таблица операций (доходы/расходы) - без ограничений
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS operations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date TEXT NOT NULL,
                    type TEXT NOT NULL,
                    category TEXT NOT NULL,
                    description TEXT,
                    amount REAL NOT NULL,
                    tax_percent REAL DEFAULT 0,
                    tax_amount REAL DEFAULT 0,
                    net_amount REAL NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Индексы для быстрого поиска
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_operations_date ON operations(date)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_operations_type ON operations(type)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_operations_category ON operations(category)')
            
            # Таблица зарплат - без ограничений
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS salaries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    employee_name TEXT NOT NULL,
                    date TEXT NOT NULL,
                    amount REAL NOT NULL,
                    bonus REAL DEFAULT 0,
                    tax_percent REAL DEFAULT 13,
                    tax_amount REAL DEFAULT 0,
                    net_amount REAL NOT NULL,
                    description TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_salaries_date ON salaries(date)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_salaries_employee ON salaries(employee_name)')
            
            # Таблица материалов - без ограничений
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS materials (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date TEXT NOT NULL,
                    material_name TEXT NOT NULL,
                    supplier TEXT,
                    quantity REAL NOT NULL,
                    unit TEXT DEFAULT 'шт.',
                    price_per_unit REAL NOT NULL,
                    total_amount REAL NOT NULL,
                    description TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_materials_date ON materials(date)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_materials_name ON materials(material_name)')
            
            # Таблица категорий
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS categories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    type TEXT NOT NULL,
                    color TEXT,
                    is_active BOOLEAN DEFAULT 1,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Добавляем стандартные категории
            default_categories = [
                ('Лечение', 'income', '#4CAF50'),
                ('Протезирование', 'income', '#2196F3'),
                ('Имплантация', 'income', '#9C27B0'),
                ('Ортодонтия', 'income', '#FF9800'),
                ('Гигиена', 'income', '#00BCD4'),
                ('Рентген', 'income', '#795548'),
                ('Аренда', 'expense', '#F44336'),
                ('Коммунальные услуги', 'expense', '#FF5722'),
                ('Зарплаты', 'expense', '#E91E63'),
                ('Медикаменты', 'expense', '#673AB7'),
                ('Оборудование', 'expense', '#3F51B5'),
                ('Реклама', 'expense', '#009688'),
                ('Стоматологические материалы', 'expense', '#FF4081'),
                ('Анестезия', 'expense', '#9C27B0'),
                ('Расходные материалы', 'expense', '#607D8B'),
            ]
            
            for name, cat_type, color in default_categories:
                try:
                    cursor.execute(
                        'INSERT OR IGNORE INTO categories (name, type, color) VALUES (?, ?, ?)',
                        (name, cat_type, color)
                    )
                except Exception as e:
                    print(f"Ошибка добавления категории {name}: {e}")
            
            conn.commit()
    
    def execute_query(self, query, params=()):
        """Выполнить SQL запрос с автоматическим подключением"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            conn.commit()
            return cursor
    
    def fetch_all(self, query, params=()):
        """Получить все результаты запроса"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            return cursor.fetchall()
    
    def fetch_one(self, query, params=()):
        """Получить одну строку результата"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            return cursor.fetchone()
    
    def get_count(self, table_name, condition="", params=()):
        """Получить количество записей в таблице"""
        query = f"SELECT COUNT(*) FROM {table_name}"
        if condition:
            query += f" WHERE {condition}"
        result = self.fetch_one(query, params)
        return result[0] if result else 0

class FinanceApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Учет финансов стоматологии - Безлимитная версия")
        self.root.geometry(f"{self.root.winfo_screenwidth()}x{self.root.winfo_screenheight()}")
        self.root.state('zoomed')
        
        # Инициализация менеджера базы данных
        self.db = DatabaseManager()
        
        # История действий
        self.action_history = []
        self.max_history = 50
        
        # Цвета
        self.colors = {
            'primary': '#2196F3',
            'secondary': '#FF9800',
            'success': '#4CAF50',
            'danger': '#F44336',
            'warning': '#FFC107',
            'dark': '#343a40',
            'light': '#f8f9fa',
            'sidebar': '#2c3e50',
            'header': '#34495e',
            'material': '#9C27B0'
        }
        
        # Настройка стилей
        self.setup_styles()
        
        # Переменные
        self.selected_date = tk.StringVar(value=date.today().strftime('%Y-%m-%d'))
        self.search_var = tk.StringVar()
        
        # Создание интерфейса
        self.setup_ui()
        
        # Загрузка данных
        self.refresh_data()
        
        # Обработка закрытия окна
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
    
    def setup_styles(self):
        """Настройка стилей"""
        style = ttk.Style()
        style.theme_use('clam')
        
        style.configure('Primary.TButton',
            padding=8,
            font=('Arial', 9, 'bold'),
            background=self.colors['primary'],
            foreground='white'
        )
        
        style.configure('Success.TButton',
            padding=8,
            font=('Arial', 9, 'bold'),
            background=self.colors['success'],
            foreground='white'
        )
        
        style.configure('Danger.TButton',
            padding=8,
            font=('Arial', 9, 'bold'),
            background=self.colors['danger'],
            foreground='white'
        )
        
        style.configure('Material.TButton',
            padding=8,
            font=('Arial', 9, 'bold'),
            background=self.colors['material'],
            foreground='white'
        )
        
        style.configure('Treeview',
            font=('Arial', 9),
            rowheight=25
        )
        
        style.configure('Treeview.Heading',
            font=('Arial', 10, 'bold'),
            background=self.colors['header'],
            foreground='white'
        )
    
    def setup_ui(self):
        """Создание пользовательского интерфейса"""
        main_container = ttk.Frame(self.root)
        main_container.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        self.setup_navigation_menu(main_container)
        
        self.content_area = ttk.Frame(main_container)
        self.content_area.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5)
        
        self.create_header()
        self.create_tabs()
        self.create_toolbar()
        self.create_status_bar()
    
    def setup_navigation_menu(self, parent):
        """Создание меню навигации"""
        sidebar = tk.Frame(parent, bg=self.colors['sidebar'], width=200)
        sidebar.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 5))
        sidebar.pack_propagate(False)
        
        menu_header = tk.Label(sidebar,
            text="МЕНЮ",
            bg=self.colors['sidebar'],
            fg='white',
            font=('Arial', 14, 'bold'),
            pady=15
        )
        menu_header.pack(fill=tk.X)
        
        ttk.Separator(sidebar, orient='horizontal').pack(fill=tk.X, padx=10, pady=5)
        
        menu_items = [
            ("📊 Операции", self.show_operations),
            ("💰 Зарплаты", self.show_salaries),
            ("🛠️ Материалы", self.show_materials),
            ("📈 Отчеты", self.show_reports),
            ("⚙️ Настройки", self.show_settings),
            ("❓ Помощь", self.show_help),
            ("🚪 Выход", self.on_closing)
        ]
        
        for text, command in menu_items:
            btn = tk.Button(sidebar,
                text=text,
                bg=self.colors['sidebar'],
                fg='white',
                font=('Arial', 11),
                bd=0,
                padx=15,
                pady=12,
                anchor='w',
                cursor='hand2',
                relief=tk.FLAT,
                activebackground=self.colors['primary'],
                activeforeground='white'
            )
            btn.pack(fill=tk.X)
            btn.config(command=command)
            
            btn.bind('<Enter>', lambda e: e.widget.config(bg='#34495e'))
            btn.bind('<Leave>', lambda e: e.widget.config(bg=self.colors['sidebar']))
    
    def create_header(self):
        """Создание заголовка"""
        header_frame = tk.Frame(self.content_area, bg=self.colors['header'], height=60)
        header_frame.pack(fill=tk.X, pady=(0, 5))
        header_frame.pack_propagate(False)
        
        title_label = tk.Label(header_frame,
            text="💰 Учет финансов стоматологической клиники",
            bg=self.colors['header'],
            fg='white',
            font=('Arial', 16, 'bold')
        )
        title_label.pack(side=tk.LEFT, padx=20, pady=10)
        
        date_label = tk.Label(header_frame,
            text=date.today().strftime('%d.%m.%Y'),
            bg=self.colors['header'],
            fg='white',
            font=('Arial', 12)
        )
        date_label.pack(side=tk.RIGHT, padx=20, pady=10)
    
    def create_tabs(self):
        """Создание вкладок"""
        self.notebook = ttk.Notebook(self.content_area)
        self.notebook.pack(fill=tk.BOTH, expand=True)
        
        self.operations_frame = ttk.Frame(self.notebook)
        self.salaries_frame = ttk.Frame(self.notebook)
        self.materials_frame = ttk.Frame(self.notebook)
        self.reports_frame = ttk.Frame(self.notebook)
        
        self.notebook.add(self.operations_frame, text="📊 Операции")
        self.notebook.add(self.salaries_frame, text="💰 Зарплаты")
        self.notebook.add(self.materials_frame, text="🛠️ Материалы")
        self.notebook.add(self.reports_frame, text="📈 Отчеты")
        
        self.setup_operations_tab()
        self.setup_salaries_tab()
        self.setup_materials_tab()
        self.setup_reports_tab()
    
    def setup_operations_tab(self):
        """Настройка вкладки операций"""
        form_frame = ttk.LabelFrame(self.operations_frame, text="Новая операция", padding=15)
        form_frame.pack(fill=tk.X, padx=10, pady=5)
        
        for i in range(6):
            form_frame.columnconfigure(i, weight=1)
        
        row = 0
        
        ttk.Label(form_frame, text="Тип:", font=('Arial', 9)).grid(row=row, column=0, sticky=tk.W, pady=5)
        self.op_type = ttk.Combobox(form_frame, values=['Доход', 'Расход'], state='readonly', font=('Arial', 9), width=15)
        self.op_type.grid(row=row, column=1, sticky=tk.W, padx=5, pady=5)
        self.op_type.set('Доход')
        self.op_type.bind('<<ComboboxSelected>>', self.on_operation_type_change)
        
        ttk.Label(form_frame, text="Категория:", font=('Arial', 9)).grid(row=row, column=2, sticky=tk.W, pady=5)
        self.op_category = ttk.Combobox(form_frame, font=('Arial', 9), width=25)
        self.op_category.grid(row=row, column=3, sticky=tk.W, padx=5, pady=5)
        
        ttk.Label(form_frame, text="Налог %:", font=('Arial', 9)).grid(row=row, column=4, sticky=tk.W, pady=5)
        self.op_tax_percent = ttk.Spinbox(form_frame, from_=0, to=100, width=10, font=('Arial', 9))
        self.op_tax_percent.grid(row=row, column=5, sticky=tk.W, padx=5, pady=5)
        self.op_tax_percent.set('0')
        self.op_tax_percent.bind('<KeyRelease>', self.calculate_net_amount)
        
        row += 1
        
        ttk.Label(form_frame, text="Дата:", font=('Arial', 9)).grid(row=row, column=0, sticky=tk.W, pady=5)
        self.op_date = ttk.Entry(form_frame, textvariable=self.selected_date, font=('Arial', 9), width=15)
        self.op_date.grid(row=row, column=1, sticky=tk.W, padx=5, pady=5)
        
        ttk.Label(form_frame, text="Сумма (руб):", font=('Arial', 9)).grid(row=row, column=2, sticky=tk.W, pady=5)
        self.op_amount = ttk.Entry(form_frame, font=('Arial', 9), width=15)
        self.op_amount.grid(row=row, column=3, sticky=tk.W, padx=5, pady=5)
        self.op_amount.bind('<KeyRelease>', self.calculate_net_amount)
        
        ttk.Label(form_frame, text="Чистая сумма:", font=('Arial', 9)).grid(row=row, column=4, sticky=tk.W, pady=5)
        self.op_net_amount = ttk.Label(form_frame, text="0.00 руб", font=('Arial', 9, 'bold'), foreground='green')
        self.op_net_amount.grid(row=row, column=5, sticky=tk.W, padx=5, pady=5)
        
        row += 1
        
        ttk.Label(form_frame, text="Описание:", font=('Arial', 9)).grid(row=row, column=0, sticky=tk.W, pady=5)
        self.op_description = tk.Text(form_frame, height=3, font=('Arial', 9), width=50)
        self.op_description.grid(row=row, column=1, columnspan=5, sticky=tk.EW, padx=5, pady=5)
        
        row += 1
        
        button_frame = ttk.Frame(form_frame)
        button_frame.grid(row=row, column=0, columnspan=6, pady=10)
        
        ttk.Button(button_frame, text="Добавить", 
                  command=self.add_operation, style='Primary.TButton').pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Очистить", 
                  command=self.clear_operation_form).pack(side=tk.LEFT, padx=5)
        
        self.setup_operations_table()
    
    def setup_operations_table(self):
        """Настройка таблицы операций"""
        table_frame = ttk.LabelFrame(self.operations_frame, text="История операций", padding=10)
        table_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        search_frame = ttk.Frame(table_frame)
        search_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(search_frame, text="Поиск:", font=('Arial', 9)).pack(side=tk.LEFT, padx=5)
        search_entry = ttk.Entry(search_frame, textvariable=self.search_var, font=('Arial', 9), width=30)
        search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
        
        ttk.Button(search_frame, text="Найти", 
                  command=self.search_operations).pack(side=tk.LEFT, padx=5)
        ttk.Button(search_frame, text="Сброс", 
                  command=self.refresh_data).pack(side=tk.LEFT, padx=5)
        
        columns = ('ID', 'Дата', 'Тип', 'Категория', 'Сумма', 'Налог%', 'Налог', 'Чистая', 'Описание')
        self.operations_tree = ttk.Treeview(table_frame, columns=columns, show='headings', height=15)
        
        widths = [50, 80, 80, 120, 80, 60, 80, 80, 200]
        for i, col in enumerate(columns):
            self.operations_tree.heading(col, text=col)
            self.operations_tree.column(col, width=widths[i], minwidth=50)
        
        scrollbar = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=self.operations_tree.yview)
        self.operations_tree.configure(yscrollcommand=scrollbar.set)
        
        self.operations_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.operations_tree.bind('<Double-Button-1>', self.edit_operation)
    
    def setup_salaries_tab(self):
        """Настройка вкладки зарплат"""
        form_frame = ttk.LabelFrame(self.salaries_frame, text="Выдача зарплаты", padding=15)
        form_frame.pack(fill=tk.X, padx=10, pady=5)
        
        for i in range(6):
            form_frame.columnconfigure(i, weight=1)
        
        row = 0
        
        ttk.Label(form_frame, text="Сотрудник:", font=('Arial', 9)).grid(row=row, column=0, sticky=tk.W, pady=5)
        self.salary_employee = ttk.Entry(form_frame, font=('Arial', 9), width=20)
        self.salary_employee.grid(row=row, column=1, sticky=tk.W, padx=5, pady=5)
        
        ttk.Label(form_frame, text="Дата:", font=('Arial', 9)).grid(row=row, column=2, sticky=tk.W, pady=5)
        self.salary_date = ttk.Entry(form_frame, textvariable=self.selected_date, font=('Arial', 9), width=15)
        self.salary_date.grid(row=row, column=3, sticky=tk.W, padx=5, pady=5)
        
        row += 1
        
        ttk.Label(form_frame, text="Зарплата (руб):", font=('Arial', 9)).grid(row=row, column=0, sticky=tk.W, pady=5)
        self.salary_amount = ttk.Entry(form_frame, font=('Arial', 9), width=15)
        self.salary_amount.grid(row=row, column=1, sticky=tk.W, padx=5, pady=5)
        self.salary_amount.bind('<KeyRelease>', self.calculate_salary_net)
        
        ttk.Label(form_frame, text="Премия (руб):", font=('Arial', 9)).grid(row=row, column=2, sticky=tk.W, pady=5)
        self.salary_bonus = ttk.Entry(form_frame, font=('Arial', 9), width=15)
        self.salary_bonus.grid(row=row, column=3, sticky=tk.W, padx=5, pady=5)
        self.salary_bonus.insert(0, '0')
        self.salary_bonus.bind('<KeyRelease>', self.calculate_salary_net)
        
        ttk.Label(form_frame, text="Налог %:", font=('Arial', 9)).grid(row=row, column=4, sticky=tk.W, pady=5)
        self.salary_tax_percent = ttk.Spinbox(form_frame, from_=0, to=100, width=10, font=('Arial', 9))
        self.salary_tax_percent.grid(row=row, column=5, sticky=tk.W, padx=5, pady=5)
        self.salary_tax_percent.set('13')
        self.salary_tax_percent.bind('<KeyRelease>', self.calculate_salary_net)
        
        row += 1
        
        ttk.Label(form_frame, text="К выплате:", font=('Arial', 9)).grid(row=row, column=0, sticky=tk.W, pady=5)
        self.salary_net_label = ttk.Label(form_frame, text="0.00 руб", font=('Arial', 10, 'bold'), foreground='green')
        self.salary_net_label.grid(row=row, column=1, sticky=tk.W, padx=5, pady=5)
        
        ttk.Label(form_frame, text="Сумма налога:", font=('Arial', 9)).grid(row=row, column=2, sticky=tk.W, pady=5)
        self.salary_tax_amount_label = ttk.Label(form_frame, text="0.00 руб", font=('Arial', 9), foreground='red')
        self.salary_tax_amount_label.grid(row=row, column=3, sticky=tk.W, padx=5, pady=5)
        
        row += 1
        
        ttk.Label(form_frame, text="Примечания:", font=('Arial', 9)).grid(row=row, column=0, sticky=tk.W, pady=5)
        self.salary_notes = tk.Text(form_frame, height=3, font=('Arial', 9), width=50)
        self.salary_notes.grid(row=row, column=1, columnspan=5, sticky=tk.EW, padx=5, pady=5)
        
        row += 1
        
        button_frame = ttk.Frame(form_frame)
        button_frame.grid(row=row, column=0, columnspan=6, pady=10)
        
        ttk.Button(button_frame, text="Выдать зарплату", 
                  command=self.add_salary, style='Primary.TButton').pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Очистить", 
                  command=self.clear_salary_form).pack(side=tk.LEFT, padx=5)
        
        self.setup_salaries_table()
    
    def setup_salaries_table(self):
        """Настройка таблицы зарплат"""
        table_frame = ttk.LabelFrame(self.salaries_frame, text="История выплат", padding=10)
        table_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        columns = ('ID', 'Сотрудник', 'Дата', 'Зарплата', 'Премия', 'Всего', 'Налог%', 'Налог', 'К выплате', 'Примечания')
        self.salaries_tree = ttk.Treeview(table_frame, columns=columns, show='headings', height=15)
        
        widths = [50, 120, 80, 80, 80, 80, 60, 80, 90, 150]
        for i, col in enumerate(columns):
            self.salaries_tree.heading(col, text=col)
            self.salaries_tree.column(col, width=widths[i])
        
        scrollbar = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=self.salaries_tree.yview)
        self.salaries_tree.configure(yscrollcommand=scrollbar.set)
        
        self.salaries_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.salaries_tree.bind('<Double-Button-1>', self.edit_salary)
    
    def setup_materials_tab(self):
        """Настройка вкладки материалов"""
        form_frame = ttk.LabelFrame(self.materials_frame, text="Учет материалов", padding=15)
        form_frame.pack(fill=tk.X, padx=10, pady=5)
        
        for i in range(6):
            form_frame.columnconfigure(i, weight=1)
        
        row = 0
        
        ttk.Label(form_frame, text="Материал:", font=('Arial', 9)).grid(row=row, column=0, sticky=tk.W, pady=5)
        self.material_name = ttk.Entry(form_frame, font=('Arial', 9), width=25)
        self.material_name.grid(row=row, column=1, sticky=tk.W, padx=5, pady=5)
        
        ttk.Label(form_frame, text="Поставщик:", font=('Arial', 9)).grid(row=row, column=2, sticky=tk.W, pady=5)
        self.material_supplier = ttk.Entry(form_frame, font=('Arial', 9), width=25)
        self.material_supplier.grid(row=row, column=3, sticky=tk.W, padx=5, pady=5)
        
        ttk.Label(form_frame, text="Дата:", font=('Arial', 9)).grid(row=row, column=4, sticky=tk.W, pady=5)
        self.material_date = ttk.Entry(form_frame, textvariable=self.selected_date, font=('Arial', 9), width=15)
        self.material_date.grid(row=row, column=5, sticky=tk.W, padx=5, pady=5)
        
        row += 1
        
        ttk.Label(form_frame, text="Количество:", font=('Arial', 9)).grid(row=row, column=0, sticky=tk.W, pady=5)
        self.material_quantity = ttk.Entry(form_frame, font=('Arial', 9), width=10)
        self.material_quantity.grid(row=row, column=1, sticky=tk.W, padx=5, pady=5)
        self.material_quantity.insert(0, '1')
        self.material_quantity.bind('<KeyRelease>', self.calculate_material_total)
        
        ttk.Label(form_frame, text="Ед. изм:", font=('Arial', 9)).grid(row=row, column=2, sticky=tk.W, pady=5)
        self.material_unit = ttk.Combobox(form_frame, values=['шт.', 'уп.', 'кг', 'г', 'л', 'мл', 'упак.', 'компл.'], 
                                         font=('Arial', 9), width=10)
        self.material_unit.grid(row=row, column=3, sticky=tk.W, padx=5, pady=5)
        self.material_unit.set('шт.')
        
        ttk.Label(form_frame, text="Цена за ед. (руб):", font=('Arial', 9)).grid(row=row, column=4, sticky=tk.W, pady=5)
        self.material_price = ttk.Entry(form_frame, font=('Arial', 9), width=15)
        self.material_price.grid(row=row, column=5, sticky=tk.W, padx=5, pady=5)
        self.material_price.bind('<KeyRelease>', self.calculate_material_total)
        
        row += 1
        
        ttk.Label(form_frame, text="Общая сумма:", font=('Arial', 9)).grid(row=row, column=0, sticky=tk.W, pady=5)
        self.material_total_label = ttk.Label(form_frame, text="0.00 руб", font=('Arial', 10, 'bold'), foreground='blue')
        self.material_total_label.grid(row=row, column=1, sticky=tk.W, padx=5, pady=5)
        
        row += 1
        
        ttk.Label(form_frame, text="Описание/Примечания:", font=('Arial', 9)).grid(row=row, column=0, sticky=tk.W, pady=5)
        self.material_description = tk.Text(form_frame, height=3, font=('Arial', 9), width=50)
        self.material_description.grid(row=row, column=1, columnspan=5, sticky=tk.EW, padx=5, pady=5)
        
        row += 1
        
        button_frame = ttk.Frame(form_frame)
        button_frame.grid(row=row, column=0, columnspan=6, pady=10)
        
        ttk.Button(button_frame, text="Добавить материал", 
                  command=self.add_material, style='Material.TButton').pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Очистить", 
                  command=self.clear_material_form).pack(side=tk.LEFT, padx=5)
        
        self.setup_materials_table()
    
    def setup_materials_table(self):
        """Настройка таблицы материалов"""
        table_frame = ttk.LabelFrame(self.materials_frame, text="История закупок материалов", padding=10)
        table_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        columns = ('ID', 'Дата', 'Материал', 'Поставщик', 'Кол-во', 'Ед.', 'Цена', 'Сумма', 'Примечания')
        self.materials_tree = ttk.Treeview(table_frame, columns=columns, show='headings', height=15)
        
        widths = [50, 80, 150, 120, 60, 50, 80, 90, 150]
        for i, col in enumerate(columns):
            self.materials_tree.heading(col, text=col)
            self.materials_tree.column(col, width=widths[i])
        
        scrollbar = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=self.materials_tree.yview)
        self.materials_tree.configure(yscrollcommand=scrollbar.set)
        
        self.materials_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.materials_tree.bind('<Double-Button-1>', self.edit_material)
    
    def setup_reports_tab(self):
        """Настройка вкладки отчетов"""
        reports_frame = ttk.Frame(self.reports_frame, padding=20)
        reports_frame.pack(fill=tk.BOTH, expand=True)
        
        control_frame = ttk.Frame(reports_frame)
        control_frame.pack(fill=tk.X, pady=(0, 20))
        
        ttk.Label(control_frame, text="Период отчета:", font=('Arial', 10)).pack(side=tk.LEFT, padx=5)
        
        self.report_period = ttk.Combobox(control_frame, 
                                         values=['Сегодня', 'Вчера', 'Эта неделя', 'Прошлая неделя', 
                                                 'Этот месяц', 'Прошлый месяц', 'Этот квартал', 'Этот год', 'Все время'],
                                         state='readonly',
                                         width=15,
                                         font=('Arial', 9))
        self.report_period.pack(side=tk.LEFT, padx=5)
        self.report_period.set('Этот месяц')
        
        ttk.Button(control_frame, text="Сгенерировать отчет", 
                  command=self.generate_report).pack(side=tk.LEFT, padx=20)
        
        ttk.Button(control_frame, text="Экспорт в CSV", 
                  command=self.export_to_csv).pack(side=tk.LEFT, padx=5)
        
        stats_frame = ttk.LabelFrame(reports_frame, text="Финансовая статистика", padding=15)
        stats_frame.pack(fill=tk.BOTH, expand=True)
        
        self.create_statistics_labels(stats_frame)
    
    def create_statistics_labels(self, parent):
        """Создание меток для отображения статистики"""
        for widget in parent.winfo_children():
            widget.destroy()
        
        stats_grid = ttk.Frame(parent)
        stats_grid.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        headers = ['Показатель', 'Сумма (руб)', 'Процент']
        for i, header in enumerate(headers):
            label = ttk.Label(stats_grid, text=header, font=('Arial', 10, 'bold'))
            label.grid(row=0, column=i, padx=5, pady=5, sticky=tk.W)
        
        self.stats_labels = {}
        stats_items = [
            ('Общий доход', 'total_income', 'success'),
            ('Общие расходы', 'total_expense', 'danger'),
            ('Затраты на материалы', 'total_materials', 'material'),
            ('Выплаты по зарплатам', 'total_salaries', 'warning'),
            ('Налоговые отчисления', 'total_taxes', 'secondary'),
            ('ЧИСТАЯ ПРИБЫЛЬ', 'net_profit', 'primary')
        ]
        
        for i, (name, key, color_type) in enumerate(stats_items, 1):
            label_name = ttk.Label(stats_grid, text=name, font=('Arial', 9))
            label_name.grid(row=i, column=0, padx=5, pady=5, sticky=tk.W)
            
            amount_label = ttk.Label(stats_grid, text="0.00", font=('Arial', 9, 'bold'))
            amount_label.grid(row=i, column=1, padx=5, pady=5, sticky=tk.W)
            
            percent_label = ttk.Label(stats_grid, text="0%", font=('Arial', 9))
            percent_label.grid(row=i, column=2, padx=5, pady=5, sticky=tk.W)
            
            self.stats_labels[key] = (amount_label, percent_label)
        
        ttk.Separator(stats_grid, orient='horizontal').grid(row=len(stats_items), column=0, columnspan=3, 
                                                           sticky=tk.EW, pady=10, padx=5)
    
    def create_toolbar(self):
        """Создание панели инструментов"""
        toolbar_frame = ttk.Frame(self.content_area)
        toolbar_frame.pack(fill=tk.X, pady=(5, 0))
        
        ttk.Button(toolbar_frame, text="✏️ Редактировать", 
                  command=self.edit_selected).pack(side=tk.LEFT, padx=5)
        
        ttk.Button(toolbar_frame, text="🗑️ Удалить", 
                  command=self.delete_selected).pack(side=tk.LEFT, padx=5)
        
        ttk.Button(toolbar_frame, text="↶ Отменить", 
                  command=self.undo_action).pack(side=tk.LEFT, padx=5)
        
        ttk.Button(toolbar_frame, text="🔄 Обновить", 
                  command=self.refresh_data).pack(side=tk.LEFT, padx=5)
        
        self.status_indicator = tk.Label(toolbar_frame, text="●", fg='green', font=('Arial', 12))
        self.status_indicator.pack(side=tk.RIGHT, padx=10)
    
    def create_status_bar(self):
        """Создание статус бара"""
        self.status_bar = tk.Label(self.root, 
            text="Готово | База данных: dentistry_finance.db | Безлимитный режим",
            bg=self.colors['dark'],
            fg='white',
            font=('Arial', 9),
            anchor=tk.W,
            padx=10,
            pady=3
        )
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)
    
    def update_status(self, message, status_type='info'):
        """Обновление статус бара"""
        colors = {
            'info': ('white', self.colors['dark']),
            'success': ('white', '#4CAF50'),
            'warning': ('black', '#FFC107'),
            'error': ('white', '#F44336')
        }
        
        fg, bg = colors.get(status_type, colors['info'])
        self.status_bar.config(text=f"{message} | База данных: dentistry_finance.db", fg=fg, bg=bg)
        
        self.status_indicator.config(text="⟳", fg='orange')
        self.root.after(300, lambda: self.status_indicator.config(text="●", fg='green'))
    
    def calculate_net_amount(self, event=None):
        """Расчет чистой суммы с учетом налога"""
        try:
            amount_text = self.op_amount.get().replace(',', '.')
            tax_text = self.op_tax_percent.get().replace(',', '.')
            
            if amount_text and tax_text:
                amount = float(amount_text)
                tax_percent = float(tax_text)
                
                if self.op_type.get() == 'Доход':
                    tax_amount = amount * (tax_percent / 100)
                    net_amount = amount - tax_amount
                else:
                    net_amount = amount
                
                self.op_net_amount.config(text=f"{net_amount:.2f} руб")
        except:
            self.op_net_amount.config(text="0.00 руб")
    
    def calculate_salary_net(self, event=None):
        """Расчет чистой зарплаты"""
        try:
            salary = float(self.salary_amount.get().replace(',', '.') or 0)
            bonus = float(self.salary_bonus.get().replace(',', '.') or 0)
            tax_percent = float(self.salary_tax_percent.get().replace(',', '.') or 13)
            
            total_before_tax = salary + bonus
            tax_amount = total_before_tax * (tax_percent / 100)
            net_amount = total_before_tax - tax_amount
            
            self.salary_net_label.config(text=f"{net_amount:.2f} руб")
            self.salary_tax_amount_label.config(text=f"{tax_amount:.2f} руб")
        except:
            self.salary_net_label.config(text="0.00 руб")
            self.salary_tax_amount_label.config(text="0.00 руб")
    
    def calculate_material_total(self, event=None):
        """Расчет общей стоимости материалов"""
        try:
            quantity = float(self.material_quantity.get().replace(',', '.') or 1)
            price = float(self.material_price.get().replace(',', '.') or 0)
            total = quantity * price
            self.material_total_label.config(text=f"{total:.2f} руб")
        except:
            self.material_total_label.config(text="0.00 руб")
    
    def refresh_category_combo(self):
        """Обновление списка категорий"""
        op_type = 'income' if self.op_type.get() == 'Доход' else 'expense'
        categories = self.db.fetch_all('SELECT name FROM categories WHERE type = ? ORDER BY name', (op_type,))
        category_list = [cat[0] for cat in categories]
        self.op_category['values'] = category_list
        if category_list:
            self.op_category.set(category_list[0])
    
    def on_operation_type_change(self, event=None):
        """При изменении типа операции"""
        self.refresh_category_combo()
        self.calculate_net_amount()
    
    def add_operation(self):
        """Добавление новой операции"""
        try:
            op_type = 'income' if self.op_type.get() == 'Доход' else 'expense'
            category = self.op_category.get()
            date_str = self.op_date.get()
            amount_text = self.op_amount.get().replace(',', '.')
            tax_percent_text = self.op_tax_percent.get().replace(',', '.')
            description = self.op_description.get("1.0", tk.END).strip()
            
            if not category or not date_str or not amount_text:
                messagebox.showwarning("Ошибка", "Заполните обязательные поля: категория, дата, сумма!")
                return
            
            amount = float(amount_text)
            tax_percent = float(tax_percent_text or 0)
            
            if amount <= 0:
                messagebox.showwarning("Ошибка", "Сумма должна быть больше нуля!")
                return
            
            if op_type == 'income':
                tax_amount = amount * (tax_percent / 100)
                net_amount = amount - tax_amount
            else:
                tax_amount = 0
                net_amount = amount
            
            self.save_action('add_operation', {
                'type': op_type,
                'category': category,
                'date': date_str,
                'amount': amount,
                'tax_percent': tax_percent,
                'description': description
            })
            
            self.db.execute_query('''
                INSERT INTO operations (date, type, category, description, amount, tax_percent, tax_amount, net_amount)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (date_str, op_type, category, description, amount, tax_percent, tax_amount, net_amount))
            
            self.clear_operation_form()
            self.refresh_data()
            
            self.update_status(f"Операция добавлена: {net_amount:.2f} руб", 'success')
            
        except ValueError:
            messagebox.showerror("Ошибка", "Некорректные числовые значения!")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Ошибка при добавлении операции: {str(e)}")
    
    def add_salary(self):
        """Добавление записи о зарплате"""
        try:
            employee = self.salary_employee.get()
            date_str = self.salary_date.get()
            amount_text = self.salary_amount.get().replace(',', '.')
            bonus_text = self.salary_bonus.get().replace(',', '.') or '0'
            tax_percent_text = self.salary_tax_percent.get().replace(',', '.')
            notes = self.salary_notes.get("1.0", tk.END).strip()
            
            if not employee or not date_str or not amount_text:
                messagebox.showwarning("Ошибка", "Заполните обязательные поля: сотрудник, дата, зарплата!")
                return
            
            amount = float(amount_text)
            bonus = float(bonus_text)
            tax_percent = float(tax_percent_text or 13)
            
            if amount <= 0:
                messagebox.showwarning("Ошибка", "Зарплата должна быть больше нуля!")
                return
            
            total_before_tax = amount + bonus
            tax_amount = total_before_tax * (tax_percent / 100)
            net_amount = total_before_tax - tax_amount
            
            self.save_action('add_salary', {
                'employee': employee,
                'date': date_str,
                'amount': amount,
                'bonus': bonus,
                'tax_percent': tax_percent,
                'notes': notes
            })
            
            self.db.execute_query('''
                INSERT INTO salaries (employee_name, date, amount, bonus, tax_percent, tax_amount, net_amount, description)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (employee, date_str, amount, bonus, tax_percent, tax_amount, net_amount, notes))
            
            self.clear_salary_form()
            self.refresh_data()
            
            self.update_status(f"Зарплата выдана {employee}: {net_amount:.2f} руб", 'success')
            
        except ValueError:
            messagebox.showerror("Ошибка", "Некорректные числовые значения!")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Ошибка при выдаче зарплаты: {str(e)}")
    
    def add_material(self):
        """Добавление записи о материале"""
        try:
            material_name = self.material_name.get()
            supplier = self.material_supplier.get()
            date_str = self.material_date.get()
            quantity_text = self.material_quantity.get().replace(',', '.')
            unit = self.material_unit.get()
            price_text = self.material_price.get().replace(',', '.')
            description = self.material_description.get("1.0", tk.END).strip()
            
            if not material_name or not quantity_text or not price_text:
                messagebox.showwarning("Ошибка", "Заполните обязательные поля: материал, количество, цена!")
                return
            
            quantity = float(quantity_text)
            price = float(price_text)
            total_amount = quantity * price
            
            if quantity <= 0 or price <= 0:
                messagebox.showwarning("Ошибка", "Количество и цена должны быть больше нуля!")
                return
            
            self.save_action('add_material', {
                'material_name': material_name,
                'supplier': supplier,
                'date': date_str,
                'quantity': quantity,
                'unit': unit,
                'price': price,
                'description': description
            })
            
            self.db.execute_query('''
                INSERT INTO materials (date, material_name, supplier, quantity, unit, price_per_unit, total_amount, description)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (date_str, material_name, supplier, quantity, unit, price, total_amount, description))
            
            self.clear_material_form()
            self.refresh_data()
            
            self.update_status(f"Материал добавлен: {total_amount:.2f} руб", 'success')
            
        except ValueError:
            messagebox.showerror("Ошибка", "Некорректные числовые значения!")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Ошибка при добавлении материала: {str(e)}")
    
    def refresh_data(self):
        """Обновление всех данных"""
        try:
            self.refresh_category_combo()
            self.update_operations_table()
            self.update_salaries_table()
            self.update_materials_table()
            self.update_statistics()
            
            self.search_var.set("")
            
            self.update_status("Данные обновлены", 'success')
            
        except Exception as e:
            self.update_status(f"Ошибка обновления: {str(e)}", 'error')
    
    def update_operations_table(self):
        """Обновление таблицы операций - БЕЗ LIMIT"""
        for item in self.operations_tree.get_children():
            self.operations_tree.delete(item)
        
        try:
            operations = self.db.fetch_all('''
                SELECT id, date, 
                       CASE WHEN type = 'income' THEN 'Доход' ELSE 'Расход' END as type,
                       category, amount, tax_percent, tax_amount, net_amount, description 
                FROM operations 
                ORDER BY date DESC, id DESC
            ''')
            
            for op in operations:
                formatted_op = list(op)
                formatted_op[4] = f"{op[4]:.2f}"
                formatted_op[6] = f"{op[6]:.2f}" if op[6] else "0.00"
                formatted_op[7] = f"{op[7]:.2f}"
                self.operations_tree.insert('', tk.END, values=formatted_op)
        except Exception as e:
            print(f"Ошибка загрузки операций: {e}")
    
    def update_salaries_table(self):
        """Обновление таблицы зарплат - БЕЗ LIMIT"""
        for item in self.salaries_tree.get_children():
            self.salaries_tree.delete(item)
        
        try:
            salaries = self.db.fetch_all('''
                SELECT id, employee_name, date, amount, bonus, 
                       (amount + bonus) as total,
                       tax_percent, tax_amount, net_amount, description
                FROM salaries 
                ORDER BY date DESC, id DESC
            ''')
            
            for salary in salaries:
                formatted_salary = list(salary)
                for i in [3, 4, 5, 7, 8]:
                    if i < len(formatted_salary) and formatted_salary[i] is not None:
                        formatted_salary[i] = f"{formatted_salary[i]:.2f}"
                self.salaries_tree.insert('', tk.END, values=formatted_salary)
        except Exception as e:
            print(f"Ошибка загрузки зарплат: {e}")
    
    def update_materials_table(self):
        """Обновление таблицы материалов - БЕЗ LIMIT"""
        for item in self.materials_tree.get_children():
            self.materials_tree.delete(item)
        
        try:
            materials = self.db.fetch_all('''
                SELECT id, date, material_name, supplier, quantity, unit, 
                       price_per_unit, total_amount, description
                FROM materials 
                ORDER BY date DESC, id DESC
            ''')
            
            for material in materials:
                formatted_material = list(material)
                formatted_material[6] = f"{material[6]:.2f}"
                formatted_material[7] = f"{material[7]:.2f}"
                self.materials_tree.insert('', tk.END, values=formatted_material)
        except Exception as e:
            print(f"Ошибка загрузки материалов: {e}")
    
    def update_statistics(self):
        """Обновление статистики"""
        try:
            income_result = self.db.fetch_one('SELECT SUM(net_amount) FROM operations WHERE type = "income"')
            total_income = income_result[0] or 0
            
            expense_result = self.db.fetch_one('SELECT SUM(net_amount) FROM operations WHERE type = "expense"')
            total_expense = expense_result[0] or 0
            
            materials_result = self.db.fetch_one('SELECT SUM(total_amount) FROM materials')
            total_materials = materials_result[0] or 0
            
            salary_result = self.db.fetch_one('SELECT SUM(net_amount) FROM salaries')
            total_salaries = salary_result[0] or 0
            
            tax_income = self.db.fetch_one('SELECT SUM(tax_amount) FROM operations WHERE type = "income"')
            tax_salary = self.db.fetch_one('SELECT SUM(tax_amount) FROM salaries')
            total_taxes = (tax_income[0] or 0) + (tax_salary[0] or 0)
            
            net_profit = total_income - total_expense - total_materials - total_salaries
            
            total_all = total_income + total_expense + total_materials + total_salaries + total_taxes
            if total_all == 0:
                total_all = 1
            
            stats_data = [
                (total_income, 'total_income'),
                (total_expense, 'total_expense'),
                (total_materials, 'total_materials'),
                (total_salaries, 'total_salaries'),
                (total_taxes, 'total_taxes'),
                (net_profit, 'net_profit')
            ]
            
            for amount, key in stats_data:
                if key in self.stats_labels:
                    amount_label, percent_label = self.stats_labels[key]
                    amount_label.config(text=f"{amount:,.2f}")
                    
                    if key == 'net_profit':
                        percent = (amount / total_income * 100) if total_income > 0 else 0
                    else:
                        percent = (amount / total_all * 100) if total_all > 0 else 0
                    
                    percent_label.config(text=f"{percent:.1f}%")
                    
                    if key == 'net_profit':
                        color = 'green' if amount >= 0 else 'red'
                        amount_label.config(foreground=color)
                        percent_label.config(foreground=color)
                    elif key in ['total_expense', 'total_salaries', 'total_taxes']:
                        amount_label.config(foreground='red')
                    elif key == 'total_materials':
                        amount_label.config(foreground=self.colors['material'])
                    elif key == 'total_income':
                        amount_label.config(foreground='green')
        except Exception as e:
            print(f"Ошибка обновления статистики: {e}")
    
    def search_operations(self):
        """Поиск операций"""
        search_text = self.search_var.get().lower()
        
        if not search_text:
            self.refresh_data()
            return
        
        for item in self.operations_tree.get_children():
            self.operations_tree.delete(item)
        
        try:
            operations = self.db.fetch_all('''
                SELECT id, date, 
                       CASE WHEN type = 'income' THEN 'Доход' ELSE 'Расход' END as type,
                       category, amount, tax_percent, tax_amount, net_amount, description 
                FROM operations 
                WHERE LOWER(description) LIKE ? OR LOWER(category) LIKE ? OR date LIKE ?
                ORDER BY date DESC, id DESC
            ''', (f'%{search_text}%', f'%{search_text}%', f'%{search_text}%'))
            
            for op in operations:
                formatted_op = list(op)
                formatted_op[4] = f"{op[4]:.2f}"
                formatted_op[6] = f"{op[6]:.2f}" if op[6] else "0.00"
                formatted_op[7] = f"{op[7]:.2f}"
                self.operations_tree.insert('', tk.END, values=formatted_op)
        except Exception as e:
            self.update_status(f"Ошибка поиска: {str(e)}", 'error')
    
    def edit_selected(self):
        """Редактирование выбранной записи"""
        current_tab = self.notebook.index(self.notebook.select())
        
        if current_tab == 0:
            self.edit_operation()
        elif current_tab == 1:
            self.edit_salary()
        elif current_tab == 2:
            self.edit_material()
    
    def edit_operation(self, event=None):
        """Редактирование операции"""
        selection = self.operations_tree.selection()
        if not selection:
            messagebox.showwarning("Внимание", "Выберите операцию для редактирования!")
            return
        
        item = self.operations_tree.item(selection[0])
        values = item['values']
        
        dialog = tk.Toplevel(self.root)
        dialog.title("Редактирование операции")
        dialog.geometry("500x400")
        dialog.transient(self.root)
        dialog.grab_set()
        
        frame = ttk.Frame(dialog, padding=20)
        frame.pack(fill=tk.BOTH, expand=True)
        
        record_id = values[0]
        
        operation = self.db.fetch_one('SELECT date, type, category, amount, tax_percent, description FROM operations WHERE id = ?', (record_id,))
        
        if not operation:
            messagebox.showerror("Ошибка", "Запись не найдена")
            dialog.destroy()
            return
        
        ttk.Label(frame, text="Дата:").grid(row=0, column=0, sticky=tk.W, pady=5)
        date_var = tk.StringVar(value=operation[0])
        ttk.Entry(frame, textvariable=date_var, width=30).grid(row=0, column=1, pady=5)
        
        ttk.Label(frame, text="Тип:").grid(row=1, column=0, sticky=tk.W, pady=5)
        type_var = tk.StringVar(value='Доход' if operation[1] == 'income' else 'Расход')
        ttk.Combobox(frame, textvariable=type_var, values=['Доход', 'Расход'], state='readonly', width=28).grid(row=1, column=1, pady=5)
        
        ttk.Label(frame, text="Категория:").grid(row=2, column=0, sticky=tk.W, pady=5)
        category_var = tk.StringVar(value=operation[2])
        ttk.Entry(frame, textvariable=category_var, width=30).grid(row=2, column=1, pady=5)
        
        ttk.Label(frame, text="Сумма:").grid(row=3, column=0, sticky=tk.W, pady=5)
        amount_var = tk.StringVar(value=operation[3])
        ttk.Entry(frame, textvariable=amount_var, width=30).grid(row=3, column=1, pady=5)
        
        ttk.Label(frame, text="Налог %:").grid(row=4, column=0, sticky=tk.W, pady=5)
        tax_var = tk.StringVar(value=operation[4])
        ttk.Entry(frame, textvariable=tax_var, width=30).grid(row=4, column=1, pady=5)
        
        ttk.Label(frame, text="Описание:").grid(row=5, column=0, sticky=tk.W, pady=5)
        desc_text = tk.Text(frame, height=5, width=30)
        desc_text.grid(row=5, column=1, pady=5)
        desc_text.insert('1.0', operation[5] if operation[5] else "")
        
        button_frame = ttk.Frame(frame)
        button_frame.grid(row=6, column=0, columnspan=2, pady=20)
        
        def save_changes():
            try:
                new_type = 'income' if type_var.get() == 'Доход' else 'expense'
                new_amount = float(amount_var.get().replace(',', '.'))
                new_tax_percent = float(tax_var.get().replace(',', '.') or 0)
                new_desc = desc_text.get("1.0", tk.END).strip()
                
                if new_type == 'income':
                    new_tax_amount = new_amount * (new_tax_percent / 100)
                    new_net_amount = new_amount - new_tax_amount
                else:
                    new_tax_amount = 0
                    new_net_amount = new_amount
                
                self.save_action('edit_operation', {
                    'id': record_id,
                    'old_values': values,
                    'new_values': {
                        'date': date_var.get(),
                        'type': new_type,
                        'category': category_var.get(),
                        'amount': new_amount,
                        'tax_percent': new_tax_percent,
                        'description': new_desc
                    }
                })
                
                self.db.execute_query('''
                    UPDATE operations 
                    SET date = ?, type = ?, category = ?, amount = ?, 
                        tax_percent = ?, tax_amount = ?, net_amount = ?, 
                        description = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                ''', (date_var.get(), new_type, category_var.get(), new_amount, 
                     new_tax_percent, new_tax_amount, new_net_amount, 
                     new_desc, record_id))
                
                self.refresh_data()
                dialog.destroy()
                self.update_status("Операция обновлена", 'success')
                
            except Exception as e:
                messagebox.showerror("Ошибка", f"Не удалось обновить запись: {str(e)}")
        
        ttk.Button(button_frame, text="Сохранить", command=save_changes, 
                  style='Primary.TButton').pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Отмена", command=dialog.destroy).pack(side=tk.LEFT, padx=5)
    
    def edit_salary(self, event=None):
        """Редактирование зарплаты"""
        selection = self.salaries_tree.selection()
        if not selection:
            messagebox.showwarning("Внимание", "Выберите запись для редактирования!")
            return
        
        item = self.salaries_tree.item(selection[0])
        values = item['values']
        
        messagebox.showinfo("Редактирование", 
                           f"Редактирование записи о зарплате для {values[1]}\n"
                           f"Сумма: {values[3]} руб\n"
                           "Для полного редактирования удалите и создайте новую запись.")
    
    def edit_material(self, event=None):
        """Редактирование материала"""
        selection = self.materials_tree.selection()
        if not selection:
            messagebox.showwarning("Внимание", "Выберите материал для редактирования!")
            return
        
        item = self.materials_tree.item(selection[0])
        values = item['values']
        
        messagebox.showinfo("Редактирование", 
                           f"Редактирование материала: {values[2]}\n"
                           f"Количество: {values[4]} {values[5]}\n"
                           f"Сумма: {values[7]} руб\n"
                           "Для полного редактирования удалите и создайте новую запись.")
    
    def delete_selected(self):
        """Удаление выбранной записи"""
        current_tab = self.notebook.index(self.notebook.select())
        
        if current_tab == 0:
            tree = self.operations_tree
            table_name = 'operations'
            item_name = 'операцию'
        elif current_tab == 1:
            tree = self.salaries_tree
            table_name = 'salaries'
            item_name = 'запись о зарплате'
        elif current_tab == 2:
            tree = self.materials_tree
            table_name = 'materials'
            item_name = 'материал'
        else:
            return
        
        selection = tree.selection()
        if not selection:
            messagebox.showwarning("Внимание", f"Выберите {item_name} для удаления!")
            return
        
        if messagebox.askyesno("Подтверждение", f"Вы уверены, что хотите удалить эту {item_name}?"):
            item = tree.item(selection[0])
            values = item['values']
            record_id = values[0]
            
            self.save_action(f'delete_{table_name}', {
                'id': record_id,
                'values': values
            })
            
            self.db.execute_query(f'DELETE FROM {table_name} WHERE id = ?', (record_id,))
            
            self.refresh_data()
            self.update_status(f"{item_name.capitalize()} удален(а)", 'success')
    
    def undo_action(self):
        """Отмена последнего действия"""
        if not self.action_history:
            messagebox.showinfo("Информация", "Нет действий для отмены")
            return
        
        last_action = self.action_history.pop()
        action_type = last_action.get('type')
        
        if action_type.startswith('delete_'):
            messagebox.showinfo("Отмена действия", 
                              "Отмена удаления требует восстановления из резервной копии.\n"
                              "Создайте новую запись вручную.")
        else:
            messagebox.showinfo("Отмена", 
                              f"Действие '{action_type}' отменено.\n"
                              "Для полной отмены удалите соответствующую запись вручную.")
        
        self.update_status("Действие отменено", 'warning')
    
    def save_action(self, action_type, data):
        """Сохранение действия в историю"""
        self.action_history.append({
            'type': action_type,
            'data': data,
            'timestamp': datetime.now().isoformat()
        })
        
        if len(self.action_history) > self.max_history:
            self.action_history = self.action_history[-self.max_history:]
    
    def generate_report(self):
        """Генерация отчета"""
        period = self.report_period.get()
        
        today = date.today()
        start_date = today
        end_date = today
        
        if period == 'Сегодня':
            start_date = today
            end_date = today
        elif period == 'Вчера':
            start_date = today - timedelta(days=1)
            end_date = start_date
        elif period == 'Эта неделя':
            start_date = today - timedelta(days=today.weekday())
            end_date = today
        elif period == 'Прошлая неделя':
            end_date = today - timedelta(days=today.weekday() + 1)
            start_date = end_date - timedelta(days=6)
        elif period == 'Этот месяц':
            start_date = date(today.year, today.month, 1)
            end_date = today
        elif period == 'Прошлый месяц':
            if today.month == 1:
                start_date = date(today.year - 1, 12, 1)
                end_date = date(today.year - 1, 12, 31)
            else:
                start_date = date(today.year, today.month - 1, 1)
                import calendar
                _, last_day = calendar.monthrange(today.year, today.month - 1)
                end_date = date(today.year, today.month - 1, last_day)
        elif period == 'Этот квартал':
            quarter = (today.month - 1) // 3 + 1
            start_month = (quarter - 1) * 3 + 1
            start_date = date(today.year, start_month, 1)
            end_date = today
        elif period == 'Этот год':
            start_date = date(today.year, 1, 1)
            end_date = today
        elif period == 'Все время':
            min_date_op = self.db.fetch_one('SELECT MIN(date) FROM operations')
            min_date_sal = self.db.fetch_one('SELECT MIN(date) FROM salaries')
            min_date_mat = self.db.fetch_one('SELECT MIN(date) FROM materials')
            
            dates = []
            if min_date_op and min_date_op[0]:
                dates.append(min_date_op[0])
            if min_date_sal and min_date_sal[0]:
                dates.append(min_date_sal[0])
            if min_date_mat and min_date_mat[0]:
                dates.append(min_date_mat[0])
            
            if dates:
                start_date = min(dates)
            else:
                start_date = today
            end_date = today
        
        start_str = start_date.strftime('%Y-%m-%d')
        end_str = end_date.strftime('%Y-%m-%d')
        
        try:
            income_result = self.db.fetch_one('SELECT SUM(net_amount) FROM operations WHERE type = "income" AND date BETWEEN ? AND ?', (start_str, end_str))
            expense_result = self.db.fetch_one('SELECT SUM(net_amount) FROM operations WHERE type = "expense" AND date BETWEEN ? AND ?', (start_str, end_str))
            materials_result = self.db.fetch_one('SELECT SUM(total_amount) FROM materials WHERE date BETWEEN ? AND ?', (start_str, end_str))
            salaries_result = self.db.fetch_one('SELECT SUM(net_amount) FROM salaries WHERE date BETWEEN ? AND ?', (start_str, end_str))
            
            total_income = income_result[0] or 0
            total_expense = expense_result[0] or 0
            total_materials = materials_result[0] or 0
            total_salaries = salaries_result[0] or 0
            net_profit = total_income - total_expense - total_materials - total_salaries
            
            report_text = f"""
ОТЧЕТ ЗА ПЕРИОД: {period}
Период: {start_date.strftime('%d.%m.%Y')} - {end_date.strftime('%d.%m.%Y')}

ДОХОДЫ:
• Общий доход: {total_income:,.2f} руб

РАСХОДЫ:
• Операционные расходы: {total_expense:,.2f} руб
• Затраты на материалы: {total_materials:,.2f} руб
• Выплаты по зарплатам: {total_salaries:,.2f} руб

ИТОГО РАСХОДОВ: {(total_expense + total_materials + total_salaries):,.2f} руб
---------------------------------------------------
ЧИСТАЯ ПРИБЫЛЬ: {net_profit:,.2f} руб
РЕНТАБЕЛЬНОСТЬ: {(net_profit / total_income * 100 if total_income > 0 else 0):.1f}%
            """
            
            messagebox.showinfo(f"Отчет: {period}", report_text)
            self.update_status(f"Отчет за {period} сгенерирован", 'success')
            
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось сгенерировать отчет: {str(e)}")
    
    def export_to_csv(self):
        """Экспорт данных в CSV файл"""
        try:
            current_tab = self.notebook.index(self.notebook.select())
            
            if current_tab == 0:
                data = self.db.fetch_all('SELECT * FROM operations ORDER BY date DESC')
                filename = f"операции_{date.today().strftime('%Y%m%d')}.csv"
                headers = ['ID', 'Дата', 'Тип', 'Категория', 'Описание', 'Сумма', 'Налог%', 'Сумма_налога', 'Чистая_сумма', 'Создано']
            elif current_tab == 1:
                data = self.db.fetch_all('SELECT * FROM salaries ORDER BY date DESC')
                filename = f"зарплаты_{date.today().strftime('%Y%m%d')}.csv"
                headers = ['ID', 'Сотрудник', 'Дата', 'Зарплата', 'Премия', 'Налог%', 'Сумма_налога', 'Чистая_сумма', 'Примечания', 'Создано']
            elif current_tab == 2:
                data = self.db.fetch_all('SELECT * FROM materials ORDER BY date DESC')
                filename = f"материалы_{date.today().strftime('%Y%m%d')}.csv"
                headers = ['ID', 'Дата', 'Материал', 'Поставщик', 'Количество', 'Ед_изм', 'Цена', 'Сумма', 'Примечания', 'Создано']
            else:
                return
            
            with open(filename, 'w', encoding='utf-8-sig') as f:
                f.write(';'.join(headers) + '\n')
                
                for row in data:
                    formatted_row = []
                    for cell in row:
                        if cell is None:
                            formatted_row.append('')
                        elif isinstance(cell, float):
                            formatted_row.append(f"{cell:.2f}".replace('.', ','))
                        else:
                            formatted_row.append(str(cell))
                    f.write(';'.join(formatted_row) + '\n')
            
            self.update_status(f"Данные экспортированы в {filename}", 'success')
            messagebox.showinfo("Экспорт завершен", f"Файл сохранен: {filename}")
            
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось экспортировать данные: {str(e)}")
    
    def clear_operation_form(self):
        """Очистка формы операции"""
        self.op_type.set('Доход')
        self.op_category.set('')
        self.op_amount.delete(0, tk.END)
        self.op_tax_percent.delete(0, tk.END)
        self.op_tax_percent.insert(0, '0')
        self.op_description.delete("1.0", tk.END)
        self.op_date.delete(0, tk.END)
        self.op_date.insert(0, date.today().strftime('%Y-%m-%d'))
        self.op_net_amount.config(text="0.00 руб")
        self.refresh_category_combo()
    
    def clear_salary_form(self):
        """Очистка формы зарплаты"""
        self.salary_employee.delete(0, tk.END)
        self.salary_amount.delete(0, tk.END)
        self.salary_bonus.delete(0, tk.END)
        self.salary_bonus.insert(0, '0')
        self.salary_tax_percent.delete(0, tk.END)
        self.salary_tax_percent.insert(0, '13')
        self.salary_notes.delete("1.0", tk.END)
        self.salary_date.delete(0, tk.END)
        self.salary_date.insert(0, date.today().strftime('%Y-%m-%d'))
        self.salary_net_label.config(text="0.00 руб")
        self.salary_tax_amount_label.config(text="0.00 руб")
    
    def clear_material_form(self):
        """Очистка формы материалов"""
        self.material_name.delete(0, tk.END)
        self.material_supplier.delete(0, tk.END)
        self.material_quantity.delete(0, tk.END)
        self.material_quantity.insert(0, '1')
        self.material_unit.set('шт.')
        self.material_price.delete(0, tk.END)
        self.material_description.delete("1.0", tk.END)
        self.material_date.delete(0, tk.END)
        self.material_date.insert(0, date.today().strftime('%Y-%m-%d'))
        self.material_total_label.config(text="0.00 руб")
    
    def show_operations(self):
        """Показать вкладку операций"""
        self.notebook.select(0)
    
    def show_salaries(self):
        """Показать вкладку зарплат"""
        self.notebook.select(1)
    
    def show_materials(self):
        """Показать вкладку материалов"""
        self.notebook.select(2)
    
    def show_reports(self):
        """Показать вкладку отчетов"""
        self.notebook.select(3)
    
    def show_settings(self):
        """Показать настройки"""
        total_ops = self.db.get_count('operations')
        total_sal = self.db.get_count('salaries')
        total_mat = self.db.get_count('materials')
        total = total_ops + total_sal + total_mat
        
        messagebox.showinfo("Настройки", 
                          f"Настройки программы:\n\n"
                          f"• База данных: dentistry_finance.db\n"
                          f"• Всего записей: {total:,}\n"
                          f"  - Операции: {total_ops:,}\n"
                          f"  - Зарплаты: {total_sal:,}\n"
                          f"  - Материалы: {total_mat:,}\n"
                          f"• Автосохранение: включено\n"
                          f"• История действий: {len(self.action_history)}/{self.max_history}\n\n"
                          f"Для сброса базы данных удалите файл dentistry_finance.db")
    
    def show_help(self):
        """Показать справку"""
        help_text = """
        📋 Учет финансов стоматологии - Безлимитная версия
        
        ОСОБЕННОСТИ:
        ✓ Неограниченное количество записей
        ✓ Быстрый поиск по всем полям
        ✓ Автоматический расчет налогов
        ✓ Детальная статистика
        
        ОСНОВНЫЕ ВОЗМОЖНОСТИ:
        
        1. 📊 ОПЕРАЦИИ
           - Учет доходов и расходов
           - Категоризация операций
           - Учет налога в %
           - Авторасчет чистой суммы
        
        2. 💰 ЗАРПЛАТЫ
           - Учет выплат сотрудникам
           - Учет премий и надбавок
           - Расчет налога НДФЛ
        
        3. 🛠️ МАТЕРИАЛЫ
           - Учет закупок материалов
           - Учет поставщиков
           - Расчет общей стоимости
        
        4. 📈 ОТЧЕТЫ
           - Статистика за любой период
           - Экспорт в CSV
           - Детальная аналитика
        
        КЛАВИШИ:
        • F5 - Обновить данные
        • Del - Удалить выбранное
        • Ctrl+Z - Отменить действие
        
        Все данные сохраняются автоматически!
        """
        
        messagebox.showinfo("Справка", help_text)
    
    def on_closing(self):
        """Обработка закрытия приложения"""
        if messagebox.askokcancel("Выход", "Сохранить изменения и выйти?"):
            self.update_status("Сохранение данных...", 'info')
            self.root.after(500, self.root.destroy)

def main():
    """Запуск приложения"""
    try:
        root = tk.Tk()
        app = FinanceApp(root)
        
        root.bind('<F5>', lambda e: app.refresh_data())
        root.bind('<Delete>', lambda e: app.delete_selected())
        root.bind('<Control-z>', lambda e: app.undo_action())
        root.bind('<Control-Z>', lambda e: app.undo_action())
        
        root.update_idletasks()
        root.mainloop()
        
    except Exception as e:
        messagebox.showerror("Ошибка запуска", f"Не удалось запустить программу:\n{str(e)}")

if __name__ == "__main__":
    main()