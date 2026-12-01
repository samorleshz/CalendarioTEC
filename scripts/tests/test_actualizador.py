"""Pruebas del actualizador. Ejecutar:  python scripts/tests/test_actualizador.py"""
import json, os, shutil, subprocess, sys, tempfile
AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(os.path.dirname(AQUI))
SCRIPT = os.path.join(RAIZ, 'scripts', 'actualizar_calendario.py')
ORIG = os.path.join(RAIZ, 'data', 'calendario-tec.json')

def correr(fixture, anio, base=ORIG, hoy='2026-12-01'):
    tmp = tempfile.mkdtemp(); j = os.path.join(tmp, 'c.json'); shutil.copy(base, j)
    r = subprocess.run([sys.executable, SCRIPT, '--html', os.path.join(AQUI, fixture), '--anio', str(anio), '--json', j, '--hoy', hoy],
                       capture_output=True, text=True, cwd=tmp)
    return r, json.load(open(j, encoding='utf-8')), j

fallos = 0
def check(cond, msg):
    global fallos
    print(('  ok  ' if cond else '  FALLA ') + msg); fallos += 0 if cond else 1

# 1) La página 2026 debe reproducir lo que ya tiene el JSON. Única diferencia esperada: al II Semestre 2026 le
#    faltaba el hito «Publicación de actas» (20-11-26) que sí aparece en la página oficial.
r, d, _ = correr('fixture_2026.html', 2026)
orig = json.load(open(ORIG, encoding='utf-8'))
check(r.returncode == 0, 'fixture 2026: salida 0')
check('actualizadas: I Semestre 2026' not in r.stdout, 'fixture 2026: I Semestre 2026 queda idéntico')
n_antes = next(p for p in orig['periodos'] if p['id'] == '2026-2')['hitos']
n_desp = next(p for p in d['periodos'] if p['id'] == '2026-2')['hitos']
extra = [h for h in n_desp if h not in n_antes]
check(len(extra) == 1 and extra[0]['clave'] == 'publicacion' and extra[0]['inicio'] == '2026-11-20' and all(h in n_desp for h in n_antes),
      'fixture 2026: II Semestre 2026 solo gana el hito «publicacion» del 20-11-26')

# 2) La página 2027 agrega 3 periodos y feriados
r, d, j = correr('fixture_2027.html', 2027)
ids = [p['id'] for p in d['periodos']]
check(r.returncode == 0 and ids[-3:] == ['2027-1', '2027-2', '2027-3'], f'fixture 2027: periodos {ids[-4:]}')
p1 = next(p for p in d['periodos'] if p['id'] == '2027-1')
check(p1['lectivo'] == {'inicio': '2027-02-15', 'fin': '2027-06-12'}, 'I-2027 lectivo')
check(p1['recesos'] and p1['recesos'][0]['inicio'] == '2027-03-22' and p1['recesos'][0]['fin'] == '2027-03-26', 'Semana Santa 2027 = 22–26 marzo')
fer = {f['fecha']: f['nombre'] for f in d['feriados']}
check(fer.get('2027-03-25') == 'Jueves Santo' and fer.get('2027-12-25') == 'Navidad', 'feriados 2027 (Jueves Santo, Navidad)')
check(d['version'] == '2026.12.01', 'versión nueva = fecha de hoy')

# 3) Variante con rangos en una sola celda produce lo mismo
r2, d2, _ = correr('fixture_2027_b.html', 2027)
check(r2.returncode == 0 and d2['periodos'] == d['periodos'], 'variante B (rangos «a») da el mismo resultado')

# 4) Segunda corrida sobre lo ya actualizado → sin cambios (idempotente)
r3, _, _ = correr('fixture_2027.html', 2027, base=j)
check('Sin cambios' in r3.stdout, 'idempotente: segunda corrida sin cambios')

# 5) Página rota → error claro, sin tocar el JSON
tmp = tempfile.mkdtemp(); open(os.path.join(tmp, 'x.html'), 'w').write('<html><body><p>nada</p></body></html>')
j2 = os.path.join(tmp, 'c.json'); shutil.copy(ORIG, j2); antes = open(j2).read()
r4 = subprocess.run([sys.executable, SCRIPT, '--html', os.path.join(tmp, 'x.html'), '--anio', '2027', '--json', j2], capture_output=True, text=True)
check(r4.returncode == 1 and open(j2).read() == antes, 'página sin tabla → error (código 1) y JSON intacto')

print('\nRESULTADO:', 'TODO BIEN' if not fallos else f'{fallos} fallo(s)')
sys.exit(1 if fallos else 0)
