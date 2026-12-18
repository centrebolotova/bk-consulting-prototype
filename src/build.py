# Собирает цельные страницы: стили и скрипты вшиваются в каждый HTML,
# чтобы страница не зависела от отдельных css/js. Фото и видео лежат в img/ рядом.
import pathlib
import re

src = pathlib.Path(__file__).parent
out = src.parent
css = (src / 'style.css').read_text(encoding='utf-8') + (src / 'variants.css').read_text(encoding='utf-8')
js = (src / 'app.js').read_text(encoding='utf-8') + (src / 'variants.js').read_text(encoding='utf-8')

import json as _json
# фото с Тильды → локальные копии из библиотеки (поле note в photos.json — исходный адрес)
CDN_MAP = {i['note']: i['file'] for i in _json.loads((out / 'library' / 'photos.json').read_text(encoding='utf-8')) if i.get('note', '').startswith('http')}

# первый экран выбран сразу при загрузке (без чёрной вспышки до запуска скриптов)
EARLY_HERO = "<script>try{var h=localStorage.getItem('bk-hero')||'video:wellness';document.body.dataset.hero=h.split(':')[0];document.body.dataset.heroFull=h}catch(e){document.body.dataset.hero='video'}</script>"

# ссылки из карточек кейсов на страницы проектов (порядок важен: частные раньше общих)
CASE_KEYS = [('Горно-Алтайск', 'gorno-altaysk'), ('200 га', 'velnes-200-ga'), ('Оздоровительный', 'velnes-200-ga'), ('велнес', 'velnes-200-ga'),
             ('Парк слонов', 'park-slonov'), ('посёлок', 'velnes-200-ga'), ('Галере', 'galereya'), ('Кенсингтон', 'kensington'),
             ('Алеон', 'aleon'), ('Гостик', 'gostika'), ('Лофт', 'loft'), ('СЛАВА', 'slava'), ('Лосин', 'losiny-ostrov'),
             ('Усть-Сем', 'altai'), ('Алтай', 'altai')]


def link_cases(s, name):
    if name.startswith('proekt-'):
        return s
    def art(m):
        blk = m.group(0)
        if 'case-link' in blk:
            return blk
        text = re.sub(r'<[^>]+>', ' ', blk)
        slug = next((v for k, v in CASE_KEYS if k in text), None)
        if not slug:
            return blk
        return blk[:blk.rindex('</article>')] + f'<a class="case-link" href="proekt-{slug}.html">Подробнее о проекте →</a></article>'
    return re.sub(r'<article class="(?:case|vid)[^"]*"[^>]*>.*?</article>', art, s, flags=re.S)


# логотип: светлый поверх фото, тёмный на светлой шапке; в подвале — полный со слоганом
LOGO_HDR = '<a href="index.html" class="logo" aria-label="BK consulting"><img class="logo-l" src="img/logo-light.png" alt="BK consulting"><img class="logo-d" src="img/logo-dark.png" alt=""></a>'
LOGO_FTR = '<div class="logo"><img src="img/logo-full-light.png" alt="BK consulting — ключ для вашего бизнеса" style="height:64px;width:auto"></div>'
ICONS = '<link rel="icon" type="image/png" href="img/favicon.png"><link rel="apple-touch-icon" href="img/apple-touch-icon.png">'

# фото с сайта (сжатые копии с Тильды) → исходники фотосессий того же кадра, если есть
def _norm(n):
    return re.sub(r'(_\d+)+$', '', n).lower()
ISH = {}
for _p in (out / 'library' / 'ish').glob('*/*.jpg'):
    ISH.setdefault(_norm(_p.stem), 'library/ish/' + _p.parent.name + '/' + _p.name)
ISH_MAP = {}
for _p in (out / 'library' / 'sait').glob('*.jpg'):
    k = _norm(_p.stem)
    if k in ISH and k.startswith(('dsc_', '_mg_', '00', '02', 'img_19')):
        ISH_MAP['library/sait/' + _p.name] = ISH[k]

NOINDEX = '<meta name="robots" content="noindex, nofollow">'

import re

# Единый подвал и ссылки меню для всех страниц (в исходниках местами стоят заглушки «#»)
FOOTER_COLS = '''<div><h4>Глэмпинги и базы</h4><a href="glamping-marketing.html">Исследование и окупаемость</a><a href="proverka-uchastka.html">Проверка участка</a><a href="glamping-conception.html">Концепция и мастер-план</a><a href="glamping-business-plan.html">Бизнес-план</a><a href="granty.html">Гранты и субсидии</a><a href="glamping-pod-kluch.html">Под ключ</a><a href="baza-otdyha.html">База отдыха</a><a href="obekty.html">Все объекты и услуги</a></div>
      <div><h4>Отели</h4><a href="marketing.html">Исследование рынка</a><a href="conception.html">Концепция</a><a href="business-plan.html">Бизнес-план</a><a href="design.html">Дизайн-проект</a><a href="hotel-pod-kluch.html">Под ключ</a><a href="hotel-upravlenie.html">Управление отелем</a><a href="reklama-otelya.html">Реклама и продвижение</a><a href="modulnaya-gostinica.html">Модульная гостиница</a></div>
      <div><h4>Компания</h4><a href="proekty.html">Проекты</a><a href="o-kompanii.html">О компании</a><a href="strategicheskaya-sessiya.html">Стратегическая сессия</a></div>
      <div><h4>Связаться</h4><a href="tel:+74996505134">+7 499 650-51-34</a><a href="mailto:gamora77@list.ru">gamora77@list.ru</a><a href="https://t.me/YG_Hotelier">Telegram</a><a href="https://wa.me/79646449988">WhatsApp</a></div>'''
SVC = {'Проверка участка': 'proverka-uchastka.html', 'Концепция и мастер-план': 'glamping-conception.html',
       'Бизнес-план и финмодель': 'glamping-business-plan.html', 'Гранты и субсидии': 'granty.html',
       'Дизайн и архитектура': 'glamping-design.html', 'Загрузка и управление': 'glamping-zagruzka.html',
       'Концепция отеля': 'conception.html', 'Бизнес-план гостиницы': 'business-plan.html', 'Дизайн-проект': 'design.html',
       'Управление и загрузка': 'hotel-upravlenie.html', 'Управление отелем': 'hotel-upravlenie.html', 'Модульная гостиница': 'modulnaya-gostinica.html'}


def fix_links(s, name):
    s = re.sub(r'(<footer>.*?<div class="grid">\s*<div>.*?</div>)\s*<div><h4>.*?(?=</div>\s*<div class="legal">)',
               lambda m: m.group(1) + '\n      ' + FOOTER_COLS + '\n    ', s, count=1, flags=re.S)
    s = s.replace('href="index.html#cases">Проекты', 'href="proekty.html">Проекты').replace('href="#cases">Проекты', 'href="proekty.html">Проекты')
    s = s.replace('href="index.html#founder">О компании', 'href="o-kompanii.html">О компании').replace('href="#founder">О компании', 'href="o-kompanii.html">О компании')
    s = s.replace('href="index.html#glamping">Глэмпинги', 'href="glamping.html">Глэмпинги').replace('href="index.html#hotel">Отели', 'href="hotel.html">Отели')
    if name == 'index.html':
        # карточки услуг: ссылка по названию; «Открытие под ключ» — своя для каждой вкладки
        def card(m):
            t = m.group(2)
            href = SVC.get(t)
            if t == 'Открытие под ключ':
                href = 'hotel-pod-kluch.html' if m.start() > s.find('data-pane="hotel"') > 0 else 'glamping-pod-kluch.html'
            return m.group(0).replace('href="#"', f'href="{href}"', 1) if href else m.group(0)
        s = re.sub(r'<a class="svc rv" href="#">(<span class="n">\d+</span>)<h4>([^<]+)</h4>', card, s)
        pane_h = s.find('data-pane="hotel"')
        first = s.find('<a class="link" href="#">Подробнее')
        if first != -1:
            s = s[:first] + s[first:].replace('<a class="link" href="#">Подробнее', '<a class="link" href="glamping-marketing.html">Подробнее', 1)
        second = s.find('<a class="link" href="#">Подробнее', pane_h)
        if second != -1:
            s = s[:second] + s[second:].replace('<a class="link" href="#">Подробнее', '<a class="link" href="marketing.html">Подробнее', 1)
        s = s.replace('<a class="link" href="#">Все проекты', '<a class="link" href="proekty.html">Все проекты')
    return s

# пустые alt у фото: подпись по первому заголовку того же раздела, иначе по H1 страницы (поиск по картинкам)
def fill_alts(s):
    def txt(h):
        return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', h)).strip().replace('"', '&quot;')
    h1 = re.search(r'<h1[^>]*>(.*?)</h1>', s, re.S)
    page = txt(h1.group(1)) if h1 else ''
    out_, pos = [], 0
    for m in re.finditer(r'<img\b[^>]*\balt=""[^>]*>', s):
        tag = m.group(0)
        if 'logo-d' in tag:
            continue
        st = s.rfind('<section', 0, m.start())
        en = s.find('</section>', m.end())
        sec = s[st:en] if st != -1 and en != -1 and s.rfind('</section>', 0, m.start()) < st else ''
        if not sec or 'id="quiz"' in sec:
            continue   # меню, подвал, квиз — декоративные картинки, alt пустой
        hm = re.search(r'<h[123][^>]*>(.*?)</h[123]>', sec, re.S)
        alt = txt(hm.group(1)) if hm and not s.startswith('<section class="cta"', st) else page
        if not alt:
            continue
        out_.append(s[pos:m.start()] + tag.replace('alt=""', f'alt="{alt}"', 1))
        pos = m.end()
    out_.append(s[pos:])
    return ''.join(out_)

for f in sorted(p for p in src.glob('*.html') if not p.name.startswith('_')):
    s = f.read_text(encoding='utf-8')
    s = s.replace('<meta charset="utf-8">', '<meta charset="utf-8">\n' + NOINDEX, 1)  # прототип не должен попадать в поиск
    s = s.replace('<link rel="stylesheet" href="style.css">', '<style>\n' + css + '\n</style>')
    s = s.replace('<script src="app.js"></script>', '<script>\n' + js + '\n</script>')
    s = s.replace('<!--GEO-->', (src / '_geo.html').read_text(encoding='utf-8'))
    s = re.sub(r'<nav class="menu">.*?</nav>', lambda m: (src / '_nav.html').read_text(encoding='utf-8'), s, count=1, flags=re.S)
    for u, loc in CDN_MAP.items():
        s = s.replace(u, loc)
    if 'hero-media' in s:
        s = s.replace('<body>', '<body>' + EARLY_HERO, 1)
    s = link_cases(s, f.name)
    s = re.sub(r'<a href="[^"]*" class="logo">.*?</a>', LOGO_HDR, s, count=1, flags=re.S)
    s = s.replace('<div class="logo">BK consulting</div>', LOGO_FTR)
    s = s.replace('</head>', ICONS + '</head>', 1)
    for a, z in ISH_MAP.items():
        s = s.replace(a, z)
    s = fix_links(s, f.name)
    s = fill_alts(s)
    (out / f.name).write_text(s, encoding='utf-8')
    print('собрано', f.name, len(s))
