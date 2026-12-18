# Режет собранную страницу прототипа на HTML-блоки Тильды (T123) с подписанными текстами.
# Запуск: python src/tilda_export.py l-proekt-turbazy.html
# Результат: ../tilda/<страница>/blocks.json, meta.json, images.txt
# Фото: ссылки берутся из ../tilda/cdn.json (локальный путь → адрес на static.tildacdn.com);
# чего там нет — попадает в images.txt, это нужно загрузить в Тильду.
import json
import pathlib
import re
import sys
from html.parser import HTMLParser

ROOT = pathlib.Path(__file__).resolve().parent.parent      # прототип/
OUT = ROOT.parent / 'tilda'                                # сайт/tilda/
SRC = ROOT / 'src'
CDN = json.loads((OUT / 'cdn.json').read_text(encoding='utf-8')) if (OUT / 'cdn.json').exists() else {}

VOID = {'img', 'br', 'hr', 'input', 'meta', 'link', 'source', 'wbr'}
INLINE = {'a', 'b', 'i', 'em', 'strong', 'span', 'mark', 'small', 'sup', 'sub', 'br', 'img', 'u', 'wbr'}
TEXTY = {'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'p', 'li', 'summary', 'button', 'label', 'figcaption'}


def slug_of(name):
    """адрес страницы на Тильде: l-proekt-turbazy.html → proekt-turbazy, index.html → '' """
    s = name[:-5] if name.endswith('.html') else name
    if s == 'index':
        return ''
    return s[2:] if s.startswith('l-') else s


# ---------- простое дерево HTML ----------
class Node:
    def __init__(self, tag, attrs=None, parent=None):
        self.tag, self.attrs, self.parent, self.kids = tag, attrs or [], parent, []

    def attr(self, k):
        return next((v for a, v in self.attrs if a == k), None)

    def cls(self):
        return (self.attr('class') or '').split()


class Builder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.root = Node('#root')
        self.cur = self.root

    def handle_starttag(self, tag, attrs):
        n = Node(tag, attrs, self.cur)
        self.cur.kids.append(n)
        if tag not in VOID:
            self.cur = n

    def handle_startendtag(self, tag, attrs):
        self.cur.kids.append(Node(tag, attrs, self.cur))

    def handle_endtag(self, tag):
        n = self.cur
        while n is not self.root and n.tag != tag:
            n = n.parent
        if n is not self.root:
            self.cur = n.parent

    def handle_data(self, d):
        self.cur.kids.append(d)

    def handle_entityref(self, name):
        self.cur.kids.append(f'&{name};')

    def handle_charref(self, name):
        self.cur.kids.append(f'&#{name};')

    def handle_comment(self, d):
        self.cur.kids.append(('#comment', d))


def parse(html):
    b = Builder()
    b.feed(html)
    return b.root


def open_tag(n):
    a = ''.join(f' {k}' if v is None else f' {k}="{v}"' for k, v in n.attrs)
    return f'<{n.tag}{a}>'


def flat(n):
    """элемент целиком в одну строку"""
    if isinstance(n, str):
        return n
    if isinstance(n, tuple):
        return f'<!--{n[1]}-->'
    if n.tag in VOID:
        return open_tag(n)
    return open_tag(n) + ''.join(flat(k) for k in n.kids) + f'</{n.tag}>'


def text_of(n):
    if isinstance(n, str):
        return n
    if isinstance(n, tuple):
        return ''
    return ''.join(text_of(k) for k in n.kids)


def is_leafish(n):
    """только текст и строчные теги внутри → печатаем одной строкой"""
    return all(isinstance(k, str) or isinstance(k, tuple) or (k.tag in INLINE and is_leafish(k)) for k in n.kids)


def label(n, counters):
    c, t = n.cls(), n.tag
    par = n.parent
    if t == 'h1':
        return 'ЗАГОЛОВОК СТРАНИЦЫ'
    if t == 'h2':
        return 'ЗАГОЛОВОК РАЗДЕЛА'
    if t in ('h3', 'h4'):
        return 'ПОДЗАГОЛОВОК'
    if t == 'summary':
        counters['q'] = counters.get('q', 0) + 1
        return f'ВОПРОС {counters["q"]}'
    if t == 'p' and par is not None and par.tag == 'details':
        return f'ОТВЕТ НА ВОПРОС {counters.get("q", 0)}'
    if t == 'p' and 'lead' in c:
        return 'ПОДЗАГОЛОВОК ПОД ГЛАВНЫМ'
    if t == 'p':
        return 'АБЗАЦ'
    if t == 'li':
        k = id(par)
        counters[k] = counters.get(k, 0) + 1
        return f'ПУНКТ {counters[k]}'
    if 'eyebrow' in c:
        return 'НАДПИСЬ НАД ЗАГОЛОВКОМ'
    if 'big' in c:
        return 'ЦЕНА'
    if 'crumbs' in c:
        return 'ХЛЕБНЫЕ КРОШКИ (путь по сайту)'
    if t == 'button' or (t == 'a' and ('btn' in c or 'link' in c)):
        return 'КНОПКА / ССЫЛКА'
    return None


def pretty(n, depth=0, counters=None):
    counters = {} if counters is None else counters
    pad = '  ' * depth
    out = []
    for k in n.kids:
        if isinstance(k, str):
            if k.strip():
                out.append(pad + k.strip())
            continue
        if isinstance(k, tuple):
            out.append(pad + f'<!--{k[1]}-->')
            continue
        if k.tag in ('script', 'style'):
            out.append(pad + flat(k))
            continue
        lab = label(k, counters) if text_of(k).strip() else None
        if k.tag in VOID or is_leafish(k):
            if lab:
                out.append(pad + f'<!-- {lab} -->')
            out.append(pad + flat(k))
        else:
            if lab and k.tag in TEXTY:
                out.append(pad + f'<!-- {lab} -->')
            out.append(pad + open_tag(k))
            out.extend(pretty(k, depth + 1, counters))
            out.append(pad + f'</{k.tag}>')
    return out


HOWTO = ('Как править: меняйте только текст между > и < на строке под подписью.\n'
         '  Всё, что внутри угловых скобок < >, не трогайте.\n'
         '  После правки: «Сохранить и закрыть», затем «Опубликовать».')


def block_name(n):
    if n.tag == 'header':
        return 'Шапка сайта (меню, телефон)'
    if n.tag == 'footer':
        return 'Подвал сайта (контакты)'
    if n.attr('id') == 'quiz':
        return 'Квиз «Обсудить проект»'
    if 'svc-hero' in n.cls() or 'hero' in n.cls():
        return 'Первый экран'
    if 'cta' in n.cls():
        return 'Призыв: расскажите о вашем объекте'
    for cls in ('eyebrow', ):
        e = find(n, lambda x: cls in x.cls())
        if e is not None:
            t = re.sub(r'\s+', ' ', text_of(e)).strip()
            h = find(n, lambda x: x.tag in ('h2', 'h3'))
            ht = re.sub(r'\s+', ' ', text_of(h)).strip() if h is not None else ''
            return f'{t}: {ht}' if ht else t
    h = find(n, lambda x: x.tag in ('h2', 'h3'))
    return re.sub(r'\s+', ' ', text_of(h)).strip() if h is not None else 'Раздел'


def find(n, pred):
    for k in n.kids:
        if isinstance(k, Node):
            if pred(k):
                return k
            r = find(k, pred)
            if r is not None:
                return r
    return None


def fix_urls(s, missing):
    # фото и видео → CDN Тильды
    def rep(m):
        p = m.group(2)
        if p in CDN:
            return m.group(1) + CDN[p]
        missing.add(p)
        if p.endswith('.mp4') and m.group(1).startswith('data-src'):
            return 'data-nosrc="'          # видео ещё не на CDN: остаётся обложка
        return m.group(0)
    s = re.sub(r'((?:src|href|poster|data-src)=")((?:img|library)/[^"]+)', rep, s)
    s = re.sub(r'(url\()((?:img|library)/[^)]+)', rep, s)
    # ссылки между страницами: x.html → /x
    def link(m):
        name, anchor = m.group(2), m.group(3) or ''
        return f'{m.group(1)}/{slug_of(name + ".html")}{anchor}"'
    s = re.sub(r'(href=")([a-z0-9-]+)\.html(#[^"]*)?"', link, s)
    return s


def main(page):
    html = (ROOT / page).read_text(encoding='utf-8')
    head = html[:html.find('<body')]
    body = html[html.find('<body'):]
    meta = {
        'file': page,
        'alias': slug_of(page),
        'title': re.search(r'<title>(.*?)</title>', head, re.S).group(1).strip(),
        'descr': re.search(r'<meta name="description" content="([^"]*)"', head).group(1),
        'keywords': (re.search(r'<meta name="keywords" content="([^"]*)"', head) or [None, ''])[1],
    }
    # тело без вшитых скриптов и стилей прототипа
    body = re.sub(r'^<body[^>]*>', '', body)
    body = body.replace('</body>', '').replace('</html>', '')
    body = re.sub(r'<script>.*?</script>', '', body, flags=re.S)
    body = re.sub(r'<p[^>]*>В прототипе ничего не отправляется\.</p>', '', body)
    body = re.sub(r'(<mark class="todo")\s+title="[^"]*"', r'\1', body)   # служебные подсказки «подтвердить у Юлии» посетителю не показываем
    root = parse(body)
    missing = set()
    blocks = []
    hero_note = ''
    for n in root.kids:
        if not isinstance(n, Node):
            continue
        if n.attr('id') == 'sticky':      # кнопка «Обсудить проект» внизу экрана на телефоне — к подвалу
            blocks[-1]['nodes'].append(n)
            continue
        blocks.append({'name': block_name(n), 'nodes': [n]})
    res = []
    for b in blocks:
        lines = [f'<!-- ===== БЛОК: {b["name"]} =====', '  ' + HOWTO, '-->']
        for n in b['nodes']:
            fake = Node('#root')
            fake.kids = [n]
            lines += pretty(fake)
        res.append({'name': b['name'], 'code': fix_urls('\n'.join(lines), missing)})

    # служебные блоки: стили — первым, скрипты — последним
    css = (SRC / 'style.css').read_text(encoding='utf-8') + (SRC / 'variants.css').read_text(encoding='utf-8')
    css = re.sub(r'\.vpanel[^{]*\{[^}]*\}|\.vbox[^{]*\{[^}]*\}|\.vtoggle[^{]*\{[^}]*\}|\.vclose[^{]*\{[^}]*\}', '', css)
    css += '\n/* Тильда */\n' + TILDA_CSS
    fonts = re.search(r'<link href="https://fonts.googleapis.com[^>]*>', head).group(0)
    hero = "document.body.dataset.hero='video';document.body.dataset.heroFull='video:wellness';document.body.classList.add('notodo');"
    res.insert(0, {'name': 'СЛУЖЕБНЫЙ: стили сайта', 'code': fix_urls(
        '<!-- ===== СЛУЖЕБНЫЙ БЛОК: оформление сайта. НЕ ТРОГАТЬ. ===== -->\n'
        '<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
        + fonts + f'\n<script>{hero}</script>\n<style>\n' + css + '\n</style>', missing)})
    js = (SRC / 'app.js').read_text(encoding='utf-8')
    vjs = (SRC / 'variants.js').read_text(encoding='utf-8')
    js += '\n' + vjs[vjs.index('// видео в карточках'):]   # всё, кроме панели «Варианты оформления»
    # видео первого экрана главной (в прототипе его запускала панель вариантов)
    js += "\n(function(){var v=document.querySelector('.h-video');if(v&&v.dataset.src){v.src=v.dataset.src;v.preload='auto';var p=v.play();if(p&&p.catch)p.catch(function(){})}})();\n"
    res.append({'name': 'СЛУЖЕБНЫЙ: скрипты сайта', 'code':
                '<!-- ===== СЛУЖЕБНЫЙ БЛОК: работа меню, квиза и анимаций. НЕ ТРОГАТЬ. ===== -->\n<script>\n'
                + js + '\n' + QUIZ_TO_TILDA + '\n</script>'})
    res[-1]['code'] = fix_urls(res[-1]['code'], missing)

    d = OUT / meta['alias'] if meta['alias'] else OUT / 'index'
    d.mkdir(parents=True, exist_ok=True)
    (d / 'blocks.json').write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    (d / 'meta.json').write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding='utf-8')
    (d / 'images.txt').write_text('\n'.join(sorted(missing)), encoding='utf-8')
    print(page, '→', d.name, '| блоков', len(res), '| без CDN', len(missing))


# поправки под Тильду: её обёртки блоков не должны мешать нашей вёрстке
TILDA_CSS = '''
.t123 .t-container_100,.t123 .t-width{max-width:none;padding:0;margin:0;width:100%}
.t-records{font-family:var(--sans)}
#allrecords a:not(.btn){color:inherit}
/* скрытая форма Тильды, через которую квиз отправляет заявку */
.t-rec:has(textarea[name="Comments"]){position:absolute!important;left:-9999px!important;height:0!important;overflow:hidden!important}
.t-form-success-popup,.t-form__errorbox-popup,.js-errorbox-all{display:none!important}
#quiz .field.err input{border-color:#C0392B}
'''

# квиз → скрытая форма Тильды (поля Name, Phone, Comments): заявка уходит туда же, куда все заявки сайта
QUIZ_TO_TILDA = r'''
(function(){
  var quiz=document.getElementById('quiz'),nx=document.getElementById('qnext');if(!quiz||!nx)return;
  function cur(){var st=quiz.querySelector('.qstep.on');return st?st.dataset.s:''}
  function contact(){return quiz.querySelectorAll('.qstep[data-s="6"] input')}
  function answers(){
    var out=[];quiz.querySelectorAll('.qstep').forEach(function(st){
      var q=(st.querySelector('h3')||{}).textContent||'';var a=[];
      st.querySelectorAll('.opt.sel').forEach(function(o){a.push(o.textContent.trim())});
      if(st.dataset.s!=='6')st.querySelectorAll('input').forEach(function(i){var l=i.closest('label');if(i.value.trim())a.push(((l&&l.querySelector('span'))?l.querySelector('span').textContent+': ':'')+i.value.trim())});
      if(a.length)out.push(q.trim()+' — '+a.join('; '))});return out}
  function tform(){var t=document.querySelector('.t-form textarea[name="Comments"]');return t?t.form:null}
  function send(){
    var f=tform();if(!f){console.warn('BK: на странице нет формы Тильды для квиза');return}
    var c=contact();
    var set=function(n,v){var el=f.querySelector('[name="'+n+'"]');if(el){el.value=v;el.dispatchEvent(new Event('input',{bubbles:true}));el.dispatchEvent(new Event('change',{bubbles:true}))}};
    // Тильда отклоняет имя с цифрами, тире, точками и т.п. — оставляем буквы и пробелы, исходное имя кладём в комментарий
    var raw=c[0]?c[0].value.trim():'',nm=raw.replace(/[^A-Za-zА-Яа-яЁё ]+/g,' ').replace(/\s+/g,' ').trim();
    set('Name',nm);set('Phone',c[1]?c[1].value.trim():'');
    set('Comments',(raw&&raw!==nm?'Имя: '+raw+'\n':'')+answers().join('\n')+'\nСтраница: '+location.pathname);
    var b=f.querySelector('[type=submit],.t-submit');if(b)b.click()}
  // без телефона дальше не пускаем
  document.addEventListener('click',function(e){
    if(!e.target.closest||!e.target.closest('#qnext')||cur()!=='6')return;
    var c=contact(),ph=c[1]?c[1].value.replace(/\D/g,''):'';
    if(ph.length<10){e.stopImmediatePropagation();e.preventDefault();if(c[1]){c[1].closest('.field').classList.add('err');c[1].focus()}return}
    setTimeout(send,0)},true);
  quiz.addEventListener('input',function(e){var f=e.target.closest('.field');if(f)f.classList.remove('err')});
})();
'''

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    for p in sys.argv[1:]:
        main(p)
