export type Lang = 'uz' | 'ru' | 'en';

const dict: Record<string, Record<Lang, string>> = {
  dashboard: { uz: 'Bosh sahifa', ru: 'Главная', en: 'Dashboard' },
  courses: { uz: 'Kurslar', ru: 'Курсы', en: 'Courses' },
  mock: { uz: 'Mock imtihon', ru: 'Пробный экзамен', en: 'Mock exam' },
  analytics: { uz: 'Natijalar', ru: 'Результаты', en: 'Results' },
  vocabulary: { uz: 'Lug‘at', ru: 'Словарь', en: 'Vocabulary' },
  live: { uz: 'Jonli darslar', ru: 'Онлайн-уроки', en: 'Live classes' },
  teacher: { uz: 'O‘qituvchi', ru: 'Преподаватель', en: 'Teacher' },
  admin: { uz: 'Admin', ru: 'Админ', en: 'Admin' },
  users: { uz: 'Foydalanuvchilar', ru: 'Пользователи', en: 'Users' },
  logout: { uz: 'Chiqish', ru: 'Выйти', en: 'Log out' },
  login: { uz: 'Kirish', ru: 'Войти', en: 'Sign in' },
  register: { uz: 'Ro‘yxatdan o‘tish', ru: 'Регистрация', en: 'Sign up' },
  noAccount: { uz: 'Akkauntingiz yo‘qmi?', ru: 'Нет аккаунта?', en: 'No account?' },
  haveAccount: { uz: 'Akkauntingiz bormi?', ru: 'Уже есть аккаунт?', en: 'Already have an account?' },
  track: { uz: 'Yo‘nalish', ru: 'Направление', en: 'Track' },
  targetBand: { uz: 'Maqsadli band', ru: 'Целевой балл', en: 'Target band' },
  welcome: { uz: 'Xush kelibsiz', ru: 'Добро пожаловать', en: 'Welcome' },
  progress: { uz: 'Progress', ru: 'Прогресс', en: 'Progress' },
  recommendations: { uz: 'Tavsiyalar', ru: 'Рекомендации', en: 'Recommendations' },
  recentAttempts: { uz: 'So‘nggi urinishlar', ru: 'Последние попытки', en: 'Recent attempts' },
  start: { uz: 'Boshlash', ru: 'Начать', en: 'Start' },
  submit: { uz: 'Topshirish', ru: 'Отправить', en: 'Submit' },
  loading: { uz: 'Yuklanmoqda…', ru: 'Загрузка…', en: 'Loading…' },
  save: { uz: 'Saqlash', ru: 'Сохранить', en: 'Save' },
  create: { uz: 'Yaratish', ru: 'Создать', en: 'Create' },
  back: { uz: 'Orqaga', ru: 'Назад', en: 'Back' },
};

export function t(key: string, lang: Lang): string {
  return dict[key]?.[lang] || key;
}
