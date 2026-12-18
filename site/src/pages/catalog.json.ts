// The trimmed catalog index for the search island, served as a static file.
import catalog from "../data/catalog.json";
export const GET = () => new Response(JSON.stringify(catalog), { headers: { "Content-Type": "application/json" } });
