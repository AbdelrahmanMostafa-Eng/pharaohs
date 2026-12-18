// Keeps every id on a page unique when the repository's Markdown is rendered into it.
// 1. A heading that starts with an empty anchor (<a id="x"></a>, kept in the Markdown so links stay stable on
//    GitHub) takes that id itself, and the anchor is dropped: otherwise the page carries the id twice.
// 2. A document's title (its h1) gets an id prefixed "doc-": a page that embeds a document under its own section
//    heading (the trust page's Roadmap and Changelog) already uses the plain slug for that section.
const text = (node) => (node.type === "text" ? node.value : (node.children ?? []).map(text).join(""));
const slug = (s) => s.toLowerCase().trim().replace(/[^\p{L}\p{N}\s-]/gu, "").replace(/\s+/g, "-");
// At this stage raw HTML in the Markdown is still in "raw" nodes, the opening and closing tags apart, so the anchor
// is either an element or the pair of raw nodes <a id="x"> and </a>. Returns the id and the nodes to drop.
const anchor = (kids) => {
  const solid = kids.filter((c) => !(c.type === "text" && !c.value.trim()));
  const [a, b] = solid;
  if (a?.type === "element" && a.tagName === "a" && a.properties?.id && !a.properties?.href) return { id: String(a.properties.id), drop: [a] };
  const m = a?.type === "raw" ? /^<a id="([^"]+)">(<\/a>)?$/.exec(a.value.trim()) : null;
  if (!m) return null;
  if (m[2]) return { id: m[1], drop: [a] };
  return b?.type === "raw" && b.value.trim() === "</a>" ? { id: m[1], drop: [a, b] } : null;
};

const visit = (node) => {
  if (node.type === "element" && /^h[1-6]$/.test(node.tagName)) {
    const found = anchor(node.children ?? []);
    if (found) {
      node.properties = { ...node.properties, id: found.id };
      node.children = node.children.filter((c) => !found.drop.includes(c));
    } else if (node.tagName === "h1" && !node.properties?.id) {
      node.properties = { ...node.properties, id: `doc-${slug(text(node))}` };
    }
    return;
  }
  for (const child of node.children ?? []) visit(child);
};
export default function rehypeAnchors() {
  return (tree) => visit(tree);
}
