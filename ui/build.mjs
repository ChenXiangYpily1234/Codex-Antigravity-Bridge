import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import * as esbuild from "esbuild";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const distDir = path.join(__dirname, "dist");
fs.mkdirSync(distDir, { recursive: true });

const mcpValidationLocale = {
  name: "mcp-validation-locale",
  setup(build) {
    build.onLoad({ filter: /[\\/]zod[\\/]v4[\\/]locales[\\/]index\.js$/ }, async ({ path: filename }) => {
      const source = await fs.promises.readFile(filename, "utf8");
      // The embedded SDK uses Zod's default English validation messages. The UI translations are separate.
      const english = source.match(/^export\s*\{\s*default as en\s*\}\s*from\s*["']\.\/en\.js["'];?$/m);
      if (english) return { contents: english[0], resolveDir: path.dirname(filename) };
    });
  },
};

async function buildSingleHtml(entryFile, title, outFile) {
  const res = await esbuild.build({
    entryPoints: [path.join(__dirname, "src", entryFile)],
    bundle: true,
    format: "esm",
    minify: true,
    write: false,
    target: ["es2022"],
    plugins: [mcpValidationLocale],
  });

  const jsCode = res.outputFiles[0].text.replaceAll("</script>", "<\\/script>");
  const html = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>${title}</title>
</head>
<body>
<div id="app"></div>
<script type="module">
${jsCode}
</script>
</body>
</html>
`;
  const target = path.join(distDir, outFile);
  fs.writeFileSync(target, html, "utf-8");
  console.log(`Built ${outFile} (${Buffer.byteLength(html, "utf-8")} bytes)`);
}

await buildSingleHtml("card.ts", "Codex", "card.html");
await buildSingleHtml("sidebar.ts", "Codex Status", "sidebar.html");
await buildSingleHtml("dashboard.ts", "Codex Monitor", "dashboard.html");
