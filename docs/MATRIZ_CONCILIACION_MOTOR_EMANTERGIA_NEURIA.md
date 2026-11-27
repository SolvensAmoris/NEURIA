# Matriz común de conciliación: Motor Emantergia ↔ NEURÍA

**Versión:** 0.1  
**Fecha:** 27 de noviembre de 2026  
**Estado:** contrato de interfaces propuesto; integración pendiente  
**Regla de alcance:** no modifica el repositorio Emantergia ni DAX v4.6.

## 1. Propósito

Esta matriz define condiciones mínimas para que componentes y motores propios puedan interoperar dentro de NEURÍA sin fusionar sus implementaciones ni transferir autoridad de un motor a otro.

La matriz es un contrato arquitectónico. No afirma que todos los repositorios ya lo implementen ni que hayan superado las pruebas correspondientes.

## 2. Contratos transversales

| Principio | Contrato técnico | Condición de aceptación |
|---|---|---|
| `REP ≠ STATE` | La representación no determina el estado. | Ninguna credencial, archivo, claim o snapshot sustituye la consulta del estado vigente. |
| `STATE ≠ PERMISO` | El estado no concede autoridad automática. | La autorización requiere sujeto, acción, recurso, contexto y política aplicable. |
| `VALID ≠ AUTHORIZED` | Validación no equivale a autorización. | La validez de formato, firma o evidencia nunca concede permiso por sí sola. |
| `CLAIM ≠ EVIDENCE` | Una afirmación no constituye evidencia. | Cada claim debe enlazar evidencia verificable o permanecer como no demostrado. |
| `VOTE ≠ QC ≠ COMMIT` | Consenso no sustituye control de calidad ni ejecución. | Cada etapa tiene resultado, autoridad y evidencia separados. |
| `PENDING ≠ ACCEPT` | Ausencia de decisión no equivale a aceptación. | Estados incompletos o ambiguos no se convierten en PASS/ACCEPT. |
| `AUDIT ≠ TRUTH` | Integridad del registro no demuestra veracidad. | Se preservan procedencia, integridad y evidencia de soporte como propiedades distintas. |

### Resultados comunes

Los motores deben distinguir al menos:

- `ACCEPT`: contrato satisfecho con evidencia suficiente.
- `REJECT`: condición contradicha o incumplida de forma demostrable.
- `UNKNOWN`: estructura, estado o evidencia insuficiente para decidir.
- `PENDING`: decisión aún no completada.

No convertir `UNKNOWN` ni `PENDING` en aceptación implícita. Los nombres pueden mapearse a enums locales, pero la semántica debe conservarse.

## 3. Dominios de interfaz

| Dominio | Entrada mínima | Salida mínima | Regla de integración |
|---|---|---|---|
| Identidad y representación | identificador, emisor, tipo, versión | identidad resuelta o UNKNOWN | No confundir identificador con sujeto autorizado. |
| Estado y transiciones | estado actual, evento, precondiciones | transición y evidencia | Transiciones explícitas; estado vigente consultable. |
| Autoridad y permisos | actor, acción, recurso, contexto, política | ALLOW / DENY / UNKNOWN | DENY prevalece; validez no implica permiso. |
| Integridad y evidencia | objeto, digest, procedencia, evidencia | integridad y suficiencia separadas | Hash no equivale a atestación ni a verdad. |
| Memoria y persistencia | evento, versión, fuente, alcance | registro recuperable y procedencia | Persistencia no demuestra identidad ni continuidad semántica. |
| Coordinación de agentes | propuesta, actor, voto, QC | decisión por etapa | VOTE, QC y COMMIT permanecen separados. |
| Ejecución y contención | operación, autorización, límites | resultado, efectos y trazas | No ejecutar desde una lectura o claim sin permiso. |
| Auditoría y trazabilidad | actor, acción, recurso, decisión, evidencia | evento append-only | Integridad del log no certifica veracidad del contenido. |

## 4. Interfaz propuesta: DAX v4.6 → SIF / StarkCore

Esta sección fija un **contrato de integración propuesto**. No afirma que DAX v4.6 ya emita exactamente este objeto ni autoriza modificar su implementación congelada.

### 4.1 Salida normalizada propuesta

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

Los campos numéricos y booleanos deben validarse por tipo y rango. `evidence_ref` debe permitir rastrear la evidencia de origen. Si falta un campo obligatorio o es inválido, el consumidor no debe inferir aceptación.

### 4.2 Reglas del consumidor

- Si `tasa_recorte > 0.5`, SIF clasifica el resultado como `INCOMPATIBLE`, aunque el productor declare convergencia.
- Si `tasa_recorte` falta, no es numérica o está fuera de rango, el resultado es `UNKNOWN`, no PASS.
- `convergencia_real = true` no anula una condición de incompatibilidad por clipping.
- `vc_concurrente_demostrado` solo puede ser true si existe evidencia verificable vinculada. Un booleano aislado es un claim, no la demostración.
- Firewall/StarkCore no concede ejecución por el mero hecho de que DAX haya producido un resultado válido.
- Si existe una representación (`REP`) sin autorización explícita (`PERMISO`), la decisión de ejecución es `DENY`.

## 5. Interfaz de autorización para StarkCore

Separar, como mínimo, dos operaciones:

1. `verify_credential(credential, expected_context)`: verifica estructura, firma, emisor, claims temporales y audiencia. No autoriza una acción.
2. `authorize(actor, action, resource, context)`: consulta estado vigente, política, alcance, propiedad y denegaciones; produce ALLOW, DENY o UNKNOWN con motivo y evidencia.

### Perfil de token propuesto

- `sub` o `user_id`: sujeto; no rol.
- `kid`: identificador de clave para rotación.
- `iat`, `exp`, `aud`: emisión, expiración y audiencia.
- `jti`: identificador único del token.

HMAC-SHA256 con digest completo es el perfil criptográfico propuesto para tokens simétricos. La rotación de claves y el manejo de secretos son obligatorios. `jti` por sí solo no evita replay: se requiere almacenamiento/consulta de consumo, revocación o una política de uso único apropiada.

### Política de denegación

- Una denegación de política aplicable prevalece sobre cualquier concesión de rol.
- OWNER y ADMIN no eluden una denegación ordinaria.
- Cambiar o revocar una política requiere un procedimiento administrativo separado, autorizado, explícito y auditable.
- Un scope solo tiene autoridad dentro de su dominio y recurso declarados. No expandir `admin:*` a otros dominios como `billing:manage`.

## 6. Matriz inicial de extracción de repositorios propios

Esta tabla consolida evidencia disponible de auditorías y descripciones previas. No sustituye una nueva inspección de cada HEAD. Los elementos no verificados quedan expresamente pendientes.

| Fuente | Aporte candidato | Decisión inicial | Límite / trabajo pendiente |
|---|---|---|---|
| Emantergia | Modelo conceptual de recurrencia, fases y representación DAG | PRESERVAR / ADAPTAR POR ADAPTADOR | Repositorio congelado; no modificar. |
| NEURÍA / DAX v4.6 | Motor DAX de integración y experimentos de clipping/convergencia | PRESERVAR / EXPONER CONTRATO | 21/21 CI y commit `72e07a0` son referencias de estado aportadas para esta matriz; verificar workflow/commit al ejecutar integración. No modificar v4.6 en esta fase. |
| solvens-core / RBAC | Roles, equipos, scopes, ACL, expiración, revocación, eventos | CONSERVAR CONCEPTOS; REDISEÑAR MECANISMOS | Siete hallazgos reproducidos; ver `05-AUDITORIA-RBAC.md`. |
| StarkCore (prototipos previos) | Separación de autorización, integridad, evidencia y contención | REDISEÑAR CONTRATOS; AISLAR PROTOTIPOS | SAT/DPLL y BFS pueden ser herramientas auxiliares, no autoridades. Simulaciones de consenso y contadores no acreditan consenso ni comprensión. Revalidar HEAD y artefactos antes de extraer. |
| -Cosmos- | Tipos de nodo, grafo de flujo, matriz de permisos de flujo, errores topológicos/semánticos | CONSERVAR PRIMITIVAS CANDIDATAS; AISLAR MOTOR | Auditoría previa señaló límites geométricos, numéricos y de recorridos; repetir pruebas antes de reutilizar. No fusionar el motor completo. |
| SIF | Evaluación de condiciones, precondiciones y postcondiciones | REDISEÑAR VERIFICADOR | Auditoría previa identificó excepciones por estructuras malformadas y rutas que podían producir PASS incorrecto; contrato requerido: estructura inválida → UNKNOWN. |
| MIOD / SwaT | Invariantes, error, discrepancias y transformaciones | MANTENER COMO MOTOR DE INVESTIGACIÓN | No convertir hipótesis o resultados de investigación en autoridad operacional sin especificación y preregistro aplicable. |
| AION | Coordinación determinista y tolerancia a fallos | AISLAR; INTEGRAR POR CONTRATO | Métricas históricas no sustituyen pruebas de protocolo, modelo de amenaza y evidencia reproducible de la versión candidata. |
| GIE / DIE / Witness Lattice | Testigos, separación de etapas y trazabilidad | ADAPTAR COMO CAPAS | Definir formato de evidencia, independencia de testigos, autoridad y límites de confianza. |

**Clasificaciones:** CONSERVAR, ADAPTAR, REDISEÑAR, AISLAR, DESCARTAR. Son decisiones de extracción, no juicios sobre el valor global de cada proyecto.

## 7. Pruebas obligatorias para aceptar un motor

1. Pruebas unitarias de sus invariantes locales.
2. Pruebas de contrato de entrada/salida y versiones.
3. Pruebas adversariales de estructura malformada, estado obsoleto, replay, privilegios y denegaciones.
4. Pruebas de integración con al menos un consumidor real.
5. Pruebas de regresión que reproduzcan defectos conocidos.
6. Trazabilidad entre resultado, evidencia, versión del motor y configuración.
7. CI reproducible, con dependencias y entorno declarados.

Un motor que no cumpla el contrato queda aislado; no se integra por compatibilidad nominal.

## 8. Límites de esta fase

- No se implementa StarkCore v2.
- No se modifica Emantergia congelado.
- No se modifica DAX v4.6.
- No se declara que todos los repositorios hayan sido re-auditados en su HEAD actual.
- La matriz no demuestra interoperabilidad todavía; define qué deberá demostrarse.

## 9. Criterio de cierre

La fase de interfaces queda documentalmente cerrada cuando los contratos anteriores estén versionados. La integración funcional solo se considerará cerrada después de pruebas de contrato, adversariales y end-to-end.

**Principio rector:** cada motor conserva su autonomía; la interoperabilidad se demuestra mediante contratos y evidencia, no por semejanza de nombres o conceptos.
