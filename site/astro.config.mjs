// @ts-check
import { defineConfig } from "astro/config";
import mdx from "@astrojs/mdx";
import { unified } from "@astrojs/markdown-remark";
import { remarkRepoLinks } from "./src/lib/remark-repo-links.mjs";
import rehypePreFocus from "./src/lib/rehype-pre-focus.mjs";
import rehypeAnchors from "./src/lib/rehype-anchors.mjs";

// The production URL comes from Vercel at build time; locally the preview server's address is used.
// A build on Vercel without it would publish localhost in canonical tags, the sitemap and robots.txt, so it stops.
if (process.env.VERCEL && !process.env.VERCEL_PROJECT_PRODUCTION_URL) {
  throw new Error("VERCEL_PROJECT_PRODUCTION_URL is not set: canonical URLs would point at localhost");
}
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
    processor: unified({ remarkPlugins: [remarkRepoLinks], rehypePlugins: [rehypeAnchors, rehypePreFocus] }),
    // Plain code blocks: syntax highlighting writes inline style attributes, which the CSP forbids.
    syntaxHighlight: false,
  },
  integrations: [mdx()],
  devToolbar: { enabled: false },
});
