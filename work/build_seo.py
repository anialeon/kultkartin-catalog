# -*- coding: utf-8 -*-
"""SEO-сборка КУЛЬТКАРТИН: берёт каталог из Google Таблицы и обновляет
dist/index.html (JSON-LD и статичные карточки каталога), dist/sitemap.xml,
dist/robots.txt и dist/llms.txt. Запускать перед каждой выкладкой:

    python3 work/build_seo.py
"""
import datetime, html, json, os, re, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, 'dist')
SITE = 'https://kultkartin.com'
SHEET_ID = '1ApEOrnflSSqiTu9kDIQwuAk9LsWOL5Syw9VfSZWJh80'
LOGO = 'https://m-files.cdnvideo.ru/lpfile/4/d/a/4da194dee1cc6ff27866dae3de89ba90.png'
OG_IMAGE = 'https://kultkartin.com/assets/img/og-main.jpg'
KZT_PER_RUB = 5.33
SOCIALS = [
    'https://kultkartin.com',
    'https://www.instagram.com/kultkartin/',
    'https://www.threads.com/@kultkartin',
    'https://www.youtube.com/@kultkartin',
    'https://t.me/kultkartin',
    'https://2gis.kz/astana/firm/70000001063937568/tab/info',
]


def key(label):
    return re.sub(r'\s+', ' ', str(label or '').replace('*', '')).strip().lower()


def sheet(name):
    url = f'https://docs.google.com/spreadsheets/d/{SHEET_ID}/gviz/tq?tqx=out:json&headers=1&sheet=' + urllib.parse.quote(name)
    raw = urllib.request.urlopen(url, timeout=30).read().decode('utf-8')
    table = json.loads(re.search(r'setResponse\((.*)\);?\s*$', raw, re.S).group(1))['table']
    keys = [key(c['label']) for c in table['cols']]
    return [{k: (c or {}).get('v') for k, c in zip(keys, row['c']) if k} for row in table.get('rows') or []]


def text(r, *labels):
    for label in labels:
        v = r.get(key(label))
        if v not in (None, ''):
            return str(int(v)) if isinstance(v, float) and v.is_integer() else str(v).strip()
    return ''


def number(r, *labels):
    try:
        return int(float(re.sub(r'[^\d.]', '', text(r, *labels)) or 0))
    except ValueError:
        return 0


def yes(v):
    return str(v).strip().lower() in ('да', 'yes', 'true', '1')


def money(v):
    return f'{v:,}'.replace(',', ' ')


def drive_image(url, width, fmt='rw'):
    m = re.search(r'drive\.google\.com/(?:file/d/|open\?id=|uc\?(?:export=\w+&)?id=|thumbnail\?id=)([\w-]{20,})|googleusercontent\.com/d/([\w-]{20,})', url or '')
    return f'https://lh3.googleusercontent.com/d/{m.group(1) or m.group(2)}=w{width}-{fmt}' if m else url


def first_link(value):
    return next((u for u in re.split(r'[\s,;]+', value or '') if u.startswith('http')), '')


def format_kind(value):
    return 'square' if 'квадрат' in (value or '').lower() else 'rect'


def frame_key(value):
    value = str(value or '').strip()
    return value.zfill(2) if value.isdigit() else value


def work_sizes(w, sizes, frames):
    if re.search(r'по запросу|нет', w['sizes_allowed'] or '', re.I):
        return []
    kind = format_kind(w['format'])
    allowed = re.findall(r'[A-Z]', (w['sizes_allowed'] or '').upper())
    frame = frames.get(frame_key(w['frame']), {})
    result = []
    for s in sizes:
        if s['format'] and s['format'] != kind or allowed and s['code'] not in allowed:
            continue
        dims = frame.get(s['code']) or s['image']
        if dims and '×' not in dims:
            dims = f'{dims} × {dims}'
        elif dims and 'вертик' in (w['format'] or '').lower():
            a, _, b = dims.partition('×')
            dims = f'{b.strip()} × {a.strip()}'
        rub = s['rub'] or round(s['kzt'] / KZT_PER_RUB / 100) * 100
        kzt = s['kzt'] or round(s['rub'] * KZT_PER_RUB / 100) * 100
        result.append({**s, 'dims': f'{dims} см' if dims else '', 'rub': rub, 'kzt': kzt})
    return result


def load():
    sizes = []
    rows = sheet('Размеры')
    if rows and 'размер' in rows[0] and ('цена, ₸' in rows[0] or 'цена, ₽' in rows[0]):
        for r in rows:
            s = {'code': text(r, 'Размер').upper(), 'format': format_kind(text(r, 'Формат')) if text(r, 'Формат') else ('square' if text(r, 'Размер').upper() in 'JCRNY' else 'rect'),
                 'image': re.sub(r'\s*см$', '', text(r, 'Изображение, см', 'Габарит')),
                 'rub': number(r, 'Цена, ₽', 'Цена ₽'), 'kzt': number(r, 'Цена, ₸', 'Цена ₸')}
            if s['code']:
                sizes.append(s)
    frames = {}
    rows = sheet('Рамы')
    if rows and 'рама' in rows[0]:
        for r in rows:
            fid = frame_key(text(r, 'Рама'))
            if fid:
                frames[fid] = {k.upper(): str(v).strip().replace('.', ',') for k, v in r.items() if len(k) == 1 and v not in (None, '')}
    works = []
    try:
        tabs = [text(r, 'Вкладка') for r in sheet('Вкладки каталога')]
        tabs = [t for t in tabs if t] or ['Живопись', 'Наличие', 'Популярные', 'Новое']
    except Exception:
        tabs = ['Живопись', 'Наличие', 'Популярные', 'Новое']
    rows_all = []
    for ti, tab in enumerate(tabs):
        try:
            rows_all += [(ti, i, r) for i, r in enumerate(sheet(tab))]
        except Exception:
            continue
    for ti, i, r in rows_all:
        fmt = text(r, 'Формат')
        w = {
            'id': number(r, 'ID') or 1000 + ti * 1000 + i,
            'order': number(r, 'Порядок на сайте', 'Порядок') or 1000 + ti * 1000 + i,
            'tab': ti,
            'name': text(r, 'Название'),
            'img': drive_image(first_link(text(r, 'URL изображения')), 1200),
            'og': drive_image(first_link(text(r, 'URL изображения')), 1200, 'rj'),
            'thumb': drive_image(first_link(text(r, 'URL изображения')), 560),
            'images': [drive_image(u, 1200) for u in re.split(r'[\s,;]+', text(r, 'URL изображения')) if u.startswith('http')],
            'format': fmt,
            'frame': text(r, 'Рама'),
            'sizes_allowed': text(r, 'Размеры в продаже'),
            'material': text(r, 'Материал'),
            'meta_size': fmt.lower() if fmt else text(r, 'Размер'),
            'description': text(r, 'Описание'),
            'photo': text(r, 'На фото'),
            'alt': text(r, 'Alt-текст'),
            'theme': text(r, 'Тема'),
            'seo': text(r, 'SEO-описание'),
            'rooms': text(r, 'Комнаты'),
            'available': yes(text(r, 'В наличии')),
            'visible': yes(text(r, 'Показывать на сайте')),
        }
        w['sizes'] = work_sizes(w, sizes, frames)
        if len(w['sizes']) == 1 and w['sizes'][0]['dims']:
            w['meta_size'] = w['sizes'][0]['dims']
        w['rub'] = min((s['rub'] for s in w['sizes']), default=0)
        w['kzt'] = min((s['kzt'] for s in w['sizes']), default=0)
        w['from'] = len(w['sizes']) > 1
        if w['visible'] and w['name'] and w['img']:
            works.append(w)
    merged = {}
    for w in works:
        if w['id'] not in merged:
            merged[w['id']] = w
    works = sorted(merged.values(), key=lambda w: (w['tab'], w['order']))
    return works, sizes


def faq_from_html(page):
    items = []
    for q, a in re.findall(r'<summary>(.*?)</summary>\s*<p>(.*?)</p>', page, re.S):
        answer = html.unescape(re.sub(r'<[^>]+>', '', a)).replace('\xa0', ' ').strip()
        items.append((html.unescape(q).strip(), answer))
    return items


ROOMS_BY_THEME = {'абстракция': 'гостиная, кабинет, прихожая', 'архитектура': 'гостиная, кабинет, прихожая',
                  'города и берега': 'гостиная, кабинет, прихожая', 'автоспорт': 'кабинет, гостиная, детская',
                  'пейзаж': 'гостиная, спальня, столовая', 'вазы': 'гостиная, столовая, спальня', 'живопись': 'гостиная, спальня, столовая'}


def seo_text(w):
    """Как seoText() в site.js: только для поисковиков и нейросетей, на сайте не показывается."""
    if w['seo']:
        return w['seo']
    rooms = w['rooms'] or ROOMS_BY_THEME.get(w['theme'].lower(), 'спальня, гостиная, кухня')
    theme = f', {w["theme"].lower()}' if w['theme'] else ''
    return (f'{w["name"]} — картина для интерьера{theme}, в раме с паспарту. Для интерьера: {rooms}. '
            'Купить картину в Астане (студия на Кабанбай батыра) или заказать с доставкой по России и Казахстану.')


KIND_BY_THEME = {'растения': 'ботанический постер', 'орхидеи': 'ботанический постер', 'розы': 'ботанический постер',
                 'растения и животные': 'ботанический постер', 'птицы и бабочки': 'постер с птицами', 'архитектура': 'архитектурный постер',
                 'города и берега': 'постер', 'автоспорт': 'ретро-постер', 'вазы': 'постер с античной вазой',
                 'абстракция': 'абстрактная картина', 'пейзаж': 'картина-пейзаж', 'живопись': 'картина'}


def work_kind(w):
    """Тип работы для заголовка страницы: по теме, иначе по материалу (запросы «постер в рамке», «ботаническая иллюстрация» и т. п.)."""
    kind = KIND_BY_THEME.get((w['theme'] or '').lower())
    if kind:
        return kind
    return {'Живопись': 'картина', 'Абстракция': 'абстрактная картина', 'Фотография': 'фотопостер'}.get(w['material'], 'постер')


ROOMS_GEN = {'гостиная': 'гостиной', 'спальня': 'спальни', 'кухня': 'кухни', 'столовая': 'столовой', 'прихожая': 'прихожей',
             'кабинет': 'кабинета', 'детская': 'детской'}


def alt_text(w):
    """Подпись картинки, как altText() в site.js: что изображено + «картина в раме для гостиной, спальни» (Google Картинки, 2026-12-21)."""
    rooms = w['rooms'] or ROOMS_BY_THEME.get(w['theme'].lower(), 'спальня, гостиная, кухня')
    gen = [ROOMS_GEN[x.strip().lower()] for x in rooms.split(',') if x.strip().lower() in ROOMS_GEN][:2]
    return (w['alt'] or w['name']).rstrip('. ') + ' — картина в раме' + (' для ' + ' и '.join(gen) if gen else '')


def product_url(w):
    return f'{SITE}/kartiny/{w["id"]}.html'


def jsonld(works, faq):
    store = {
        '@type': 'Store', '@id': SITE + '/#store', 'name': 'КУЛЬТКАРТИН',
        'alternateName': ['Культкартин', 'Культ картин', 'KULTKARTIN', 'Kult Kartin', 'Студия декора «Культкартин»'], 'url': SITE + '/', 'logo': LOGO, 'image': OG_IMAGE,
        'description': 'Авторские картины, графика и иллюстрации для интерьера в раме с паспарту. Подбор под интерьер, студия в Астане, онлайн-заказ в Москве.',
        'telephone': '+7 707 101 08 14', 'email': 'zakaz@kultkartin.ru',
        'address': {'@type': 'PostalAddress', 'streetAddress': 'Кабанбай батыра 60/10, офис 2', 'addressLocality': 'Астана', 'addressCountry': 'KZ'},
        'areaServed': [{'@type': 'Country', 'name': 'Казахстан'}, {'@type': 'Country', 'name': 'Россия'}],
        'currenciesAccepted': 'KZT, RUB', 'sameAs': SOCIALS,
        'contactPoint': [
            {'@type': 'ContactPoint', 'telephone': '+7 707 101 08 14', 'contactType': 'sales', 'areaServed': 'KZ', 'availableLanguage': 'ru'},
            {'@type': 'ContactPoint', 'telephone': '+7 900 096 97 93', 'contactType': 'sales', 'areaServed': 'RU', 'availableLanguage': 'ru'},
        ],
    }
    graph = [
        store,
        {'@type': 'WebSite', '@id': SITE + '/#website', 'url': SITE + '/', 'name': 'КУЛЬТКАРТИН', 'alternateName': ['Культкартин', 'Культ картин', 'KULTKARTIN'], 'inLanguage': 'ru', 'publisher': {'@id': SITE + '/#store'}},
        {'@type': 'ItemList', 'name': 'Каталог картин КУЛЬТКАРТИН', 'itemListElement': [
            {'@type': 'ListItem', 'position': i + 1, 'url': product_url(w), 'name': w['name'], 'description': seo_text(w)} for i, w in enumerate(works)]},
    ]
    if faq:
        graph.append({'@type': 'FAQPage', 'mainEntity': [
            {'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': a}} for q, a in faq]})
    data = json.dumps({'@context': 'https://schema.org', '@graph': graph}, ensure_ascii=False, indent=1)
    data = data.replace('<', '\\u003c')  # текст из таблицы не закроет <script>
    return f'<script type="application/ld+json">\n{data}\n</script>'


def catalog_cards(works):
    """Та же разметка карточек, что рисует assets/site.js: видна поисковикам без JavaScript."""
    heart = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M19.5 12.572l-7.5 7.428l-7.5 -7.428a5 5 0 1 1 7.5 -6.566a5 5 0 1 1 7.5 6.572"></path></svg>'
    cards = []
    for w in works:
        e = lambda s: html.escape(s, quote=True)
        meta = ' · '.join(x for x in (w['material'], w['meta_size']) if x)
        cards.append(
            f'<article class="product" data-product-id="{w["id"]}">\n<div class="product-image">\n'
            f'<img loading="lazy" src="{e(w["thumb"])}" alt="{e(alt_text(w))}">\n'
            f'<button class="heart" data-id="{w["id"]}" aria-label="Добавить в избранное">{heart}</button>\n</div>\n'
            f'<h3><a href="kartiny/{w["id"]}.html">{e(w["name"])}</a></h3>\n<div class="meta">{e(meta)}</div>\n'
            f'<div class="price">{"от " if w["from"] else ""}{money(w["rub"])} ₽</div>\n</article>')
    return '\n'.join(cards)


def replace_block(page, name, content):
    pattern = re.compile(rf'(<!-- seo:{name}:start -->\n).*?(<!-- seo:{name}:end -->)', re.S)
    assert pattern.search(page), name
    return pattern.sub(lambda m: m.group(1) + content + '\n' + m.group(2), page)


def llms(works, sizes, faq, idei=(), libs=()):
    lines = [
        '# КУЛЬТКАРТИН',
        '',
        '> Авторские картины, графика и иллюстрации для интерьера. Каждая работа продаётся в раме с паспарту, '
        'в нескольких размерах по фиксированной цене (всего 10 форматов: 5 прямоугольных и 5 квадратных). Студия декора «Культкартин» в Астане (Казахстан), '
        'онлайн-заказ в Москве (Россия). Помогаем подобрать картину, формат и оформление под интерьер.',
        '',
        '## Россия',
        '',
        '- Заказ из любого города России: консультация и заказ в мессенджерах, цены в рублях, отправка по всем городам России. Сайт с ценами в рублях: ' + SITE + '/?cur=RUB (адрес для России — kultkartin.ru).',
        '- Менеджер для России: +7 900 096 97 93 (WhatsApp, Telegram, MAX).',
        '- Онлайн-примерка: пришлите фото стены — менеджер бесплатно подберёт картины, размеры и развеску и пришлёт коллаж с ценами.',
        '',
        '## Для дизайнеров и студий интерьера',
        '',
        '- Работаем с дизайн-студиями и застройщиками: подборки под проект, готовые наборы картин в рамах с ценами, любое изображение можно сделать в другом размере и оформлении. Каталог — по запросу.',
        '',
        '## Контакты',
        '',
        '- Сайт-каталог: ' + SITE + '/',
        '- Основной сайт: https://kultkartin.com',
        '- Менеджер в WhatsApp (Астана): https://wa.me/77071010814, телефон +7 707 101 08 14',
        '- Студия в Астане: Кабанбай батыра 60/10, офис 2. 2ГИС: https://2gis.kz/astana/firm/70000001063937568/tab/info',
        '- Москва, онлайн: +7 900 096 97 93, Telegram https://t.me/kult_kartin',
        '- Почта: zakaz@kultkartin.ru',
        '- Instagram: https://www.instagram.com/kultkartin/ · Threads: https://www.threads.com/@kultkartin · '
        'YouTube: https://www.youtube.com/@kultkartin · Telegram-канал: https://t.me/kultkartin',
        '',
    ]
    if sizes:
        lines += ['## Размеры и цены за штуку', '', 'Цены фиксированные и включают раму, паспарту, декор, иллюстрацию и бумагу. '
                  'Общий габарит зависит от рамы и указан на странице каждой картины.', '']
        for s in sizes:
            prices = ', '.join(p for p in (f'{money(s["kzt"])} ₸' if s['kzt'] else '', f'{money(s["rub"])} ₽' if s['rub'] else '') if p)
            kind = {'rect': 'прямоугольный', 'square': 'квадратный'}.get(s['format'], '')
            img = f', изображение {s["image"]} см' if s['image'] else ''
            lines.append(f'- {s["code"]}' + (f' ({kind}{img})' if kind or img else '') + (f' — {prices}' if prices else ''))
        lines.append('')
    if idei:
        lines += ['## Идеи для интерьера', '', 'Статьи о том, какие картины выбрать для комнаты, какого размера и как повесить: готовые образы, схемы развески, живые фото и цены.', '']
        lines += [f'- [{t}]({u}): {d}' for u, t, d in idei] + ['']
    if libs:
        lines += ['## Библиотеки', '', 'Каталоги для дизайнеров и покупателей: любую иллюстрацию можно заказать в раме нужного размера, назвав менеджеру артикул.', '']
        for u, t, d, items in libs:
            lines.append(f'- [{t}]({u}): {d}')
            for t_, ss, n in items:
                lines.append(f'  - {t_} ({n})' + (': ' + ', '.join(ss) if ss else ''))
        lines.append('')
    lines += ['## Каталог', '']
    for w in works:
        meta = ', '.join(x for x in (w['material'], w['meta_size']) if x)
        price = ('от ' if w['from'] else '') + f'{money(w["rub"])} ₽ / {money(w["kzt"])} ₸'
        if w['sizes']:
            meta += '; размеры: ' + ', '.join(f'{s["code"]} {s["dims"]}'.strip() for s in w['sizes'])
        extra = (f' {w["description"]}' if w['description'] else '') + ' ' + seo_text(w)
        lines.append(f'- [{w["name"]}]({product_url(w)}): {meta}, {price}{", в наличии" if w["available"] else ""}.{extra}')
    lines.append('')
    if faq:
        lines += ['## Частые вопросы', '']
        for q, a in faq:
            lines += [f'### {q}', '', a, '']
    return '\n'.join(lines)


def product_jsonld(w):
    url = product_url(w)
    offers = []
    for s in w['sizes']:
        for cur, price, city in (('KZT', s['kzt'], 'Астана'), ('RUB', s['rub'], 'Москва')):
            if price:
                offers.append({'@type': 'Offer', 'name': f'Размер {s["code"]}' + (f', {s["dims"]}' if s['dims'] else ''), 'price': price,
                               'priceCurrency': cur, 'availability': 'https://schema.org/InStock' if w['available'] else 'https://schema.org/MadeToOrder',
                               'url': url, 'areaServed': {'@type': 'City', 'name': city}, 'seller': {'@id': SITE + '/#store'}})
    rooms = w['rooms'] or ROOMS_BY_THEME.get(w['theme'].lower(), 'спальня, гостиная, кухня')
    product = {'@type': 'Product', '@id': url + '#product', 'name': w['name'], 'image': [w['og']], 'url': url,
               'description': w['description'] or seo_text(w), 'sku': str(w['id']), 'category': w['material'] or 'Картина',
               'brand': {'@type': 'Brand', 'name': 'КУЛЬТКАРТИН'},
               'keywords': ', '.join(['картина для интерьера', 'картина в Астане', 'картина в Москве'] + ['картина ' + r.strip() for r in rooms.split(',')])}
    if offers:
        product['offers'] = offers
    data = {'@context': 'https://schema.org', '@graph': [product, {'@type': 'BreadcrumbList', 'itemListElement': [
        {'@type': 'ListItem', 'position': 1, 'name': 'Главная', 'item': SITE + '/'},
        {'@type': 'ListItem', 'position': 2, 'name': 'Каталог', 'item': SITE + '/#catalog'},
        {'@type': 'ListItem', 'position': 3, 'name': w['name'], 'item': url}]}]}
    return json.dumps(data, ensure_ascii=False).replace('<', '\\u003c')


def product_page(template, w):
    """Готовая страница картины для поисковиков и ИИ-ботов, которые не выполняют JavaScript. Скрипт потом рисует её как обычно."""
    e = lambda s: html.escape(s or '', quote=True)
    url = product_url(w)
    title = f'{w["name"]} — {work_kind(w)} в раме для интерьера | КУЛЬТКАРТИН'
    desc = seo_text(w)[:300]
    page = template.replace('<meta charset="UTF-8">', '<meta charset="UTF-8">\n<base href="../">', 1)
    page = re.sub(r'<title>.*?</title>', f'<title>{e(title)}</title>', page, count=1, flags=re.S)
    for attr, value in (('name="description"', desc), ('property="og:title"', title), ('property="og:description"', desc),
                        ('property="og:url"', url), ('property="og:image"', w['og']), ('name="twitter:title"', title),
                        ('name="twitter:description"', desc), ('name="twitter:image"', w['og'])):
        page = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + e(value) + m.group(2), page, count=1)
    page = re.sub(r'(<link rel="canonical" href=")[^"]*(")', lambda m: m.group(1) + url + m.group(2), page, count=1)
    page = page.replace("<script>document.documentElement.classList.add('kk-wait')</script>\n", '', 1)
    page = page.replace('</head>', f'<link rel="preload" as="image" href="{e(w["img"])}" fetchpriority="high">\n</head>', 1)
    page = page.replace('</head>', f'<script type="application/ld+json" id="productJsonLd">{product_jsonld(w)}</script>\n</head>', 1)
    page = page.replace('<body class="v2s">', f'<body class="v2s" data-product-id="{w["id"]}" data-canonical="{url}">', 1)
    page = page.replace('href="#contacts"', f'href="kartiny/{w["id"]}.html#contacts"')
    price = ('от ' if w['from'] else '') + f'{money(w["rub"])} ₽ / {money(w["kzt"])} ₸' if w['rub'] or w['kzt'] else 'Цена по запросу'
    sizes = ''.join(f'<li><span class="size-code">{e(s["code"])}</span><span class="size-dim">{e("Общий габарит " + s["dims"] if s["dims"] else "")}</span>'
                    f'<span class="size-price">{money(s["rub"])} ₽ / {money(s["kzt"])} ₸ за шт.</span></li>' for s in w['sizes'])
    meta = ', '.join(x for x in (w['material'], w['meta_size']) if x)
    images = w['images'] or [w['img']]
    thumbs = ''.join(f'<button class="thumb{"" if i else " active"}" type="button" data-src="{e(src)}" aria-label="Фото {i + 1}"><img src="{e(src)}" alt=""></button>' for i, src in enumerate(images))
    fit = ' class="fit"' if w['material'] == 'Живопись' else ''
    app = (f'<a class="back" href="/#catalog"><span>←</span>Вернуться в каталог</a><div class="product-layout"><div class="gallery"><div class="thumbs">{thumbs}</div><div class="main-image">'
           f'<img{fit} src="{e(w["img"])}" alt="{e(alt_text(w))}" fetchpriority="high"></div></div><div class="product-info"><h1>{e(w["name"])}</h1><p class="meta">{e(meta)}</p>'
           f'<p class="price">{price}</p><div class="product-details">' + (f'<p>{e(w["description"])}</p>' if w['description'] else '')
           + (f'<p>На фото: {e(w["photo"])}</p>' if w['photo'] else '')
           + (f'<h3>Доступно в следующих размерах</h3><ul class="size-list">{sizes}</ul><p class="details-note">Цены фиксированные и уже включают раму, паспарту, декор, иллюстрацию и бумагу.</p>' if sizes else '')
           + '</div></div></div>')
    page = page.replace('<div class="product-page" id="app"></div>', f'<div class="product-page" id="app">{app}</div>', 1)
    return page


def hidden_ids():
    """Работы, скрытые из выдачи каталога (catalogHiddenIds в site.js): в фиды и выгрузки для площадок не идут."""
    js = open(os.path.join(DIST, 'assets', 'site.js'), encoding='utf-8').read()
    m = re.search(r'catalogHiddenIds=new Set\(\[([^\]]*)\]', js)
    return {int(x) for x in m.group(1).split(',') if x.strip()} if m else set()


def yml_feed(works, cur='RUR'):
    """Товарный фид для Яндекса (YML): каждая картина в каждом размере — отдельное предложение.
    cur='RUR' — feed.yml (рубли, для России), cur='KZT' — feed-kz.yml (тенге, для Яндекс Бизнеса в Казахстане)."""
    e = lambda x: html.escape(x or '', quote=False)
    cats = {}
    for w in works:
        cats.setdefault(w['material'] or 'Картина', len(cats) + 1)
    out = ['<?xml version="1.0" encoding="UTF-8"?>', f'<yml_catalog date="{datetime.datetime.now().strftime("%Y-%m-%dT%H:%M")}">', '<shop>',
           '<name>КУЛЬТКАРТИН</name>', '<company>Студия декора «Культкартин»</company>', f'<url>{SITE}/</url>',
           f'<currencies><currency id="{cur}" rate="1"/></currencies>', '<categories>']
    out += [f'<category id="{i}">{e(c)}</category>' for c, i in cats.items()]
    out += ['</categories>', '<offers>']
    for w in works:
        if w['id'] in hidden_ids():
            continue
        for x in w['sizes']:
            price = x['rub'] if cur == 'RUR' else (x['kzt'] or (round(x['rub'] * KZT_PER_RUB / 100) * 100 if x['rub'] else 0))
            if not price:
                continue
            name = f'{w["name"]} — картина в раме с паспарту, размер {x["code"]}' + (f', {x["dims"]}' if x['dims'] else '')
            out += [f'<offer id="{w["id"]}-{e(x["code"])}" group_id="{w["id"]}" available="true">', f'<name>{e(name)}</name>', f'<url>{product_url(w)}</url>',
                    f'<price>{price}</price>', f'<currencyId>{cur}</currencyId>', f'<categoryId>{cats[w["material"] or "Картина"]}</categoryId>',
                    f'<picture>{e(w["og"])}</picture>', '<vendor>КУЛЬТКАРТИН</vendor>', f'<description>{e(w["description"] or seo_text(w))}</description>',
                    f'<param name="Размер">{e(x["code"])}</param>'] + ([f'<param name="Габарит">{e(x["dims"])}</param>'] if x['dims'] else []) + ['</offer>']
    out += ['</offers>', '</shop>', '</yml_catalog>', '']
    return '\n'.join(out)


# --- Библиотеки: открыты для поиска и ИИ (Анна, 2026-12-01) ---
LIB_PAGES = [
    ('biblioteki.html', 'Библиотеки картин для дизайнеров и покупателей | КУЛЬТКАРТИН',
     'Три каталога Культкартин: все иллюстрации по темам, готовые картины в раме с артикулами и живые фото работ в интерьерах клиентов.'),
    ('biblioteka.html', 'Библиотека иллюстраций для печати в раме — 450+ работ по темам | КУЛЬТКАРТИН',
     'Ботаника, птицы, орхидеи, ракушки, архитектура, военная форма и другие иллюстрации, которые Культкартин печатает и оформляет в раму на заказ в нужном размере. Назовите менеджеру артикул.'),
    ('biblioteka-ramy.html', 'Картины в раме с паспарту: артикулы, размеры и цены | КУЛЬТКАРТИН',
     'Готовые картины в раме Культкартин: серии по темам, размер, рама и паспарту зашифрованы в артикуле, цены в тенге и рублях. Астана и доставка по Казахстану и России.'),
    ('zhivye-foto.html', 'Живые фото картин в интерьерах клиентов | КУЛЬТКАРТИН',
     'Реальные фото картин Культкартин в рамах: примерки и квартиры клиентов. Посмотрите, как работа выглядит на стене, прежде чем заказать.'),
]


def lib_items(name):
    """Темы и серии библиотеки для JSON-LD, noscript и llms.txt: [(тема, [серии], число работ)]."""
    from collections import OrderedDict
    rows = []
    try:
        if name == 'biblioteka.html':
            t = open(os.path.join(DIST, name), encoding='utf-8').read()
            i = t.index('const DATA=') + len('const DATA=')
            rows = [(x['t'], x['s']) for x in json.JSONDecoder().raw_decode(t[i:])[0]]
        elif name == 'biblioteka-ramy.html':
            t = open(os.path.join(DIST, 'assets', 'ramy', 'data.js'), encoding='utf-8').read()
            rows = [(x['t'], x['s']) for x in json.loads(t[t.index('=') + 1:].strip().rstrip(';'))]
        elif name == 'zhivye-foto.html':
            d = json.load(open(os.path.join(DIST, 'assets', 'live', 'data.json'), encoding='utf-8'))
            rows = [(g['t'], g['s']) for g in d for _ in range(g['photos'] if isinstance(g['photos'], int) else len(g['photos']))]
    except (OSError, ValueError, KeyError):
        return []
    themes = OrderedDict()
    for t_, s_ in rows:
        th = themes.setdefault(t_ or 'Разное', [0, OrderedDict()])
        th[0] += 1
        if s_:
            th[1][s_] = 1
    return [(t_, list(v[1]), v[0]) for t_, v in themes.items()]


def lib_seo():
    """Снимает noindex, ставит title/description/canonical, JSON-LD и текст для ботов без JS. Возвращает данные для llms.txt."""
    out = []
    for name, title, desc in LIB_PAGES:
        path = os.path.join(DIST, name)
        if not os.path.isfile(path):
            continue
        page = open(path, encoding='utf-8').read()
        url = f'{SITE}/{name}'
        items = lib_items(name)
        page = re.sub(r'\s*<meta name="robots"[^>]*>', '', page, count=1)
        page = re.sub(r'\s*<link rel="canonical"[^>]*>', '', page)
        page = re.sub(r'\s*<meta name="description"[^>]*>', '', page)
        page = re.sub(r'<title>.*?</title>', f'<title>{html.escape(title)}</title>', page, count=1, flags=re.S)
        for prop, val in (('og:title', title), ('og:description', desc), ('og:url', url)):
            if f'property="{prop}"' in page:
                page = re.sub(rf'(<meta property="{prop}" content=")[^"]*', lambda m: m.group(1) + html.escape(val), page, count=1)
            else:
                page = page.replace('</title>', f'</title>\n<meta property="{prop}" content="{html.escape(val)}">', 1)
        head_add = (f'<meta name="robots" content="index,follow,max-image-preview:large">\n'
                    f'<meta name="description" content="{html.escape(desc)}">\n<link rel="canonical" href="{url}">')
        page = page.replace('</title>', '</title>\n' + head_add, 1)
        h1 = title.split(' | ')[0]
        if name == 'biblioteki.html':
            parts = [(t_, f'{SITE}/{n}') for n, t_, _ in LIB_PAGES[1:]]
            ld_items = [{'@type': 'ListItem', 'position': i + 1, 'name': t_.split(' | ')[0], 'url': u} for i, (t_, u) in enumerate(parts)]
        else:
            ld_items = [{'@type': 'ListItem', 'position': i + 1, 'name': f'{t_}: ' + ', '.join(ss[:12]) if ss else t_}
                        for i, (t_, ss, n) in enumerate(items)]
        ld = {'@context': 'https://schema.org', '@graph': [
            {'@type': 'CollectionPage', '@id': url + '#page', 'url': url, 'name': h1, 'description': desc, 'inLanguage': 'ru',
             'isPartOf': {'@id': SITE + '/#website'}, 'publisher': {'@id': SITE + '/#store'},
             'mainEntity': {'@type': 'ItemList', 'numberOfItems': len(ld_items), 'itemListElement': ld_items}},
            {'@type': 'BreadcrumbList', 'itemListElement': [
                {'@type': 'ListItem', 'position': 1, 'name': 'Главная', 'item': SITE + '/'}]
                + ([{'@type': 'ListItem', 'position': 2, 'name': 'Библиотеки', 'item': SITE + '/biblioteki.html'}] if name != 'biblioteki.html' else [])
                + [{'@type': 'ListItem', 'position': 3 if name != 'biblioteki.html' else 2, 'name': h1, 'item': url}]}]}
        block = '<!-- seo:lib -->\n<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False) + '</script>\n<!-- /seo:lib -->'
        page = re.sub(r'\s*<!-- seo:lib -->.*?<!-- /seo:lib -->', '', page, flags=re.S)
        page = page.replace('</head>', block + '\n</head>', 1)
        # текст для ботов без JavaScript
        if name == 'biblioteki.html':
            lis = ''.join(f'<li><a href="{n}">{html.escape(t_.split(" | ")[0])}</a> — {html.escape(d_)}</li>' for n, t_, d_ in LIB_PAGES[1:])
        else:
            lis = ''.join(f'<li>{html.escape(t_)} ({n})' + (': ' + html.escape(', '.join(ss)) if ss else '') + '</li>' for t_, ss, n in items)
        ns = (f'<!-- seo:libtext --><noscript><section class="seo-text"><h2>{html.escape(h1)}</h2><p>{html.escape(desc)}</p>'
              f'<ul>{lis}</ul><p>Заказ и подбор: WhatsApp <a href="https://wa.me/77071010814">+7 707 101 08 14</a> (Астана), '
              f'+7 900 096 97 93 (Россия). <a href="{SITE}/">Каталог Культкартин</a> · <a href="{SITE}/biblioteki.html">Все библиотеки</a></p>'
              f'</section></noscript><!-- /seo:libtext -->')
        page = re.sub(r'<!-- seo:libtext -->.*?<!-- /seo:libtext -->\n?', '', page, flags=re.S)
        k = page.rindex('</body>')
        page = page[:k] + ns + '\n' + page[k:]
        open(path, 'w', encoding='utf-8').write(page)
        out.append((url, h1, desc, items))
    return out


def idei_pages():
    """Статьи «Идеи для интерьера» без noindex: [(url, заголовок, описание)]."""
    res = []
    idei_dir = os.path.join(DIST, 'idei')
    if os.path.isdir(idei_dir):
        for slug in sorted(os.listdir(idei_dir)):
            f = os.path.join(idei_dir, slug, 'index.html')
            if not os.path.isfile(f):
                continue
            t = open(f, encoding='utf-8').read()
            if 'content="noindex"' in t:
                continue
            title = re.search(r'<title>(.*?)</title>', t, re.S)
            desc = re.search(r'<meta name="description" content="([^"]*)"', t)
            res.append((f'{SITE}/idei/{slug}/', html.unescape(title.group(1).split(' | ')[0]) if title else slug,
                        html.unescape(desc.group(1)) if desc else ''))
    return res


def main():
    works, sizes = load()
    today = datetime.date.today().isoformat()
    index_path = os.path.join(DIST, 'index.html')
    page = open(index_path, encoding='utf-8').read()
    faq = faq_from_html(page)
    page = replace_block(page, 'jsonld', jsonld(works, faq))
    page = replace_block(page, 'catalog', catalog_cards(works))
    open(index_path, 'w', encoding='utf-8').write(page)

    urls = [(SITE + '/', '1.0'), (SITE + '/autumn/', '0.9')] + [(product_url(w), '0.8') for w in works]  # /autumn/ — лукбук «Осень» 2026
    idei = idei_pages()  # статьи «Идеи для интерьера» без noindex (черновики build_idei.py помечает noindex)
    libs = lib_seo()
    urls += [(u, '0.8') for u, _, _ in idei] + [(u, '0.7') for u, _, _, _ in libs]
    sitemap = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    sitemap += [f'<url><loc>{html.escape(u)}</loc><lastmod>{today}</lastmod><priority>{p}</priority></url>' for u, p in urls]
    sitemap.append('</urlset>')
    open(os.path.join(DIST, 'sitemap.xml'), 'w', encoding='utf-8').write('\n'.join(sitemap) + '\n')

    bots = ['GPTBot', 'OAI-SearchBot', 'ChatGPT-User', 'ClaudeBot', 'Claude-User', 'Claude-SearchBot', 'anthropic-ai',
            'PerplexityBot', 'Perplexity-User', 'Google-Extended', 'Applebot-Extended', 'YandexBot', 'YandexAdditional', 'Bingbot']
    robots = ['User-agent: *', 'Allow: /', 'Disallow: /favorites.html', '']
    for b in bots:
        robots += [f'User-agent: {b}', 'Allow: /', 'Disallow: /favorites.html'] + (['Clean-param: cur&utm_source&utm_medium&utm_campaign&utm_content&utm_term'] if b.startswith('Yandex') else []) + ['']
    # ?cur= и метки — та же страница, иначе Яндекс считает их дублями title/description (2026-12-21)
    robots += ['User-agent: Yandex', 'Allow: /', 'Disallow: /favorites.html', 'Clean-param: cur&utm_source&utm_medium&utm_campaign&utm_content&utm_term', '']
    robots += [f'Sitemap: {SITE}/sitemap.xml', '']
    open(os.path.join(DIST, 'robots.txt'), 'w', encoding='utf-8').write('\n'.join(robots))

    open(os.path.join(DIST, 'llms.txt'), 'w', encoding='utf-8').write(llms(works, sizes, faq, idei, libs))

    # готовые страницы картин + список для ссылок на сайте (assets/pages.js)
    pages_dir = os.path.join(DIST, 'kartiny')
    os.makedirs(pages_dir, exist_ok=True)
    for name in os.listdir(pages_dir):
        if name.endswith('.html') and name != 'index.html':  # index.html — переадресация со старого адреса /kartiny (2026-11-23)
            os.remove(os.path.join(pages_dir, name))
    template = open(os.path.join(DIST, 'product.html'), encoding='utf-8').read()
    for w in works:
        open(os.path.join(pages_dir, f'{w["id"]}.html'), 'w', encoding='utf-8').write(product_page(template, w))
    open(os.path.join(DIST, 'assets', 'pages.js'), 'w', encoding='utf-8').write(
        '// Сгенерировано work/build_seo.py: картины, у которых есть готовая страница kartiny/ID.html\nwindow.kkStaticPages=' + json.dumps([w['id'] for w in works]) + ';\n')
    open(os.path.join(DIST, 'feed.yml'), 'w', encoding='utf-8').write(yml_feed(works))
    open(os.path.join(DIST, 'feed-kz.yml'), 'w', encoding='utf-8').write(yml_feed(works, 'KZT'))
    print(f'ok: {len(works)} картин, {len(sizes)} размеров, {len(faq)} вопросов')


if __name__ == '__main__':
    main()
