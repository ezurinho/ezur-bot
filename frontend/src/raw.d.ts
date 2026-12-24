declare module "*?raw" {
  const content: string;
  export default content;
}

declare module "node:fs" {
  export function readFileSync(path: string, encoding: string): string;
}

declare module "node:path" {
  export function resolve(...parts: string[]): string;
}

declare const process: { cwd(): string };
