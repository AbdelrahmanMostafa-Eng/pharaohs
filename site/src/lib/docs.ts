import { getCollection, type CollectionEntry } from "astro:content";

export type Doc = { id: string; title: string; group: string; kind: "docs" | "pages"; entry: CollectionEntry<"docs"> | CollectionEntry<"pages"> };

const titleOf = (body: string | undefined, id: string) =>
  body?.match(/^#\s+(.+)$/m)?.[1]?.replace(/[`*]/g, "").trim() ?? id.split("/").pop()!;

const GROUPS: Record<string, string> = {
  "": "Guides", architecture: "Architecture", concepts: "Architecture", evaluation: "Evaluation", governance: "Governance",
  security: "Security", skills: "Skills", release: "Release", plans: "Plans and decisions",
};

export async function allDocs(): Promise<Doc[]> {
  const docs = (await getCollection("docs")).map((entry) => {
    const folder = entry.id.includes("/") ? entry.id.split("/")[0]! : "";
    return { id: entry.id, title: titleOf(entry.body, entry.id), group: GROUPS[folder] ?? folder, kind: "docs" as const, entry };
  });
  const pages = (await getCollection("pages")).map((entry) => ({
    id: entry.id, title: entry.data.title, group: "Method", kind: "pages" as const, entry,
  }));
  return [...pages, ...docs].sort((a, b) => a.title.localeCompare(b.title));
}

export const GROUP_ORDER = ["Method", "Guides", "Architecture", "Governance", "Security", "Evaluation", "Skills", "Release", "Plans and decisions"];
