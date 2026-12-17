import { defineCollection } from "astro:content";
import { glob } from "astro/loaders";
import { z } from "astro/zod";
import canon from "./data/chambers.json";

// The repository's own Markdown, rendered where it lives. Nothing is copied into the site.
const docs = defineCollection({
  loader: glob({
    base: "../docs",
    pattern: "**/*.md",
    generateId: ({ entry }) => entry.replace(/\.md$/, "").toLowerCase(),
  }),
});

const repo = defineCollection({
  loader: glob({
    base: "..",
    pattern: [
      "CHANGELOG.md",
      "ROADMAP.md",
      "SECURITY.md",
      "hieroglyphics/ledger/SPEC.md",
      "hieroglyphics/weighing/METHOD.md",
    ],
    generateId: ({ entry }) => entry.replace(/\.md$/, "").toLowerCase(),
  }),
});

const canonPaths = canon.canon.skills.map((s) => s.path.replace(/^skills\//, ""));
const skills = defineCollection({
  loader: glob({
    base: "../skills",
    pattern: canonPaths,
    generateId: ({ entry }) => entry.replace(/\/SKILL\.md$/, ""),
  }),
  schema: z.object({ name: z.string().optional(), description: z.string().optional() }).passthrough(),
});

const pages = defineCollection({
  loader: glob({ base: "./src/content", pattern: "*.mdx" }),
  schema: z.object({ title: z.string(), description: z.string() }),
});

export const collections = { docs, repo, skills, pages };
