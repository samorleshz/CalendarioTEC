#!/usr/bin/env python3
"""
Actualiza data/calendario-tec.json leyendo las páginas del TEC
(https://www.tec.ac.cr/semestre-verano-AAAA-BBBB). Solo usa la biblioteca estándar.

Uso:
  python scripts/actualizar_calendario.py                 # consulta el sitio del TEC
  python scripts/actualizar_calendario.py --html pagina.html --anio 2027   # prueba con un archivo local

Códigos de salida:  0 = sin cambios · 0 + "cambios=true" en GITHUB_OUTPUT = hay cambios
                    1 = error (la página cambió de formato, no hay conexión, etc.)
"""
import argparse, json, os, re, sys, urllib.request, urllib.error
from datetime import date, timedelta
from html.parser import HTMLParser

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JSON_PATH = os.path.join(RAIZ, 'data', 'calendario-tec.json')
URL_BASE = 'https://www.tec.ac.cr/semestre-verano-{a}-{b}'

# ------------------------------------------------------------ lectura de HTML

class _Tablas(HTMLParser):
    """Extrae todas las tablas como lista de filas; cada fila es una lista de celdas (texto)."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tablas, self._t, self._f, self._c, self._span = [], None, None, None, 1
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'table': self._t = []
        elif tag == 'tr' and self._t is not None: self._f = []
        elif tag in ('td', 'th') and self._f is not None:
            self._c = []
            try: self._span = max(1, int(a.get('colspan', 1)))
            except ValueError: self._span = 1
        elif tag == 'br' and self._c is not None: self._c.append(' ')
    def handle_endtag(self, tag):
        if tag in ('td', 'th') and self._c is not None:
            txt = re.sub(r'\s+', ' ', ''.join(self._c)).strip()
            self._f.extend([txt] * self._span)      # el colspan se expande
            self._c = None
        elif tag == 'tr' and self._f is not None:
            if self._t is not None and self._f: self._t.append(self._f)
            self._f = None
        elif tag == 'table' and self._t is not None:
            self.tablas.append(self._t); self._t = None
    def handle_data(self, data):
        if self._c is not None: self._c.append(data)

def tablas_de(html):
    p = _Tablas(); p.feed(html); return p.tablas

# -------------------------------------------------------------------- fechas

FECHA = re.compile(r'(\d{1,2})\s*[-/]\s*(\d{1,2})\s*[-/]\s*(\d{2,4})')

def fechas_en(texto):
    out = []
    for dd, mm, aa in FECHA.findall(texto):
        a = int(aa); a = a + 2000 if a < 100 else a
        out.append(date(a, int(mm), int(dd)))
    return out

def norm(s):
    s = s.lower()
    for a, b in zip('áéíóúü', 'aeiouu'): s = s.replace(a, b)
    return re.sub(r'\s+', ' ', s).strip()

# ------------------------------------------------- interpretar la tabla del TEC

def periodos_de_cabecera(filas):
    """Devuelve la lista ordenada de (etiqueta, anio, orden, tipo, semanas) vista en las filas de cabecera."""
    vistos = []
    for fila in filas:
        for celda in fila:
            n = norm(celda)
            m = re.search(r'\b(ii|i) semestre\s*(\d{4})', n)
            if m:
                orden = 2 if m.group(1) == 'ii' else 1
                clave = ('semestre', int(m.group(2)), orden)
            else:
                m = re.search(r'verano\s*(\d{4})', n)
                clave = ('verano', int(m.group(1)), 3) if m else None
            if clave and all(v[0] != clave for v in vistos):
                s = re.search(r'\((\d+)\s*sem', n)
                vistos.append((clave, int(s.group(1)) if s else (6 if clave[0] == 'verano' else 16)))
    return vistos

ETIQUETAS = {
    'lectivo':      ('periodo lectivo',),
    'inicio_lecc':  ('inicio de lecciones',),
    'fin_lecc':     ('fin de lecciones',),
    'preparacion':  ('preparacion para evaluaciones',),
    'evaluaciones': ('evaluaciones y actividades finales',),
    'publicacion':  ('publicacion de actas',),
    'actas':        ('entrega de actas',),
}

def extraer(html):
    """Busca la tabla con 'Periodo lectivo' (o 'Inicio de lecciones') y devuelve {(tipo,anio,orden): {...}}."""
    for tabla in tablas_de(html):
        etiquetas = [norm(f[0]) for f in tabla if f]
        if not any(e.startswith(ETIQUETAS['lectivo'][0]) or e.startswith(ETIQUETAS['inicio_lecc'][0]) for e in etiquetas):
            continue
        cab = periodos_de_cabecera(tabla)
        if not cab:
            continue
        ncols = max(len(f) for f in tabla)
        k = (ncols - 1) // len(cab)                    # columnas de datos por periodo (normalmente 2: Inicio/Fin)
        if k < 1:
            raise ValueError('No se pudo determinar las columnas de cada periodo.')
        filas = {}
        for fila in tabla:
            nombre = norm(fila[0]) if fila else ''
            for clave, prefijos in ETIQUETAS.items():
                if any(nombre.startswith(p) for p in prefijos) and clave not in filas:
                    filas[clave] = fila
        res = {}
        for i, (clave, semanas) in enumerate(cab):
            def rango(c):
                f = filas.get(c)
                if not f: return None
                celdas = f[1 + i * k: 1 + (i + 1) * k]
                ds = fechas_en(' '.join(celdas))
                return (min(ds), max(ds)) if ds else None
            lect = rango('lectivo')
            if not lect:
                a, b = rango('inicio_lecc'), rango('fin_lecc')
                lect = (a[0], b[1]) if a and b else None
            res[clave] = dict(semanas=semanas, lectivo=lect, preparacion=rango('preparacion'),
                              evaluaciones=rango('evaluaciones'), publicacion=rango('publicacion'),
                              actas=rango('actas'))
        return res
    raise ValueError('No se encontró la tabla de «Periodo lectivo» en la página.')

# ------------------------------------------------ construir periodos y feriados

def pascua(y):
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25; g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mes = (h + l - 7 * m + 114) // 31; dia = (h + l - 7 * m + 114) % 31 + 1
    return date(y, mes, dia)

def iso(d): return d.isoformat()

def construir_periodo(clave, datos):
    tipo, anio, orden = clave
    if not datos['lectivo'] or not datos['evaluaciones'] or not datos['actas']:
        raise ValueError(f'Faltan fechas obligatorias en {tipo} {anio} (orden {orden}): {datos}')
    ini, fin = datos['lectivo']
    ev_i, ev_f = datos['evaluaciones']
    if not (ini < fin < ev_i <= ev_f):
        raise ValueError(f'Fechas fuera de orden en {tipo} {anio}: lectivo {ini}–{fin}, evaluaciones {ev_i}–{ev_f}')
    if tipo == 'verano':
        nombre, corto = f'Verano {anio}-{anio + 1}', f'V-{anio}'
    else:
        rom = 'I' if orden == 1 else 'II'
        nombre, corto = f'{rom} Semestre {anio}', f'{rom}-{anio}'
    hitos = []
    def h(c, nom, rango, derivado=False):
        if rango:
            hitos.append(dict(clave=c, nombre=nom, inicio=iso(rango[0]), fin=iso(rango[1]), **({'derivado': True} if derivado else {})))
    h('publicacion', 'Publicación de actas de calificaciones para registro de notas', datos['publicacion'])
    h('preparacion', 'Preparación para evaluaciones y actividades finales', datos['preparacion'])
    h('evaluaciones', 'Evaluaciones y actividades finales', datos['evaluaciones'])
    if (ev_f - ev_i).days >= 7:      # misma interpretación que ya usa la app: finales (lun–sáb) + reposición
        h('finales', 'Semana de exámenes finales', (ev_i, ev_i + timedelta(days=5)), True)
        h('reposicion', 'Semana de reposición / ampliación', (ev_i + timedelta(days=7), ev_f), True)
    h('actas', 'Entrega de actas', datos['actas'])
    recesos = []
    if tipo == 'semestre' and orden == 1:      # Semana Santa: lunes a viernes de la Semana Mayor
        domingo_ramos = pascua(anio) - timedelta(days=7)
        lun = domingo_ramos + timedelta(days=1)
        if ini <= lun and lun + timedelta(days=4) <= fin:
            recesos.append(dict(inicio=iso(lun), fin=iso(lun + timedelta(days=4)), nombre='Semana Santa', derivado=True))
    return dict(id=f'{anio}-{orden}', anio=anio, orden=orden, tipo=tipo, nombre=nombre, corto=corto,
                semanasEsperadas=datos['semanas'], lectivo=dict(inicio=iso(ini), fin=iso(fin)),
                recesos=recesos, hitos=hitos)

def feriados_de(anio):
    """Feriados de ley (art. 148 y 147 del Código de Trabajo). Desde 2025 el MTSS ya no los traslada."""
    e = pascua(anio)
    fijos = [(1, 1, 'Año Nuevo'), (4, 11, 'Batalla de Rivas (Juan Santamaría)'), (5, 1, 'Día Internacional del Trabajo'),
             (7, 25, 'Anexión del Partido de Nicoya'), (8, 2, 'Virgen de los Ángeles'), (8, 15, 'Día de la Madre'),
             (8, 31, 'Día de la Persona Negra y la Cultura Afrocostarricense'), (9, 15, 'Independencia Nacional'),
             (12, 1, 'Abolición del Ejército'), (12, 25, 'Navidad')]
    lista = [dict(fecha=iso(date(anio, m, d)), nombre=n) for m, d, n in fijos]
    lista.append(dict(fecha=iso(e - timedelta(days=3)), nombre='Jueves Santo'))
    lista.append(dict(fecha=iso(e - timedelta(days=2)), nombre='Viernes Santo'))
    return sorted(lista, key=lambda x: x['fecha'])

# --------------------------------------------------------------------- fusión

def fusionar(datos, nuevos, hoy):
    """Agrega o actualiza periodos. Conserva los recesos que ya estaban en un periodo existente."""
    cambios = []
    por_id = {p['id']: p for p in datos['periodos']}
    for p in nuevos:
        viejo = por_id.get(p['id'])
        if viejo is None:
            datos['periodos'].append(p); cambios.append(f"➕ Nuevo periodo: {p['nombre']}")
        else:
            p['recesos'] = viejo.get('recesos', p['recesos'])
            if {k: v for k, v in viejo.items()} != p:
                viejo.clear(); viejo.update(p); cambios.append(f"✏️ Fechas actualizadas: {p['nombre']}")
    datos['periodos'].sort(key=lambda p: (p['anio'], p['orden']))
    fer = {(f['fecha']) for f in datos['feriados']}
    anios = sorted({p['anio'] for p in nuevos} | {p['anio'] + 1 for p in nuevos if p['tipo'] == 'verano'})
    limite = max(max([h['fin'] for h in p['hitos']] + [p['lectivo']['fin']]) for p in nuevos)   # no más allá del último periodo
    agregados = [f for a in anios for f in feriados_de(a) if f['fecha'] not in fer and f['fecha'] <= limite]
    if agregados:
        datos['feriados'] = sorted(datos['feriados'] + agregados, key=lambda x: x['fecha'])
        cambios.append(f"➕ {len(agregados)} feriado(s) de ley agregados ({', '.join(str(a) for a in anios)})")
    if cambios:
        datos['version'] = hoy.strftime('%Y.%m.%d'); datos['actualizado'] = iso(hoy)
    return cambios

# ----------------------------------------------------------------------- red

def descargar(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'CalendarioTEC-actualizador/1.0'})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode('utf-8', 'replace')

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--html', help='archivo HTML local en vez de consultar el TEC')
    ap.add_argument('--anio', type=int, help='año de la página (con --html)')
    ap.add_argument('--json', default=JSON_PATH)
    ap.add_argument('--hoy', help='AAAA-MM-DD (solo para pruebas)')
    a = ap.parse_args()

    hoy = date.fromisoformat(a.hoy) if a.hoy else date.today()
    datos = json.load(open(a.json, encoding='utf-8'))
    ultimo = max(p['anio'] for p in datos['periodos'])

    if a.html:
        paginas = [(a.anio or ultimo + 1, open(a.html, encoding='utf-8').read())]
    else:
        paginas, errores = [], []
        for y in sorted({ultimo, ultimo + 1}):           # el año del último periodo y el siguiente
            url = URL_BASE.format(a=y, b=y + 1)
            try: paginas.append((y, descargar(url)))
            except urllib.error.HTTPError as e:
                (errores if e.code != 404 else []).append(f'{url}: HTTP {e.code}')
            except Exception as e:
                errores.append(f'{url}: {e}')
        if errores: print('Avisos de red:', *errores, sep='\n  ', file=sys.stderr)
        if not paginas:
            print('No hay página publicada todavía para el próximo año (o no hubo conexión).')
            return 1 if errores else 0

    nuevos = []
    for y, html in paginas:
        try:
            ext = extraer(html)
        except ValueError as e:
            print(f'ERROR al leer la página de {y}: {e}', file=sys.stderr); return 1
        for clave, d in ext.items():
            if clave[1] >= ultimo - 1:                   # no tocar historia antigua
                nuevos.append(construir_periodo(clave, d))

    cambios = fusionar(datos, nuevos, hoy)
    if not cambios:
        print('Sin cambios: el calendario ya está al día.'); _salida(False, ''); return 0
    with open(a.json, 'w', encoding='utf-8') as f:
        json.dump(datos, f, ensure_ascii=False, indent=2); f.write('\n')
    resumen = '\n'.join(cambios)
    print(resumen); _salida(True, resumen); return 0

def _salida(hay, resumen):
    out = os.environ.get('GITHUB_OUTPUT')
    if out:
        with open(out, 'a', encoding='utf-8') as f: f.write(f'cambios={"true" if hay else "false"}\n')
    if hay:
        with open(os.path.join(os.getcwd(), 'resumen-cambios.md'), 'w', encoding='utf-8') as f:
            f.write('Cambios detectados en el calendario del TEC:\n\n' + resumen +
                    '\n\n> Revise las fechas contra https://www.tec.ac.cr/calendario-institucional-academico antes de aprobar.\n'
                    '> Los feriados se calculan por ley y los recesos de Semana Santa se derivan de la fecha de Pascua; '
                    'las vacaciones colectivas no se leen de la página y deben revisarse a mano.\n')

if __name__ == '__main__':
    sys.exit(main())
