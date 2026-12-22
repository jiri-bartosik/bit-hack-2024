/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_URL?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}

// vue-material-design-icons ships no type declarations.
declare module "vue-material-design-icons/*.vue" {
  import type { DefineComponent } from "vue";
  const icon: DefineComponent<{ size?: number; fillColor?: string; title?: string }>;
  export default icon;
}
