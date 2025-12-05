from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import sqlite3
import os
import hashlib
import secrets
import json
from datetime import datetime, timedelta

app = Flask(__name__, static_folder='static')
CORS(app, supports_credentials=True)

app.config['SECRET_KEY'] = 'chemedu-secret-key-2024'
app.config['DATABASE'] = 'database.db'

# ==================== БАЗА ДАННЫХ ====================

def get_db():
    """Подключение к базе данных"""
    conn = sqlite3.connect(app.config['DATABASE'])
    conn.row_factory = sqlite3.Row
    return conn

def init_database():
    """Инициализация базы данных при первом запуске"""
    if not os.path.exists(app.config['DATABASE']):
        print("📦 Создаем новую базу данных...")
    
    conn = get_db()
    cursor = conn.cursor()
    
    # Таблица пользователей
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            avatar_color TEXT DEFAULT '#4a6bff',
            level INTEGER DEFAULT 1,
            experience INTEGER DEFAULT 0,
            total_tests INTEGER DEFAULT 0,
            correct_answers INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Таблица химических элементов
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS elements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            atomic_number INTEGER UNIQUE NOT NULL,
            symbol TEXT NOT NULL,
            name TEXT NOT NULL,
            category TEXT,
            description TEXT,
            atomic_mass REAL,
            discovered_by TEXT,
            year_discovered INTEGER,
            fun_fact TEXT
        )
    ''')
    
    # Таблица изученных элементов
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS studied_elements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            element_id INTEGER NOT NULL,
            studied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (element_id) REFERENCES elements(id),
            UNIQUE(user_id, element_id)
        )
    ''')
    
    # Таблица тестовых вопросов
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS quiz_questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question TEXT NOT NULL,
            option_a TEXT NOT NULL,
            option_b TEXT NOT NULL,
            option_c TEXT NOT NULL,
            option_d TEXT NOT NULL,
            correct_answer TEXT NOT NULL,
            category TEXT DEFAULT 'easy',
            difficulty INTEGER DEFAULT 1,
            explanation TEXT
        )
    ''')
    
    # Таблица результатов тестов
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS quiz_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            score INTEGER NOT NULL,
            total_questions INTEGER NOT NULL,
            percentage REAL NOT NULL,
            time_spent INTEGER,
            quiz_type TEXT DEFAULT 'general',
            details TEXT,  -- JSON с вопросами и ответами
            completed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    ''')
    
    # Таблица статистики по дням
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS daily_stats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            date DATE NOT NULL,
            tests_taken INTEGER DEFAULT 0,
            elements_studied INTEGER DEFAULT 0,
            total_score INTEGER DEFAULT 0,
            UNIQUE(user_id, date),
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    ''')
    
    # Добавляем начальные данные
    add_initial_data(cursor)
    
    conn.commit()
    conn.close()
    print("✅ База данных готова!")

def add_initial_data(cursor):
    """Добавление начальных данных"""
    
    # Элементы (если их нет)
    cursor.execute("SELECT COUNT(*) FROM elements")
    if cursor.fetchone()[0] == 0:
        elements = [
            (1, 'H', 'Сутек', 'Бейметал', 'Сутек - ең жеңіл элемент. Барлық элементтердің анасы.', 1.008, 'Генри Кавендиш', 1766, 'Әлемдегі атомдардың 90% сутек атомдарынан тұрады.'),
            (2, 'He', 'Гелий', 'Инертті газ', 'Гелий - ауадан жеңіл, отшашанбайтын газ.', 4.0026, 'Пьер Жансен', 1868, 'Гелий Күннен табылған бірінші элемент.'),
            (3, 'Li', 'Литий', 'Сілтілік метал', 'Литий - ең жеңіл металл. Сумен қауіпті реакцияға түседі.', 6.94, 'Йохан Арфведсон', 1817, 'Литий-ионды батареяларда қолданылады.'),
            (6, 'C', 'Көміртек', 'Бейметал', 'Көміртек - тіршіліктің негізі. Алмаз және графит түрінде кездеседі.', 12.011, 'Ежелгі заманнан белгілі', 0, 'Барлық органикалық қосылыстардың негізі.'),
            (7, 'N', 'Азот', 'Бейметал', 'Азот - атмосфераның 78% құрайды. Өсімдіктер үшін маңызды.', 14.007, 'Даниел Резерфорд', 1772, 'Тіршілік үшін қажет 20 аминқышқылының құрамында бар.'),
            (8, 'O', 'Оттек', 'Бейметал', 'Оттек - тыныс алу үшін қажет. Су құрамында бар.', 15.999, 'Карл Шееле, Джозеф Пристли', 1774, 'Жер қыртысының жартысын құрайды.'),
            (11, 'Na', 'Натрий', 'Сілтілік метал', 'Натрий - теңіз суында көп болады. Өте белсенді металл.', 22.990, 'Хамфри Дэви', 1807, 'Адам денесінде 100 грамм натрий болады.'),
            (12, 'Mg', 'Магний', 'Сілтілік-жер метал', 'Магний - жасыл өсімдіктерде хлорофиллдің құрамдас бөлігі.', 24.305, 'Жозеф Блэк', 1755, 'Шамдар жағу үшін пайдаланылады.'),
            (26, 'Fe', 'Темір', 'Көшпелі метал', 'Темір - Жер ядросының негізгі құрамы. Қанда гемоглобин құрамында бар.', 55.845, 'Ежелгі заманнан белгілі', 0, 'Әлемде ең көп қолданылатын металл.'),
            (79, 'Au', 'Алтын', 'Асыл метал', 'Алтын - коррозияға төзімді, икемді асыл металл.', 196.97, 'Ежелгі заманнан белгілі', 0, 'Бір тонна алтын кенінен 5 грамм алтын алынады.')
        ]
        cursor.executemany('''
            INSERT INTO elements 
            (atomic_number, symbol, name, category, description, atomic_mass, discovered_by, year_discovered, fun_fact)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', elements)
    
    # Вопросы для тестов (если их нет)
    cursor.execute("SELECT COUNT(*) FROM quiz_questions")
    if cursor.fetchone()[0] == 0:
        questions = [
            ('Судың химиялық формуласы қандай?', 'H₂O', 'CO₂', 'NaCl', 'O₂', 'H₂O', 'easy', 1, 'Су молекуласы екі сутек атомы мен бір оттек атомынан тұрады.'),
            ('Ауаның негізгі құрамы қандай газ?', 'Азот', 'Оттек', 'Көмірқышқыл газы', 'Сутек', 'Азот', 'easy', 1, 'Атмосфераның шамамен 78% азоттан тұрады.'),
            ('Көміртек қышқыл газының формуласы қандай?', 'CO₂', 'CO', 'CH₄', 'H₂O', 'CO₂', 'easy', 1, 'CO₂ - өсімдіктер фотосинтез үшін пайдаланатын газ.'),
            ('Қай элемент диаметрі бойынша ең жеңіл?', 'Сутек', 'Гелий', 'Литий', 'Көміртек', 'Сутек', 'easy', 1, 'Сутек атомы 1 протоннан және 1 электроннан тұрады.'),
            ('Тұз қышқылының химиялық формуласы қандай?', 'HCl', 'H₂SO₄', 'HNO₃', 'H₂CO₃', 'HCl', 'medium', 2, 'HCl - күшті қышқыл, ас қорытуда қатысады.'),
            ('Судың қайнау температурасы қандай?', '100°C', '0°C', '50°C', '200°C', '100°C', 'medium', 2, 'Теңіз деңгейінде су 100°C-та қайнайды.'),
            ('Периодтық жүйені құрған ғалым кім?', 'Д.И. Менделеев', 'А. Эйнштейн', 'И. Ньютон', 'Н. Коперник', 'Д.И. Менделеев', 'medium', 2, 'Менделеев периодтық кестені 1869 жылы жасады.'),
            ('Қандай элементтің символы "Au"?', 'Алтын', 'Күміс', 'Мыс', 'Темір', 'Алтын', 'easy', 1, 'Алтынның латынша аты "Aurum" сөзінен шыққан.'),
            ('Қандай элемент "Сі" деп белгіленеді?', 'Кремний', 'Көміртек', 'Хлор', 'Кальций', 'Кремний', 'hard', 3, 'Кремний компьютер чиптерінің негізгі құрамы.'),
            ('Метанның формуласы қандай?', 'CH₄', 'C₂H₆', 'C₃H₈', 'C₄H₁₀', 'CH₄', 'medium', 2, 'Метан - табиғи газдың негізгі компоненті.')
        ]
        cursor.executemany('''
            INSERT INTO quiz_questions 
            (question, option_a, option_b, option_c, option_d, correct_answer, category, difficulty, explanation)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', questions)
    
    # Тестовый пользователь
    cursor.execute("SELECT COUNT(*) FROM users WHERE email = 'student@chemedu.kz'")
    if cursor.fetchone()[0] == 0:
        hashed_password = hashlib.sha256('student123'.encode()).hexdigest()
        cursor.execute('''
            INSERT INTO users (name, email, password, level, experience)
            VALUES ('Студент', 'student@chemedu.kz', ?, 1, 100)
        ''', (hashed_password,))
        print("👤 Создан тестовый пользователь: student@chemedu.kz / student123")

# ==================== ХЕЛПЕРЫ ====================

def hash_password(password):
    """Хеширование пароля"""
    return hashlib.sha256(password.encode()).hexdigest()

def calculate_level(experience):
    """Расчет уровня на основе опыта"""
    return min(50, (experience // 100) + 1)  # Каждые 100 XP = 1 уровень

# ==================== API ENDPOINTS ====================

@app.route('/')
def index():
    return send_from_directory('static', 'index.html')

@app.route('/api/health', methods=['GET'])
def health():
    return jsonify({'status': 'OK', 'message': 'Сервер жұмыс істеп тұр'})

# ============== РЕГИСТРАЦИЯ И ВХОД ==============

@app.route('/api/register', methods=['POST'])
def register():
    """Регистрация нового пользователя"""
    try:
        data = request.json
        name = data.get('name', '').strip()
        email = data.get('email', '').strip().lower()
        password = data.get('password', '').strip()
        
        if not all([name, email, password]):
            return jsonify({'success': False, 'message': 'Барлық өрістерді толтырыңыз'}), 400
        
        if len(password) < 6:
            return jsonify({'success': False, 'message': 'Құпия сөз кемінде 6 таңба болуы керек'}), 400
        
        hashed_password = hash_password(password)
        
        conn = get_db()
        cursor = conn.cursor()
        
        # Проверяем email
        cursor.execute('SELECT id FROM users WHERE email = ?', (email,))
        if cursor.fetchone():
            conn.close()
            return jsonify({'success': False, 'message': 'Бұл пошта бұрыннан тіркелген'}), 400
        
        # Цвет аватара
        colors = ['#4a6bff', '#00c9ff', '#ff6b8b', '#10b981', '#f59e0b', '#8b5cf6']
        avatar_color = secrets.choice(colors)
        
        # Создаем пользователя
        cursor.execute('''
            INSERT INTO users (name, email, password, avatar_color)
            VALUES (?, ?, ?, ?)
        ''', (name, email, hashed_password, avatar_color))
        
        user_id = cursor.lastrowid
        
        # Получаем данные пользователя
        cursor.execute('''
            SELECT id, name, email, avatar_color, level, experience, total_tests, correct_answers, created_at
            FROM users WHERE id = ?
        ''', (user_id,))
        user = dict(cursor.fetchone())
        
        conn.commit()
        conn.close()
        
        return jsonify({
            'success': True,
            'message': 'Сәтті тіркелдіңіз!',
            'user': user
        })
        
    except Exception as e:
        print(f"Register error: {e}")
        return jsonify({'success': False, 'message': 'Сервер қатесі'}), 500

@app.route('/api/login', methods=['POST'])
def login():
    """Вход пользователя"""
    try:
        data = request.json
        email = data.get('email', '').strip().lower()
        password = data.get('password', '').strip()
        
        hashed_password = hash_password(password)
        
        conn = get_db()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, name, email, password, avatar_color, level, experience, total_tests, correct_answers, created_at
            FROM users WHERE email = ?
        ''', (email,))
        
        user = cursor.fetchone()
        conn.close()
        
        if not user:
            return jsonify({'success': False, 'message': 'Пайдаланушы табылмады'}), 404
        
        if user['password'] != hashed_password:
            return jsonify({'success': False, 'message': 'Құпия сөз дұрыс емес'}), 401
        
        user_dict = dict(user)
        del user_dict['password']
        
        return jsonify({
            'success': True,
            'message': 'Кіруді сәтті өтті!',
            'user': user_dict
        })
        
    except Exception as e:
        print(f"Login error: {e}")
        return jsonify({'success': False, 'message': 'Сервер қатесі'}), 500

@app.route('/api/user/profile', methods=['GET'])
def get_profile():
    """Получение профиля пользователя"""
    try:
        email = request.args.get('email')
        
        if not email:
            return jsonify({'success': False, 'message': 'Email табылмады'}), 400
        
        conn = get_db()
        cursor = conn.cursor()
        
        # Данные пользователя
        cursor.execute('''
            SELECT id, name, email, avatar_color, level, experience, total_tests, correct_answers, created_at
            FROM users WHERE email = ?
        ''', (email,))
        
        user = cursor.fetchone()
        if not user:
            conn.close()
            return jsonify({'success': False, 'message': 'Пайдаланушы табылмады'}), 404
        
        user_dict = dict(user)
        
        # Изученные элементы
        cursor.execute('''
            SELECT COUNT(*) as count FROM studied_elements 
            WHERE user_id = ?
        ''', (user_dict['id'],))
        elements_studied = cursor.fetchone()['count']
        
        # Результаты тестов
        cursor.execute('''
            SELECT * FROM quiz_results 
            WHERE user_id = ? 
            ORDER BY completed_at DESC 
            LIMIT 10
        ''', (user_dict['id'],))
        test_results = [dict(row) for row in cursor.fetchall()]
        
        # Статистика за последние 7 дней
        week_ago = (datetime.now() - timedelta(days=7)).strftime('%Y-%m-%d')
        cursor.execute('''
            SELECT date, tests_taken, elements_studied, total_score
            FROM daily_stats 
            WHERE user_id = ? AND date >= ?
            ORDER BY date
        ''', (user_dict['id'], week_ago))
        weekly_stats = [dict(row) for row in cursor.fetchall()]
        
        conn.close()
        
        return jsonify({
            'success': True,
            'profile': user_dict,
            'stats': {
                'elements_studied': elements_studied,
                'weekly_stats': weekly_stats,
                'accuracy': round(user_dict['correct_answers'] / (user_dict['total_tests'] * 10) * 100, 1)
                if user_dict['total_tests'] > 0 else 0
    },
    'test_history': test_results
})

        
    except Exception as e:
        print(f"Profile error: {e}")
        return jsonify({'success': False, 'message': 'Сервер қатесі'}), 500

# ============== ЭЛЕМЕНТЫ ==============

@app.route('/api/elements', methods=['GET'])
def get_elements():
    """Получение списка элементов"""
    try:
        conn = get_db()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, atomic_number, symbol, name, category, description, fun_fact
            FROM elements 
            ORDER BY atomic_number
        ''')
        
        elements = [dict(row) for row in cursor.fetchall()]
        conn.close()
        
        return jsonify({
            'success': True,
            'elements': elements,
            'total': len(elements)
        })
        
    except Exception as e:
        print(f"Elements error: {e}")
        return jsonify({'success': False, 'message': 'Сервер қатесі'}), 500

@app.route('/api/elements/study', methods=['POST'])
def study_element():
    """Отметка элемента как изученного"""
    try:
        data = request.json
        user_email = data.get('email')
        element_id = data.get('element_id')
        
        if not user_email or not element_id:
            return jsonify({'success': False, 'message': 'Деректер жетіксіз'}), 400
        
        conn = get_db()
        cursor = conn.cursor()
        
        # Получаем ID пользователя
        cursor.execute('SELECT id FROM users WHERE email = ?', (user_email,))
        user = cursor.fetchone()
        if not user:
            conn.close()
            return jsonify({'success': False, 'message': 'Пайдаланушы табылмады'}), 404
        
        user_id = user['id']
        
        # Проверяем, не изучен ли уже элемент
        cursor.execute('''
            SELECT id FROM studied_elements 
            WHERE user_id = ? AND element_id = ?
        ''', (user_id, element_id))
        
        if cursor.fetchone():
            conn.close()
            return jsonify({'success': True, 'message': 'Элемент бұрыннан зерттелген'})
        
        # Добавляем в изученные
        cursor.execute('''
            INSERT INTO studied_elements (user_id, element_id)
            VALUES (?, ?)
        ''', (user_id, element_id))
        
        # Обновляем опыт
        cursor.execute('UPDATE users SET experience = experience + 10 WHERE id = ?', (user_id,))
        cursor.execute('SELECT experience FROM users WHERE id = ?', (user_id,))
        new_exp = cursor.fetchone()['experience']
        
        # Проверяем повышение уровня
        new_level = calculate_level(new_exp)
        cursor.execute('UPDATE users SET level = ? WHERE id = ?', (new_level, user_id))
        
        # Обновляем ежедневную статистику
        today = datetime.now().strftime('%Y-%m-%d')
        cursor.execute('''
            INSERT OR REPLACE INTO daily_stats (user_id, date, elements_studied)
            VALUES (?, ?, COALESCE((SELECT elements_studied FROM daily_stats WHERE user_id = ? AND date = ?), 0) + 1)
        ''', (user_id, today, user_id, today))
        
        conn.commit()
        conn.close()
        
        return jsonify({
            'success': True,
            'message': 'Элемент зерттелген ретінде белгіленді! +10 XP',
            'new_experience': new_exp,
            'new_level': new_level
        })
        
    except Exception as e:
        print(f"Study element error: {e}")
        return jsonify({'success': False, 'message': 'Сервер қатесі'}), 500

# ============== ТЕСТЫ ==============

@app.route('/api/quiz/questions', methods=['GET'])
def get_questions():
    """Получение вопросов для теста"""
    try:
        category = request.args.get('category', 'easy')
        limit = int(request.args.get('limit', 10))
        
        conn = get_db()
        cursor = conn.cursor()
        
        if category == 'all':
            cursor.execute('''
                SELECT id, question, option_a, option_b, option_c, option_d, correct_answer, explanation
                FROM quiz_questions 
                ORDER BY RANDOM() 
                LIMIT ?
            ''', (limit,))
        else:
            cursor.execute('''
                SELECT id, question, option_a, option_b, option_c, option_d, correct_answer, explanation
                FROM quiz_questions 
                WHERE category = ? 
                ORDER BY RANDOM() 
                LIMIT ?
            ''', (category, limit))
        
        questions = []
        for row in cursor.fetchall():
            q = dict(row)
            q['options'] = [q['option_a'], q['option_b'], q['option_c'], q['option_d']]
            del q['option_a'], q['option_b'], q['option_c'], q['option_d']
            questions.append(q)
        
        conn.close()
        
        return jsonify({
            'success': True,
            'questions': questions
        })
        
    except Exception as e:
        print(f"Quiz questions error: {e}")
        return jsonify({'success': False, 'message': 'Сервер қатесі'}), 500

@app.route('/api/quiz/submit', methods=['POST'])
def submit_quiz():
    """Отправка результатов теста"""
    try:
        data = request.json
        user_email = data.get('email')
        answers = data.get('answers', [])
        time_spent = data.get('time_spent', 0)
        quiz_type = data.get('quiz_type', 'general')
        
        if not user_email or not answers:
            return jsonify({'success': False, 'message': 'Деректер жетіксіз'}), 400
        
        conn = get_db()
        cursor = conn.cursor()
        
        # Получаем ID пользователя
        cursor.execute('SELECT id FROM users WHERE email = ?', (user_email,))
        user = cursor.fetchone()
        if not user:
            conn.close()
            return jsonify({'success': False, 'message': 'Пайдаланушы табылмады'}), 404
        
        user_id = user['id']
        
        # Проверяем ответы
        total_questions = len(answers)
        correct_count = 0
        quiz_details = []
        
        for answer in answers:
            question_id = answer.get('question_id')
            user_answer = answer.get('answer')
            
            if question_id and user_answer:
                cursor.execute('SELECT correct_answer, explanation FROM quiz_questions WHERE id = ?', (question_id,))
                question = cursor.fetchone()
                
                if question:
                    is_correct = user_answer == question['correct_answer']
                    if is_correct:
                        correct_count += 1
                    
                    quiz_details.append({
                        'question_id': question_id,
                        'user_answer': user_answer,
                        'correct_answer': question['correct_answer'],
                        'is_correct': is_correct,
                        'explanation': question['explanation']
                    })
        
        # Рассчитываем результат
        score = correct_count
        total = total_questions
        percentage = round((score / total) * 100, 1) if total > 0 else 0
        
        # Сохраняем результат
        cursor.execute('''
            INSERT INTO quiz_results 
            (user_id, score, total_questions, percentage, time_spent, quiz_type, details)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (user_id, score, total, percentage, time_spent, quiz_type, json.dumps(quiz_details)))
        
        # Обновляем статистику пользователя
        cursor.execute('''
            UPDATE users 
            SET total_tests = total_tests + 1,
                correct_answers = correct_answers + ?,
                experience = experience + ?
            WHERE id = ?
        ''', (score, score * 5, user_id))  # 5 XP за каждый правильный ответ
        
        # Проверяем уровень
        cursor.execute('SELECT experience FROM users WHERE id = ?', (user_id,))
        new_exp = cursor.fetchone()['experience']
        new_level = calculate_level(new_exp)
        cursor.execute('UPDATE users SET level = ? WHERE id = ?', (new_level, user_id))
        
        # Обновляем ежедневную статистику
        today = datetime.now().strftime('%Y-%m-%d')
        cursor.execute('''
            INSERT OR REPLACE INTO daily_stats (user_id, date, tests_taken, total_score)
            VALUES (?, ?, 
                COALESCE((SELECT tests_taken FROM daily_stats WHERE user_id = ? AND date = ?), 0) + 1,
                COALESCE((SELECT total_score FROM daily_stats WHERE user_id = ? AND date = ?), 0) + ?
            )
        ''', (user_id, today, user_id, today, user_id, today, score))
        
        conn.commit()
        conn.close()
        
        return jsonify({
            'success': True,
            'message': 'Тест нәтижелері сақталды!',
            'result': {
                'score': score,
                'total': total,
                'percentage': percentage,
                'experience_earned': score * 5,
                'new_experience': new_exp,
                'new_level': new_level
            }
        })
        
    except Exception as e:
        print(f"Submit quiz error: {e}")
        return jsonify({'success': False, 'message': 'Сервер қатесі'}), 500

@app.route('/api/quiz/results', methods=['GET'])
def get_quiz_results():
    """Получение истории тестов пользователя"""
    try:
        email = request.args.get('email')
        limit = int(request.args.get('limit', 10))
        
        if not email:
            return jsonify({'success': False, 'message': 'Email табылмады'}), 400
        
        conn = get_db()
        cursor = conn.cursor()
        
        # Получаем ID пользователя
        cursor.execute('SELECT id FROM users WHERE email = ?', (email,))
        user = cursor.fetchone()
        if not user:
            conn.close()
            return jsonify({'success': False, 'message': 'Пайдаланушы табылмады'}), 404
        
        user_id = user['id']
        
        cursor.execute('''
            SELECT id, score, total_questions, percentage, time_spent, quiz_type, completed_at
            FROM quiz_results 
            WHERE user_id = ? 
            ORDER BY completed_at DESC 
            LIMIT ?
        ''', (user_id, limit))
        
        results = [dict(row) for row in cursor.fetchall()]
        conn.close()
        
        return jsonify({
            'success': True,
            'results': results
        })
        
    except Exception as e:
        print(f"Quiz results error: {e}")
        return jsonify({'success': False, 'message': 'Сервер қатесі'}), 500

# ============== СТАТИСТИКА ==============

@app.route('/api/global/stats', methods=['GET'])
def get_global_stats():
    """Глобальная статистика для главной страницы"""
    try:
        conn = get_db()
        cursor = conn.cursor()
        
        # Всего пользователей
        cursor.execute('SELECT COUNT(*) as count FROM users')
        total_users = cursor.fetchone()['count']
        
        # Всего элементов
        cursor.execute('SELECT COUNT(*) as count FROM elements')
        total_elements = cursor.fetchone()['count']
        
        # Всего вопросов
        cursor.execute('SELECT COUNT(*) as count FROM quiz_questions')
        total_questions = cursor.fetchone()['count']
        
        # Всего пройденных тестов
        cursor.execute('SELECT SUM(total_tests) as count FROM users')
        total_tests = cursor.fetchone()['count'] or 0
        
        # Топ пользователей по опыту
        cursor.execute('''
            SELECT name, level, experience 
            FROM users 
            ORDER BY experience DESC 
            LIMIT 5
        ''')
        top_users = [dict(row) for row in cursor.fetchall()]
        
        conn.close()
        
        return jsonify({
            'success': True,
            'stats': {
                'total_users': total_users,
                'total_elements': total_elements,
                'total_questions': total_questions,
                'total_tests': total_tests,
                'top_users': top_users
            }
        })
        
    except Exception as e:
        print(f"Global stats error: {e}")
        return jsonify({'success': False, 'message': 'Сервер қатесі'}), 500

# ============== СТАТИЧЕСКИЕ ФАЙЛЫ ==============

@app.route('/static/<path:filename>')
def static_files(filename):
    return send_from_directory('static', filename)

# ==================== ЗАПУСК СЕРВЕРА ====================

if __name__ == '__main__':
    # Инициализируем базу данных
    init_database()
    
    print("=" * 60)
    print("🚀 ChemEdu Сервері іске қосылды!")
    print("🌐 http://localhost:5000")
    print("📚 API эндпоинттар:")
    print("   POST /api/register      - Тіркелу")
    print("   POST /api/login         - Кіру")
    print("   GET  /api/user/profile  - Профиль")
    print("   GET  /api/elements      - Элементтер")
    print("   POST /api/quiz/submit   - Тест нәтижесі")
    print("=" * 60)
    print("👤 Тест аккаунттары:")
    print("   student@chemedu.kz / student123")
    print("=" * 60)
    
    app.run(debug=True, host='0.0.0.0', port=5000)