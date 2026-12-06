// The few Node APIs the build and dist tests use, typed here so `astro check` passes without adding
// @types/node as a dependency (the same reason playwright.config.ts declares `process` itself).
// Each signature is a narrowed subset of the real Node one.

declare const process: { execPath: string; env: Record<string, string | undefined> };

declare module 'node:fs' {
  export function cpSync(source: string, destination: string, options?: { recursive?: boolean }): void;
  export function existsSync(path: string): boolean;
  export function mkdirSync(path: string, options?: { recursive?: boolean }): void;
  export function readdirSync(path: string): string[];
  export function readdirSync(path: string, options: { recursive: true }): string[];
  export function readFileSync(path: string, encoding: 'utf8' | 'latin1'): string;
  export function statSync(path: string): { size: number; isFile(): boolean };
  export function writeFileSync(path: string, data: string): void;
}

declare module 'node:child_process' {
  export function spawnSync(
    command: string,
    args: readonly string[],
    options: { cwd?: string; encoding: 'utf8'; env?: Record<string, string | undefined> },
  ): { status: number | null; stdout: string; stderr: string; error?: Error };
}

declare module 'node:path' {
  export function dirname(path: string): string;
  export function join(...paths: string[]): string;
}
