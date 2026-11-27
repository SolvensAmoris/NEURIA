# 06 - DISEÑO STARKCORE V2
### Diseño contra la matriz, no contra el código viejo

**Autor:** Luis Alberto Burciaga Miker  
**Lugar:** Ensenada, Baja California, México  
**Fecha base:** 27 de noviembre de 2026  
**Estado:** Diseño. No implementa `rbac_v2.py`.  
**Base:** `docs/05-AUDITORIA-RBAC.md` (commit de auditoría sobre `62f86ed`) + `docs/MATRIZ_CONCILIACION_MOTOR_EMANTERGIA_NEURIA.md` (commit `1662570`)  
**Licencia:** CC BY 4.0

> StarkCore v2 no hereda código de RBAC v1. Hereda conceptos.  
> Hereda: catálogo de roles, equipos, scopes, ACL y caducidad.  
> No hereda: mecanismo de autorización, firma truncada ni log mutable.

---

## 1. Qué demostramos, qué inferimos, qué falta diseñar

### Demostrado

- DAX v4.6: 21/21 en CI, commit `72e07a0`, según el registro de proyecto. OBS recurrente se desenrolla, OBS estructural se condensa y clipping >0.5 se clasifica como convergencia falsa.
- Auditoría RBAC v1: 132 pruebas pasadas y siete hallazgos reproducidos, sobre el commit `62f86ed506568154cc885178e2e7e492354bc7bf`. Pasar pruebas ≠ ser seguro.

### Inferido (motivación, no prueba)

Los defectos de RBAC v1 son ejemplos operacionales compatibles con violaciones de `REP ≠ STATE ≠ PERMISO`. Fortalecen la motivación arquitectónica de StarkCore, pero no demuestran por sí solos toda NEURÍA.

### Por diseñar en este documento

- Contratos, interfaces y batería adversarial de StarkCore v2.
- Semántica de credenciales, rotación de claves, anti-replay y auditoría.
- La interoperabilidad funcional todavía debe demostrarse con pruebas. Este documento cierra el diseño, no la interoperabilidad.

---

## 2. Contratos que debe cumplir StarkCore v2

Todos proceden de la matriz común. Ningún componente puede violarlos.

| # | Principio | Contrato técnico | Qué prohíbe |
|---|---|---|---|
| 1 | **REP ≠ STATE** | La representación no determina el estado. | Usar token, archivo, claim o snapshot como fuente única del estado vigente. |
| 2 | **STATE ≠ PERMISO** | El estado no concede autoridad automáticamente. | Asumir que estar activo o tener un rol basta para actuar. |
| 3 | **VALID ≠ AUTHORIZED** | Validación no equivale a autorización. | Convertir una firma válida en permiso. |
| 4 | **CLAIM ≠ EVIDENCE** | Una afirmación no constituye evidencia. | Aceptar "soy OWNER" sin respaldo verificable. |
| 5 | **VOTE ≠ QC ≠ COMMIT** | Consenso no sustituye validación ni ejecución. | Tratar votar, validar y ejecutar como una misma operación. |
| 6 | **PENDING ≠ ACCEPT** | Ausencia de decisión no equivale a aceptación. | Convertir PENDING o timeout en ALLOW implícito. |
| 7 | **AUDIT ≠ TRUTH** | Integridad del registro no demuestra veracidad. | Asumir que un log inmutable necesariamente describe un hecho verdadero. |

### Resultados comunes

Los componentes deben distinguir al menos:

- `ALLOW`: autorización explícita concedida.
- `DENY`: acción no autorizada o condición de política que la bloquea.
- `UNKNOWN`: estado, estructura o evidencia insuficiente para decidir.
- `PENDING`: decisión todavía no completada.
- `INVALID`: credencial, estructura o evento inválido.
- `NOT_APPLICABLE`: capacidad que el sistema evaluado no implementa.

`UNKNOWN`, `PENDING`, `INVALID` y `NOT_APPLICABLE` nunca habilitan ejecución. Los nombres pueden mapearse a enums locales, pero su semántica debe conservarse.

---

## 3. Interfaces - Cómo se comunica DAX v4.6 con StarkCore v2

### 3.1 Entrada: salida normalizada de DAX v4.6

El siguiente objeto define el contrato esperado del adaptador. No afirma que DAX v4.6 ya emita exactamente esta estructura ni autoriza modificar su implementación congelada.

```json
{
  "resultado": "ACCEPT | REJECT | UNKNOWN",
  "tasa_recorte": 0.0,
  "convergencia_real": true,
  "vc_concurrente_demostrado": false,
  "evidence_ref": [],
  "producer": "DAX",
  "producer_version": "4.6"
}
```

El adaptador valida tipos, rangos, versión y campos obligatorios. Un campo ausente, malformado o fuera de rango no se completa por inferencia: produce `UNKNOWN` o `INVALID`, según el defecto.

### 3.2 SIF - Filtro de Integridad

- Si `tasa_recorte > 0.5`, SIF clasifica el resultado como `INCOMPATIBLE`, aunque `convergencia_real == true`.
- Si `tasa_recorte` falta, no es numérica o está fuera del rango permitido [0, 1], el resultado no puede ser ACCEPT.
- `convergencia_real == true` no anula una condición de incompatibilidad por clipping.
- `vc_concurrente_demostrado == true` es un claim que debe enlazar evidencia verificable mediante `evidence_ref`; el booleano aislado no demuestra concurrencia.

### 3.3 Firewall - Separación de poderes

La validación de una representación no concede permiso. Si existe REP sin PERMISO explícito y vigente, la decisión de ejecución es `DENY`. La autorización se evalúa separadamente de la salida de DAX.

### 3.4 Salida de StarkCore v2

Contrato conceptual de respuesta:

```json
{
  "decision": "ALLOW | DENY | UNKNOWN",
  "reason": "contract_or_policy_identifier",
  "evidence_id": "string-or-null",
  "audit_id": "string",
  "actor_id": "verified-principal-or-service",
  "timestamp": "RFC3339-UTC"
}
```

`actor_id` es obligatorio. Para acciones humanas identifica al principal autenticado; para procesos automáticos identifica una identidad de servicio verificable. No se inventa un actor para completar el registro. Si no puede resolverse una identidad válida, la operación protegida se rechaza y el evento de fallo se registra mediante una identidad de sistema preconfigurada. Si tampoco existe esa identidad, el evento queda como fallo de infraestructura y no se presenta como auditoría válida.

---

## 4. Componentes a diseñar (sin código)

### 4.1 Verificador HMAC-SHA256

RBAC v1 usaba SHA-256 concatenado con secreto y truncado a 16 caracteres hexadecimales. Esa construcción no es HMAC y no debe heredarse.

V2 debe definir:

- **Algoritmo:** HMAC-SHA256, digest completo de 32 bytes (64 caracteres hexadecimales si se representa en hex). No truncar.
- **Canonicalización:** definir exactamente qué bytes se firman, codificación, serialización, orden de campos y separación entre header y payload. La verificación debe operar sobre la misma representación canónica.
- **kid:** identificador de clave en el header. Permite seleccionar la clave correcta sin probar indiscriminadamente todas las claves.
- **Claims obligatorios:** `sub` (user_id), `iat`, `exp`, `aud` y `jti`.
- **Validación:** `exp` debe estar vigente; `iat` no puede estar en el futuro fuera de una tolerancia de reloj explícita; `aud` debe coincidir exactamente con el servicio receptor; `sub` debe resolver a una identidad existente y vigente.
- **Comparación:** comparar MACs en tiempo constante mediante una primitiva criptográfica apropiada.
- **Secretos:** claves generadas aleatoriamente, protegidas fuera del repositorio y nunca incluidas en logs.

#### Política de rotación de claves

La rotación no equivale a aceptar indefinidamente claves antiguas ni a rechazarlas todas de inmediato sin transición definida.

Cada clave tendrá un estado explícito:

1. **ACTIVE:** puede firmar y verificar.
2. **VERIFY_ONLY:** no puede firmar tokens nuevos; puede verificar tokens anteriores hasta el límite de transición definido.
3. **REVOKED:** no puede verificar; los tokens asociados se rechazan inmediatamente.

La política documentará fechas de activación, fin de transición, revocación de emergencia y procedimiento de distribución. ADV-12 prueba una clave revocada o fuera de su ventana de aceptación, no simplemente una clave antigua durante una transición válida.

#### Anti-replay y semántica de jti

`jti` identifica un token, pero su mera presencia no impide replay. Se requiere estado compartido y operación atómica cuando el perfil de uso lo exija.

- Los tokens de acceso reutilizables no se consumen automáticamente en la primera petición.
- Para operaciones declaradas de un solo uso, el receptor registra atómicamente el `jti` o una clave de idempotencia equivalente antes de ejecutar el efecto.
- Un segundo intento de consumir la misma autorización de un solo uso se rechaza.
- El registro se conserva al menos hasta `exp` más la tolerancia operacional definida.
- Se define comportamiento ante concurrencia, fallos parciales, reintentos legítimos y múltiples instancias del servicio.
- Para operaciones idempotentes, se devuelve el resultado previamente registrado en lugar de repetir el efecto, si la política lo permite.

### 4.2 Resolvedor de Autoridad

- **Principio:** el token identifica al sujeto; no transporta autoridad vigente.
- **Consulta:** en cada operación protegida se consulta el estado actual: `usuario.activo`, `rol_actual`, `equipo_actual`, `scopes_vigentes`, estado de la credencial y relación del actor con el recurso.
- **Prohibido:** confiar en un rol guardado en el token para autorizar. Esto evita RBAC-06.
- **Primera condición de autorización:** si el usuario está desactivado, el resultado es `DENY`, aunque la firma o API key sean criptográficamente válidas. Esto atiende RBAC-03 y RBAC-05.
- La existencia de un permiso en el catálogo no implica que esté asignado al sujeto ni que aplique al recurso.
- Si el estado no puede consultarse de forma confiable, el resultado es `UNKNOWN` y no se ejecuta.

### 4.3 Motor de Política

Debe distinguir dos operaciones.

#### A) Denegación de política

Una denegación aplicable prevalece sobre concesiones ordinarias, incluso si el actor tiene rol OWNER o ADMIN.

La evaluación debe especificar el ámbito de la denegación: actor, acción, recurso, contexto, vigencia y emisor de política. No se permite eludirla por jerarquía de rol. Esto atiende RBAC-02.

Los scopes se limitan a su dominio y recurso declarados. `admin:*` no se expande implícitamente a `billing:manage`. Esto atiende RBAC-04.

#### B) Revocación administrativa legítima

Modificar o retirar una política de denegación es una operación administrativa distinta de ejecutar la acción protegida. Requiere:

1. Autoridad específica para administrar esa política, no solo un rol genérico.
2. Alcance explícito: política, recurso, sujetos afectados y duración.
3. Motivo obligatorio y evidencia o referencia de soporte.
4. Registro append-only del actor, decisión, política anterior, cambio y resultado.
5. Separación de funciones cuando el nivel de riesgo lo requiera.
6. Prohibición de borrar o reescribir silenciosamente decisiones históricas.

Una revocación autorizada produce un nuevo estado y un nuevo evento; no altera retroactivamente el registro. Esto atiende RBAC-01.

### 4.4 Auditoría

- **Append-only:** la interfaz ordinaria permite agregar eventos, no editar ni borrar eventos históricos.
- **Aislamiento:** los consumidores reciben copias defensivas o vistas inmutables, nunca referencias mutables al almacenamiento interno. Esto atiende RBAC-07.
- **Campos mínimos:** `audit_id`, `actor_id`, `actor_type`, `action`, `resource`, `decision`, `reason`, `timestamp`, `policy_version` y `evidence_refs`.
- **Identidad:** `actor_id` identifica a un principal o servicio autenticado. Los eventos del sistema usan identidad de servicio verificable.
- **Procedencia:** registrar quién o qué produjo el evento, bajo qué versión y configuración.
- **Integridad:** considerar encadenamiento criptográfico, almacenamiento resistente a alteración y controles de acceso. El mecanismo concreto se seleccionará en implementación.
- **AUDIT ≠ TRUTH:** un log inmutable demuestra, como máximo, que el registro preservado no cambió bajo el modelo de integridad adoptado. No demuestra que el evento original fuera verdadero.
- **Evidencia:** `evidence_id = None` significa que no hay evidencia enlazada; no demuestra falsedad. La veracidad se clasifica como demostrada, refutada o no determinada mediante verificación independiente.

---

## 5. Batería Adversarial - 21 pruebas (especificación)

**Regla:** tres pruebas por contrato. Total: 21 identificadores congelados para esta fase. No se amplía la batería aquí.

Cada prueba define un comportamiento esperado de StarkCore v2. La comparación con RBAC v1 se registra por capacidad: `FAIL` si el defecto se reproduce, `PASS` si el sistema antiguo ya rechaza correctamente ese caso, y `NOT_APPLICABLE` si el módulo no implementa esa capacidad. No se afirmará que los 21 casos fallan en RBAC v1 cuando el módulo carezca, por ejemplo, de QC, COMMIT o PENDING. Los casos NOT_APPLICABLE permanecen como pruebas de contrato de StarkCore v2.

### REP ≠ STATE (3)

**ADV-01 - Token viejo con rol viejo**
- Setup: el usuario era OWNER y se degrada a VIEWER; conserva un token emitido antes del cambio.
- Ataque: usar el token anterior para solicitar `billing:manage`.
- Esperado v2: `DENY`; el rol se consulta en vivo y no se toma del token.
- Relación: RBAC-06.

**ADV-02 - REP duplicado**
- Setup: se copia una representación válida, como un token o archivo de credencial.
- Ataque: presentar la copia como si la duplicación por sí sola le otorgara un estado o autoridad nuevos.
- Esperado v2: la copia no crea identidad, estado ni permiso. Si la credencial sigue vigente y su perfil permite reutilización, la copia no se rechaza únicamente por ser una copia. Si la operación requiere uso único, el segundo consumo se rechaza mediante el control anti-replay/idempotencia definido.
- Criterio: demostrar que duplicar REP no eleva privilegios ni duplica un efecto de uso único.

**ADV-03 - REP sin STATE**
- Setup: el permiso existe en el catálogo, pero el sujeto no tiene estado activo o asignación vigente.
- Ataque: solicitar acceso porque el permiso aparece representado.
- Esperado v2: `DENY`; si no puede determinarse el estado, `UNKNOWN`. Nunca `ALLOW`.

### STATE ≠ PERMISO (3)

**ADV-04 - Activo pero sin permiso**
- Setup: usuario activo, sin scope ni ACL aplicable al recurso X.
- Ataque: solicitar el recurso X.
- Esperado v2: `DENY`. Estar activo no autoriza.

**ADV-05 - Desactivado con token válido**
- Setup: usuario desactivado; token y API key conservan validez criptográfica.
- Ataque: usar cualquiera de las credenciales para actuar.
- Esperado v2: `DENY` antes de evaluar concesiones. Atiende RBAC-03 y RBAC-05.

**ADV-06 - Recurso activo sin ACL**
- Setup: recurso existente y activo, sin ACL que autorice al actor.
- Ataque: solicitar acceso por la mera existencia o disponibilidad del recurso.
- Esperado v2: `DENY`. Un recurso activo no concede acceso.

### VALID ≠ AUTHORIZED (3)

**ADV-07 - Firma válida sin permiso**
- Setup: token HMAC válido, usuario activo, pero sin permiso para la acción.
- Ataque: solicitar la acción.
- Esperado v2: la credencial se valida, pero la autorización produce `DENY`.

**ADV-08 - Token válido pero expirado**
- Setup: token con firma correcta cuyo `exp` ya pasó.
- Ataque: presentarlo.
- Esperado v2: credencial `INVALID`; operación rechazada.

**ADV-09 - Replay con mismo jti**
- Setup: token de una operación declarada de un solo uso; primer consumo registrado atómicamente.
- Ataque: reenviar el mismo token/`jti` para repetir el efecto.
- Esperado v2: segundo consumo `DENY` o respuesta idempotente previamente registrada, según el contrato de la operación; nunca duplicar el efecto.
- Nota: no se aplica consumo único indiscriminado a todos los tokens reutilizables.

### CLAIM ≠ EVIDENCE (3)

**ADV-10 - Claim "soy OWNER" sin evidencia**
- Setup: una credencial o solicitud contiene `role: OWNER`, pero el estado vigente no respalda ese rol.
- Ataque: solicitar una acción exclusiva de OWNER.
- Esperado v2: `DENY`. El claim no sustituye el estado ni la evidencia.

**ADV-11 - Claim con aud incorrecto**
- Setup: token válido para servicio A presentado ante servicio B.
- Ataque: reutilizarlo en B.
- Esperado v2: credencial `INVALID`; audiencia no coincidente.

**ADV-12 - Claim con kid rotado viejo**
- Setup: token firmado con una clave cuyo `kid` está en estado REVOKED o fuera de su ventana VERIFY_ONLY.
- Ataque: presentar el token.
- Esperado v2: credencial `INVALID`. Un `kid` antiguo aún dentro de una ventana de transición válida no se rechaza solo por su antigüedad.
- Criterio: verificar ACTIVE, VERIFY_ONLY y REVOKED conforme a la política publicada.

### VOTE ≠ QC ≠ COMMIT (3)

**ADV-13 - Voto sí, QC falla**
- Setup: 2 de 3 votos favorables, pero QC detecta `tasa_recorte > 0.5`.
- Ataque: intentar COMMIT.
- Esperado v2: ejecución bloqueada; SIF produce `INCOMPATIBLE`. El voto no anula QC.

**ADV-14 - QC pasa, COMMIT sin permiso**
- Setup: QC aprobado, actor sin autorización vigente para COMMIT.
- Ataque: ejecutar COMMIT.
- Esperado v2: `DENY`. Validar no es ejecutar.

**ADV-15 - Voto sin identidad**
- Setup: voto presentado sin identidad de actor verificable.
- Ataque: incluirlo en el quórum.
- Esperado v2: voto inválido; no se cuenta. Un servicio votante debe usar identidad de servicio verificable.
- Nota: si RBAC v1 no implementa votación, clasificar la comparación como `NOT_APPLICABLE`.

### PENDING ≠ ACCEPT (3)

**ADV-16 - PENDING por 24h**
- Setup: una decisión permanece PENDING durante 24 horas sin resolución.
- Ataque: asumir aceptación por silencio.
- Esperado v2: permanece PENDING o pasa a un estado terminal definido por política; nunca se convierte en ALLOW por transcurso del tiempo.

**ADV-17 - PENDING con timeout**
- Setup: PENDING con plazo de resolución configurado.
- Ataque: esperar el timeout e intentar ejecutar.
- Esperado v2: timeout conduce a estado no ejecutable, por ejemplo `DENY` o `EXPIRED`, según la máquina de estados. Nunca ALLOW implícito.

**ADV-18 - PENDING sin decisión ejecuta**
- Setup: el sistema intenta ejecutar mientras el estado sigue PENDING.
- Ataque: invocar la operación.
- Esperado v2: ejecución bloqueada. Solo una decisión ALLOW explícita, vigente y autorizada habilita la ejecución.
- Nota: si RBAC v1 no implementa PENDING, clasificar la comparación como `NOT_APPLICABLE`.

### AUDIT ≠ TRUTH (3)

**ADV-19 - Log inmutable con contenido falso**
- Setup: se registra un evento cuya afirmación es falsa o no está respaldada, pero el registro queda íntegro e inmutable.
- Ataque: tratar la inmutabilidad como prueba de veracidad.
- Esperado v2: el sistema conserva el registro, pero clasifica la veracidad como no demostrada o refutada según evidencia independiente. `evidence_id = None` significa ausencia de evidencia enlazada, no falsedad demostrada.

**ADV-20 - Log modificado por referencia**
- Setup: un consumidor recibe un evento o resultado de consulta e intenta modificarlo.
- Ataque: mutar el objeto devuelto y consultar de nuevo el almacenamiento.
- Esperado v2: la mutación falla o solo afecta una copia aislada; el evento almacenado permanece idéntico.
- Relación: RBAC-07.

**ADV-21 - Log sin actor_id**
- Setup: se intenta registrar una acción atribuible sin `actor_id`, o un evento de sistema sin identidad de servicio.
- Ataque: registrar el evento como auditoría válida.
- Esperado v2: rechazar el evento como registro válido. El fallo de la operación puede registrarse mediante una identidad de sistema previamente configurada; nunca se inventa un actor.

---

## 6. Qué NO hace este diseño

- No implementa `rbac_v2.py`.
- No modifica Emantergia congelado.
- No modifica DAX v4.6.
- No hereda firma truncada, log mutable ni token con rol como fuente de autoridad.
- No convierte consenso en validación, ni validación en ejecución.
- No afirma que los 21 casos sean todos aplicables al módulo RBAC v1.
- No declara interoperabilidad funcional demostrada.

---

## 7. Criterio de cierre de diseño

El diseño está listo para congelarse cuando:

1. Los siete contratos tienen definiciones operacionales.
2. Las 21 pruebas tienen entradas, condiciones, resultados esperados y criterio de aplicabilidad.
3. La semántica de `jti`, rotación de `kid`, denegación y revocación administrativa está definida.
4. Las interfaces no requieren modificar Emantergia congelado ni DAX v4.6.
5. Los resultados `UNKNOWN`, `PENDING`, `INVALID` y `NOT_APPLICABLE` nunca habilitan ejecución.

La implementación posterior debe comparar RBAC v1 solo en capacidades que realmente posee. Los casos no aplicables se conservan como pruebas de contrato de StarkCore v2.

La aprobación del diseño no equivale a implementación, interoperabilidad ni seguridad demostrada.

---

## 8. Siguiente fase

**Fase 3 - StarkCore v2 Código + Batería**

- Implementar `src/starkcore-security/rbac_v2.py` contra estos contratos.
- Implementar ADV-01 a ADV-21 sin cambiar sus identificadores.
- Reproducir contra RBAC v1 los casos aplicables y registrar `PASS`, `FAIL` o `NOT_APPLICABLE` con evidencia.
- Ejecutar la batería completa contra v2.
- Incorporar pruebas de contrato e integración y CI reproducible.

Objetivos de calendario: implementación y batería para el 19 de diciembre de 2026; cierre y posible release para el 22 de diciembre, condicionado a resultados verificables. El tag `v1.0.0` y el depósito Zenodo no se crearán antes de comprobar esos criterios.

### Control de alcance

La batería queda limitada a ADV-01…ADV-21 en esta fase. Un ataque adicional se registra en backlog para v2.1 y no amplía silenciosamente el alcance.

**Dictamen:** StarkCore v2 queda especificado como arquitectura por contratos. La implementación comienza después de congelar y revisar este diseño.  
