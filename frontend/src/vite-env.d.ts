/// <reference types="vite/client" />

declare namespace NodeJS {
  interface ProcessEnv {
    [key: string]: string | undefined;
  }
  interface Timeout {}
}

interface EventTarget {
  value?: string;
  checked?: boolean;
}
