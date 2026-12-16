import type { SidebarsConfig } from '@docusaurus/plugin-content-docs';

// Visibilidad de los temas en producción.
//
// Un tema con `hiddenInProduction: true` se ve en `npm start`, pero `npm run build`
// lo deja fuera: sale del sidebar y sus páginas no se generan (la URL da 404).
// Para publicar un tema, cambia su valor a `false`.
//
// `docsDirs` son las carpetas de `docs/` que forman el tema.

export const topics = {
  tema01: { hiddenInProduction: false, docsDirs: ['backend-java-quarkus/01-fundamentos', 'api/msa-security', 'api/msa-audit'] },
  tema02: { hiddenInProduction: false, docsDirs: ['backend-java-quarkus/02-seguridad', 'api-reference'] },
  tema03: { hiddenInProduction: false, docsDirs: ['backend-java-quarkus/03-auditoria'] },
  tema04: { hiddenInProduction: false, docsDirs: ['backend-java-quarkus/04-persistencia-cache'] },
  tema05: { hiddenInProduction: false, docsDirs: ['backend-java-quarkus/05-resiliencia'] },
  tema06: { hiddenInProduction: false, docsDirs: ['backend-java-quarkus/06-event-driven-mfa'] },
  tema07: { hiddenInProduction: false, docsDirs: ['backend-java-quarkus/07-kafka'] },
  tema08: { hiddenInProduction: false, docsDirs: ['backend-java-quarkus/08-testing'] },
  tema09: { hiddenInProduction: false, docsDirs: ['backend-java-quarkus/09-patron-saga'] },
  tema10: { hiddenInProduction: false, docsDirs: ['backend-java-quarkus/10-saga-sesion-02'] },
  tema11: { hiddenInProduction: false, docsDirs: ['backend-java-quarkus/11-saga-sesion-03'] },
  tema12: { hiddenInProduction: false, docsDirs: ['backend-java-quarkus/12-saga-sesion-04'] },
  tema13: { hiddenInProduction: false, docsDirs: ['backend-java-quarkus/13-saga-sesion-05'] },
  tema14: { hiddenInProduction: false, docsDirs: ['backend-java-quarkus/14-saga-sesion-06'] },
  tema15: { hiddenInProduction: false, docsDirs: ['backend-java-quarkus/15-saga-sesion-07'] },
  tema16: { hiddenInProduction: false, docsDirs: ['backend-java-quarkus/16-saga-sesion-08'] },
  tema17: { hiddenInProduction: false, docsDirs: ['backend-java-quarkus/17-saga-sesion-09'] },
} satisfies Record<string, { hiddenInProduction: boolean; docsDirs: string[] }>;

export type TopicKey = keyof typeof topics;

// `docusaurus build` fija NODE_ENV=production antes de leer la configuración y los sidebars.
const isProduction = process.env.NODE_ENV === 'production';

export function isTopicHidden(key: TopicKey): boolean {
  return isProduction && topics[key].hiddenInProduction;
}

type SidebarItem = Extract<SidebarsConfig[string], unknown[]>[number];

/** El tema como lista: vacía si está oculto, para expandirla con `...` en el sidebar. */
export function topic(key: TopicKey, category: SidebarItem): SidebarItem[] {
  return isTopicHidden(key) ? [] : [category];
}

// Exclusiones por defecto del plugin de docs (GlobExcludeDefault de @docusaurus/utils):
// al definir `exclude` hay que repetirlas.
const DEFAULT_DOCS_EXCLUDE = [
  '**/_*.{js,jsx,ts,tsx,md,mdx}',
  '**/_*/**',
  '**/*.test.{js,jsx,ts,tsx}',
  '**/__tests__/**',
];

/** Globs para la opción `exclude` del plugin de docs: las carpetas de los temas ocultos. */
export function docsExclude(): string[] {
  const hidden = (Object.keys(topics) as TopicKey[])
    .filter(isTopicHidden)
    .flatMap((key) => topics[key].docsDirs.map((dir) => `${dir}/**`));
  return [...DEFAULT_DOCS_EXCLUDE, ...hidden];
}
