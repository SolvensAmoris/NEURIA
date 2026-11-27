# StarkCore Security v2

Prototipo ejecutable de referencia para `docs/06-DISENO-STARKCORE-V2.md`.

Implementa HMAC-SHA256 con serialización canónica, claims obligatorios, rotación ACTIVE/VERIFY_ONLY/REVOKED, anti-replay opt-in para tokens de un solo uso, resolución de estado vigente, autorización fail-closed por permiso y ACL específicos, denegación explícita y registros inmutables por interfaz.

## Límites de despliegue

Este commit NO es una implementación de producción certificada.

- `ReplayCache` es local al proceso. Producción requiere almacenamiento compartido con consumo atómico y TTL.
- `AuditLog` es append-only por interfaz pero en memoria. Producción requiere persistencia durable y protección contra truncamiento.
- Principales y ACL residen en memoria. Producción requiere proveedor de estado autoritativo y consistencia definida.
- La verificación de credencial y lectura de estado deben protegerse contra carreras de revocación.
- El formato SCV2 es propio, no JWT.
- Los tests usan secretos ficticios. No guardar secretos reales en Git.

## Ejecutar

```bash
PYTHONPATH=src/starkcore-security python -m unittest discover -s tests/starkcore-security -p "test_*.py" -v
```
