// Parse @file:/@folder:/@url:/@git: context references out of a prompt
// (SHIP_PRD_V2 §13.4). The chips are shown to the user; the raw prompt is still
// sent to the backend, which owns actually resolving the references.

export type ContextRef = {
  kind: "file" | "folder" | "url" | "git";
  value: string;
  raw: string;
};

const REF_RE = /@(file|folder|url|git):(\S+)/g;

export function parseRefs(prompt: string): ContextRef[] {
  const refs: ContextRef[] = [];
  for (const m of prompt.matchAll(REF_RE)) {
    refs.push({
      kind: m[1] as ContextRef["kind"],
      value: m[2],
      raw: m[0],
    });
  }
  return refs;
}

const ICON: Record<ContextRef["kind"], string> = {
  file: "📄",
  folder: "📁",
  url: "🔗",
  git: "🌿",
};

export function refIcon(kind: ContextRef["kind"]): string {
  return ICON[kind];
}
