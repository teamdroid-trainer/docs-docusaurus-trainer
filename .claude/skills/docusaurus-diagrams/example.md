# Example requests

Natural requests (agents with skill support activate the skill automatically):

```text
Añade un diagrama de secuencia del flujo de login con Keycloak a la sección de seguridad.
```

```text
Convierte los diagramas Mermaid de la sección de Kafka a Archify.
```

Resulting steps:

```bash
npm run diagrams:new -- keycloak/login-oidc sequence "Login OIDC con Keycloak"
# author diagrams/keycloak/login-oidc.sequence.json
npm run diagrams:build -- keycloak/login-oidc
```

```mdx
<ArchifyDiagram id="keycloak/login-oidc.sequence" minHeight={520} />
```
