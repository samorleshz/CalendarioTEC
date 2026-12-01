# Cómo se actualiza el Calendario TEC

## El recorrido completo

```
 TEC publica el calendario nuevo
 (tec.ac.cr/semestre-verano-AAAA-BBBB)
              │
              ▼   cada lunes (o botón «Run workflow»)
 ┌──────────────────────────────┐
 │ GitHub Actions lee la página │──── si la página cambió de formato ──► la ejecución sale en rojo
 │ y actualiza el archivo JSON  │                                        y GitHub le envía un correo
 └──────────────┬───────────────┘
                ▼
 Se abre un Pull Request  «Actualización del calendario TEC»
                │
                ▼   usted revisa las fechas y pulsa «Merge pull request»
 data/calendario-tec.json  ya es el nuevo
                │
                ▼   (GitHub Pages publica solo, en 1–2 minutos)
 La app, al abrirse con conexión, ve la versión nueva,
 agrega los periodos del año siguiente y muestra un aviso verde-azul.
```

**Lo único que hace usted cada año:** abrir el Pull Request y pulsar *Merge*. Nada más.

## Una sola vez: activar el permiso para el Pull Request

En GitHub: `Settings → Actions → General → Workflow permissions` →
marcar **Read and write permissions** y **Allow GitHub Actions to create and approve pull requests** → *Save*.

## Probarlo ahora mismo

`Actions → Actualizar calendario TEC → Run workflow`. Si el calendario ya está al día, termina en verde y no pasa nada.

## Qué lee y qué calcula

| Dato | De dónde sale |
|---|---|
| Inicio/fin de lecciones, preparación, evaluaciones finales, publicación y entrega de actas | Página oficial del TEC |
| Semana de finales y de reposición | Derivadas (mismo criterio que ya usaba la app) |
| Feriados de ley | Se calculan (fechas fijas + Jueves/Viernes Santo según la Pascua) |
| Receso de Semana Santa | Se calcula (lunes a viernes de la Semana Mayor) |
| Vacaciones colectivas (medio año, fin de año) | **No vienen en la página**: hay que cargarlas a mano en `data/calendario-tec.json`, sección `vacaciones` |

## Si algo sale mal

- **Ejecución en rojo:** el TEC cambió el formato de la página. Los datos no se tocaron. Pegue el error en un chat con ClaudIA y se ajusta `scripts/actualizar_calendario.py`.
- **Plan B manual:** en la app, `Ajustes → Editar periodos`.
- **Probar el lector en su computadora:** `python scripts/tests/test_actualizador.py`.

## Qué pasa en cada dispositivo

- La app compara la versión del archivo con la última aplicada. Si es más nueva, agrega los periodos que falten y corrige los que **usted no haya editado a mano**; los editados se respetan.
- Sin conexión sigue funcionando con lo guardado.
- Si algo queda raro: `Ajustes → Copia de seguridad → Restaurar datos originales`.
