const select = document.getElementById("node");
const view = document.getElementById("view");
const parent = document.getElementById("parent");
const status = document.getElementById("status");
let tree;
function add(tag, text, container = view) {
  const element = document.createElement(tag);
  element.textContent = text;
  container.append(element);
  return element;
}
function show() {
  const id = select.value;
  const node = tree.nodes[id];
  const parentId = id.split("/").slice(0, -1).join("/");
  parent.disabled = !tree.nodes[parentId];
  view.replaceChildren();
  add("h2", id);
  add("p", `Confiança ${(node.state.tLvl * 100).toFixed(0)}% · ${node.state.current_mental_state} · ${node.outcome || "em andamento"}`);
  const history = add("ul", "");
  for (const message of node.state.messages) add("li", `${message.role === "user" ? "Viajante" : "Marta"} · ${message.content}`, history);
  for (const [intent, edge] of Object.entries(node.edges)) {
    const child = tree.nodes[edge.next];
    const section = add("article", "");
    add("h3", `${intent} · ${edge.action}`, section);
    add("p", `Viajante · ${edge.utterance}`, section);
    add("p", `Marta · ${edge.reply}`, section);
    add("p", `Origem ${edge.source} · ${(child.state.tLvl * 100).toFixed(0)}% · ${child.state.current_mental_state}`, section);
    const next = add("button", "Abrir nó filho", section);
    next.onclick = () => { select.value = edge.next; show(); };
  }
  const details = add("details", "");
  add("summary", "Estado comportamental e perfil", details);
  add("pre", JSON.stringify(node.state, null, 2), details);
}
parent.onclick = () => { select.value = select.value.split("/").slice(0, -1).join("/"); show(); };
select.onchange = show;
try {
  const response = await fetch("/api/taverna/arvore");
  if (!response.ok) throw new Error("árvore indisponível");
  tree = await response.json();
  for (const id of Object.keys(tree.nodes)) select.add(new Option(id, id));
  status.textContent = `${Object.keys(tree.nodes).length} nós · ${tree.experiment?.profile || "controle"}`;
  select.value = tree.root;
  show();
} catch (error) {
  status.textContent = error.message;
}
