// @ts-check
import { defineConfig } from "astro/config";
import mdx from "@astrojs/mdx";
import { unified } from "@astrojs/markdown-remark";
import { remarkRepoLinks } from "./src/lib/remark-repo-links.mjs";
import rehypePreFocus from "./src/lib/rehype-pre-focus.mjs";

// The production URL comes from Vercel at build time; locally the preview server's address is used.
const site = process.env.VERCEL_PROJECT_PRODUCTION_URL
  ? `https://${process.env.VERCEL_PROJECT_PRODUCTION_URL}`
  : "http://localhost:4321";

export default defineConfig({
  site,
  output: "static",
  trailingSlash: "always",
  compressHTML: true,
  build: { inlineStylesheets: "never", format: "directory" },
  // No inline scripts: the CSP forbids them. Every processed script ships as a file.
  vite: { build: { assetsInlineLimit: 0 } },
  markdown: {
    processor: unified({ remarkPlugins: [remarkRepoLinks], rehypePlugins: [rehypePreFocus] }),
    // Plain code blocks: syntax highlighting writes inline style attributes, which the CSP forbids.
    syntaxHighlight: false,
  },
  integrations: [mdx()],
  devToolbar: { enabled: false },
});
