# 05. Auditoría técnica: SOLVENS CORE / RBAC

**Proyecto:** NEURÍA / Motor Emantergia  
**Repositorio de origen:** `SolvensAmoris/solvens-core`  
**Commit auditado:** `62f86ed506568154cc885178e2e7e492354bc7bf`  
**Módulo:** `cosmos/security/rbac.py`  
**Fecha de auditoría:** 27 de noviembre de 2026  
**Estado:** auditoría del módulo RBAC concluida; integración no autorizada.

## 1. Objetivo y alcance

Determinar qué conceptos del módulo RBAC pueden contribuir a la arquitectura común de NEURÍA/StarkCore y qué mecanismos no deben heredarse sin rediseño.

Se realizó inspección estática y cuatro baterías dinámicas auxiliares, sin modificar el repositorio de origen. La suite existente se ejecutó en un entorno virtual independiente.

Esta auditoría no es una certificación integral del repositorio, ni demuestra la seguridad de todos sus consumidores o rutas de ejecución.

## 2. Línea base

- Commit fijado: `62f86ed506568154cc885178e2e7e492354bc7bf`.
- Suite existente: **132 passed, 30 warnings**.
- Entorno: Python 3.14.4.
- Resultado de suite: los casos existentes pasan; esto no demuestra ausencia de defectos ni autorización correcta en escenarios no cubiertos.

## 3. Hallazgos reproducidos

| ID | Hallazgo | Resultado observado |
|---|---|---|
| RBAC-01 | Escalada de rol sin autorización | Un usuario VIEWER pudo cambiar el rol de otro usuario a OWNER mediante `update_user_role()`. |
| RBAC-02 | Bypass de denegación explícita | ADMIN y OWNER pudieron ejecutar un workflow pese a figurar en `denied_users`. Ambas reproducciones corresponden a la misma causa estructural. |
| RBAC-03 | API key de usuario inactivo | `validate_api_key()` aceptó una clave cuyo usuario propietario estaba desactivado. |
| RBAC-04 | Scope administrativo excesivo | `admin:*` permitió la acción `billing:manage`. |
| RBAC-05 | Token de usuario inactivo | `validate_token()` aceptó un token asociado a un usuario desactivado. |
| RBAC-06 | Rol obsoleto en token | Un token emitido cuando el usuario era OWNER conservó ese rol después de degradarlo a VIEWER. |
| RBAC-07 | Registro de auditoría mutable | Modificar un objeto `AuditEntry` devuelto por `get_audit_log()` modificó el registro almacenado internamente. |

Los siete hallazgos anteriores fueron reproducidos por las baterías auxiliares. RBAC-02 fue probado con dos roles privilegiados, pero se contabiliza como una sola causa.

## 4. Observaciones estructurales y límites de evidencia

### 4.1 Consulta del registro de auditoría

`get_audit_log()` permite filtrar por `team_id` o `actor_id`, pero no recibe ni verifica la identidad y autoridad del solicitante. Esto evidencia que el método carece de autorización contextual propia. **No demuestra por sí solo** que un usuario autenticado de otro equipo haya conseguido acceder a registros ajenos en un flujo completo.

### 4.2 Aislamiento multi-tenant

Un escenario concreto de acceso cruzado a workflow fue rechazado. Ese resultado no demuestra aislamiento multi-tenant completo. Quedan pendientes pruebas sistemáticas de propiedad de recursos, equipos, ACL y consumidores.

### 4.3 Construcción de firma de tokens

El código usa SHA-256 sobre datos concatenados con el secreto y trunca el resultado a 16 caracteres hexadecimales. No implementa HMAC. La prueba básica de manipulación realizada fue rechazada; no se demostró una falsificación práctica. La construcción no debe considerarse un MAC criptográfico adecuado.

### 4.4 Validación de API keys

La validación de claves revocadas y expiradas funcionó en los escenarios probados. Sin embargo, la evaluación de scopes es una operación separada y no garantiza por sí misma que se hayan comprobado vigencia, revocación, estado del usuario y contexto del recurso. El contrato debe hacer obligatoria la secuencia completa.

### 4.5 Advertencias y configuración

Se observó un warning sobre generación de clave temporal durante pruebas. El módulo crea una instancia global al importarse, por lo que no debe atribuirse automáticamente ese warning a la instancia configurada por cada prueba. Debe verificarse el ciclo de inicialización antes de corregirlo.

## 5. Controles que sí funcionaron en los escenarios ejecutados

- API key revocada: rechazada.
- API key expirada: rechazada.
- Scope ordinario para `billing:manage`: rechazado.
- Escenario concreto de workflow entre equipos: rechazado.
- Firma de token manipulada: rechazada.
- Token expirado: rechazado.
- Token validado con secreto distinto: rechazado.

Son resultados limitados a las entradas y rutas probadas, no garantías generales.

## 6. Contratos de seguridad derivados

1. **REP ≠ STATE:** la representación de una credencial no determina el estado vigente de su titular.
2. **STATE ≠ PERMISO:** estar activo o tener un rol no concede automáticamente autoridad sobre una acción o recurso.
3. **VALID ≠ AUTHORIZED:** validar una firma, clave o estructura no equivale a autorizar una operación.
4. **Denegación de política prevalece:** ningún rol ordinario, incluido OWNER o ADMIN, puede omitir una denegación aplicable.
5. **Revocación administrativa ≠ bypass:** modificar una política o retirar una denegación requiere una autoridad específica, un procedimiento explícito y trazabilidad.
6. **Autoridad en vivo:** los permisos y roles se consultan desde el estado vigente; no se confía en una fotografía de privilegios guardada en el token.
7. **AUDIT ≠ TRUTH:** la inmutabilidad protege el registro frente a alteraciones posteriores; no demuestra que el evento registrado sea verdadero.

## 7. Requisitos de diseño para una futura implementación

Estos son requisitos propuestos, no código implementado ni controles ya verificados:

- Separar `verificar_credencial()` de `autorizar(actor, acción, recurso, contexto)`.
- Tokens con identificador de sujeto y claims temporales/audiencia; no incluir roles como fuente de autoridad.
- HMAC-SHA256 con digest completo, identificador de clave `kid` y estrategia documentada de rotación.
- Validar `iat`, `exp`, `aud` y demás claims definidos por el perfil del token.
- Usar `jti` como identificador único. Para anti-replay real se requiere además estado de consumo/revocación o una semántica de uso único; el claim por sí solo no impide replay.
- Consultar el estado actual del usuario, credencial, política, equipo y recurso antes de autorizar.
- Resolver denegaciones explícitas antes de cualquier concesión; definir por separado el procedimiento de administración de políticas.
- Limitar scopes por dominio y recurso. `admin:*` no debe convertirse implícitamente en `billing:manage`.
- Exponer eventos de auditoría como estructuras inmutables o copias defensivas; restringir escritura a una interfaz append-only.
- Separar integridad del evento, procedencia, evidencia de soporte y veracidad de la afirmación.

## 8. Extracción para NEURÍA / StarkCore

**CONSERVAR como conceptos:** catálogo de roles, equipos, scopes, ACL, expiración, revocación y eventos de auditoría.

**ADAPTAR:** representación de sujetos, credenciales y recursos; esquema de scopes; estructura de eventos.

**REDISEÑAR:** autorización contextual, validación de credenciales, precedencia de denegaciones, resolución multi-tenant, firma de tokens y acceso al registro histórico.

**NO HEREDAR como autoridad:** la implementación RBAC auditada en su estado actual.

## 9. Dictamen

El módulo aporta vocabulario y estructuras aprovechables, pero sus mecanismos de autorización no deben integrarse directamente como núcleo de seguridad.

La decisión es **conservar conceptos y evidencia; rediseñar contratos antes de implementar**. La futura versión StarkCore deberá superar pruebas unitarias, de contrato, adversariales y de integración que reproduzcan como regresiones los siete hallazgos RBAC-01 a RBAC-07.

**Regla de cierre:** `PASS ≠ PROOF OF SECURITY`.

---
Auditoría realizada sobre el commit indicado. Los hallazgos y límites aquí descritos no deben extrapolarse a código o versiones no examinadas.
