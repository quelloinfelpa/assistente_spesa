// Prove del Markdown sicuro con le librerie vere di vendor/ e jsdom al posto del browser.
import assert from "node:assert/strict";
import { test } from "node:test";

import { JSDOM } from "jsdom";

import { rendiMarkdown } from "../../frontend/statico/markdown.js";
import { marked } from "../../frontend/statico/vendor/marked.esm.js";
import creaPurificatore from "../../frontend/statico/vendor/purify.es.mjs";

const finestra = new JSDOM("").window;
const dipendenze = { marked, purificatore: creaPurificatore(finestra) };
const rendi = (testo) => rendiMarkdown(testo, dipendenze);

function leggi(html) {
  const contenitore = finestra.document.createElement("div");
  contenitore.innerHTML = html;
  return contenitore;
}

test("elenchi, grassetto e tabelle", () => {
  const h = rendi("- **uno**\n- due\n\n1. a\n2. b\n\n| Nome | Sale |\n|---|--:|\n| X | 0,5 |\n");
  for (const pezzo of ["<ul>", "<strong>uno</strong>", "<ol>", "<table>", "<th>Nome</th>", '<td align="right">0,5</td>']) {
    assert.ok(h.includes(pezzo), `${pezzo} non trovato in ${h}`);
  }
});

test("titoli, citazioni, codice e corsivo", () => {
  const h = rendi("## Titolo\n\n> nota\n\n`a < b` e *corsivo* ~~no~~\n\n```\nx\n```\n\n---\n");
  for (const pezzo of ["<h2>Titolo</h2>", "<blockquote>", "<code>a &lt; b</code>", "<em>corsivo</em>", "<del>no</del>",
    "<pre><code>x", "<hr>"]) {
    assert.ok(h.includes(pezzo), `${pezzo} non trovato in ${h}`);
  }
});

test("un elenco numerato può partire da un altro numero", () => {
  assert.match(rendi("3. tre\n4. quattro"), /<ol start="3">/);
});

test("grassetto e corsivo scritti in HTML", () => {
  assert.match(rendi("<b>a</b> <i>b</i>"), /<b>a<\/b> <i>b<\/i>/);
});

test("un a capo resta un a capo", () => {
  assert.match(rendi("Grassi: 5 g\nSale: 1 g"), /Grassi: 5 g<br>Sale: 1 g/);
});

test("le citazioni numerate restano testo", () => {
  assert.equal(rendi("Limitare il sale [1] [2].").trim(), "<p>Limitare il sale [1] [2].</p>");
});

test("un elenco delle fonti in fondo non toglie le citazioni", () => {
  // Per il Markdown "[1]: x" sarebbe la definizione di un collegamento: la riga sparirebbe.
  const h = rendi("Meno sale [1] [2].\n\n[1]: CREA\n[2]: https://esempio.it/x");
  assert.ok(leggi(h).textContent.includes("Meno sale [1] [2]."), h);
  assert.ok(leggi(h).textContent.includes("[1]: CREA"), h);
  assert.ok(leggi(h).textContent.includes("[2]: https://esempio.it/x"), h);
});

test("una riga [n]: resta leggibile anche negli elenchi, nelle citazioni e nel codice", () => {
  for (const coda of ["- [1]: CREA", "- [1]: https://esempio.it/x", "1. [1]: CREA", "> [1]: CREA", "- a\n  - [1]: CREA",
    "[ 1 ]: CREA", "[fonte]: https://esempio.it/x"]) {
    const testo = leggi(rendi(`Meno sale [1].\n\nFonti:\n\n${coda}`)).textContent;
    assert.ok(testo.includes("Meno sale [1]."), `${coda}: ${testo}`);
    assert.ok(testo.includes(coda.slice(coda.indexOf("["))), `${coda}: ${testo}`);
  }
  assert.equal(leggi(rendi("```\n[1]: CREA\n```")).textContent.trim(), "[1]: CREA");
});

test("html malevolo neutralizzato", () => {
  for (const t of ["<script>x</script>", "<img src=x onerror=x>", "[a](javascript:x)", "<a href='data:text/html,x'>a</a>",
    "![i](http://x/y.png)", "<form><input></form>", "<p style='position:fixed'>x</p>", "<svg onload=x><script>y</script></svg>",
    "<math><mtext><table><mglyph><style><img src=x onerror=x>", "[a](JaVa&#x09;script:x)", "<a href='java&#10;script:x'>a</a>",
    "<b onclick=x onerror=x>a</b>", "![i](x\"onerror=\"x)"]) {
    const h = rendi(t);
    assert.doesNotMatch(h, /<script|<img|onerror=|onclick|onload|href="(javascript|data)|href="java|<form|<input|style=|<svg|<math/i, t);
  }
});

test("restano solo gli elementi e gli attributi ammessi", () => {
  const ammessi = new Set(["P", "BR", "HR", "H1", "H2", "H3", "H4", "H5", "H6", "STRONG", "EM", "B", "I", "DEL", "CODE", "PRE",
    "BLOCKQUOTE", "UL", "OL", "LI", "TABLE", "THEAD", "TBODY", "TR", "TH", "TD", "A"]);
  const attributi = new Set(["href", "target", "rel", "align", "start"]);
  const h = rendi("<iframe src=x></iframe><video src=x></video><button>b</button><style>p{}</style><link rel=x href=x>"
    + "<base href=x><meta http-equiv=refresh><object></object><embed><select><option>o</option></select><textarea>t</textarea>"
    + "<div>testo</div><p id=elenco class=x name=x data-x=1 aria-label=x role=x hidden title=x>paragrafo</p>\n\n[l](https://e.it \"titolo\")\n\n"
    + "```js\nx\n```\n\n- [x] latte\n");
  for (const elemento of leggi(h).querySelectorAll("*")) {
    assert.ok(ammessi.has(elemento.tagName), elemento.tagName);
    for (const nome of elemento.getAttributeNames()) {
      assert.ok(attributi.has(nome), `${elemento.tagName} ${nome}`);
    }
  }
  assert.ok(h.includes("testo") && h.includes("latte"), "il testo degli elementi tolti resta");
});

test("collegamenti esterni", () => {
  for (const t of ["[a](https://esempio.it/x)", "<a href='https://esempio.it/x' target=_self rel=opener>a</a>"]) {
    const a = leggi(rendi(t)).querySelector("a");
    assert.equal(a.getAttribute("href"), "https://esempio.it/x");
    assert.equal(a.getAttribute("target"), "_blank");
    assert.equal(a.getAttribute("rel"), "noopener noreferrer");
  }
});

test("indirizzo scritto nel testo", () => {
  assert.equal(leggi(rendi("vedi https://esempio.it/x")).querySelector("a").getAttribute("href"), "https://esempio.it/x");
});

test("un collegamento non http resta testo", () => {
  for (const t of ["[**nome**](/api/chat)", "[**nome**](//esempio.it)", "[**nome**](mailto:a@b.it)", "[**nome**](#x)",
    "[**nome**](javascript:x)", "[**nome**](ftp://x/y)", "<a><strong>nome</strong></a>"]) {
    assert.equal(rendi(t).trim(), "<p><strong>nome</strong></p>", t);
  }
});

test("due conversioni di seguito non si influenzano", () => {
  const prima = rendi("[a](https://esempio.it/x) **b**");
  rendi("[a](javascript:x)");
  assert.equal(rendi("[a](https://esempio.it/x) **b**"), prima);
});

test("testo vuoto o mancante", () => {
  for (const t of ["", null, undefined]) {
    assert.equal(rendi(t), "");
  }
});

test("se la conversione fallisce si mostra il testo, senza interpretarlo", () => {
  const rotto = { ...dipendenze, marked: { parse() { throw new Error("rotto"); } } };
  assert.equal(rendiMarkdown("<img src=x> & \"a\"\nb", rotto), "<p>&lt;img src=x&gt; &amp; &quot;a&quot;<br>b</p>");
});

test("senza un purificatore funzionante nessun HTML passa", () => {
  const spento = creaPurificatore({});
  assert.equal(spento.isSupported, false);
  assert.equal(rendiMarkdown("<script>x</script>", { marked, purificatore: spento }), "<p>&lt;script&gt;x&lt;/script&gt;</p>");
  const finto = { isSupported: false, sanitize: () => leggi("<script>x</script>") };
  assert.equal(rendiMarkdown("a", { marked, purificatore: finto }), "<p>a</p>");
});

test("un testo annidato all'eccesso non fa cadere la pagina", () => {
  const h = rendi("> ".repeat(20000) + "fine");
  assert.ok(h.includes("fine"));
});
