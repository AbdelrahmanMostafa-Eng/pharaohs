// Rewrite links in repository Markdown so they work on the site:
//   docs/<x>.md           -> /docs/<x>/
//   other repository file -> the file on GitHub
// The file being rendered is known from the vfile path, so relative links resolve correctly.
import path from "node:path";
import { fileURLToPath } from "node:url";

const REPO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../..");
export const GITHUB = "https://github.com/AbdelrahmanMostafa-Eng/pharaohs/blob/main/";

/** @param {string} url @param {string} from absolute path of the rendered file */
export function rewrite(url, from) {
  if (/^(?:[a-z]+:|#|\/)/i.test(url) || !from) return url;
  const [target, hash = ""] = url.split("#");
  const abs = path.resolve(path.dirname(from), target ?? "");
  const rel = path.relative(REPO, abs).split(path.sep).join("/");
  if (rel.startsWith("..")) return url;
  const anchor = hash ? `#${hash}` : "";
  if (rel.startsWith("docs/") && rel.endsWith(".md")) {
    return `/docs/${rel.slice(5, -3).toLowerCase()}/${anchor}`;
  }
  return `${GITHUB}${rel}${anchor}`;
}

export function remarkRepoLinks() {
  /** @param {any} tree @param {any} file */
  return (tree, file) => {
    const from = file?.path ? path.resolve(file.cwd ?? process.cwd(), file.path) : "";
    /** @param {any} node */
    const walk = (node) => {
      if ((node.type === "link" || node.type === "definition") && typeof node.url === "string") {
        node.url = rewrite(node.url, from);
      }
      // Claims ledger rows get an anchor (#claim-c-002) so every figure on the site can link to its row.
      if (node.type === "tableRow") {
        const first = node.children?.[0]?.children?.[0];
        if (first?.type === "text" && /^C-\d{3}$/.test(first.value)) {
          node.data = { ...(node.data ?? {}), hProperties: { id: `claim-${first.value.toLowerCase()}` } };
        }
      }
      if (Array.isArray(node.children)) node.children.forEach(walk);
    };
    walk(tree);
  };
}
