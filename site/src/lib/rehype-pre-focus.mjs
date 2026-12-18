// Code blocks in rendered Markdown can scroll sideways; a keyboard user must be able to reach them (WCAG 2.1.1).
const visit = (node) => {
  if (node.type === "element" && node.tagName === "pre") node.properties = { ...node.properties, tabIndex: 0 };
  for (const child of node.children ?? []) visit(child);
};
export default function rehypePreFocus() {
  return (tree) => visit(tree);
}
