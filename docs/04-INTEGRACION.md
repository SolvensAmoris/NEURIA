# 04 - INTEGRACIÓN
### Cómo NEURÍA integra Emantergia sin modificarla

**Estado:** Documento de integración. No modifica el repo de Emantergia.  
**DAX base:** v4.5 congelada en `SolvensAmoris/emantergia`. No se toca.  
**DAX de integración:** v4.6 en `SolvensAmoris/NEURIA/src/dax-v4.6/`. Versión separada.

---

## 1. El problema que corrige esta integración

DAX v4.5 y Emantergia se peleaban en dos puntos. Esta integración los reconcilia sin reescribir Emantergia.

### Problema 1: El ciclo OBS

**DAX v4.5 decía:**

```python
if ciclo_es_OBS_puro(ciclo):
    raise ValueError  # INCOMPATIBLE
```

**Emantergia dice (p. 4-5):**

> Un DAG describe una representación particular de las relaciones, no necesariamente la estructura ontológica de aquello que representa. Desenrollar un ciclo en un DAG permite estudiar una secuencia de ocurrencias, pero no convierte el ciclo original en una estructura acíclica.
>
> El DAG evita que el círculo se muerda la cola en la representación; no elimina el cierre cíclico de la emantergia.

**Corrección en v4.6:**

Un ciclo OBS puro NO es error. Es recurrencia. Se pregunta qué tipo es:

| Tipo de ciclo OBS | Ejemplo | Acción en v4.6 |
|---|---|---|
| **RECURRENTE** | Ciclo del agua: agua → retención → liberación → agua | **Desenrollar.** `agua1 → retención1 → liberación1 → agua2...` No se elimina el cierre, solo se despliega para estudiarlo. |
| **ESTRUCTURAL** | Anillo de benceno: 6 carbonos cerrados | **Condensar como Super-Nodo cerrado.** No se corta el enlace de cierre. El cierre ES la forma. El anillo es el acorde, el recorrido es la melodía. |

Regla:

> Si es recurrente, se desenrolla. Si es estructural, se condensa. Nunca se truena por ser OBS.

### Problema 2: Persistencia falsa por clipping

**DAX v4.5 decía:**

`convergió = True` sin reportar cuánto se recortó.

**Entrelumbre dice:**

> Un valor constante puede representar estabilidad. También puede ser consecuencia de una limitación artificial del sistema.
>
> No debemos confundir persistencia con identidad.

**Evidencia declarada: Experimento Criptocromo.**

Motor original con clipping: 42 iteraciones, persistencia absoluta, pero recortó 8,907 de 10,080 valores (88.36%). Motor diagnóstico sin clipping: desbordamiento entre ticks 15-17. La persistencia era saturación, no identidad.

Estos valores se documentan como resultados reportados del experimento; su reproducción independiente corresponde a `test_criptocromo.py`.

**Corrección en v4.6 - Auditoría Entrelumbre:**

Todo `ejecutar_fijo()` debe reportar:

```python
{
    "convergencia": bool,
    "total_valores": int,
    "valores_recortados": int,
    "tasa_recorte": float,  # valores_recortados / total_valores
    "convergencia_real": bool
}
```

Regla Entrelumbre:

> Si `convergencia == True` y `tasa_recorte > 0.5`, entonces `convergencia_real = False`. Resultado: PERSISTENCIA FALSA. Es saturación, no identidad.

---

## 2. Mapa de conceptos: OBS / INF / PRED = Ver / Inferir / No saber

Entrelumbre define al observador así:

> El observador debe aprender a distinguir entre lo que ve, lo que infiere y aquello que todavía no puede conocer.

Eso es DAX:

| Entrelumbre | DAX | Definición |
|---|---|---|
| Lo que ve | **OBS** | Observado. Lo que el sensor captó. |
| Lo que infiere | **INF** | Inferido. Lo que se deduce de OBS. |
| Lo que todavía no puede conocer | **PRED** | Predicho. Lo que se adivina, no está autorizado a correr solo. |

Un observador que no distingue los 3 confunde REP con PERMISO. Ese es el bug de Pegasus, prompt injection y propaganda.

---

## 3. Orientar no es preceder

**Emantergia p. 6:**

> Orientar no es preceder. La voluntad orienta transformaciones; la precedencia ordena su descripción.

- **Precedencia:** Lo que hace DAX. Ordena la descripción. `A precede a B` = para describir B necesito haber considerado A.
- **Orientación:** Lo que hace la Voluntad / La Intención. Orienta transformaciones locales, sin dirección global.

DAX v4.6 hace precedencia. No pretende hacer orientación. La orientación la aporta La Intención (PERMISO). Por eso REP ≠ STATE ≠ PERMISO es el candado de DAX.

---

## 4. Qué NO hace esta integración

- NO modifica el README arquitectónico de Emantergia.
- NO modifica DAX v4.5.
- NO duplica el texto de Emantergia. Lo referencia.
- NO convierte un ciclo en acíclico ontológicamente. Solo lo despliega para estudiarlo.

---

## 5. Pruebas de v4.6

`src/dax-v4.6/` tiene pruebas propias, separadas de v4.5:

- `test_dax_v46.py`: prueba que el ciclo OBS recurrente se desenrolla, el ciclo OBS estructural se condensa, el ciclo INF se condensa y el ciclo PRED se rompe.
- `test_criptocromo.py`: prueba la auditoría Entrelumbre. Si `tasa_recorte > 0.5`, `convergencia_real = False` aunque el motor indique convergencia.

Si una prueba de v4.6 falla, no se toca v4.5. Se corrige aquí.

---

## 6. Cierre

NEURÍA es el cerebro. SOLVENS AMORIS es su sistema operativo. DAX v4.6 es el motor que ejecuta ese sistema operativo sin mentir. REP ≠ STATE ≠ PERMISO es el candado.

Emantergia queda intacta como archivo. NEURÍA avanza como taller.
